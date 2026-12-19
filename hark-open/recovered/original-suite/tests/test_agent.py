import json
import os
import random
import sys
import tempfile
import unittest
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent.core import Agent
from agent.memory import Memory
from agent.sandbox import Sandbox
from agent.scheduler import Scheduler
from agent.subagents import parse_plan
from agent.arena import Arena
from agent.tools import netsafe
from agent.tools.builtin import build_tools
from agent.tools.context import Context
from agent.tools.design import sanitize_svg


class FakeLLM:
    def __init__(self, script):
        self.script = list(script)
        self.model = "fake"

    def chat(self, messages, tools=None, model=None):
        return self.script.pop(0)


def call(name, args, cid="c1"):
    return NS(content="", tool_calls=[NS(id=cid, function=NS(name=name, arguments=json.dumps(args)))])


def say(text):
    return NS(content=text, tool_calls=None)


def make_agent(script, approve=None):
    tmp = tempfile.mkdtemp()
    return Agent(approve=approve, llm=FakeLLM(script), memory=Memory(":memory:"), workspace=tmp, auto_fetch=False)


class ToolSet(unittest.TestCase):
    def test_24_baseline_tools_and_approval_rule(self):
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
        base = build_tools(ctx, include_extended=False)
        self.assertEqual(len(base), 24)
        self.assertEqual([t["name"] for t in base if t["needs_approval"]], ["send_email"])

    def test_extended_tools_registered_with_registry(self):
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
        all_t = build_tools(ctx, include_extended=True)
        names = {t["name"] for t in all_t}
        for req in ("github_read", "skydive_inspect", "cron_add", "queue_add", "stripe_order"):
            self.assertIn(req, names)


class Loop(unittest.TestCase):
    def test_tool_then_answer(self):
        a = make_agent([call("remember", {"content": "likes tea"}), say("Done.")])
        self.assertEqual(a.run("remember I like tea"), "Done.")
        self.assertEqual(a.memory.all_facts(), ["likes tea"])

    def test_approval_denied_blocks_email(self):
        a = make_agent([call("send_email", {"to": "x@y.z", "subject": "s", "body": "b"}), say("ok")])
        a.run("email x")
        self.assertTrue(a.history[2]["content"].startswith("DENIED"))

    def test_approval_granted_reaches_handler(self):
        a = make_agent([call("send_email", {"to": "x@y.z", "subject": "s", "body": "b"}), say("ok")], approve=lambda n, args: True)
        a.run("email x")
        self.assertIn("SMTP_HOST not configured", a.history[2]["content"])
    def test_bad_json_args_and_unknown_tool(self):
        bad = NS(content="", tool_calls=[NS(id="c", function=NS(name="remember", arguments="{oops"))])
        a = make_agent([bad, call("nope", {}), say("fine")])
        self.assertEqual(a.run("x"), "fine")
        self.assertIn("not valid JSON", a.history[2]["content"])
        self.assertIn("unknown tool", a.history[4]["content"])

    def test_max_steps(self):
        a = make_agent([call("current_time", {}, f"c{i}") for i in range(3)])
        self.assertIn("max steps", a.run("loop", max_steps=3))


class Safety(unittest.TestCase):
    def setUp(self):
        self.ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
        self.t = {t["name"]: t["handler"] for t in build_tools(self.ctx)}

    def test_path_escape_blocked(self):
        with self.assertRaises(ValueError):
            self.ctx.path("../etc/passwd")

    def test_command_allowlist(self):
        self.assertIn("not allowed", self.t["run_command"]("rm -rf /"))
        self.assertIn("leaves the workspace", self.t["run_command"]("cat /etc/passwd"))
        self.assertIn("blocked", self.t["run_command"]("git push origin main"))
        self.assertIn("exit=0", self.t["run_command"]("echo hi"))

    def test_ssrf_blocked(self):
        for u in ("http://127.0.0.1/", "http://169.254.169.254/latest", "http://10.0.0.1", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                netsafe.check_url(u)

    def test_sandbox_runs_and_hides_env(self):
        os.environ["HARK_TEST_SECRET"] = "s3cret"
        try:
            self.assertEqual(Sandbox().run_python("print(1+1)"), "2")
            self.assertEqual(Sandbox().run_python("import os;print(os.environ.get('HARK_TEST_SECRET'))"), "None")
        finally:
            os.environ.pop("HARK_TEST_SECRET", None)

    def test_svg_sanitizer(self):
        ok = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><circle r="1"/></svg>'
        self.assertEqual(sanitize_svg("junk " + ok + " junk"), ok)
        for bad in (
            '<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg"><rect onclick="x()"/> </svg>',
            '<svg xmlns="http://www.w3.org/2000/svg"><image href="http://evil/x.png"/></svg>',
        ):
            with self.assertRaises(ValueError):
                sanitize_svg(bad)


class Outputs(unittest.TestCase):
    def setUp(self):
        self.ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
        self.t = {t["name"]: t["handler"] for t in build_tools(self.ctx)}

    def test_docs_sheet_deck_landing_scaffold(self):
        self.assertIn("Created", self.t["create_doc"]("notes", "# Hi\n- a"))
        self.assertIn("Created", self.t["create_sheet"]("s", [["a", "b"], [1, 2]]))
        self.assertIn("Created", self.t["create_deck"]("d", [{"title": "T", "bullets": ["x"]}]))
        self.assertIn("Saved", self.t["build_landing_page"]("lp", "<b>", "tag", [{"heading": "h", "body": "b"}]))
        self.assertNotIn("<b>", (self.ctx.workspace / "lp.html").read_text())
        self.assertIn("Scaffolded", self.t["scaffold_app"]("app1", "flask"))

    def test_calendar_roundtrip(self):
        self.t["add_calendar_event"]("Lunch, with; Ann", "2026-12-20T12:00:00+03:00", "2026-12-20T13:00:00+03:00")
        out = self.t["list_calendar_events"]()
        self.assertIn("20261220T090000Z", out)
        self.assertIn("Lunch", out)


class Misc(unittest.TestCase):
    def test_parse_plan(self):
        txt = "1. research|find facts\nbogus|x\nwriter|write it\nno pipe here"
        self.assertEqual(parse_plan(txt), [("research", "find facts"), ("writer", "write it")])

    def test_scheduler_tick(self):
        s, hits = Scheduler(), []
        s.add("j", 10, lambda: hits.append(1), run_immediately=True)
        s.tick()
        s.tick()
        self.assertEqual(len(hits), 1)


if __name__ == "__main__":
    unittest.main()

