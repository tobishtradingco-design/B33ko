try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest
from agent.approvals import ApprovalStore
from agent.chunking import (chunk_text, map_reduce, split_ascii, needs_file,
                            reassemble, multipart_label)
from agent.jobs import JobStore
from agent.job_runner import JobRunner, DENIED_NO_APPROVER
from agent.llm_chain import backoff_delay, CircuitBreaker, FallbackLLM
from agent.mcp_client import McpSessionClient, McpNotReady
from agent.memory import Memory
from agent.sandbox import Sandbox
from agent.security import confine, check_command, redact
from agent.tools.context import Context


class ApprovalsTest(unittest.TestCase):
    def test_request_decide_expire(self):
        m = Memory(":memory:")
        a = ApprovalStore(m, ttl=1000)
        aid = a.request("send_email", {"to": "x"}, "test")
        self.assertEqual(len(a.pending()), 1)
        self.assertTrue(a.decide(aid, True, "tester"))
        self.assertIsNone(a.decide(aid, True))
        self.assertEqual(m.approvals_log()[0]["decision"], "approved")

    def test_expiry_audited(self):
        m = Memory(":memory:")
        a = ApprovalStore(m, ttl=-1)
        a.request("t", {})
        self.assertEqual(a.expire(), 1)
        self.assertEqual(len(a.pending()), 0)
        self.assertEqual(m.approvals_log()[0]["decision"], "expired")


class SecurityTest(unittest.TestCase):
    def test_symlink_escape_rejected(self):
        tmp = tempfile.mkdtemp()
        outside = tempfile.mkdtemp()
        link = os.path.join(tmp, "evil")
        try:
            os.symlink(outside, link)
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            confine(tmp, "evil/x.txt")
        self.assertTrue(str(confine(tmp, "ok/f.txt")).startswith(tmp))

    def test_command_policy(self):
        self.assertIsNone(check_command(["python3", "-m", "pytest"]))
        self.assertIn("DENIED", check_command(["rm", "-rf", "/"]))
        self.assertIn("DENIED", check_command(["echo", "hi; rm x"]))
        self.assertEqual(check_command([]), "DENIED: empty command")

    def test_redact(self):
        fake = "sk-" + "abcdefghabc"
        self.assertNotIn(fake, redact("key=" + fake))
        self.assertIn("[REDACTED]", redact("token=abc123"))


class ChunkingTest(unittest.TestCase):
    def test_map_reduce_discloses(self):
        r = map_reduce("z" * 5000, lambda c: f"[{len(c)}]")
        self.assertEqual(r["chunks"], 3)
        self.assertIn("compressed", r["cut"])

    def test_ascii_split_and_file_rule(self):
        self.assertEqual(len(split_ascii("a" * 9000)), 3)
        self.assertFalse(needs_file(split_ascii("a" * 9000)))
        self.assertTrue(needs_file(split_ascii("a" * 13000)))
        self.assertEqual(multipart_label(0, 2), "(part 1/2) ")

    def test_reassemble(self):
        r = reassemble(["ab", "cd"])
        self.assertEqual((r["text"], r["parts"], r["cut"]), ("abcd", 2, "none"))


class McpReadyTest(unittest.TestCase):
    def test_rejects_before_ready(self):
        c = McpSessionClient("http://mock", opener=lambda *a, **k: None)
        with self.assertRaises(McpNotReady):
            c._rpc("tools/list")
        with self.assertRaises(McpNotReady):
            c._rpc("tools/call", {"name": "x"})


class JobsStateTest(unittest.TestCase):
    def test_priority_order_and_states(self):
        m = Memory(":memory:")
        s = JobStore(m)
        s.add("task", {"t": "low"}, priority=20)
        s.add("task", {"t": "high"}, priority=1)
        due = s.due()
        self.assertEqual(json.loads(due[0]["payload"])["t"], "high")
        self.assertEqual(due[0]["status"], "queued")
        s.cancel(due[0]["id"])
        self.assertEqual(s.get(due[0]["id"])["status"], "cancelled")

    def test_idempotency(self):
        m = Memory(":memory:")
        s = JobStore(m)
        a = s.add("task", {"t": "x"}, idempotency_key="k1")
        b = s.add("task", {"t": "x"}, idempotency_key="k1")
        self.assertEqual(a, b)

    def test_retry_then_failed(self):
        m = Memory(":memory:")
        s = JobStore(m)
        jid = s.add("task", {"t": "x"})
        self.assertEqual(s.fail_or_retry(jid, "e1"), "retry")
        self.assertEqual(s.fail_or_retry(jid, "e2"), "retry")
        self.assertEqual(s.fail_or_retry(jid, "e3"), "failed")
        self.assertEqual(s.get(jid)["status"], "failed")


