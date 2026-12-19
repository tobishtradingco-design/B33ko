"""Coding agent tools: write files, run tests, run allow-listed commands (never
 via a shell)."""
import os
import shlex
import subprocess
import sys
from .context import tool
ALLOWED = {
    "ls",
    "cat",
    "echo",
    "pwd",
    "grep",
    "find",
    "wc",
    "head",
    "tail",
    "git",
    "python",
    "python3",
    "pytest",
    "node",
    "npm",
    "npx",
    "pip",
    "make",
    "tsc",
    "ruff",
    "black",
    "mypy",
}
BLOCKED_GIT = {"push", "remote", "config", "credential"}


def _run(argv, cwd, timeout):
    try:
        p = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={
                k: v
                for k, v in os.environ.items()
                if not any(x in k.upper() for x in ("KEY", "PASS", "TOKEN", "SECRET"))
            },
        )
    except subprocess.TimeoutExpired:
        return f"ERROR: timed out after {timeout}s"
    except FileNotFoundError:
        return f"ERROR: command not found: {argv[0]}"
    out = (p.stdout + p.stderr).strip()
    return f"exit={p.returncode}\n{out[-6000:]}"
def tools(ctx):
    timeout = int(os.getenv("SANDBOX_TIMEOUT", "20")) * 3

    def write_code(path, content):
        p = ctx.path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return f"Wrote {len(content)} chars to {path}"

    def run_tests(path="."):
        cwd = ctx.path(path)
        if not cwd.is_dir():
            return f"ERROR: not a directory: {path}"
        r = _run([sys.executable, "-m", "pytest", "-q"], cwd, timeout)
        if "No module named pytest" in r:
            r = _run([sys.executable, "-m", "unittest", "discover", "-v"], cwd, timeout)
        return r

    def run_command(command, cwd="."):
        argv = shlex.split(command)
        if not argv or argv[0] not in ALLOWED:
            return f"ERROR: command not allowed. Allowed: {', '.join(sorted(ALLOWED))}"
        if argv[0] == "git" and len(argv) > 1 and argv[1] in BLOCKED_GIT:
            return "ERROR: that git subcommand is blocked"
        if argv[0] in {"pip", "npm", "npx"} and os.getenv("HARK_ALLOW_INSTALL") != "1":
            return "ERROR: package installs disabled (set HARK_ALLOW_INSTALL=1 to enable)"
        for a in argv[1:]:
            if a.startswith("/") or ".." in a.split("/"):
                return f"ERROR: argument leaves the workspace: {a}"
        return _run(argv, ctx.path(cwd), timeout)

    s = {"type": "string"}
    return [
        tool(
            "write_code",
            "Create or overwrite a source file in the workspace.",
            {"path": s, "content": s},
            ["path", "content"],
            write_code,
        ),
        tool("run_tests", "Run the test suite (pytest, else unittest) in a workspace directory.", {"path": s}, [], run_tests),
        tool(
            "run_command",
            "Run an allow-listed dev command (git, python, node, grep, ls...) in the workspace. No shell.",
            {"command": s, "cwd": s},


              ["command"],
              run_command,
         ),
     ]
