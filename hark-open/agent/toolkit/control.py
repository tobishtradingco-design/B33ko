"""Agent control plane over agent.subagents: create, delegate, message, status,
cancel, collect. Runs execute on a small thread pool; nothing leaves the process
except through the configured LLM provider (LLM_PROVIDER=mock runs offline).

Cancellation is cooperative: a queued run never starts; a running LLM call is not
interrupted, but its result is discarded and the run ends as 'cancelled'.
Nested agents (ctx.depth > 0) cannot use the control plane (no recursive spawning)."""
import itertools
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .. import subagents
from .common import S, mk

TERMINAL = {"done", "failed", "cancelled"}


class AgentControl:
    def __init__(self, llm_factory=None, max_workers=4, max_runs=200):
        self.llm_factory = llm_factory
        self.pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="b33ko-agent")
        self.runs = {}
        self.max_runs = max_runs
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _llm(self):
        llm = self.llm_factory() if self.llm_factory else None
        return llm or subagents._default_llm()

    def _new(self, kind, role, task):
        with self._lock:
            active = [r for r in self.runs.values() if r["status"] not in TERMINAL]
            if len(active) >= self.max_runs:
                raise RuntimeError("too many active agent runs")
            rid = f"a{next(self._ids)}"
            self.runs[rid] = {"id": rid, "kind": kind, "role": role, "task": task,
                              "status": "queued", "messages": [], "result": None,
                              "error": None, "created": time.time(), "finished": None,
                              "cancel": False}
        return rid

    def _finish(self, rid, status, result=None, error=None):
        with self._lock:
            r = self.runs[rid]
            if r["cancel"]:
                status, result = "cancelled", None
            r.update(status=status, result=result, error=error, finished=time.time())

    def _start(self, rid, fn):
        def run():
            with self._lock:
                r = self.runs[rid]
                if r["cancel"]:
                    r.update(status="cancelled", finished=time.time())
                    return
                r["status"] = "running"
            try:
                self._finish(rid, "done", result=fn())
            except Exception as e:
                self._finish(rid, "failed", error=f"{type(e).__name__}: {e}"[:300])
        self.pool.submit(run)

    def create(self, role, task):
        role = (role or "").strip().lower()
        if role not in subagents.SPECIALISTS:
            raise ValueError(f"role must be one of {sorted(subagents.SPECIALISTS)}")
        if not str(task or "").strip():
            raise ValueError("task is required")
        rid = self._new("subagent", role, task)
        self._start(rid, lambda: subagents.SubAgent(role, self._llm()).solve(self._prompt(rid)))
        return rid

    def delegate(self, goal):
        if not str(goal or "").strip():
            raise ValueError("goal is required")
        rid = self._new("delegation", "planner", goal)
        self._start(rid, lambda: subagents.Orchestrator(self._llm()).delegate_detailed(goal))
        return rid

    def _prompt(self, rid):
        r = self.runs[rid]
        if not r["messages"]:
            return r["task"]
        notes = "\n".join(f"- {m['text']}" for m in r["messages"])
        return f"{r['task']}\n\nAdditional instructions from the supervisor:\n{notes}"

    def message(self, rid, text):
        with self._lock:
            r = self._get(rid)
            if r["status"] in TERMINAL:
                raise ValueError(f"run {rid} is {r['status']}; messages only reach active runs")
            r["messages"].append({"ts": time.time(), "text": str(text)[:4000]})
            started = r["status"] == "running"
        return {"id": rid, "queued_messages": len(r["messages"]),
                "applies": ("recorded only: the run already started and subagents read "
                            "messages at start") if started else "at start"}

    def _get(self, rid):
        r = self.runs.get(rid)
        if not r:
            raise KeyError(f"unknown run {rid}")
        return r

    def status(self, rid=""):
        with self._lock:
            rs = [self._get(rid)] if rid else list(self.runs.values())
            return [{k: r[k] for k in ("id", "kind", "role", "status", "created", "finished",
                                         "error")} | {"task": r["task"][:120]} for r in rs]

    def cancel(self, rid):
        with self._lock:
            r = self._get(rid)
            if r["status"] in TERMINAL:
                return {"id": rid, "status": r["status"], "cancelled": False}
            r["cancel"] = True
            if r["status"] == "queued":
                r.update(status="cancelled", finished=time.time())
        return {"id": rid, "status": r["status"], "cancelled": True}

    def collect(self, rid, wait=0.0):
        deadline = time.time() + max(0.0, min(float(wait or 0), 120.0))
        while True:
            with self._lock:
                r = dict(self._get(rid))
            if r["status"] in TERMINAL or time.time() >= deadline:
                break
            time.sleep(0.02)
        return {"id": rid, "status": r["status"], "result": r["result"], "error": r["error"]}


def tools(ctx):
    def ctl():
        c = getattr(ctx, "agent_control", None)
        if c is None:
            c = AgentControl(llm_factory=getattr(ctx, "llm_factory", None))
            ctx.agent_control = c
        return c

    def guard():
        if getattr(ctx, "depth", 0) > 0:
            raise PermissionError("nested agents cannot spawn or control agents")

    def agent_create(role, task):
        guard()
        return {"id": ctl().create(role, task)}

    def agent_delegate(goal):
        guard()
        return {"id": ctl().delegate(goal)}

    def agent_message(run_id, text):
        guard()
        return ctl().message(run_id, text)

    def agent_status(run_id=""):
        return ctl().status(run_id)

    def agent_cancel(run_id):
        guard()
        return ctl().cancel(run_id)

    def agent_collect(run_id, wait_seconds=0):
        return ctl().collect(run_id, wait_seconds)

    G = "agents"
    return [
        mk("agent_create", "Start a specialist subagent (research/code/design/writer/browser).",
           {"role": S, "task": S}, agent_create, G, "write"),
        mk("agent_delegate", "Plan a goal and run specialists in parallel; returns a run id.",
           {"goal": S}, agent_delegate, G, "write"),
        mk("agent_message", "Send extra instructions to an active run.",
           {"run_id": S, "text": S}, agent_message, G, "write"),
        mk("agent_status", "Status of one run or all runs.", {"run_id": S}, agent_status, G, "read"),
        mk("agent_cancel", "Cancel a run (queued: never starts; running: result discarded).",
           {"run_id": S}, agent_cancel, G, "write"),
        mk("agent_collect", "Get a run's result, optionally waiting up to N seconds.",
           {"run_id": S, "wait_seconds": {"type": "number"}}, agent_collect, G, "read"),
    ]
