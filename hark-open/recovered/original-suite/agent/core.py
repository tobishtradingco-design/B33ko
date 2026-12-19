"""The orchestrator: perception -> planning -> action -> evaluation loop."""
import json
import os
from .llm import LLM
from .urlreader import attach_urls, to_ascii
from .memory import Memory
from .prompts import SYSTEM_PROMPT
from .sandbox import Sandbox
from .tools.context import Context
from .tools.registry import ToolRegistry

MAX_TOOL_RESULT = 8000
MAX_HISTORY = 40
class Agent:
    def __init__(
        self,
        approve=None,
        llm=None,
        memory=None,
        workspace=None,
        depth=0,
        sandbox=None,
        auto_fetch=None,
        plain_ascii=None,
        jobs=None,
        projects=None,
        project_name=None,
        interactive_approval=None,
    ):
        self.auto_fetch = os.getenv("HARK_AUTO_FETCH", "1") == "1" if auto_fetch is None else bool(auto_fetch)
        self.plain_ascii = os.getenv("HARK_PLAIN_ASCII", "0") == "1" if plain_ascii is None else bool(plain_ascii)
        self.llm = llm or LLM()
        self.memory = memory or Memory()
        self.jobs = jobs
        self.projects = projects
        self.project_name = project_name
        kw = {"workspace": workspace} if workspace else {}
        has_interactive = (approve is not None) if interactive_approval is None else bool(interactive_approval)
        self.ctx = Context(
             memory=self.memory,
             sandbox=sandbox or Sandbox(),
             llm_factory=lambda: self.llm,
             depth=depth,
             jobs=self.jobs,
             projects=self.projects,
             interactive_approval=has_interactive,
             **kw,
        )
        self.tools = ToolRegistry(self.ctx)
        self.approve = approve or (lambda name, args: False)
        self.history = []
        if self.projects and self.project_name:
            self.load_project(self.project_name)

    def load_project(self, name):
        if not self.projects:
            return
        self.project_name = self.projects.set_active("cli", name)
        msgs = self.projects.messages(self.project_name, limit=MAX_HISTORY)
        self.history = [{"role": m["role"], "content": m["content"]} for m in
msgs if m["role"] in ("user", "assistant")]

    def _system(self):
        facts = self.memory.all_facts()
        mem = "\n".join(f"- {f}" for f in facts) if facts else "none yet"
        plugins_info = (
            ", ".join(self.tools.plugin_tools)
            if getattr(self.tools, "plugin_tools", None)
            else "none configured"
        )
        proj_line = f"\nActive project: {self.project_name}" if self.project_name else ""
        return (
            f"{SYSTEM_PROMPT}{proj_line}\nEnabled plugin tools: {plugins_info}\n\n"
            f"Known facts about the user:\n{mem}"
        )

    def _out(self, text):
        return to_ascii(text) if self.plain_ascii else text

    def run(self, user_message, max_steps=8):
        if self.auto_fetch:
            user_message = user_message + attach_urls(user_message, self.llm)
        self.history.append({"role": "user", "content": user_message})
        self.history = self.history[-MAX_HISTORY:]
        if self.projects and self.project_name:
            self.projects.append_message(self.project_name, "user", user_message)
        for _ in range(max_steps):
            messages = [{"role": "system", "content": self._system()}] + self.history
            msg = self.llm.chat(messages, tools=self.tools.schemas())
            calls = getattr(msg, "tool_calls", None) or []
            entry = {"role": "assistant", "content": msg.content or ""}
            if calls:
                entry["tool_calls"] = [
                     {
                         "id": c.id,
                         "type": "function",
                         "function": {"name": c.function.name, "arguments": c.function.arguments or "{}"},
                     }
                     for c in calls
                 ]
            self.history.append(entry)
            if not calls:
                reply = self._out(msg.content or "")
                if self.projects and self.project_name:
                    self.projects.append_message(self.project_name, "assistant", reply)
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
        tool = self.tools.get(name)
        if not tool:
            return f"ERROR: unknown tool {name}"
        if tool.get("needs_approval") and not self.approve(name, args):
            return "DENIED: the user did not approve this action."
        try:
            return tool["handler"](**args)
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"
        except Exception as e:
            return f"ERROR: {type(e).__name__}: {e}"
