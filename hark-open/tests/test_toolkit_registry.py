try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import base64
import json
import os
import tempfile
import unittest

from tests.test_toolkit_common import FakeTransport, agent_for, env, handlers, make_ctx, registry

BASELINE = {
    "assistant": ["remember", "recall", "current_time", "read_file", "run_code"],
    "communication": ["send_email", "read_inbox", "add_calendar_event", "list_calendar_events"],
    "web": ["browser", "web_fetch", "web_research"],
    "coding": ["write_code", "run_tests", "run_command"],
    "documents": ["create_doc", "create_sheet", "create_deck"],
    "design": ["generate_svg", "build_landing_page", "scaffold_app"],
    "workflows": ["save_specialty", "run_specialty", "list_specialties"],
}
EXTENDED = ["github_read", "skydive_inspect", "cron_add", "queue_add"]
FLAG_GATED = ["stripe_order", "generate_image_asset"]
NEW_FAMILIES = {"files", "memory", "ai", "database", "automation", "security", "agents",
                "deployment"}


class BaselineReconcileTest(unittest.TestCase):
    def test_24_baseline_in_seven_groups_plus_extended_and_flag_gated(self):
        names = set(registry(make_ctx()).names())
        base = [n for g in BASELINE.values() for n in g]
        self.assertEqual(len(BASELINE), 7)
        self.assertEqual(len(base), 24)
        for n in base + EXTENDED + FLAG_GATED:
            self.assertIn(n, names, n)

    def test_every_tool_has_complete_metadata(self):
        from agent.toolkit.meta import FAMILIES, RISKS
        reg = registry(make_ctx())
        for m in reg.list_tools():
            self.assertIn(m["family"], FAMILIES, m["name"])
            self.assertIn(m["risk"], RISKS, m["name"])
            self.assertIn(m["status"], ("configured", "not configured"))
            self.assertIsInstance(m["approval"], bool)
            self.assertTrue(m["description"], m["name"])
        fams = {m["family"] for m in reg.list_tools()}
        self.assertTrue(NEW_FAMILIES <= fams, NEW_FAMILIES - fams)

    def test_money_and_external_effects_are_gated(self):
        reg = registry(make_ctx())
        for m in reg.list_tools():
            if m["risk"] == "money":
                self.assertTrue(m["approval"], m["name"])
        for n in ["memory_delete", "db_restore", "webhook_send", "stripe_order", "send_email",
                  "gmail_send", "slack_post", "sms_send", "publish_site"]:
            self.assertTrue(reg.get(n)["needs_approval"], n)

    def test_status_follows_env_only(self):
        reg = registry(make_ctx())
        with env(HARK_TTS_API_KEY=None, OPENAI_API_KEY=None):
            self.assertEqual(reg.meta("tts_speak")["status"], "not configured")
        with env(HARK_TTS_API_KEY="x"):
            self.assertEqual(reg.meta("tts_speak")["status"], "configured")
        with env(HARK_WEBHOOK_SECRET=None):
            m = reg.meta("webhook_send")
            self.assertEqual(m["missing_env"], ["HARK_WEBHOOK_SECRET"])
        self.assertEqual(reg.meta("fs_read")["status"], "configured")

    def test_listing_and_summary_functions(self):
        from agent import toolkit
        items = toolkit.listing()
        s = toolkit.summary()
        self.assertEqual(s["total"], len(items))
        self.assertEqual(sum(s["by_family"].values()), s["total"])
        self.assertEqual(sum(s["by_status"].values()), s["total"])
        self.assertEqual({"name", "family", "risk", "approval", "status"} - set(items[0]), set())

    def test_unique_names_and_schemas(self):
        reg = registry(make_ctx())
        self.assertEqual(len(reg.names()), len(set(reg.names())))
        for s in reg.schemas():
            self.assertEqual(s["function"]["parameters"]["type"], "object")

    def test_docs_markdown_is_ascii_and_lists_every_tool(self):
        from agent.toolkit.docs import markdown
        text = markdown()
        text.encode("ascii")
        for n in registry(make_ctx()).names():
            self.assertIn(f"| {n} |", text)


