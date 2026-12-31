"""Blueprint Phase 1: Intelligence Core. Offline: providers are fakes, no network."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

from agent.intelligence import enabled
from agent.intelligence.contracts import ContractError, new_contract
from agent.intelligence.core import IntelligenceCore
from agent.intelligence.gateway import NoModelAvailable
from agent.intelligence.governance import GovernanceError
from agent.intelligence.knowledge import KnowledgeError
from agent.intelligence.lineage import LineageError, validate_manifest
from agent.intelligence.registry import RegistryError, seed_from_env
from agent.intelligence.roles import ROLES
from agent.intelligence.store import Store
from agent.providers import ProviderError


class _Res:
    def __init__(self, content):
        self.content = content
        self.tool_calls = []


class FakeLLM:
    def __init__(self, reply="ok", error=None):
        self.reply, self.error, self.calls = reply, error, 0

    def chat(self, messages, tools=None, model=None):
        self.calls += 1
        if self.error:
            raise self.error
        return _Res(self.reply)


def core_with(fakes, **kw):
    c = IntelligenceCore(path=":memory:", factory=lambda m: fakes[m["id"]], seed=False, **kw)
    return c


MSG = [{"role": "user", "content": "write a sorting function"}]


def manifest(mid="b33ko-coder", parent="base:coder", typ="fine_tuned", lic="apache-2.0"):
    return {"model": {"id": mid, "version": "0.1.0", "family": "specialist",
                      "status": "experimental", "license": lic, "produced_by": "fine_tuning",
                      "origin": {"type": typ, "parent_model": parent, "base_revision": "r1"},
                      "training": {"method": "lora", "dataset_versions": ["ds@1"],
                                   "training_code_commit": "abc123"}}}


class TestFlagAndStore(unittest.TestCase):
    def test_disabled_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("B33KO_INTELLIGENCE", None)
            self.assertFalse(enabled())
        with mock.patch.dict(os.environ, {"B33KO_INTELLIGENCE": "1"}):
            self.assertTrue(enabled())

    def test_migrations_idempotent_and_survive_restart(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "i.sqlite")
        c = IntelligenceCore(path=p, seed=False)
        c.knowledge.add("research", {"finding": "MoE routing note"})
        v = c.store.schema_version()
        c2 = IntelligenceCore(path=p, seed=False)
        self.assertEqual(c2.store.schema_version(), v)
        self.assertEqual(len(c2.knowledge.search("MoE")), 1)

    def test_audit_is_append_only(self):
        s = Store(":memory:")
        s.audit("x", "y")
        with self.assertRaises(sqlite3.DatabaseError):
            s.execute("DELETE FROM audit_events")
        with self.assertRaises(sqlite3.DatabaseError):
            s.execute("UPDATE audit_events SET actor='z'")


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self.c = core_with({})
        r = self.c.registry
        r.register("a", "groq", "m-a", ["chat", "coding"], cost_in_per_1k=0.5)
        r.register("b", "ollama", "m-b", ["chat", "coding"], locality="local")
        r.register("v", "gemini", "m-v", ["vision"], context_window=1000)

    def test_capability_routing(self):
        self.assertEqual([m["id"] for m in self.c.registry.select("image_understanding")], ["v"])
        self.assertEqual(self.c.registry.select("audio_transcription"), [])

    def test_cheaper_first_then_eval_score_wins(self):
        self.assertEqual(self.c.registry.select("software_engineering")[0]["id"], "b")
        self.c.store.execute("INSERT INTO evaluations(model_id, suite, dimension, score,"
                             " evaluator, created) VALUES('a','s','coding',0.9,'benchmark',0)")
        self.assertEqual(self.c.registry.select("software_engineering")[0]["id"], "a")

    def test_privacy_context_and_cost_filters(self):
        self.assertEqual([m["id"] for m in self.c.registry.select("chat", private=True)], ["b"])
        self.assertEqual(self.c.registry.select("image_understanding", need_tokens=5000), [])
        self.assertEqual([m["id"] for m in self.c.registry.select("chat", max_cost_per_1k=0.1)],
                         ["b"])

    def test_validation(self):
        with self.assertRaises(RegistryError):
            self.c.registry.register("x", "p", "m", ["telepathy"])
        with self.assertRaises(RegistryError):
            self.c.registry.register("y", "p", "m", ["chat"], locality="moon")

    def test_seed_only_configured_providers(self):
        c = core_with({})
        env = {k: "" for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "CLOUDFLARE_ACCOUNT_ID",
                               "CLOUDFLARE_API_TOKEN")}
        with mock.patch.dict(os.environ, env):
            added = seed_from_env(c.registry)
        self.assertEqual(len(added), 1)
        self.assertTrue(added[0].startswith("ollama:"))
        with mock.patch.dict(os.environ, dict(env, GROQ_API_KEY="test-placeholder")):
            self.assertTrue(any(a.startswith("groq:") for a in seed_from_env(c.registry)))
        with mock.patch.dict(os.environ, dict(env, OPENROUTER_API_KEY="test-placeholder",
                                              OPENROUTER_MODEL="vendor/model:free")):
            self.assertIn("openrouter:vendor/model:free", seed_from_env(c.registry))


class TestGateway(unittest.TestCase):
    def test_failover_and_ledger(self):
        bad = FakeLLM(error=ProviderError("down", kind="server"))
        good = FakeLLM("def sort(x): return sorted(x)")
        c = core_with({"a": bad, "b": good})
        c.registry.register("a", "groq", "m", ["coding"])
        c.registry.register("b", "ollama", "m", ["coding"], cost_in_per_1k=1.0, locality="local")
        out = c.gateway.complete("software_engineering", MSG)
        self.assertEqual(out["model"], "b")
        self.assertEqual(out["attempts"], [{"model": "a", "error": "server"}])
        self.assertGreater(out["cost"], 0)
        rows = {r["model_id"]: r for r in c.gateway.compare()}
        self.assertEqual(rows["a"]["success_rate"], 0)
        self.assertEqual(rows["b"]["success_rate"], 1)

    def test_unhealthy_after_repeated_failures(self):
        bad = FakeLLM(error=TimeoutError("slow"))
        c = core_with({"a": bad})
        c.registry.register("a", "groq", "m", ["chat"])
        for _ in range(3):
            with self.assertRaises(NoModelAvailable):
                c.gateway.complete("chat", MSG)
        self.assertFalse(c.registry.get("a")["healthy"])
        with self.assertRaises(NoModelAvailable):
            c.gateway.complete("chat", MSG)
        self.assertEqual(bad.calls, 3)

    def test_prompts_hashed_not_stored_by_default(self):
        c = core_with({"a": FakeLLM()})
        c.registry.register("a", "groq", "m", ["chat"])
        with mock.patch.dict(os.environ, {"INTELLIGENCE_LOG_PROMPTS": "0"}):
            c.gateway.complete("chat", MSG)
        r = c.store.rows("SELECT * FROM resource_usage")[0]
        self.assertIsNone(r["prompt_text"])
        self.assertEqual(len(r["prompt_hash"]), 64)


class TestContracts(unittest.TestCase):
    def setUp(self):
        self.c = core_with({"a": FakeLLM("report")})
        self.c.registry.register("a", "groq", "m", ["research"])

    def test_contract_shape_and_validation(self):
        k = new_contract("architecture_researcher", "Investigate hybrid MoE", budget_limit=20,
                         deliverables=["research_report"])
        for f in ("task_id", "project", "agent_role", "objective", "inputs", "constraints",
                  "deliverables", "status"):
            self.assertIn(f, k)
        with self.assertRaises(ContractError):
            new_contract("x", "  ")
        with self.assertRaises(ContractError):
            self.c.tasks.create(new_contract("not_a_role", "x"))

    def test_run_submit_and_no_self_review(self):
        tid = self.c.tasks.create(new_contract("literature", "Summarise MoE papers"))
        out = self.c.run_task(tid, "literature", "general_research", MSG)
        self.assertEqual(out["status"], "submitted")
        with self.assertRaises(ContractError):
            self.c.tasks.review(tid, "literature", True)
        self.c.tasks.review(tid, "independent_auditor", True, "evidence checked")
        self.assertEqual(self.c.tasks.get(tid)["status"], "accepted")

    def test_result_needs_evidence_and_valid_transitions(self):
        tid = self.c.tasks.create(new_contract("literature", "x"))
        with self.assertRaises(ContractError):
            self.c.tasks.submit(tid, "literature", {"evidence": ["e"]})  # still pending
        self.c.tasks.start(tid, "literature")
        with self.assertRaises(ContractError):
            self.c.tasks.submit(tid, "literature", {"evidence": [], "model": "a", "history": [],
                                                   "confidence": 0.5, "unresolved": []})
        with self.assertRaises(ContractError):
            self.c.tasks.submit(tid, "literature", {"evidence": ["e"], "model": "a",
                                                   "history": [], "confidence": 2,
                                                   "unresolved": []})

    def test_failed_call_marks_task_failed_and_retry(self):
        c = core_with({"a": FakeLLM(error=ProviderError("x", kind="auth"))})
        c.registry.register("a", "groq", "m", ["research"])
        tid = c.tasks.create(new_contract("literature", "x"))
        self.assertEqual(c.run_task(tid, "literature", "general_research", MSG)["status"],
                         "failed")
        c.tasks.retry(tid, "literature")
        self.assertEqual(c.tasks.get(tid)["status"], "pending")

    def test_over_budget_task_waits_for_approval(self):
        c = core_with({"a": FakeLLM()}, experiment_budget=5)
        c.registry.register("a", "groq", "m", ["research"])
        tid = c.tasks.create(new_contract("literature", "x", budget_limit=50))
        out = c.run_task(tid, "literature", "general_research", MSG)
        self.assertEqual(out["status"], "awaiting_approval")
        self.assertEqual(c.tasks.get(tid)["status"], "pending")


class TestGovernance(unittest.TestCase):
    def setUp(self):
        self.c = core_with({})
        self.g = self.c.governor

    def test_levels(self):
        self.assertEqual(self.g.check("literature", "research.read"), "allow")
        with self.assertRaises(GovernanceError):
            self.g.check("literature", "experiment.sandbox")  # max level 1
        self.assertEqual(self.g.check("fine_tuning", "experiment.sandbox", cost=1), "allow")
        rid = self.g.check("training_engineer", "training.start")
        self.assertIsInstance(rid, int)
        with self.assertRaises(GovernanceError):
            self.g.check("deployment", "model.promote")  # level 4 above every role

    def test_forbidden_and_unknown_actions(self):
        for a in ("approval.remove_own", "monitoring.disable", "permissions.expand_own",
                  "experiment.conceal", "audit.delete"):
            with self.assertRaises(GovernanceError):
                self.g.check("evolution_controller", a)
        with self.assertRaises(GovernanceError):
            self.g.check("evolution_controller", "something.new")

    def test_approvals(self):
        rid = self.g.check("training_engineer", "training.start")
        with self.assertRaises(GovernanceError):
            self.g.decide(rid, "training_engineer", True)
        self.assertEqual(self.g.decide(rid, "resource_manager", True), "approved")
        self.assertTrue(self.g.is_approved(rid))

    def test_roles_cover_blueprint(self):
        self.assertEqual(len(ROLES), 21)
        self.assertEqual({r["division"] for r in ROLES.values()},
                         {"research", "model_engineering", "quality_safety", "evolution"})


class TestLineage(unittest.TestCase):
    def setUp(self):
        self.c = core_with({})
        self.c.registry.register("base:coder", "ollama", "coder", ["coding"],
                                 locality="local", license="apache-2.0")
        self.L = self.c.lineage

    def test_manifest_validation(self):
        validate_manifest(manifest())
        bad = manifest()
        bad["model"]["training"]["dataset_versions"] = []
        with self.assertRaises(LineageError):
            validate_manifest(bad)
        with self.assertRaises(LineageError):
            self.L.register_derivative(manifest(lic="proprietary"), "ollama", "c", ["coding"])
        with self.assertRaises(LineageError):
            self.L.register_derivative(manifest(parent="ghost"), "ollama", "c", ["coding"])

    def test_generations(self):
        m1 = self.L.register_derivative(manifest(), "ollama", "c1", ["coding"])
        m2 = self.L.register_derivative(manifest(mid="b33ko-coder-2", parent=m1),
                                        "ollama", "c2", ["coding"])
        self.assertEqual(self.L.generation("base:coder"), 0)
        self.assertEqual(self.L.generation(m2), 2)
        self.assertEqual(self.L.tree("base:coder")["children"][0]["children"][0]["id"], m2)

    def _eval_all(self, mid, score=0.8, auditor=True):
        for d in ("coding", "reasoning", "safety"):
            self.L.record_eval(mid, "b33ko-eval-v1", d, score, 0.7, "benchmark", "run log 1")
        if auditor:
            self.L.record_eval(mid, "b33ko-eval-v1", "factual", 0.8, 0.7,
                               "independent_auditor", "audit report")

    def test_unauthorized_promotion_blocked(self):
        mid = self.L.register_derivative(manifest(), "ollama", "c1", ["coding"])
        with self.assertRaises(LineageError):
            self.L.request_promotion(mid, "model_selection")
        self._eval_all(mid, auditor=False)
        self.assertIn("no Independent Auditor sign-off", self.L.promotion_gaps(mid))
        with self.assertRaises(LineageError):
            self.L.record_eval(mid, "s", "coding", 1.0, 0.5, "fine_tuning", "self")

    def test_failed_candidate_cannot_reach_production(self):
        mid = self.L.register_derivative(manifest(), "ollama", "c1", ["coding"])
        self._eval_all(mid, score=0.5)
        self.assertTrue(any("below baseline" in g for g in self.L.promotion_gaps(mid)))
        self.L.reject(mid, "independent_auditor", "below baseline")
        self.assertEqual(self.c.registry.get(mid)["status"], "rejected")
        self.assertEqual(len(self.c.knowledge.search(mid, store="model")), 1)

    def test_promotion_needs_human(self):
        mid = self.L.register_derivative(manifest(), "ollama", "c1", ["coding"])
        self._eval_all(mid)
        rid = self.L.request_promotion(mid, "model_selection")
        with self.assertRaises(GovernanceError):
            self.L.promote(mid, rid)
        with self.assertRaises(GovernanceError):
            self.c.governor.decide(rid, "independent_auditor", True, human=False)
        self.c.governor.decide(rid, "owner", True, human=True)
        self.L.promote(mid, rid)
        self.assertEqual(self.c.registry.get(mid)["status"], "production")


class TestKnowledge(unittest.TestCase):
    def test_lessons(self):
        k = core_with({}).knowledge
        k.add_lesson(tool="pip", task="install torch", error="no wheel", fix="use cpu index",
                     verification="import ok", lesson="pin cpu wheel on CI", commit="abc")
        self.assertEqual(k.search("cpu wheel")[0]["record"]["kind"], "tool_lesson")
        with self.assertRaises(KnowledgeError):
            k.add_lesson(tool="pip")
        with self.assertRaises(KnowledgeError):
            k.add("dreams", {})


class TestStatusRoute(unittest.TestCase):
    def test_route_disabled_then_enabled(self):
        from agent.web import Backend
        b = Backend()
        with mock.patch.dict(os.environ, {"B33KO_INTELLIGENCE": "0"}):
            self.assertIsNone(b.get_intelligence())
        with mock.patch.dict(os.environ, {"B33KO_INTELLIGENCE": "1"}):
            st = b.get_intelligence().status()
        self.assertTrue(st["enabled"])
        self.assertEqual(st["roles"], 21)
        self.assertIn("note", st)


if __name__ == "__main__":
    unittest.main()
