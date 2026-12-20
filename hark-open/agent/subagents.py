"""Multi-agent orchestration: planner delegates to specialists in parallel.

Every call goes through the provider layer (agent.providers.make_llm / default_llm), so
LLM_PROVIDER=mock or --provider mock runs the whole flow offline. A failing subagent is
reported in the aggregate instead of sinking the others."""
import time
from concurrent.futures import ThreadPoolExecutor


def _default_llm():
    from .providers import default_llm
    return default_llm()

SPECIALISTS = {
    "research": "You are a research subagent. Gather and summarize facts with citations.",
    "code": "You are a coding subagent. Write, run and test code. Be precise.",
    "design": "You are a design subagent. Produce SVG, layouts, and visual specs.",
    "writer": "You are a writing subagent. Write docs, decks, and clear prose.",
    "browser": "You are a browser subagent. Navigate and extract web information.",
}


class SubAgent:
    def __init__(self, role, llm=None):
        self.role = role
        self.llm = llm or _default_llm()

    def solve(self, task):
        sys_prompt = SPECIALISTS.get(self.role, "You are a capable subagent.")
        msg = self.llm.chat([{"role": "system", "content": sys_prompt},
                             {"role": "user", "content": task}])
        return msg.content or ""


def parse_plan(text, max_tasks=5):
    tasks = []
    for line in (text or "").splitlines():
        if "|" not in line:
            continue
        role, _, task = line.partition("|")
        role = role.strip().lower().strip("-*0123456789. ")
        if role in SPECIALISTS and task.strip():
            tasks.append((role, task.strip()))
    return tasks[:max_tasks]


class Orchestrator:
    def __init__(self, llm=None):
        self.llm = llm or _default_llm()

    def delegate(self, goal):
        return self.delegate_detailed(goal)["final"]

    def delegate_detailed(self, goal, max_workers=5):
        """Plan, run specialists in parallel, merge. Returns a dict with the plan,
        per-subagent results (ok/error/provider/latency), the merged answer and which
        providers answered."""
        plan = self.llm.chat([
            {"role": "system", "content":
                "Break the goal into at most 5 subtasks. Return one per line as: ROLE|subtask. "
                "ROLE is one of: research, code, design, writer, browser. No other text."},
            {"role": "user", "content": goal}]).content
        tasks = parse_plan(plan)
        if not tasks:
            out = SubAgent("writer", self.llm).solve(goal)
            return {"goal": goal, "plan": [], "results": [
                {"role": "writer", "task": goal, "ok": True, "output": out}],
                "final": out, "ok_count": 1, "failed_count": 0,
                "providers": [getattr(self.llm, "last_provider", None)]}

        def run_one(rt):
            role, task = rt
            t0 = time.time()
            try:
                out = SubAgent(role, self.llm).solve(task)
                return {"role": role, "task": task, "ok": True, "output": out,
                        "latency_ms": int((time.time() - t0) * 1000)}
            except Exception as e:
                return {"role": role, "task": task, "ok": False, "output": "",
                        "error": f"{type(e).__name__}: {e}"[:300],
                        "latency_ms": int((time.time() - t0) * 1000)}

        with ThreadPoolExecutor(max_workers=max(1, min(len(tasks), max_workers))) as ex:
            results = list(ex.map(run_one, tasks))
        report = "\n\n".join(
            f"### {r['role'].upper()}: {r['task']}\n" +
            (r["output"] if r["ok"] else f"(subagent failed: {r['error']})")
            for r in results)
        ok = [r for r in results if r["ok"]]
        final = None
        if ok:
            try:
                final = self.llm.chat([
                    {"role": "system", "content": "Merge these specialist results into one concise, coherent answer."},
                    {"role": "user", "content": f"Goal: {goal}\n\n{report}"}]).content
            except Exception as e:
                final = None
                report += f"\n\n(merge step failed: {type(e).__name__}: {e})"
        return {"goal": goal, "plan": tasks, "results": results,
                "final": final or report, "ok_count": len(ok),
                "failed_count": len(results) - len(ok),
                "providers": [getattr(self.llm, "last_provider", None)]}
