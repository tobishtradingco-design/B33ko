"""Specialties: save and run repeatable workflows."""
from ..specialties import Specialties
from .context import tool


def tools(ctx):
    store = Specialties()

    def save_specialty(name, description, template):
        store.save(name, description, template)
        return f"Saved specialty '{name}'."

    def list_specialties():
        items = store.all()
        return "\n".join(f"- {k}: {v['description']}" for k, v in items.items()) or "No specialties saved."

    def run_specialty(name, args=None):
        if ctx.depth >= 1:
            return "ERROR: specialties cannot be nested"
        try:
            prompt = store.render(name, args)
        except KeyError:
            return f"ERROR: unknown specialty '{name}'"
        from ..core import Agent

        # Nested run has no interactive approval callback and denies irreversible actions
        sub = Agent(
            memory=ctx.memory,
            llm=ctx.llm(),
            depth=ctx.depth + 1,
            workspace=ctx.workspace,
            jobs=ctx.jobs,
            projects=ctx.projects,
            interactive_approval=False,
        )
        return sub.run(prompt)

    s = {"type": "string"}
    return [
        tool(
            "save_specialty",
            "Save a repeatable workflow. template may use {placeholders}.",
            {"name": s, "description": s, "template": s},
            ["name", "description", "template"],
            save_specialty,
        ),
        tool(
            "run_specialty",
            "Run a saved workflow by name with args for its placeholders.",
            {"name": s, "args": {"type": "object"}},
            ["name"],
            run_specialty,
        ),
        tool("list_specialties", "List saved workflows.", handler=list_specialties),
    ]
