"""Core assistant tools: memory, time, files, code execution."""
from datetime import datetime
from .context import tool


def tools(ctx):
    def remember(content):
        ctx.memory.remember(content)
        return "Remembered."

    def recall(query):
        hits = ctx.memory.recall(query)
        return "\n".join(f"- {h}" for h in hits) if hits else "No matching memories."

    def current_time():
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def read_file(path, max_chars=8000):
        p = ctx.path(path)
        if not p.is_file():
            return f"ERROR: not a file: {path}"
        return p.read_text(errors="replace")[: int(max_chars)]

    def run_code(code):
        return ctx.sandbox.run_python(code)

    s = {"type": "string"}
    return [
        tool("remember", "Store a durable fact about the user.", {"content": s}, ["content"], remember),
        tool("recall", "Search stored memories by keyword.", {"query": s}, ["query"], recall),
        tool("current_time", "Get the current local date and time.",
handler=current_time),
        tool(
            "read_file",
            "Read a text file from the agent workspace.",
            {"path": s, "max_chars": {"type": "integer"}},
            ["path"],
            read_file,
        ),
        tool(
            "run_code",
            "Execute Python in an isolated sandbox with a timeout. Print results.",
            {"code": s},
            ["code"],
            run_code,
        ),
    ]
