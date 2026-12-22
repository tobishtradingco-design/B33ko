try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest
from types import SimpleNamespace

from agent.mock_llm import MockLLM, MOCK_LABEL
from agent.memory import Memory
from agent.providers import ProviderError
from agent.skillpacks import SkillPacks


class _Call:
    def __init__(self, name, args, cid="c1"):
        self.id = cid
        self.function = SimpleNamespace(name=name, arguments=json.dumps(args))


class ScriptedLLM:
    """Returns scripted replies: a tool call first, then text."""

    def __init__(self, calls):
        self.calls = list(calls)
        self.seen_tools = []
        self.last_provider = "scripted:test"

    def chat(self, messages, tools=None, model=None):
        self.seen_tools.append(sorted(t["function"]["name"] for t in (tools or [])))
        if self.calls:
            return SimpleNamespace(content="", tool_calls=[self.calls.pop(0)])
        last_tool = [m for m in messages if m.get("role") == "tool"]
        return SimpleNamespace(content="done: " + (last_tool[-1]["content"] if last_tool else ""),
                               tool_calls=[])


class FailingLLM:
    last_provider = "failing:test"

    def chat(self, messages, tools=None, model=None):
        raise ProviderError("upstream 429", kind="rate_limit", status=429, provider="x")


class SkillRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = SkillPacks()

    def test_every_runnable_prompt_skill_runs_through_provider(self):
        runnable = [r["id"] for r in self.packs.list(runnable=True)]
        self.assertGreater(len(runnable), 100)
        for sid in runnable:
            s = self.packs.skills[sid]
            inputs = {k: "sample input" for k in (s.get("inputs") or {})}
            approved = s["approval_level"] == "explicit"
            r = self.packs.run(sid, inputs, llm=MockLLM(), memory=Memory(":memory:"),
                               approved=approved, max_steps=2)
            self.assertTrue(r["ok"], (sid, r))
            self.assertIn(MOCK_LABEL, r["output"])
            self.assertEqual(r["provider"], "mock:mock-1")

    def test_planned_skills_never_run(self):
        for r in self.packs.list(status="planned"):
            out = self.packs.run(r["id"], {"request": "x"}, llm=MockLLM())
            self.assertFalse(out["ok"])
            self.assertEqual(out["error"], "not_runnable")

    def test_tool_scope_is_least_privilege(self):
        llm = ScriptedLLM([_Call("run_code", {"code": "print(1)"})])
        r = self.packs.run("b33ko_url_tldr", {"request": "https://example.com"}, llm=llm,
                           memory=Memory(":memory:"))
        self.assertTrue(r["ok"])
        self.assertEqual(llm.seen_tools[0], ["web_fetch"])
        self.assertIn("unknown tool run_code", r["output"])

    def test_allowed_tool_executes(self):
        llm = ScriptedLLM([_Call("current_time", {})])
        r = self.packs.run("b33ko_countdown_timer", {"request": "until 2027-01-01"}, llm=llm,
                           memory=Memory(":memory:"))
        self.assertTrue(r["ok"])
        self.assertEqual(r["mode"], "agent")
        self.assertRegex(r["output"], r"done: .*20\d\d")

    def test_approval_gated_tool_denied_by_default(self):
        llm = ScriptedLLM([_Call("slack_post", {"channel": "#x", "text": "hi"})])
        r = self.packs.run("b33ko_slack_message", {"request": "say hi"}, llm=llm,
                           memory=Memory(":memory:"))
        self.assertTrue(r["ok"])
        # never sent: either not configured (no token) or denied by the default-deny approver
        self.assertRegex(r["output"], "DENIED|NOT CONFIGURED")

    def test_explicit_approval_required(self):
        sid = "b33ko_sf_regression_testing"
        self.packs.skills[sid] = dict(self.packs.skills[sid], approval_level="explicit")
        try:
            r = self.packs.run(sid, {"request": "x"}, llm=MockLLM())
            self.assertEqual(r["error"], "approval_required")
        finally:
            self.packs.skills[sid] = dict(self.packs.skills[sid], approval_level="none")

    def test_missing_required_input(self):
        r = self.packs.run("b33ko_joke", {}, llm=MockLLM())
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "missing_input")

    def test_provider_failure_classified(self):
        r = self.packs.run("b33ko_joke", {"request": "x"}, llm=FailingLLM())
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "provider_error")
        self.assertEqual(r["kind"], "rate_limit")

    def test_partial_skill_reports_missing(self):
        r = self.packs.run("b33ko_youtube_summary", {"request": "https://youtube.com/x"},
                           llm=MockLLM(), memory=Memory(":memory:"), max_steps=2)
        self.assertTrue(r["ok"])
        self.assertTrue(r["partial"])
        self.assertIn("youtube_transcript", r["tools_missing"])

    def test_disable_enable_and_usage_persist(self):
        state = os.path.join(tempfile.mkdtemp(), "state.json")
        p = SkillPacks(state_path=state)
        p.set_enabled("b33ko_joke", False)
        self.assertEqual(p.run("b33ko_joke", {"request": "x"}, llm=MockLLM())["error"], "disabled")
        p2 = SkillPacks(state_path=state)
        self.assertIn("b33ko_joke", p2.state["disabled"])
        p2.set_enabled("b33ko_joke", True)
        self.assertTrue(p2.run("b33ko_joke", {"request": "x"}, llm=MockLLM())["ok"])
        self.assertEqual(SkillPacks(state_path=state).state["usage"]["b33ko_joke"]["ok"], 1)

    def test_registry_regression_blocks_built_skill(self):
        p = SkillPacks(tool_names={"current_time"})
        self.assertFalse(p.check("b33ko_url_tldr")["runnable"])
        self.assertEqual(p.run("b33ko_url_tldr", {"request": "x"}, llm=MockLLM())["error"], "not_runnable")

    def test_prompt_file_skill_includes_skill_md(self):
        prompt = self.packs.build_prompt("skillmd_web_engineering", {"request": "x"})
        self.assertIn("Web Engineering skill", prompt)


if __name__ == "__main__":
    unittest.main()
