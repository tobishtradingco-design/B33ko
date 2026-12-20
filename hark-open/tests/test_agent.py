try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import tempfile
import unittest
from agent.core import Agent
from agent.memory import Memory
from agent.sandbox import Sandbox
from agent.tools.context import Context
from agent.tools.registry import ToolRegistry


class FakeMsg:
    def __init__(self, content="", calls=None):
        self.content = content
        self.tool_calls = calls or []


class FakeLLM:
    def __init__(self, script):
        self.script = list(script)
    def chat(self, messages, tools=None, model=None):
        return self.script.pop(0) if self.script else FakeMsg("done")


def mkagent(script, **kw):
    mem = Memory(":memory:")
    return Agent(approve=lambda n, a: False, llm=FakeLLM(script), memory=mem, **kw)


class MemoryTest(unittest.TestCase):
    def test_remember_recall(self):
        m = Memory(":memory:")
        m.remember("user likes tea")
        self.assertEqual(m.recall("tea"), ["user likes tea"])
        with self.assertRaises(ValueError):
            m.remember("  ")


class CoreLoopTest(unittest.TestCase):
    def test_plain_reply_no_tools(self):
        a = mkagent([FakeMsg("hello there")])
        self.assertEqual(a.run("hi"), "hello there")

    def test_unknown_tool_reported(self):
        call = type("C", (), {"id": "1", "function": type(
            "F", (), {"name": "nope", "arguments": "{}"})()})()
        a = mkagent([FakeMsg("", [call]), FakeMsg("done")])
        self.assertEqual(a.run("x"), "done")
        self.assertIn("unknown tool", a.history[2]["content"])

    def test_approval_deny_default(self):
        call = type("C", (), {"id": "1", "function": type(
            "F", (), {"name": "send_email", "arguments": '{"to":"a","subject":"s","body":"b"}'})()})()
        a = mkagent([FakeMsg("", [call]), FakeMsg("done")])
        a.run("send it")
        self.assertIn("DENIED", a.history[2]["content"])
        self.assertEqual(a.memory.approvals_log()[0]["decision"], "denied")

    def test_nested_never_approves(self):
        a = mkagent([FakeMsg("x")], depth=1)
        out = a._invoke("send_email", {"to": "a", "subject": "s", "body": "b"})
        self.assertIn("DENIED", out)


class RegistryCountTest(unittest.TestCase):
    def test_24_baseline_tools(self):
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        names = ToolRegistry(ctx).names()
        for t in ["remember", "recall", "current_time", "read_file", "run_code",
                  "send_email", "read_inbox", "add_calendar_event", "list_calendar_events",
                  "browser", "web_fetch", "web_research",
                  "write_code", "run_tests", "run_command",
                  "create_doc", "create_sheet", "create_deck",
                  "generate_svg", "build_landing_page", "scaffold_app",
                  "save_specialty", "run_specialty", "list_specialties"]:
            self.assertIn(t, names)
        self.assertGreaterEqual(len(names), 24)


class SandboxTest(unittest.TestCase):
    def test_runs_and_times_out(self):
        s = Sandbox(timeout=5)
        self.assertEqual(s.run_python("print(2+2)"), "4")
        self.assertIn("timed out", Sandbox(timeout=1).run_python("import time; time.sleep(3)"))
        self.assertIn("ERROR", s.run_python("raise ValueError('boom')"))

    def test_env_scrubbed(self):
        os.environ["HARK_TEST_SECRET"] = "shh"
        out = Sandbox(timeout=5).run_python("import os; print(os.environ.get('HARK_TEST_SECRET','none'))")
        self.assertEqual(out, "none")


class PromptTest(unittest.TestCase):
    def test_memory_injected(self):
        m = Memory(":memory:")
        m.remember("prefers ascii")
        a = Agent(llm=FakeLLM([]), memory=m)
        self.assertIn("prefers ascii", a._system())


class CommsTest(unittest.TestCase):
    def test_unconfigured_email_errors(self):
        from agent.tools import comms
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in comms.tools(ctx)}
        os.environ.pop("SMTP_HOST", None)
        self.assertIn("ERROR", fns["send_email"](to="a", subject="s", body="b"))
        self.assertTrue([t for t in comms.tools(ctx) if t["name"] == "send_email"][0]["needs_approval"])


class PublishTest(unittest.TestCase):
    def test_publish_flag_gated(self):
        from agent.tools import design
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        fns = {t["name"]: t["handler"] for t in design.tools(ctx)}
        os.environ.pop("HARK_ENABLE_PUBLISH", None)
        self.assertIn("DISABLED", fns["publish_site"](path="x"))
        self.assertTrue([t for t in design.tools(ctx) if t["name"] == "publish_site"][0]["needs_approval"])


if __name__ == "__main__":
    unittest.main()
