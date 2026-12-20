try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import threading
import unittest
import urllib.request
from agent.memory import Memory
from agent.plugins import PluginRegistry
from agent.web import Backend, make_handler, serve
from http.server import ThreadingHTTPServer


class WebCase(unittest.TestCase):
    def start(self, token="t-secret", origin=""):
        os.environ["HARK_API_TOKEN"] = token
        os.environ["HARK_CORS_ORIGIN"] = origin
        mem = Memory(":memory:")
        reg = PluginRegistry("/nonexistent.json")
        self.backend = Backend(memory=mem, plugins=reg, catalog_path="/nonexistent.json")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.backend))
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def tearDown(self):
        try:
            self.srv.shutdown()
        except Exception:
            pass

    def req(self, path, method="GET", body=None, headers=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=json.dumps(body).encode() if body is not None else None,
                                   headers=headers or {}, method=method)
        # Talk to the loopback test server directly: an HTTP(S)_PROXY in the
        # environment would otherwise intercept 127.0.0.1 and return non-JSON.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode()), dict(resp.headers)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode() or "{}"), dict(e.headers)


import urllib.error  # noqa: E402


class AuthTest(WebCase):
    def test_token_required(self):
        self.start()
        code, _, _ = self.req("/api/status")
        self.assertEqual(code, 401)
        code, _, _ = self.req("/api/status", headers={"Authorization": "Bearer wrong"})
        self.assertEqual(code, 401)
        code, body, _ = self.req("/api/status", headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])

    def test_cors_only_configured_origin(self):
        self.start(origin="https://app.example")
        _, _, h = self.req("/api/status", headers={"Authorization": "Bearer t-secret",
                                                   "Origin": "https://app.example"})
        self.assertEqual(h.get("Access-Control-Allow-Origin"), "https://app.example")
        _, _, h = self.req("/api/status", headers={"Authorization": "Bearer t-secret",
                                                   "Origin": "https://evil.example"})
        self.assertIsNone(h.get("Access-Control-Allow-Origin"))

    def test_csp_header(self):
        self.start()
        _, _, h = self.req("/api/status", headers={"Authorization": "Bearer t-secret"})
        self.assertIn("default-src 'none'", h.get("Content-Security-Policy", ""))


class StatusTest(WebCase):
    def test_status_reports_chain(self):
        self.start()
        os.environ["LLM_FALLBACK"] = "ollama:llama3.1,groq:llama-3.1-8b-instant"
        _, body, _ = self.req("/api/status", headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(body["provider_chain"], ["ollama:llama3.1", "groq:llama-3.1-8b-instant"])
        self.assertEqual(body["safety"]["approval_default"], "deny")
        del os.environ["LLM_FALLBACK"]


class ApprovalsTest(WebCase):
    def test_request_and_decide(self):
        self.start()
        aid = self.backend.request_approval("send_email", {"to": "a"}, "test")
        _, body, _ = self.req("/api/approvals", headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(len(body["pending"]), 1)
        _, body, _ = self.req("/api/approve", method="POST", body={"id": aid, "ok": False},
                              headers={"Authorization": "Bearer t-secret"})
        self.assertFalse(body["ok"])
        self.assertEqual(self.backend.memory.approvals_log()[0]["decision"], "denied")


class SettingsTest(WebCase):
    def test_ascii_toggle(self):
        self.start()
        _, body, _ = self.req("/api/settings", method="POST", body={"plain_ascii": True},
                              headers={"Authorization": "Bearer t-secret"})
        self.assertTrue(body["ascii"])
        self.assertEqual(os.environ.get("HARK_PLAIN_ASCII"), "1")
        os.environ.pop("HARK_PLAIN_ASCII", None)


class ProjectsTest(WebCase):
    def test_projects_endpoint(self):
        self.start()
        self.backend.memory.project_get_or_create("alpha")
        _, body, _ = self.req("/api/projects", headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(body["projects"][0]["name"], "alpha")


class GoogleSigninTest(WebCase):
    def test_disabled_by_default(self):
        self.start()
        os.environ.pop("HARK_ENABLE_GOOGLE_SIGNIN", None)
        code, body, _ = self.req("/api/auth/google", method="POST", body={"id_token": "x"},
                                 headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(code, 403)
        self.assertIn("flag-gated", body["error"])

    def test_rejects_malformed_token(self):
        self.start()
        os.environ["HARK_ENABLE_GOOGLE_SIGNIN"] = "1"
        os.environ["GOOGLE_SIGNIN_CLIENT_ID"] = "cid"
        code, _, _ = self.req("/api/auth/google", method="POST", body={"id_token": "bad"},
                              headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(code, 400)
        os.environ.pop("HARK_ENABLE_GOOGLE_SIGNIN", None)


class PluginsEndpointTest(WebCase):
    def test_empty_without_config(self):
        self.start()
        _, body, _ = self.req("/api/plugins", headers={"Authorization": "Bearer t-secret"})
        self.assertEqual(body["tools"], [])
        self.assertTrue(body["warnings"])


class MiniAppEndpointsTest(WebCase):
    """Endpoints backing the Telegram Mini App dashboard (same auth/permissions)."""

    def test_memory_roundtrip(self):
        self.start()
        h = {"Authorization": "Bearer t-secret"}
        code, _, _ = self.req("/api/memory", method="POST", body={"fact": ""}, headers=h)
        self.assertEqual(code, 400)
        code, body, _ = self.req("/api/memory", method="POST", body={"fact": "bee likes honey"}, headers=h)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        _, body, _ = self.req("/api/memory?q=honey", headers=h)
        self.assertEqual(body["facts"], ["bee likes honey"])
        code, _, _ = self.req("/api/memory?q=honey")
        self.assertEqual(code, 401)

    def test_jobs_enqueue_ack(self):
        self.start()
        h = {"Authorization": "Bearer t-secret"}
        code, _, _ = self.req("/api/jobs", method="POST", body={"task": ""}, headers=h)
        self.assertEqual(code, 400)
        code, body, _ = self.req("/api/jobs", method="POST",
                              body={"task": "do x", "priority": 3, "idempotency_key": "idem1"}, headers=h)
        self.assertEqual(code, 200)
        self.assertEqual(body["ack"], "queued")
        _, body2, _ = self.req("/api/jobs", method="POST",
                             body={"task": "do x", "idempotency_key": "idem1"}, headers=h)
        self.assertEqual(body2["job_id"], body["job_id"])
        _, body3, _ = self.req("/api/jobs", headers=h)
        self.assertEqual(len(body3["jobs"]), 1)

    def test_cron_validation(self):
        self.start()
        h = {"Authorization": "Bearer t-secret"}
        code, _, _ = self.req("/api/cron", method="POST",
                           body={"name": "", "task": "t", "every_minutes": 5}, headers=h)
        self.assertEqual(code, 400)
        code, body, _ = self.req("/api/cron", method="POST",
                              body={"name": "c", "task": "t", "every_minutes": 5}, headers=h)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])


if __name__ == "__main__":
    unittest.main()