class OptionalModulesTest(unittest.TestCase):
    def test_registry_survives_missing_or_broken_publish_and_mcp(self):
        import sys
        saved = {k: sys.modules.get(k) for k in ("agent.publish.tools", "agent.mcp.tools")}
        try:
            sys.modules["agent.publish.tools"] = None  # import -> ImportError
            sys.modules["agent.mcp.tools"] = None
            self.assertIn("fs_read", registry(make_ctx()).names())
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

    def test_publish_and_mcp_tools_registered_without_override(self):
        import sys
        import types
        from agent.tools.registry import tool
        fake = types.ModuleType("agent.publish.tools")
        fake.tools = lambda ctx: [tool("publish_preview_x", "fake", {}, lambda: "ok"),
                                  tool("fs_read", "must not override", {}, lambda: "bad")]
        fm = types.ModuleType("agent.mcp.tools")
        fm.tools = lambda ctx: [tool("mcp__srv__echo", "fake mcp", {}, lambda: "e",
                                     needs_approval=True)]
        saved = {k: sys.modules.get(k) for k in ("agent.publish.tools", "agent.mcp.tools")}
        sys.modules["agent.publish.tools"], sys.modules["agent.mcp.tools"] = fake, fm
        import agent.publish as pub
        import agent.mcp as mcp
        old_p, old_m = getattr(pub, "tools", None), getattr(mcp, "tools", None)
        pub.tools, mcp.tools = fake, fm
        try:
            reg = registry(make_ctx())
            self.assertEqual(reg.get("publish_preview_x")["handler"](), "ok")
            self.assertEqual(reg.meta("publish_preview_x")["family"], "deployment")
            self.assertEqual(reg.meta("mcp__srv__echo")["family"], "mcp")
            self.assertEqual(reg.meta("mcp__srv__echo")["risk"], "external")
            self.assertNotEqual(reg.get("fs_read")["description"], "must not override")
        finally:
            for k, v in saved.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
            for mod, old in ((pub, old_p), (mcp, old_m)):
                if old is None:
                    if hasattr(mod, "tools"):
                        delattr(mod, "tools")
                else:
                    mod.tools = old


class PolicyAndCallTest(unittest.TestCase):
    def test_roles(self):
        reg = registry(make_ctx())
        self.assertTrue(reg.check("research", "web_fetch")["allowed"])
        self.assertFalse(reg.check("research", "stripe_order")["allowed"])
        self.assertFalse(reg.check("research", "fs_write")["allowed"])  # max risk read
        self.assertTrue(reg.check("developer", "fs_write")["allowed"])
        self.assertFalse(reg.check("developer", "db_restore")["allowed"])
        self.assertFalse(reg.check("developer", "send_email")["allowed"])
        self.assertTrue(reg.check("assistant", "stripe_order")["allowed"])
        self.assertFalse(reg.check("nobody", "fs_read")["allowed"])
        self.assertFalse(reg.check("admin", "no_such_tool")["allowed"])

    def test_rate_limit(self):
        from agent.toolkit.security_ops import PolicyEngine
        t = [0.0]
        eng = PolicyEngine(rate_limits={"read": 2}, window=10, clock=lambda: t[0])
        ctx = make_ctx()
        ctx.policy_engine = eng
        reg = registry(ctx)
        self.assertTrue(reg.check("admin", "fs_list", consume=True)["allowed"])
        self.assertTrue(reg.check("admin", "fs_list", consume=True)["allowed"])
        self.assertIn("rate limit", reg.check("admin", "fs_list", consume=True)["reason"])
        t[0] = 11
        self.assertTrue(reg.check("admin", "fs_list", consume=True)["allowed"])

    def test_governed_call_audits_and_counts(self):
        from agent.toolkit.ops import METRICS
        from agent.toolkit.security_ops import AuditLog
        ctx = make_ctx()
        reg = registry(ctx)
        before = METRICS.get("tool.fs_write.calls")
        out = reg.call("fs_write", {"path": "a.txt", "content": "hi"}, role="developer")
        self.assertIn('"bytes": 2', out)
        self.assertEqual(METRICS.get("tool.fs_write.calls"), before + 1)
        self.assertTrue(reg.call("fs_write", {"path": "b", "content": "x"},
                                 role="research").startswith("DENIED"))
        log = AuditLog(ctx).query(action="tool.call")
        self.assertEqual([r["outcome"] for r in log][:2], ["denied", "ok"])
        self.assertIn("ERROR: bad arguments", reg.call("fs_write", {"nope": 1}))