class DeniedNoApproverTest(unittest.TestCase):
    def test_unattended_fails_closed(self):
        from agent.core import Agent

        class FakeLLM:
            def chat(self, *a, **k):
                class M:
                    content = ""
                    tool_calls = [type("C", (), {"id": "1", "function": type(
                        "F", (), {"name": "send_email",
                                  "arguments": '{"to":"a","subject":"s","body":"b"}'})()})()]
                return M()

        class FakeLLM2:
            def chat(self, *a, **k):
                class M:
                    content = "done"
                    tool_calls = None
                return M()

        a = Agent(llm=FakeLLM(), memory=Memory(":memory:"), unattended=True)
        out = a._invoke("send_email", {"to": "a", "subject": "s", "body": "b"})
        self.assertIn(DENIED_NO_APPROVER, out)

    def test_runner_marks_waiting(self):
        m = Memory(":memory:")
        JobStore(m).add("task", {"task": "send the email now"})

        class Ag:
            unattended = False

            def run(self, task):
                return DENIED_NO_APPROVER + ": approval needed"

        r = JobRunner(m, agent_factory=lambda: Ag(), notify=lambda x: None).run_due()
        self.assertEqual(r, [(1, "waiting_approval")])


class BreakerTest(unittest.TestCase):
    def test_backoff_bounds(self):
        for i in range(5):
            d = backoff_delay(i)
            self.assertGreaterEqual(d, 2 ** i)
            self.assertLessEqual(d, 31.0)

    def test_breaker_opens_and_skips(self):
        b = CircuitBreaker(threshold=2, cooldown=60)
        b.record("p:m", False)
        b.record("p:m", False)
        self.assertFalse(b.allow("p:m"))

        class Fail:
            def chat(self, *a, **k):
                raise RuntimeError("down")

        fb = FallbackLLM(chain=[("p", "m")], factory=lambda p, m: Fail(),
                         breaker=b, sleep=lambda s: None)
        with self.assertRaises(Exception):
            fb.chat([])
        self.assertIn("circuit-open", fb.attempts[0]["error"])


class KgTest(unittest.TestCase):
    def test_edges(self):
        m = Memory(":memory:")
        m.kg_add("b33ko", "uses", "ollama")
        self.assertEqual(m.kg_query(src="b33ko")[0]["dst"], "ollama")
        self.assertEqual(m.kg_query(rel="uses")[0]["src"], "b33ko")


class ObjectStatusTest(unittest.TestCase):
    def test_honest_unavailable(self):
        from agent import objectstore
        for k in ("HARK_R2_ENDPOINT", "HARK_R2_KEY", "HARK_S3_BUCKET", "HARK_S3_KEY",
                  "HARK_R2_ACCESS_KEY_ID", "HARK_S3_ACCESS_KEY_ID",
                  "HARK_EFS_PATH", "HARK_OBJECT_STORE", "HARK_ENABLE_OBJECT_STORE"):
            os.environ.pop(k, None)
        st = objectstore.backend_status()
        self.assertTrue(st["local"]["available"])
        self.assertFalse(st["r2"]["available"])
        self.assertIn("unavailable", st["s3"]["reason"])
        self.assertIn("DISABLED", objectstore.put("a", b"x"))


class TelegramDeltaTest(unittest.TestCase):
    def test_help_status_updates(self):
        import sys
        sys.path.insert(0, ".")
        from tests.test_telegram import FakeGW
        gw = FakeGW()
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111},
                           "message_id": 20, "text": "/help"})
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111},
                           "message_id": 21, "text": "/status"})
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111},
                           "message_id": 22, "text": "/updates"})
        self.assertIn("Commands", gw.sent[0]["text"])
        self.assertIn("b33ko online", gw.sent[1]["text"])
        self.assertIn("approvals", gw.sent[2]["text"].lower())

    def test_multipart_labels(self):
        import sys
        sys.path.insert(0, ".")
        from tests.test_telegram import FakeGW
        gw = FakeGW()
        gw.send(111, "x" * 5000)
        self.assertEqual(len(gw.sent), 2)
        self.assertTrue(gw.sent[0]["text"].startswith("(part 1/2)"))


if __name__ == "__main__":
    unittest.main()
