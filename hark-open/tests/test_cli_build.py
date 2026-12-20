"""X1/X2/X7: hark.py CLI, build.py, pinned requirements, mock provider end to end,
and test hygiene (no writes to hark-open/data or hark-open/workspace)."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from agent.memory import Memory
from agent.tools.context import Context

REPO = _hark_test_env.REPO


def run_hark(args, tmp, extra_env=None, timeout=60):
    env = dict(os.environ)
    env.update({"MEMORY_DB": os.path.join(tmp, "memory.sqlite"),
                "PROJECTS_DB": os.path.join(tmp, "projects.sqlite"),
                "SCHEDULER_DB": os.path.join(tmp, "scheduler.sqlite"),
                "HARK_WORKSPACE": os.path.join(tmp, "ws")})
    env.pop("LLM_FALLBACK", None)
    env.pop("LLM_PROVIDER", None)
    env.update(extra_env or {})
    return subprocess.run([sys.executable, os.path.join(REPO, "hark.py")] + args,
                          cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout)


class HarkCliTest(unittest.TestCase):
    def test_help(self):
        r = run_hark(["--help"], tempfile.mkdtemp())
        self.assertEqual(r.returncode, 0, r.stderr)
        for flag in ("--provider", "--web", "--serve", "--tick", "--scheduler", "chat"):
            self.assertIn(flag, r.stdout)
        self.assertNotIn("live", r.stdout.lower())

    def test_mock_chat_end_to_end_and_restart(self):
        tmp = tempfile.mkdtemp()
        r = run_hark(["--provider", "mock", "chat", "--project", "e2e", "-m", "hello hive"], tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[MOCK PROVIDER", r.stdout)
        self.assertIn("hello hive", r.stdout)
        self.assertIn("MOCK", r.stderr)  # banner says mock, on stderr
        r2 = run_hark(["--provider", "mock", "chat", "-m", "second"], tmp)  # new process
        self.assertEqual(r2.returncode, 0, r2.stderr)
        con = sqlite3.connect(os.path.join(tmp, "projects.sqlite"))
        rows = con.execute("SELECT project, role, content FROM project_messages ORDER BY id").fetchall()
        self.assertEqual([(p, ro) for p, ro, _ in rows],
                         [("e2e", "user"), ("e2e", "assistant")] * 2)  # resumed 'e2e'

    def test_provider_from_env(self):
        r = run_hark(["chat", "-m", "env pick"], tempfile.mkdtemp(), {"LLM_PROVIDER": "mock"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[MOCK PROVIDER", r.stdout)

    def test_tick_runs_queue_job(self):
        tmp = tempfile.mkdtemp()
        from agent.jobs import JobStore
        mem = Memory(os.path.join(tmp, "memory.sqlite"))
        jid = JobStore(mem).add("task", {"task": "tick work"})
        mem.conn.close()
        r = run_hark(["--provider", "mock", "--tick"], tmp, {"HARK_QUEUE_SECONDS": "30"})
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["ran"], [])  # first start: job-queue first due in 30 s
        # make it due and tick again (simulates the scheduler coming back later)
        con = sqlite3.connect(os.path.join(tmp, "scheduler.sqlite"))
        con.execute("UPDATE sched_jobs SET next_run=0 WHERE name='job-queue'")
        con.commit()
        con.close()
        r = run_hark(["--provider", "mock", "--tick"], tmp)
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out["ran"], [["job-queue", "ok"]])
        self.assertEqual(out["recovered"]["missed"], ["job-queue"])
        mem = Memory(os.path.join(tmp, "memory.sqlite"))
        self.assertEqual(JobStore(mem).get(jid)["status"], "done")
        self.assertIn("MOCK", JobStore(mem).get(jid)["result"])

    def test_scheduler_loop_bounded(self):
        tmp = tempfile.mkdtemp()
        r = run_hark(["--provider", "mock", "--scheduler", "--poll", "0", "--max-ticks", "2"], tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        con = sqlite3.connect(os.path.join(tmp, "scheduler.sqlite"))
        names = [n for (n,) in con.execute("SELECT name FROM sched_jobs")]
        self.assertEqual(names, ["job-queue"])


class BuildTest(unittest.TestCase):
    def test_build_help(self):
        r = subprocess.run([sys.executable, os.path.join(REPO, "build.py"), "--help"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0)
        self.assertIn("--backend", r.stdout)

    def test_backend_smoke(self):
        sys.path.insert(0, REPO)
        import build
        ok, rep = build.backend_smoke(out=lambda *a: None)
        self.assertTrue(ok, rep)
        self.assertEqual(rep["no_token"], 401)
        self.assertIn("smoke", rep["projects"])
        self.assertEqual(os.environ.get("LLM_PROVIDER"), None)  # env restored

    def test_requirements_pinned(self):
        with open(os.path.join(REPO, "requirements.txt")) as fh:
            lines = [ln.split("#")[0].strip() for ln in fh]
        reqs = [ln for ln in lines if ln]
        self.assertTrue(reqs)
        for ln in reqs:
            self.assertRegex(ln, r"^[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.]*$")
        names = {ln.split("==")[0].lower() for ln in reqs}
        self.assertIn("openai", names)


class HygieneTest(unittest.TestCase):
    def test_default_paths_point_outside_repo(self):
        data_dir = os.path.join(REPO, "data")
        ws_dir = os.path.join(REPO, "workspace")
        for key in ("MEMORY_DB", "PROJECTS_DB", "SCHEDULER_DB", "HARK_WORKSPACE"):
            path = os.path.abspath(os.environ[key])
            self.assertFalse(path.startswith(data_dir) or path.startswith(ws_dir), key)
            self.assertTrue(path.startswith(_hark_test_env.TMP), key)
        m = Memory()
        self.assertTrue(os.path.abspath(m.db_path).startswith(_hark_test_env.TMP))
        self.assertTrue(str(Context().workspace).startswith(os.path.realpath(_hark_test_env.TMP)))


if __name__ == "__main__":
    unittest.main()