class FlagGatedRuntimeTest(unittest.TestCase):
    def test_stripe_order_off_without_flag(self):
        fns, _ = handlers(make_ctx())
        with env(HARK_ENABLE_PAYMENTS=None):
            self.assertIn("DISABLED", fns["stripe_order"](amount="1", currency="USD", payee="p"))

    def test_stripe_order_direct_is_preview_only(self):
        t = FakeTransport()
        fns, _ = handlers(make_ctx(transport=t))
        with env(HARK_ENABLE_PAYMENTS="1"):
            out = fns["stripe_order"](amount="12.5", currency="USD", payee="acme")
        self.assertIn("12.50 USD to acme", out)
        self.assertIn("default deny", out)
        self.assertEqual(t.calls, [])

    def test_stripe_order_through_core_creates_payment_intent(self):
        t = FakeTransport([(200, {"id": "pi_1", "status": "requires_payment_method",
                                  "client_secret": "cs"})])
        ctx = make_ctx(transport=t)
        seen = []
        a = agent_for(ctx, approve=lambda n, args: seen.append(args) or True)
        with env(HARK_ENABLE_PAYMENTS="1", STRIPE_SECRET_KEY="sk_test_x"):
            out = a._invoke("stripe_order", {"amount": "12.50", "currency": "USD",
                                             "payee": "acme"})
        self.assertEqual(json.loads(out)["id"], "pi_1")
        self.assertIn("12.50 USD to acme", seen[0]["approval_summary"])
        self.assertEqual(len(t.calls), 1)
        self.assertIn("/payment_intents", t.calls[0]["url"])

    def test_stripe_order_denied_by_human_makes_no_call(self):
        t = FakeTransport()
        a = agent_for(make_ctx(transport=t), approve=lambda n, args: False)
        with env(HARK_ENABLE_PAYMENTS="1", STRIPE_SECRET_KEY="sk_test_x"):
            out = a._invoke("stripe_order", {"amount": "5", "currency": "USD", "payee": "x"})
        self.assertIn("DENIED", out)
        self.assertEqual(t.calls, [])

    def test_generate_image_asset_flag_and_provider(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
        t = FakeTransport([(200, {"data": [{"b64_json": base64.b64encode(png).decode()}]})])
        ctx = make_ctx(transport=t)
        fns, _ = handlers(ctx)
        with env(HARK_ENABLE_IMAGE_GEN=None):
            self.assertIn("DISABLED", fns["generate_image_asset"](prompt="bee"))
        led = os.path.join(tempfile.mkdtemp(), "ledger.json")
        with env(HARK_ENABLE_IMAGE_GEN="1", OPENAI_API_KEY=None, CLOUDFLARE_API_TOKEN=None,
                 CLOUDFLARE_ACCOUNT_ID=None, HARK_IMAGE_PROVIDER=None):
            self.assertIn("NOT CONFIGURED", fns["generate_image_asset"](prompt="bee"))
        with env(HARK_ENABLE_IMAGE_GEN="1", OPENAI_API_KEY="k", HARK_IMAGE_LEDGER=led,
                 HARK_IMAGE_PROVIDER="openai"):
            res = json.loads(fns["generate_image_asset"](prompt="bee"))
        self.assertEqual(res["provider"], "openai")
        self.assertEqual((ctx.workspace / res["path"]).read_bytes(), png)


if __name__ == "__main__":
    unittest.main()
