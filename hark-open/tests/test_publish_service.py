"""G34 PublishService and tools: approval gate (default deny, exact params, single use),
digest re-check after approval, local preview on 127.0.0.1, tool wiring via core."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest
import urllib.request

from agent.integrations.approval import ApprovalError, ApprovalGate
from agent.integrations.status import NotConfigured
from agent.integrations.transport import FakeTransport
from agent.publish import site_digest, render_site
from agent.publish.service import PublishService, snapshot
from agent.publish.preview import start_preview

SPEC = {"title": "Bee Co", "pages": [{"slug": "index", "title": "Home", "sections": [
    {"type": "hero", "heading": "Hello", "body": "Busy as a bee"}]}]}


def vercel_ok(n_files):
    return [(200, {})] * n_files + [(200, {"id": "dpl_9", "url": "bee.vercel.app",
                                           "readyState": "BUILDING"})]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.pop("VERCEL_TOKEN", None)
        os.environ["VERCEL_TOKEN"] = "vt"
        self.dir = os.path.join(tempfile.mkdtemp(), "site")
        self.info = render_site(SPEC, self.dir)
        self.gate = ApprovalGate(secret="pub")

    def tearDown(self):
        os.environ.pop("VERCEL_TOKEN", None)
        if self.saved is not None:
            os.environ["VERCEL_TOKEN"] = self.saved

    def test_snapshot_digest_matches_site_digest(self):
        files, digest, total = snapshot(self.dir)
        self.assertEqual(digest, site_digest(self.dir))
        self.assertEqual([r for r, _ in files], sorted(self.info["files"]))

    def test_prepare_has_no_effect_and_publish_needs_token(self):
        http = FakeTransport(vercel_ok(len(self.info["files"])))
        svc = PublishService(gate=self.gate, transport=http)
        prev = svc.prepare(self.dir, "vercel", "bee-site")
        self.assertEqual(http.calls, [])
        self.assertIn("vercel project 'bee-site'", prev["summary"])
        self.assertIn(prev["digest"][:12], prev["summary"])
        for tok in (None, "", "a.b.c", prev["preview_id"] + ".9999999999.deadbeef"):
            with self.assertRaises(ApprovalError):
                svc.publish(prev["preview_id"], tok)
        self.assertEqual(http.calls, [])
        token = self.gate.approve(prev["preview_id"], "human")
        out = svc.publish(prev["preview_id"], token)
        self.assertEqual(out["url"], "https://bee.vercel.app")
        self.assertEqual(out["state"], "BUILDING")
        self.assertEqual(out["digest"], prev["digest"])
        n = len(http.calls)
        with self.assertRaises(ApprovalError):  # single use
            svc.publish(prev["preview_id"], token)
        self.assertEqual(len(http.calls), n)

    def test_token_bound_to_one_preview(self):
        svc = PublishService(gate=self.gate, transport=FakeTransport())
        a = svc.prepare(self.dir, "vercel", "site-a")
        b = svc.prepare(self.dir, "vercel", "site-b")
        tok_a = self.gate.approve(a["preview_id"], "human")
        with self.assertRaises(ApprovalError):
            svc.publish(b["preview_id"], tok_a)

    def test_content_changed_after_approval_is_refused(self):
        http = FakeTransport()
        svc = PublishService(gate=self.gate, transport=http)
        prev = svc.prepare(self.dir, "vercel", "bee-site")
        token = self.gate.approve(prev["preview_id"], "human")
        with open(os.path.join(self.dir, "index.html"), "a") as f:
            f.write("<script>evil()</script>")
        with self.assertRaises(ApprovalError) as cm:
            svc.publish(prev["preview_id"], token)
        self.assertIn("changed after approval", str(cm.exception))
        self.assertEqual(http.calls, [])
        # a new file is also a change
        os.environ["VERCEL_TOKEN"] = "vt"
        render_site(SPEC, self.dir)
        prev = svc.prepare(self.dir, "vercel", "bee-site")
        token = self.gate.approve(prev["preview_id"], "human")
        with open(os.path.join(self.dir, "extra.html"), "w") as f:
            f.write("x")
        with self.assertRaises(ApprovalError):
            svc.publish(prev["preview_id"], token)
        self.assertEqual(http.calls, [])

    def test_not_configured_before_approval(self):
        os.environ.pop("VERCEL_TOKEN", None)
        svc = PublishService(gate=self.gate, transport=FakeTransport())
        with self.assertRaises(NotConfigured):
            svc.prepare(self.dir, "vercel", "bee-site")


class PreviewTest(unittest.TestCase):
    def test_serves_on_loopback_free_port(self):
        d = os.path.join(tempfile.mkdtemp(), "s")
        render_site(SPEC, d)
        srv = start_preview(d)
        try:
            self.assertTrue(srv.url.startswith("http://127.0.0.1:"))
            self.assertNotEqual(srv.port, 0)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(srv.url, timeout=5) as r:
                self.assertIn(b"Busy as a bee", r.read())
            with self.assertRaises(urllib.error.HTTPError):
                opener.open(srv.url + "../../etc/passwd", timeout=5)
        finally:
            srv.stop()


class ToolsTest(unittest.TestCase):
    def setUp(self):
        from tests.test_integrations_fakes import make_ctx
        self.saved = os.environ.pop("VERCEL_TOKEN", None)
        self.gate = ApprovalGate(secret="tools")
        self.http = FakeTransport()
        self.ctx = make_ctx(transport=self.http, gate=self.gate)

    def tearDown(self):
        os.environ.pop("VERCEL_TOKEN", None)
        if self.saved is not None:
            os.environ["VERCEL_TOKEN"] = self.saved

    def defs(self):
        from agent.publish import tools
        return {t["name"]: t for t in tools.tools(self.ctx)}

    def via_core(self, approve):
        from agent.core import Agent
        from tests.test_integrations_fakes import NoLLM
        defs = self.defs()
        agent = Agent(llm=NoLLM(), memory=self.ctx.memory, workspace=tempfile.mkdtemp(),
                      approve=approve)
        agent.ctx = self.ctx

        class _Reg:
            def get(self, name):
                return defs.get(name)
        agent.tools = _Reg()
        return lambda _tool, **kw: agent._invoke(_tool, kw)

    def test_build_preview_and_direct_publish_denied(self):
        d = self.defs()
        out = json.loads(d["site_build"]["handler"](name="bee", spec=json.dumps(SPEC)))
        self.assertIn("index.html", out["files"])
        self.assertIn("ERROR", d["site_build"]["handler"](name="../x", spec="{}"))
        self.assertIn("ERROR", d["site_build"]["handler"](name="bee", spec="{not json"))
        prev = json.loads(d["site_preview"]["handler"](name="bee"))
        self.assertTrue(prev["url"].startswith("http://127.0.0.1:"))
        self.assertIn("NOT CONFIGURED", d["site_publish"]["handler"](
            name="bee", host="vercel", project="bee"))
        os.environ["VERCEL_TOKEN"] = "vt"
        self.assertTrue(d["site_publish"]["handler"](
            name="bee", host="vercel", project="bee").startswith("DENIED"))
        self.assertTrue(d["site_publish"]["needs_approval"])
        self.assertEqual(self.http.calls, [])
        st = json.loads(d["site_publish_status"]["handler"]())
        self.assertEqual(st["vercel"]["status"], "configured")
        self.assertNotIn("live", json.dumps(st).lower())

    def test_core_denies_then_approves(self):
        os.environ["VERCEL_TOKEN"] = "vt"
        build = self.defs()["site_build"]["handler"]
        files = json.loads(build(name="bee", spec=json.dumps(SPEC)))["files"]
        seen = []
        deny = self.via_core(lambda n, a: seen.append(a) or False)
        out = deny("site_publish", name="bee", host="vercel", project="bee-site")
        self.assertTrue(out.startswith("DENIED"), out)
        self.assertIn("bee-site", seen[0]["approval_summary"])
        self.assertEqual(self.http.calls, [])
        out = self.via_core(lambda n, a: True)(
            "site_publish", name="bee", host="vercel", project="bee-site",
            approval_token="model-made")
        self.assertTrue(out.startswith("DENIED"))  # a model cannot pass its own token
        self.http.responses.extend(vercel_ok(len(files)))
        out = self.via_core(lambda n, a: True)("site_publish", name="bee", host="vercel",
                                                project="bee-site")
        res = json.loads(out)
        self.assertEqual(res["url"], "https://bee.vercel.app")
        self.assertEqual(len(self.http.calls), len(files) + 1)


if __name__ == "__main__":
    unittest.main()
