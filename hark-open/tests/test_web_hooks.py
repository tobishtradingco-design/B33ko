"""Signed inbound routes on agent/web.py: Stripe and Slack webhooks, Google OAuth callback,
Telegram Mini App data, gateway-forwarded Telegram updates, and the scheduler on --serve.
Offline: loopback server, fake transports, secrets generated per run."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

from agent.memory import Memory
from agent.plugins import PluginRegistry
from agent.web import Backend, make_handler, gateway_hmac
from agent.jobs import JobStore

ENV = ["HARK_API_TOKEN", "HARK_CORS_ORIGIN", "STRIPE_WEBHOOK_SECRET", "SLACK_SIGNING_SECRET",
       "SLACK_ALLOWED_USERS", "TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS",
       "HARK_GATEWAY_HMAC_SECRET", "GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET",
       "GOOGLE_OAUTH_REDIRECT_URI", "HARK_TOKEN_KEY", "HARK_SERVE_SCHEDULER"]


class HookCase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV}
        for k in ENV:
            os.environ.pop(k, None)
        os.environ["HARK_API_TOKEN"] = "t-" + secrets.token_hex(8)
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def start(self, backend=None):
        self.mem = Memory(":memory:")
        self.backend = backend or Backend(memory=self.mem,
                                          plugins=PluginRegistry("/nonexistent.json"),
                                          catalog_path="/nonexistent.json")
        self.mem = self.backend.memory
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.backend))
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def raw(self, path, method="POST", body=b"", headers=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=body if method != "GET" else None,
                                   headers=headers or {}, method=method)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(r, timeout=10) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def jraw(self, *a, **kw):
        code, text = self.raw(*a, **kw)
        return code, json.loads(text or "{}")


class StripeWebhookTest(HookCase):
    def sign(self, secret, body, ts=None):
        ts = str(int(ts or time.time()))
        sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    def test_not_configured_is_503(self):
        self.start()
        code, out = self.jraw("/webhooks/stripe", body=b"{}", headers={"Stripe-Signature": "t=1,v1=x"})
        self.assertEqual(code, 503)

    def test_verified_event_and_rejections(self):
        secret = "whsec_" + secrets.token_hex(8)
        os.environ["STRIPE_WEBHOOK_SECRET"] = secret
        self.start()
        body = json.dumps({"id": "evt_1", "type": "payment_intent.succeeded"}).encode()
        code, out = self.jraw("/webhooks/stripe", body=body,
                              headers={"Stripe-Signature": self.sign(secret, body)})
        self.assertEqual((code, out["type"], out["duplicate"]),
                         (200, "payment_intent.succeeded", False))
        code, out = self.jraw("/webhooks/stripe", body=body,
                              headers={"Stripe-Signature": self.sign(secret, body)})
        self.assertTrue(out["duplicate"])
        self.assertEqual(len(self.backend.webhook_events), 1)
        # wrong secret, tampered body, stale timestamp, missing header -> 400
        for hdr, b in ((self.sign("whsec_other", body), body),
                       (self.sign(secret, body), body + b" "),
                       (self.sign(secret, body, time.time() - 3600), body),
                       ("", body)):
            code, _ = self.jraw("/webhooks/stripe", body=b, headers={"Stripe-Signature": hdr})
            self.assertEqual(code, 400)

    def test_no_bearer_needed_but_not_a_bypass(self):
        os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_x"
        self.start()
        code, _ = self.jraw("/api/approvals", method="GET")
        self.assertEqual(code, 401)


class SlackWebhookTest(HookCase):
    def signed(self, secret, body, ts=None):
        ts = str(int(ts or time.time()))
        sig = "v0=" + hmac.new(secret.encode(), b"v0:" + ts.encode() + b":" + body,
                               hashlib.sha256).hexdigest()
        return {"X-Slack-Request-Timestamp": ts, "X-Slack-Signature": sig,
                "Content-Type": "application/json"}

    def test_challenge_enqueue_allowlist(self):
        secret = secrets.token_hex(16)
        os.environ["SLACK_SIGNING_SECRET"] = secret
        os.environ["SLACK_ALLOWED_USERS"] = "U1"
        self.start()
        ch = json.dumps({"type": "url_verification", "challenge": "abc"}).encode()
        code, out = self.jraw("/webhooks/slack", body=ch, headers=self.signed(secret, ch))
        self.assertEqual((code, out), (200, {"challenge": "abc"}))
        ev = json.dumps({"type": "event_callback", "event_id": "Ev1", "event": {
            "type": "message", "user": "U1", "text": "summarise my inbox", "channel": "C1"}}).encode()
        code, out = self.jraw("/webhooks/slack", body=ev, headers=self.signed(secret, ev))
        self.assertEqual(code, 200)
        self.assertIn("queued", out)
        jobs = JobStore(self.mem).pending()
        self.assertEqual(len(jobs), 1)
        self.assertIn("summarise my inbox", json.dumps(jobs[0]))
        # retry of the same event is not queued twice
        code, out = self.jraw("/webhooks/slack", body=ev, headers=self.signed(secret, ev))
        self.assertTrue(out.get("duplicate"))
        other = json.dumps({"type": "event_callback", "event_id": "Ev2", "event": {
            "type": "message", "user": "U9", "text": "x"}}).encode()
        code, out = self.jraw("/webhooks/slack", body=other, headers=self.signed(secret, other))
        self.assertTrue(out.get("ignored"))
        code, _ = self.jraw("/webhooks/slack", body=ev, headers=self.signed("wrong", ev))
        self.assertEqual(code, 401)
        self.assertEqual(len(JobStore(self.mem).pending()), 1)

    def test_unconfigured_refuses(self):
        self.start()
        code, _ = self.jraw("/webhooks/slack", body=b"{}", headers=self.signed("s", b"{}"))
        self.assertEqual(code, 401)


class GoogleCallbackTest(HookCase):
    def test_exchange_and_replay(self):
        from agent.integrations.google import GoogleOAuth
        from agent.integrations.token_vault import TokenVault
        from tests.test_integrations_google import Router
        self.start()
        tmp = tempfile.mkdtemp()
        router = Router()
        oauth = GoogleOAuth("cid", "csecret", "https://example.test/oauth/google/callback",
                            transport=router,
                            vault=TokenVault(os.path.join(tmp, "t.json"), key="k" * 32))
        self.backend.google_oauth = oauth
        # a state issued by another instance in this process (the agent tool) is accepted
        issuer = GoogleOAuth("cid", "csecret", "https://example.test/oauth/google/callback",
                             transport=router, vault=oauth.vault)
        state = issuer.start()["state"]
        q = urllib.parse.urlencode({"code": "good-code", "state": state})
        code, text = self.raw("/oauth/google/callback?" + q, method="GET")
        self.assertEqual(code, 200, text)
        self.assertIn("connected", text)
        self.assertEqual(oauth.vault.get("google")["access_token"], "AT1")
        code, text = self.raw("/oauth/google/callback?" + q, method="GET")  # replay
        self.assertEqual(code, 400)
        code, _ = self.raw("/oauth/google/callback?state=x", method="GET")
        self.assertEqual(code, 400)
        code, text = self.raw("/oauth/google/callback?error=access_denied", method="GET")
        self.assertEqual(code, 400)

    def test_not_configured(self):
        self.start()
        code, text = self.raw("/oauth/google/callback?code=a&state=b", method="GET")
        self.assertEqual(code, 503)
        self.assertIn("not configured", text.lower())


class WebAppDataTest(HookCase):
    def test_signed_initdata_queues_and_forgery_refused(self):
        from agent.integrations.telegram_webapp import sign_init_data
        tok = "123:" + secrets.token_hex(16)
        os.environ["TELEGRAM_BOT_TOKEN"] = tok
        os.environ["TELEGRAM_ALLOWED_IDS"] = "42"
        self.start()
        init = sign_init_data({"auth_date": str(int(time.time())),
                               "user": json.dumps({"id": 42}), "query_id": "q1"}, tok)
        body = json.dumps({"initData": init, "data": json.dumps({"skill": "Projects"})}).encode()
        code, out = self.jraw("/api/webapp-data", body=body)
        self.assertEqual(code, 200, out)
        self.assertTrue(out["ok"])
        self.assertEqual(len(JobStore(self.mem).pending()), 1)
        forged = sign_init_data({"auth_date": str(int(time.time())),
                                 "user": json.dumps({"id": 42})}, "999:other")
        code, out = self.jraw("/api/webapp-data", body=json.dumps(
            {"initData": forged, "data": "{\"skill\": \"x\"}"}).encode())
        self.assertEqual(code, 403)
        stranger = sign_init_data({"auth_date": str(int(time.time())),
                                   "user": json.dumps({"id": 7})}, tok)
        code, out = self.jraw("/api/webapp-data", body=json.dumps(
            {"initData": stranger, "data": "{\"skill\": \"x\"}"}).encode())
        self.assertEqual(code, 403)
        self.assertEqual(len(JobStore(self.mem).pending()), 1)

    def test_empty_allowlist_denies(self):
        os.environ["TELEGRAM_BOT_TOKEN"] = "1:x"
        self.start()
        code, out = self.jraw("/api/webapp-data", body=b'{"initData":"a=1","data":"{}"}')
        self.assertEqual(code, 403)


class FakeGW:
    def __init__(self):
        self.messages, self.callbacks = [], []
        self.done = threading.Event()

    def handle_message(self, m):
        self.messages.append(m)
        self.done.set()

    def handle_callback(self, q):
        self.callbacks.append(q)
        self.done.set()


class TelegramUpdateTest(HookCase):
    PATH = "/api/telegram/update"

    def test_requires_secret(self):
        self.start()
        code, _ = self.jraw(self.PATH, body=b"{}")
        self.assertEqual(code, 503)

    def test_signed_forward_dispatches_once(self):
        secret = secrets.token_hex(16)
        os.environ["HARK_GATEWAY_HMAC_SECRET"] = secret
        self.start()
        gw = FakeGW()
        self.backend.telegram_gateway = gw
        body = json.dumps({"update_id": 5, "message": {"chat": {"id": 1}, "from": {"id": 1},
                                                       "text": "hi"}}).encode()
        g = gateway_hmac()
        code, out = self.jraw(self.PATH, body=body,
                              headers=g.sign(secret, "POST", self.PATH, body))
        self.assertEqual(code, 200, out)
        self.assertTrue(gw.done.wait(5))
        self.assertEqual(gw.messages[0]["text"], "hi")
        code, out = self.jraw(self.PATH, body=body, headers=g.sign(secret, "POST", self.PATH, body))
        self.assertTrue(out["duplicate"])
        self.assertEqual(len(gw.messages), 1)
        # wrong secret, tampered body, wrong path, stale timestamp, no headers -> 401
        bad = [(g.sign("other", "POST", self.PATH, body), body),
               (g.sign(secret, "POST", self.PATH, body), body + b" "),
               (g.sign(secret, "POST", "/api/other", body), body),
               (g.sign(secret, "POST", self.PATH, body, now=time.time() - 3600), body),
               ({}, body)]
        for hdrs, b in bad:
            code, _ = self.jraw(self.PATH, body=b, headers=hdrs)
            self.assertEqual(code, 401)

    def test_unconfigured_bot_is_503(self):
        secret = secrets.token_hex(16)
        os.environ["HARK_GATEWAY_HMAC_SECRET"] = secret
        self.start()
        body = b'{"update_id": 9, "message": {"text": "x"}}'
        code, out = self.jraw(self.PATH, body=body,
                              headers=gateway_hmac().sign(secret, "POST", self.PATH, body))
        self.assertEqual(code, 503)


class ServeSchedulerTest(HookCase):
    def test_serve_backend_has_scheduler(self):
        import main
        b = main.build_serve_backend(memory=Memory(":memory:"))
        self.start(backend=b)
        tok = os.environ["HARK_API_TOKEN"]
        code, out = self.jraw("/api/scheduler", method="GET",
                              headers={"Authorization": "Bearer " + tok})
        self.assertEqual(code, 200)
        self.assertTrue(out["enabled"])
        self.assertIn("job-queue", [j["name"] for j in out["jobs"]])
        b.scheduler.close()

    def test_opt_out(self):
        import main
        os.environ["HARK_SERVE_SCHEDULER"] = "0"
        b = main.build_serve_backend(memory=Memory(":memory:"))
        self.assertIsNone(b.scheduler)


if __name__ == "__main__":
    unittest.main()
