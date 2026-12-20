try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest
from agent.jobs import JobStore
from agent.job_runner import JobRunner
from agent.llm_chain import parse_fallback, FallbackLLM
from agent.long_input import chunk_text, summarize_long
from agent.memory import Memory
from agent.sandbox import Sandbox
from agent.tools.context import Context


class FallbackTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_fallback("a:m1, bad, b:m2"), [("a", "m1"), ("b", "m2")])
        self.assertEqual(parse_fallback(""), [])

    def test_falls_through_and_reports(self):
        class Fail:
            def chat(self, *a, **k):
                raise RuntimeError("down")
        class Msg:
            content = "hi"
            tool_calls = None
        class Good:
            last_provider = "g:gm"
            last_latency_ms = 5
            def chat(self, *a, **k):
                return Msg()
        fb = FallbackLLM(chain=[("f", "fm"), ("g", "gm")],
                         factory=lambda p, m: Fail() if p == "f" else Good())
        self.assertEqual(fb.chat([]).content, "hi")
        self.assertEqual(fb.last_provider, "g:gm")
        self.assertFalse(fb.attempts[0]["ok"])
        self.assertTrue(fb.attempts[1]["ok"])

    def test_all_fail_raises(self):
        class Fail:
            def chat(self, *a, **k):
                raise RuntimeError("down")
        fb = FallbackLLM(chain=[("f", "fm")], factory=lambda p, m: Fail())
        with self.assertRaises(Exception):
            fb.chat([])


class JobsTest(unittest.TestCase):
    def test_add_due_mark(self):
        m = Memory(":memory:")
        s = JobStore(m)
        jid = s.add("task", {"task": "hello"})
        self.assertEqual(len(s.due()), 1)
        s.mark(jid, "done", "ok")
        self.assertEqual(s.get(jid)["status"], "done")

    def test_runner_executes_and_notifies(self):
        m = Memory(":memory:")
        JobStore(m).add("task", {"task": "t"})
        notes = []
        r = JobRunner(m, notify=notes.append)
        self.assertEqual(r.run_due(), [(1, "done")])
        self.assertTrue(notes[0].startswith("job #1 done"))

    def test_cron_reschedules(self):
        m = Memory(":memory:")
        s = JobStore(m)
        s.add("cron", {"name": "c", "every_minutes": 5, "task": "t"})
        JobRunner(m, notify=lambda x: None).run_due()
        pend = [j for j in s.pending() if j["kind"] == "cron"]
        self.assertEqual(len(pend), 1)

    def test_queue_add_replies_queued(self):
        from agent.tools import ext_tools
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in ext_tools.tools(ctx)}
        self.assertTrue(fns["queue_add"](task="do x").startswith("queued"))
        self.assertIn("every 5", fns["cron_add"](name="n", every_minutes="5", task="t"))


class LongInputTest(unittest.TestCase):
    def test_chunks_and_discloses(self):
        self.assertEqual(len(chunk_text("a" * 5000)), 3)
        r = summarize_long("a" * 5000, lambda c: f"[{len(c)}]")
        self.assertEqual(r["chunks"], 3)
        self.assertIn("compressed", r["cut"])
        r1 = summarize_long("short", lambda c: c)
        self.assertIn("one chunk", r1["cut"])


class ExtToolsTest(unittest.TestCase):
    def test_github_validates(self):
        from agent.tools import ext_tools
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in ext_tools.tools(ctx)}
        self.assertIn("ERROR", fns["github_read"](repo="bad", path="x"))
        self.assertIn("ERROR", fns["github_read"](repo="o/n", path="../etc"))

    def test_skydive_config_error(self):
        from agent.tools import ext_tools
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in ext_tools.tools(ctx)}
        os.environ.pop("SKYDIVE_URL", None)
        self.assertIn("not configured", fns["skydive_inspect"](target="t"))


class PaymentsTest(unittest.TestCase):
    def test_flag_gated_and_preview(self):
        from agent.tools import commerce
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in commerce.tools(ctx)}
        os.environ.pop("HARK_ENABLE_PAYMENTS", None)
        self.assertIn("DISABLED", fns["stripe_order"](amount="1", currency="USD", payee="p"))
        os.environ["HARK_ENABLE_PAYMENTS"] = "1"
        out = fns["stripe_order"](amount="12.5", currency="USD", payee="acme", description="d")
        self.assertIn("12.50 USD to acme", out)
        os.environ.pop("HARK_ENABLE_PAYMENTS", None)


class ChannelsTest(unittest.TestCase):
    def test_gated(self):
        from agent import channels_p3
        os.environ.pop("HARK_ENABLE_CHANNELS", None)
        self.assertIn("DISABLED", channels_p3.send_slack("hi"))


class GoogleTest(unittest.TestCase):
    def test_gated_mock(self):
        from agent import google_oauth
        os.environ.pop("HARK_ENABLE_GOOGLE_OAUTH", None)
        self.assertIn("DISABLED", google_oauth.gmail_draft("a", "s", "b"))
        os.environ["HARK_ENABLE_GOOGLE_OAUTH"] = "1"
        os.environ["GOOGLE_OAUTH_CLIENT_ID"] = "c"
        self.assertIn("MOCK-QUEUED", google_oauth.calendar_add("t", "w"))
        os.environ.pop("HARK_ENABLE_GOOGLE_OAUTH", None)


class ImageTest(unittest.TestCase):
    def test_gated(self):
        from agent.tools import design
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in design.tools(ctx)}
        os.environ.pop("HARK_ENABLE_IMAGE_GEN", None)
        self.assertIn("DISABLED", fns["generate_image_asset"](prompt="bee"))


class VectorTest(unittest.TestCase):
    def test_ranked_and_fallback(self):
        from agent.vector_memory import VectorMemory, embed
        m = Memory(":memory:")
        m.remember("the bee likes honey")
        m.remember("unrelated zebra")
        vm = VectorMemory(m)
        self.assertIn("honey", vm.recall_ranked("honey bee")[0])
        self.assertTrue(embed("x"))


class ObjectStoreTest(unittest.TestCase):
    def test_gated_local_driver(self):
        from agent import objectstore
        os.environ.pop("HARK_ENABLE_OBJECT_STORE", None)
        os.environ.pop("HARK_OBJECT_STORE", None)
        self.assertIn("DISABLED", objectstore.put("a", b"x"))
        tmp = tempfile.mkdtemp()
        os.environ["HARK_OBJECT_STORE"] = tmp
        objectstore.put("a.bin", b"data")
        self.assertEqual(objectstore.get("a.bin"), b"data")
        with self.assertRaises(ValueError):
            objectstore.put("../evil", b"x")
        os.environ.pop("HARK_OBJECT_STORE", None)


class AsciiTest(unittest.TestCase):
    def test_to_ascii(self):
        from agent.urlreader import to_ascii
        self.assertEqual(to_ascii("caf\u00e9 \u2603"), "caf? ?")


class ProjectsTest(unittest.TestCase):
    def test_cli_telegram_api_share_store(self):
        m = Memory(":memory:")
        m.project_get_or_create("shared")
        m.project_add_message("shared", "user", "from-cli")
        self.assertEqual(m.project_messages("shared")[0]["content"], "from-cli")


if __name__ == "__main__":
    unittest.main()
