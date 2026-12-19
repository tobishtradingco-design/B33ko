"""Runs code in an isolated subprocess with a timeout, scrubbed env and resource limits."""
import os
import subprocess
import sys
import tempfile


def _limits():
    try:
        import resource

        mem = int(os.getenv("SANDBOX_MEM_MB", "512")) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        cpu = int(os.getenv("SANDBOX_TIMEOUT", "20")) + 5
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
    except Exception:
        pass


class Sandbox:
    def __init__(self, timeout=None):
        self.timeout = int(timeout or os.getenv("SANDBOX_TIMEOUT", "20"))

    def run_python(self, code: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    cwd=tmp,
                    env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")},
                    preexec_fn=_limits if os.name == "posix" else None,
                )
            except subprocess.TimeoutExpired:
                return f"ERROR: execution timed out after {self.timeout}s"
        out = proc.stdout.strip()
        return out if proc.returncode == 0 else f"ERROR: {proc.stderr.strip() or out}"
