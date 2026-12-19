"""Multi-agent orchestration: a planner delegates to specialist subagents in parallel."""
from concurrent.futures import ThreadPoolExecutor
from .llm import LLM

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
        self.llm = llm or LLM()

    def solve(self, task):
        sys_prompt = SPECIALISTS.get(self.role, "You are a capable subagent.")
        msg = self.llm.chat([{"role": "system", "content": sys_prompt}, {"role": "user", "content": task}])
        return msg.content or ""


def parse_plan(text, max_tasks=5):
    """Parse 'ROLE|subtask' lines; ignore anything malformed or with an unknown role."""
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
        self.llm = llm or LLM()

    def delegate(self, goal):
        plan = self.llm.chat(
            [
                {
                    "role": "system",
                    "content": (
                        "Break the goal into at most 5 subtasks. Return one per line as: ROLE|subtask. "
                        "ROLE is one of: research, code, design, writer, browser. No other text."
                    ),
                },
                {"role": "user", "content": goal},
            ]
        ).content
        tasks = parse_plan(plan)
        if not tasks:
            return SubAgent("writer", self.llm).solve(goal)
        with ThreadPoolExecutor(max_workers=len(tasks)) as ex:
            results = list(ex.map(lambda rt: (rt[0], rt[1], SubAgent(rt[0], self.llm).solve(rt[1])), tasks))
        report = "\n\n".join(f"### {r.upper()}: {t}\n{out}" for r, t, out in results)
        final = self.llm.chat(
            [
                {"role": "system", "content": "Merge these specialist results into one concise, coherent answer."},
                {"role": "user", "content": f"Goal: {goal}\n\n{report}"},
            ]
        ).content
        return final or report
