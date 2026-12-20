"""G12: subagent delegation and arena comparison run through the provider layer
(the MOCK provider here) and aggregate their results."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import random
import unittest
from unittest import mock

from agent.arena import Arena
from agent.mock_llm import MOCK_LABEL, MockLLM
from agent.providers import make_llm
from agent.subagents import Orchestrator, parse_plan


class Flaky(MockLLM):
    """Mock that fails for the research specialist only."""

    def chat(self, messages, tools=None, model=None):
        if messages and "research subagent" in str(messages[0].get("content", "")):
            raise RuntimeError("research provider down")
        return super().chat(messages, tools=tools, model=model)


class OrchestratorTest(unittest.TestCase):
    def test_plan_parse(self):
        self.assertEqual(parse_plan("1. research|a\nbogus|b\nwriter| c\nno pipe"),
                         [("research", "a"), ("writer", "c")])

    def test_delegation_runs_and_aggregates(self):
        llm = MockLLM()
        r = Orchestrator(llm).delegate_detailed("plan a bee garden")
        self.assertEqual([x["role"] for x in r["results"]], ["research", "writer"])
        self.assertTrue(all(x["ok"] for x in r["results"]))
        self.assertTrue(all(MOCK_LABEL in x["output"] for x in r["results"]))
        self.assertIn("merged 2 specialist results", r["final"])
        self.assertEqual((r["ok_count"], r["failed_count"]), (2, 0))
        self.assertEqual(llm.calls, 4)  # plan + 2 specialists + merge
        self.assertEqual(r["providers"], ["mock:mock-1"])

    def test_one_failure_does_not_sink_the_rest(self):
        r = Orchestrator(Flaky()).delegate_detailed("plan a bee garden")
        self.assertEqual((r["ok_count"], r["failed_count"]), (1, 1))
        bad = [x for x in r["results"] if not x["ok"]][0]
        self.assertIn("research provider down", bad["error"])
        self.assertIn("merged 2 specialist results", r["final"])

    def test_default_llm_comes_from_provider_env(self):
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "mock"}):
            os.environ.pop("LLM_FALLBACK", None)
            out = Orchestrator().delegate("x")
        self.assertIn(MOCK_LABEL, out)


class ArenaTest(unittest.TestCase):
    def test_compare_via_provider_specs(self):
        arena = Arena(judge=MockLLM("judge"), rng=random.Random(1))
        r = arena.compare("say hi", "mock:short", "mock:a-much-longer-model-name")
        # mock reply embeds the model name, so the longer name gives the longer answer
        self.assertEqual(r["winner"], "mock:a-much-longer-model-name")
        self.assertIn("WINNER", r["verdict"])
        self.assertEqual(r["runs"]["mock:short"]["provider"], "mock:short")

    def test_position_randomised_but_winner_stable(self):
        winners = set()
        orders = set()
        for seed in range(6):
            r = Arena(judge=MockLLM(), rng=random.Random(seed)).compare("p", "mock:aa", "mock:bbbbbb")
            winners.add(r["winner"])
            orders.add(tuple(r["order"]))
        self.assertEqual(winners, {"mock:bbbbbb"})
        self.assertEqual(len(orders), 2)

    def test_compare_many_ranks(self):
        arena = Arena(judge=MockLLM(), rng=random.Random(0))
        r = arena.compare_many("p", ["mock:m", "mock:mmm", "mock:mmmmmm"])
        self.assertEqual(r["ranking"], ["mock:mmmmmm", "mock:mmm", "mock:m"])
        self.assertEqual(r["wins"], {"mock:mmmmmm": 2, "mock:mmm": 1, "mock:m": 0})
        self.assertEqual(len(r["matches"]), 3)

    def test_failed_contestant_reported(self):
        def factory(spec):
            if spec == "broken:x":
                raise RuntimeError("no such provider")
            return make_llm("mock", spec)
        r = Arena(judge=MockLLM(), runner_factory=factory).compare("p", "ok", "broken:x")
        self.assertEqual(r["winner"], "ok")
        self.assertIn("broken:x", r["verdict"])
        with self.assertRaises(ValueError):
            Arena(judge=MockLLM()).compare_many("p", ["mock:a"])


if __name__ == "__main__":
    unittest.main()
