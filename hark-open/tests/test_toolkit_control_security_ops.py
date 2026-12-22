try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import logging
import os
import tempfile
import threading
import time
import unittest

from tests.test_toolkit_common import env, handlers, make_ctx


class _Msg:
    def __init__(self, c):
        self.content = c
        self.tool_calls = []


class ScriptLLM:
    """Offline fake: plans 2 subtasks, answers each, merges. Optional gate blocks calls."""

    def __init__(self, gate=None):
        self.gate = gate
        self.calls = []

    def chat(self, messages, tools=None, **kw):
        if self.gate:
            self.gate.wait(5)
        sys_ = messages[0]["content"]
        user = messages[-1]["content"]
        self.calls.append(user)
        if "Break the goal" in sys_:
            return _Msg("research|find facts\nwriter|write it up")
        if "Merge" in sys_:
            return _Msg("MERGED")
        return _Msg(f"done: {user}")


class ControlPlaneTest(unittest.TestCase):
    def setUp(self):
        self.ctx = make_ctx()

    def ctl(self, llm):
        from agent.toolkit.control import AgentControl
        self.ctx.agent_control = AgentControl(llm_factory=lambda: llm)
        return handlers(self.ctx)[0]

    def test_create_message_collect(self):
        gate = threading.Event()
        llm = ScriptLLM(gate)
        f = self.ctl(llm)
        # fill the pool so the run under test stays queued while we message it
        rid = json.loads(f["agent_create"](role="research", task="look up bees"))["id"]
        st = json.loads(f["agent_status"](run_id=rid))[0]
        self.assertIn(st["status"], ("queued", "running"))
        gate.set()
        out = json.loads(f["agent_collect"](run_id=rid, wait_seconds=5))
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["result"], "done: look up bees")
        self.assertIn("ERROR", f["agent_message"](run_id=rid, text="late"))
        self.assertIn("ERROR", f["agent_create"](role="hacker", task="x"))
        self.assertIn("ERROR", f["agent_collect"](run_id="a999"))

    def test_message_before_start_reaches_prompt(self):
        from agent.toolkit.control import AgentControl
        llm = ScriptLLM()
        c = AgentControl(llm_factory=lambda: llm, max_workers=1)
        block = threading.Event()
        c.pool.submit(block.wait, 5)  # occupy the only worker
        rid = c.create("writer", "draft intro")
        self.assertEqual(c.message(rid, "keep it short")["applies"], "at start")
        block.set()
        self.assertEqual(c.collect(rid, 5)["status"], "done")
        self.assertIn("keep it short", llm.calls[-1])

    def test_cancel_queued_and_running(self):
        from agent.toolkit.control import AgentControl
        gate = threading.Event()
        c = AgentControl(llm_factory=lambda: ScriptLLM(gate), max_workers=1)
        r1 = c.create("code", "one")
        r2 = c.create("code", "two")
        time.sleep(0.05)
        self.assertTrue(c.cancel(r2)["cancelled"])
        self.assertTrue(c.cancel(r1)["cancelled"])
        gate.set()
        self.assertEqual(c.collect(r1, 5)["status"], "cancelled")
        self.assertIsNone(c.collect(r1)["result"])
        self.assertEqual(c.collect(r2, 5)["status"], "cancelled")
        self.assertFalse(c.cancel(r2)["cancelled"])

    def test_delegate_runs_orchestrator(self):
        f = self.ctl(ScriptLLM())
        rid = json.loads(f["agent_delegate"](goal="bee report"))["id"]
        out = json.loads(f["agent_collect"](run_id=rid, wait_seconds=5))
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["result"]["final"], "MERGED")
        self.assertEqual(out["result"]["ok_count"], 2)

    def test_failure_reported(self):
        class Boom:
            def chat(self, *a, **k):
                raise RuntimeError("provider down")
        f = self.ctl(Boom())
        rid = json.loads(f["agent_create"](role="code", task="x"))["id"]
        out = json.loads(f["agent_collect"](run_id=rid, wait_seconds=5))
        self.assertEqual(out["status"], "failed")
        self.assertIn("provider down", out["error"])

    def test_nested_agents_cannot_spawn(self):
        self.ctx.depth = 1
        f = self.ctl(ScriptLLM())
        self.assertIn("nested", f["agent_create"](role="code", task="x"))


