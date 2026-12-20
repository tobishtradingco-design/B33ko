"""Orchestrator: perception -> planning -> action -> evaluation loop."""
import json
import os
from .memory import Memory
from .prompts import SYSTEM_PROMPT, PLUGIN_PROMPT_TEMPLATE
from .sandbox import Sandbox
from .tools.context import Context
from .tools.registry import ToolRegistry
from .urlreader import to_ascii

MAX_TOOL_RESULT = 8000
MAX_HISTORY = 40


class Agent:
    DENIED_NO_APPROVER = "DENIED_NO_APPROVER"

    def __init__(self, approve=None, llm=None, memory=None, workspace=None, depth=0,
                 sandbox=None, plugins=None, unattended=False, url_fetcher=None,
                 auto_urls=None):
        if llm is None:
            from .providers import default_llm  # LLM_PROVIDER / LLM_FALLBACK / mock
            llm = default_llm()
        self.llm = llm
        self.url_fetcher = url_fetcher  # None -> SSRF-guarded agent.urlreader.fetch_url
        self.auto_urls = (os.getenv("HARK_AUTO_URLS", "1") != "0") if auto_urls is None else auto_urls
        self.last_url_report = []
        self.memory = memory or Memory()
        kw = {"workspace": workspace} if workspace else {}
        self.ctx = Context(memory=self.memory, sandbox=sandbox or Sandbox(),
                           llm_factory=lambda: self.llm, depth=depth, **kw)
        self.tools = ToolRegistry(self.ctx)
        self.plugins = plugins
        self.approve = approve or (lambda name, args: False)  # deny by default
        self.unattended = unattended
        self.history = []
        self.depth = depth
        self.approver_label = "human"  # recorded as the approver on minted tokens

    def _system(self, user_message=""):
        facts = self.memory.all_facts()
        mem = "\n".join(f"- {f}" for f in facts) if facts else "none yet"
        # recall-before-answer: surface top keyword hits for this message
        try:
            hits = self.memory.recall(" ".join(user_message.split()[:12]), 3) if user_message else []
            if hits:
                mem += "\n--- recall hits ---\n" + "\n".join(f"- {h}" for h in hits)
        except Exception:
            pass
        sys = f"{SYSTEM_PROMPT}\n\nKnown facts about the user:\n{mem}"
        if self.plugins:
            listing = self.plugins.describe()
            if listing:
                sys += "\n\n" + PLUGIN_PROMPT_TEMPLATE.format(listing=listing)
        return sys

    def _ascii(self, text):
        return to_ascii(text) if os.getenv("HARK_PLAIN_ASCII") == "1" else text

    def _attach_urls(self, user_message):
        """G13: fetch URLs found in the message in code; content arrives marked untrusted."""
        self.last_url_report = []
        if not self.auto_urls or self.depth > 0:
            return user_message
        from .url_attach import attach_urls, make_llm_summarizer, _extractive
        model_sum = make_llm_summarizer(self.llm)

        def summarize(chunk):
            if os.getenv("HARK_URL_SUMMARIZER", "model") != "model":
                return _extractive(chunk)
            try:
                return model_sum(chunk)
            except Exception:
                return _extractive(chunk)
        try:
            out, self.last_url_report = attach_urls(user_message, fetch=self.url_fetcher,
                                                    summarize=summarize)
            return out
        except Exception as e:  # never block the turn on URL handling
            self.last_url_report = [{"ok": False, "error": f"url attach failed: {e}"}]
            return user_message

    def run(self, user_message, max_steps=8):
        user_message = self._attach_urls(user_message)
        self.history.append({"role": "user", "content": user_message})
        self.history = self.history[-MAX_HISTORY:]
        for _ in range(max_steps):
            messages = [{"role": "system", "content": self._system(self.history[0]["content"] if self.history and self.history[0]["role"] == "user" else "")}] + self.history
            schemas = self.tools.schemas()
            if self.plugins:
                schemas = schemas + self.plugins.tool_schemas()
            msg = self.llm.chat(messages, tools=schemas)
            calls = getattr(msg, "tool_calls", None) or []
            entry = {"role": "assistant", "content": msg.content or ""}
            if calls:
                entry["tool_calls"] = [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments or "{}"}}
                    for c in calls]
            self.history.append(entry)
            if not calls:
                reply = self._ascii(msg.content or "")
                try:  # save-after: compact turn summary
                    self.memory.save_summary("turn", f"Q: {user_message[:200]} | A: {reply[:400]}")
                except Exception:
                    pass
                return reply
            for c in calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                    result = self._invoke(c.function.name, args)
                except json.JSONDecodeError:
                    result = "ERROR: tool arguments were not valid JSON"
                self.history.append({"role": "tool", "tool_call_id": c.id,
                                     "content": str(result)[:MAX_TOOL_RESULT]})
        return "(Reached max steps without finishing.)"

    def _invoke(self, name, args):
        # Plugin tools route through the manifest gate.
        if self.plugins and self.plugins.has(name):
            if self.depth > 0 or self.unattended:
                self.memory.audit_approval(name, args, "denied-no-approver", "agent")
                return "DENIED_NO_APPROVER: no approver in nested/unattended runs."
            meta = self.plugins.meta(name)
            if meta.get("needs_approval", True) and not self.approve(name, args):
                self.memory.audit_approval(name, args, "denied", "agent")
                return "DENIED: the user did not approve this action."
            try:
                return self.plugins.call(name, args)
            except Exception as e:
                return f"ERROR: plugin {name} failed: {e}"
        t = self.tools.get(name)
        if not t:
            return f"ERROR: unknown tool {name}"
        if t.get("needs_approval"):
            if self.depth > 0 or self.unattended:
                self.memory.audit_approval(name, args, "denied-no-approver", "agent")
                return "DENIED_NO_APPROVER: no approver in nested/unattended runs."
            if t.get("execute"):
                return self._invoke_token_gated(name, t, args)
            if not self.approve(name, args):
                self.memory.audit_approval(name, args, "denied", "agent")
                return "DENIED: the user did not approve this action."
            self.memory.audit_approval(name, args, "approved", "agent")
        try:
            return t["handler"](**args)
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"

    def _invoke_token_gated(self, name, t, args):
        """External-effect tools (Stripe, Gmail send, Calendar create, Slack, SMS).
        1. prepare(): preview with no effect (payee/amount/recipient), shown to the human.
        2. self.approve(): the human decision. Anything but an explicit yes denies.
        3. Only then core mints the single-use token bound to that exact preview and
           passes it to execute(). Handlers never mint tokens (default deny)."""
        from .integrations.approval import GATE, ApprovalError
        gate = t.get("gate") or GATE
        if "approval_token" in args:  # a model can never supply its own token
            self.memory.audit_approval(name, args, "denied", "agent")
            return "DENIED: approval_token is minted by core, not passed by the model."
        try:
            prev = t["prepare"](**args) if t.get("prepare") else None
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"
        if isinstance(prev, str):  # not configured / invalid input: nothing to approve
            return prev
        if not isinstance(prev, dict) or not prev.get("preview_id"):
            return f"ERROR: {name} produced no approval preview"
        pid = prev["preview_id"]
        shown = dict(args)
        if prev.get("summary"):
            shown["approval_summary"] = prev["summary"]
        try:
            ok = bool(self.approve(name, shown))
        except Exception:
            ok = False
        if not ok:
            gate.deny(pid, "human")
            self.memory.audit_approval(name, args, "denied", "agent")
            return "DENIED: the user did not approve this action."
        self.memory.audit_approval(name, args, "approved", "agent")
        try:
            token = gate.approve(pid, getattr(self, "approver_label", "") or "human")
        except ApprovalError as e:
            return f"DENIED: {e}"
        try:
            rest = {k: v for k, v in args.items() if k != "preview_id"}
            return t["execute"](pid, token, **rest)
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"
