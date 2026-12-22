"""Skill packs: load skills/catalog.json, check tools against the live registry, run skills.

What "run" means here, honestly:
  * A prompt skill is rendered from its template ({placeholders} filled from inputs) and
    sent through the provider layer (agent.providers / any object with .chat()).
  * A skill with no required tools is a single model call.
  * A skill with required tools runs inside agent.core.Agent with a tool registry scoped
    to exactly the skill's tools that exist right now (least privilege). Approval-gated
    tools still ask the human through the approve callback (default deny).
  * "planned" skills, and skills whose tools are all missing, never run: the result names
    the missing tools. Nothing is simulated.
  * "partial" skills run with the tools that exist; the result lists what is missing.
  * approval_level "explicit" skills refuse to run unless the caller passes approved=True.

The tool registry is imported read-only: this module never adds or changes tools.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

from .schema import validate

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[3]           # .../b33ko
DEFAULT_CATALOG = REPO_ROOT / "skills" / "catalog.json"
DEFAULT_SCHEMA = REPO_ROOT / "skills" / "catalog.schema.json"
MAX_PROMPT_FILE = 12000


class SkillError(Exception):
    def __init__(self, code, message, **extra):
        super().__init__(message)
        self.code = code
        self.extra = extra


def live_tool_names(ctx=None):
    """Names in the live ToolRegistry (read-only). Builds a throwaway context when none given."""
    from ..tools.registry import ToolRegistry
    if ctx is None:
        from ..memory import Memory
        from ..sandbox import Sandbox
        from ..tools.context import Context
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
    return set(ToolRegistry(ctx).names())


class ScopedRegistry:
    """Read-only view of a ToolRegistry limited to an allow-list of tool names."""

    def __init__(self, inner, allowed):
        self._inner = inner
        self._allowed = set(allowed) & set(inner.names())

    def get(self, name):
        return self._inner.get(name) if name in self._allowed else None

    def names(self):
        return sorted(self._allowed)

    def schemas(self):
        return [s for s in self._inner.schemas() if s["function"]["name"] in self._allowed]


def _render(template, inputs):
    vals = {k: str(v) for k, v in (inputs or {}).items()}
    return re.sub(r"\{(\w+)\}", lambda m: vals.get(m.group(1), m.group(0)), template)


class SkillPacks:
    def __init__(self, catalog_path=None, tool_names=None, state_path=None):
        self.catalog_path = Path(catalog_path or os.getenv("B33KO_SKILL_CATALOG", DEFAULT_CATALOG))
        self.data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        self.skills = {s["id"]: s for s in self.data.get("skills", [])}
        self._tool_names = set(tool_names) if tool_names is not None else None
        self.state_path = Path(state_path) if state_path else None
        self._lock = threading.Lock()
        self.state = {"disabled": [], "usage": {}}
        if self.state_path and self.state_path.exists():
            try:
                self.state.update(json.loads(self.state_path.read_text()))
            except (ValueError, OSError):
                pass

    # ------------------------------------------------------------------ registry views
    @property
    def tool_names(self):
        if self._tool_names is None:
            self._tool_names = live_tool_names()
        return self._tool_names

    def validate(self, schema_path=None):
        schema = json.loads(Path(schema_path or DEFAULT_SCHEMA).read_text())
        return validate(self.data, schema)

    def list(self, status=None, category=None, q=None, runnable=None):
        out = []
        for s in self.skills.values():
            if status and s["status"] != status:
                continue
            if category and s["category"].lower() != category.lower():
                continue
            if q and q.lower() not in (s["name"] + " " + s["description"] + " " + s["id"]).lower():
                continue
            row = {k: s[k] for k in ("id", "name", "category", "status", "approval_level")}
            row["runnable"] = self.check(s["id"])["runnable"]
            if runnable is not None and row["runnable"] != runnable:
                continue
            out.append(row)
        return out

    def check(self, skill_id):
        """Live check: which required tools exist right now, and can the skill run."""
        s = self._get(skill_id)
        have = [t for t in s["required_tools"] if t in self.tool_names]
        missing_now = sorted(set(s["missing_tools"]) | {t for t in s["required_tools"] if t not in self.tool_names})
        has_prompt = bool(s.get("prompt"))
        enabled = skill_id not in self.state["disabled"]
        runnable = (s.get("kind", "prompt") == "prompt" and has_prompt and enabled
                    and s["status"] in ("built", "partial")
                    and (not s["required_tools"] or bool(have)))
        if s["status"] == "built" and missing_now:
            runnable = False  # registry regressed under a built skill: refuse, do not pretend
        return {"id": skill_id, "status": s["status"], "enabled": enabled, "tools_present": have,
                "tools_missing": missing_now, "runnable": runnable}

    def describe(self, skill_id):
        s = dict(self._get(skill_id))
        s["live"] = self.check(skill_id)
        return s

    def _get(self, skill_id):
        s = self.skills.get(skill_id)
        if not s:
            raise SkillError("unknown_skill", f"no skill with id {skill_id}")
        return s

    # ------------------------------------------------------------------ activation + usage
    def set_enabled(self, skill_id, enabled):
        self._get(skill_id)
        with self._lock:
            d = set(self.state["disabled"])
            (d.discard if enabled else d.add)(skill_id)
            self.state["disabled"] = sorted(d)
            self._save()

    def _record(self, skill_id, ok, provider):
        with self._lock:
            u = self.state["usage"].setdefault(skill_id, {"runs": 0, "ok": 0, "failed": 0})
            u["runs"] += 1
            u["ok" if ok else "failed"] += 1
            u["last_provider"] = provider
            u["last_run"] = int(time.time())
            self._save()

    def _save(self):
        if self.state_path:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(self.state, indent=1))

    # ------------------------------------------------------------------ execution
    def build_prompt(self, skill_id, inputs=None):
        s = self._get(skill_id)
        inputs = dict(inputs or {})
        for name, spec in (s.get("inputs") or {}).items():
            if spec.get("required") and not str(inputs.get(name, "")).strip():
                raise SkillError("missing_input", f"missing_input:{name}", input=name)
        text = _render(s["prompt"], inputs)
        if s.get("prompt_file"):
            p = (REPO_ROOT / s["prompt_file"]).resolve()
            if REPO_ROOT not in p.parents:
                raise SkillError("bad_prompt_file", "prompt_file escapes the repo")
            text = p.read_text(encoding="utf-8")[:MAX_PROMPT_FILE] + "\n\n" + text
        return text

    def run(self, skill_id, inputs=None, llm=None, approve=None, approved=False, memory=None,
            workspace=None, max_steps=8, agent_factory=None):
        """Run one skill. Returns a dict; never raises for expected failures."""
        try:
            s = self._get(skill_id)
        except SkillError as e:
            return {"ok": False, "skill": skill_id, "error": e.code, "message": str(e)}
        live = self.check(skill_id)
        base = {"skill": skill_id, "status": s["status"], "tools_missing": live["tools_missing"]}
        if not live["enabled"]:
            return {**base, "ok": False, "error": "disabled", "message": "skill is deactivated"}
        if not live["runnable"]:
            return {**base, "ok": False, "error": "not_runnable",
                    "message": (s.get("blocker") or "required tools are not built: "
                                + ", ".join(live["tools_missing"]) or "no runnable prompt")}
        if s["approval_level"] == "explicit" and approved is not True:
            return {**base, "ok": False, "error": "approval_required",
                    "message": "this skill needs explicit human approval before it runs"}
        try:
            prompt = self.build_prompt(skill_id, inputs)
        except SkillError as e:
            return {**base, "ok": False, "error": e.code, "message": str(e)}
        if llm is None:
            from ..providers import default_llm
            llm = default_llm()
        system = (f"You are running the B33KO skill '{s['name']}'. {s['description']} "
                  "Use only the tools provided. If something needed is missing, say so; never "
                  "claim an action happened unless a tool result shows it.")
        if live["tools_missing"]:
            system += " Not available in this deployment: " + ", ".join(live["tools_missing"]) + "."
        t0 = time.time()
        try:
            if not live["tools_present"]:
                msg = llm.chat([{"role": "system", "content": system},
                                {"role": "user", "content": prompt}])
                output, mode = msg.content or "", "model"
            else:
                if agent_factory is None:
                    from ..core import Agent
                    agent = Agent(approve=approve, llm=llm, memory=memory, workspace=workspace)
                else:
                    agent = agent_factory()
                agent.tools = ScopedRegistry(agent.tools, live["tools_present"])
                output, mode = agent.run(system + "\n\n" + prompt, max_steps=max_steps), "agent"
            provider = getattr(llm, "last_provider", None)
            self._record(skill_id, True, provider)
            return {**base, "ok": True, "mode": mode, "output": output, "provider": provider,
                    "tools_allowed": live["tools_present"], "latency_ms": int((time.time() - t0) * 1000),
                    "partial": s["status"] == "partial"}
        except Exception as e:  # provider/network failures are reported, not hidden
            kind = "unknown"
            try:
                from ..providers import classify_error
                kind = classify_error(e)
            except Exception:
                pass
            self._record(skill_id, False, getattr(llm, "last_provider", None))
            return {**base, "ok": False, "error": "provider_error", "kind": kind,
                    "message": f"{type(e).__name__}: {e}"[:300]}


def skillpack_tools(packs):
    """Tool dicts (agent.tools.registry.tool format) exposing list/describe/run, for whoever
    owns the registry to add. Not registered automatically by this module."""
    from ..tools.registry import tool
    s = {"type": "string"}

    def _list(status="", category="", q=""):
        return json.dumps(packs.list(status or None, category or None, q or None))[:8000]

    def _describe(skill_id):
        try:
            return json.dumps(packs.describe(skill_id))[:8000]
        except SkillError as e:
            return f"ERROR: {e}"

    return [tool("skill_list", "List B33KO skills (filters: status, category, q).",
                 {"status": s, "category": s, "q": s}, _list),
            tool("skill_describe", "Describe one B33KO skill with a live tool check.",
                 {"skill_id": s}, _describe)]