class SecretScanTest(unittest.TestCase):
    def test_scan_reports_without_values(self):
        ctx = make_ctx()
        f, _ = handlers(ctx)
        gh = "ghp_" + "A1b2C3d4E5" * 4
        sk = "sk-" + "Zz9" * 10
        aws = "AKIA" + "ABCDEFGHIJKLMNOP"
        (ctx.workspace / "conf").mkdir()
        (ctx.workspace / "conf/app.env").write_text(
            f"GITHUB={gh}\nOPENAI={sk}\napi_key = 'abcdef1234567890'\nkey=os.environ\n")
        (ctx.workspace / "notes.txt").write_text(f"aws {aws}\nnothing here\n")
        (ctx.workspace / "bin.dat").write_bytes(b"\0\0" + gh.encode())
        out = f["secret_scan"](path=".")
        for v in (gh, sk, aws, "abcdef1234567890"):
            self.assertNotIn(v, out)
        res = json.loads(out)
        kinds = sorted((x["path"], x["kind"]) for x in res["findings"])
        self.assertEqual(kinds, [("conf/app.env", "generic_assignment"),
                                 ("conf/app.env", "github_token"),
                                 ("conf/app.env", "openai_key"),
                                 ("notes.txt", "aws_access_key")])
        self.assertTrue(all(len(x["fingerprint"]) == 12 for x in res["findings"]))
        self.assertTrue(f["secret_scan"](path="../..").startswith("ERROR"))
        one = json.loads(f["secret_scan"](path="notes.txt"))
        self.assertEqual(one["count"], 1)


class AuditLogTest(unittest.TestCase):
    def test_append_query_redacts(self):
        ctx = make_ctx()
        f, _ = handlers(ctx)
        f["audit_append"](actor="ops", action="deploy.start", target="site",
                          outcome="ok", detail="token=supersecretvalue123")
        f["audit_append"](actor="dev", action="tool.call", target="fs_write",
                          outcome="ok", detail="")
        rows = json.loads(f["audit_query"](actor="ops", action="deploy.*", limit=10))
        self.assertEqual(len(rows), 1)
        self.assertNotIn("supersecretvalue123", rows[0]["detail"])
        self.assertIn("ERROR", f["audit_append"](actor="", action="x", target="",
                                                 outcome="", detail=""))
        self.assertEqual(len(json.loads(f["audit_query"](actor="", action="", limit=10))), 2)


class OpsTest(unittest.TestCase):
    def test_health(self):
        ctx = make_ctx()
        f, _ = handlers(ctx)
        h = json.loads(f["health_check"]())
        self.assertEqual(h["status"], "ok")
        self.assertTrue(h["checks"]["database"]["ok"])
        self.assertTrue(h["checks"]["workspace"]["ok"])
        self.assertGreater(h["checks"]["tools"]["total"], 80)

    def test_logs_tail_redacted_and_file(self):
        f, _ = handlers(make_ctx())
        logging.getLogger("hark.test").warning("deploy failed token=abcdefsecret99")
        logging.getLogger("hark.test").info("unique-info-line-42")
        out = json.loads(f["logs_recent"](lines=50, level="WARNING", contains=""))
        joined = "\n".join(out["memory"])
        self.assertIn("deploy failed", joined)
        self.assertNotIn("abcdefsecret99", joined)
        self.assertNotIn("unique-info-line-42", joined)
        p = os.path.join(tempfile.mkdtemp(), "app.log")
        with open(p, "w") as fh:
            fh.write("".join(f"line {i}\n" for i in range(500)) + "password: hunter2hunter2\n")
        with env(HARK_LOG_FILE=p):
            out = json.loads(f["logs_recent"](lines=3, level="INFO", contains=""))
        self.assertEqual(out["file"][:2], ["line 498", "line 499"])
        self.assertNotIn("hunter2hunter2", out["file"][2])

    def test_metrics_count_calls_errors_denials(self):
        from agent.toolkit.ops import METRICS
        f, _ = handlers(make_ctx())
        b = METRICS.snapshot("tool.fs_read")
        f["fs_read"](path="missing.txt")
        f["memory_delete"](fact_id="", query="x")
        s = METRICS.snapshot("tool.")
        self.assertEqual(s["tool.fs_read.calls"], b.get("tool.fs_read.calls", 0) + 1)
        self.assertEqual(s["tool.fs_read.errors"], b.get("tool.fs_read.errors", 0) + 1)
        self.assertIn("tool.memory_delete.calls", json.loads(f["metrics_snapshot"](prefix="tool.memory")))


if __name__ == "__main__":
    unittest.main()
