"""Google OAuth (code + PKCE + refresh), Gmail and Calendar against a fake transport."""
import base64
import hashlib
import json
import os
import tempfile
import unittest
import urllib.parse

from agent.integrations import google
from agent.integrations.approval import ApprovalGate, ApprovalError
from agent.integrations.status import NotConfigured
from agent.integrations.token_vault import TokenVault
from tests.test_integrations_fakes import FakeTransport, make_ctx, tool_map, core_map


def b64(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


class Router:
    """Fake Google: token endpoint + Gmail + Calendar."""

    def __init__(self):
        self.calls = []
        self.token_n = 0

    def __call__(self, method, url, headers=None, body=None, timeout=30, **kw):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
        from agent.integrations.transport import Response

        def js(code, obj):
            return Response(code, {"content-type": "application/json"}, json.dumps(obj).encode())
        if url == google.TOKEN_URL:
            form = dict(urllib.parse.parse_qsl(body.decode()))
            self.token_n += 1
            if form["grant_type"] == "authorization_code":
                if form["code"] != "good-code":
                    return js(400, {"error": "invalid_grant"})
                return js(200, {"access_token": "AT1", "refresh_token": "RT1",
                                "expires_in": 3600, "scope": "gmail calendar"})
            return js(200, {"access_token": f"AT{self.token_n}", "expires_in": 3600})
        if not headers.get("Authorization", "").startswith("Bearer AT"):
            return js(401, {"error": {"message": "no auth"}})
        if "/messages?" in url:
            return js(200, {"messages": [{"id": "m1"}]})
        if "/messages/m1?format=metadata" in url:
            return js(200, {"id": "m1", "snippet": "hello", "payload": {"headers": [
                {"name": "From", "value": "a@ex.com"}, {"name": "Subject", "value": "Hi"}]}})
        if "/messages/m1?format=full" in url:
            return js(200, {"id": "m1", "threadId": "t1", "payload": {
                "mimeType": "multipart/alternative",
                "headers": [{"name": "Subject", "value": "Hi"}],
                "parts": [{"mimeType": "text/html", "body": {"data": b64("<b>html</b>")}},
                          {"mimeType": "text/plain", "body": {"data": b64("plain body")}}]}})
        if url.endswith("/drafts"):
            return js(200, {"id": "d1", "message": {"id": "m9"}})
        if url.endswith("/messages/send"):
            return js(200, {"id": "sent1"})
        if "/events?" in url and method == "GET":
            return js(200, {"items": [{"id": "e1", "summary": "Standup",
                                       "start": {"dateTime": "2026-12-21T09:00:00+03:00"},
                                       "end": {"dateTime": "2026-12-21T09:15:00+03:00"}}]})
        if "/events?" in url and method == "POST":
            return js(200, {"id": "e2", "htmlLink": "https://calendar.google.com/e2"})
        return js(404, {"error": {"message": "nope"}})


class _Base:
    def setUp(self):
        self.now = [1_000_000.0]
        self.http = Router()
        self.vault = TokenVault(os.path.join(tempfile.mkdtemp(), "tok.json"), key="k" * 32)
        self.o = google.GoogleOAuth("cid", "csecret", "https://ex.com/cb", self.http,
                                    self.vault, clock=lambda: self.now[0])

    def connect(self):
        start = self.o.start()
        return start, self.o.exchange("good-code", start["state"])


class OAuthTest(_Base, unittest.TestCase):

    def test_pkce_start_and_exchange(self):
        start, res = self.connect()
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(start["url"]).query))
        self.assertEqual(q["code_challenge_method"], "S256")
        self.assertEqual(q["response_type"], "code")
        self.assertEqual(q["access_type"], "offline")
        form = dict(urllib.parse.parse_qsl(self.http.calls[0]["body"].decode()))
        verifier = form["code_verifier"]
        self.assertTrue(43 <= len(verifier) <= 128)
        chal = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        self.assertEqual(chal, q["code_challenge"])
        self.assertTrue(res["has_refresh_token"])
        raw = self.vault.path.read_text()
        self.assertNotIn("RT1", raw)
        self.assertEqual(self.o.access_token(), "AT1")

    def test_state_single_use_and_unknown(self):
        start = self.o.start()
        with self.assertRaises(google.GoogleError):
            self.o.exchange("good-code", "wrong-state")
        self.o.exchange("good-code", start["state"])
        with self.assertRaises(google.GoogleError):
            self.o.exchange("good-code", start["state"])

    def test_bad_code_raises(self):
        start = self.o.start()
        with self.assertRaises(google.GoogleError):
            self.o.exchange("bad", start["state"])

    def test_refresh_when_expired_keeps_refresh_token(self):
        self.connect()
        self.now[0] += 4000
        tok = self.o.access_token()
        self.assertEqual(tok, "AT2")
        form = dict(urllib.parse.parse_qsl(self.http.calls[-1]["body"].decode()))
        self.assertEqual(form["grant_type"], "refresh_token")
        self.assertEqual(form["refresh_token"], "RT1")
        self.assertEqual(self.vault.get("google")["refresh_token"], "RT1")

    def test_not_configured(self):
        o = google.GoogleOAuth("", "", "", self.http, self.vault)
        o.client_id = o.client_secret = o.redirect_uri = ""
        with self.assertRaises(NotConfigured):
            o.start()
        with self.assertRaises(NotConfigured):
            google.GoogleOAuth("a", "b", "c", self.http,
                               TokenVault(os.path.join(tempfile.mkdtemp(), "x"), key="k" * 32)
                               ).access_token()


class GmailCalendarTest(_Base, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.connect()
        self.gate = ApprovalGate(secret="g")
        self.gm = google.GmailClient(self.o, gate=self.gate)
        self.cal = google.CalendarClient(self.o, gate=self.gate)

    def test_list_read_draft(self):
        lst = self.gm.list("is:unread", 5)
        self.assertEqual(lst[0]["subject"], "Hi")
        self.assertIn("q=is%3Aunread", self.http.calls[1]["url"])
        self.assertEqual(self.gm.read("m1")["body"], "plain body")
        d = self.gm.draft("b@ex.com", "S", "Body")
        self.assertEqual(d["draft_id"], "d1")
        raw = json.loads(self.http.calls[-1]["body"])["message"]["raw"]
        mime = base64.urlsafe_b64decode(raw + "==").decode()
        self.assertIn("To: b@ex.com", mime)

    def test_send_gated(self):
        p = self.gm.prepare_send("b@ex.com", "S", "Body")
        self.assertIn("b@ex.com", p["summary"])
        n = len(self.http.calls)
        with self.assertRaises(ApprovalError):
            self.gm.send(p["preview_id"], None)
        self.assertEqual(len(self.http.calls), n)
        out = self.gm.send(p["preview_id"], self.gate.approve(p["preview_id"], "user"))
        self.assertTrue(out["sent"])
        self.assertTrue(self.http.calls[-1]["url"].endswith("/messages/send"))

    def test_header_injection_and_bad_recipient(self):
        with self.assertRaises(google.GoogleError):
            self.gm.prepare_send("b@ex.com", "S\r\nBcc: evil@ex.com", "x")
        with self.assertRaises(google.GoogleError):
            self.gm.prepare_send("not-an-email", "S", "x")

    def test_calendar_list_and_gated_create(self):
        ev = self.cal.list("2026-12-21T00:00:00Z", "2026-12-22T00:00:00Z")
        self.assertEqual(ev[0]["summary"], "Standup")
        p = self.cal.prepare_create("Lunch", "2026-12-21T12:00:00+03:00",
                                    "2026-12-21T13:00:00+03:00", "a@ex.com")
        self.assertIn("invites will be emailed", p["summary"])
        with self.assertRaises(ApprovalError):
            self.cal.create(p["preview_id"], "x.y.z")
        out = self.cal.create(p["preview_id"], self.gate.approve(p["preview_id"], "user"))
        self.assertEqual(out["id"], "e2")
        self.assertIn("sendUpdates=all", self.http.calls[-1]["url"])
        body = json.loads(self.http.calls[-1]["body"])
        self.assertEqual(body["start"], {"dateTime": "2026-12-21T12:00:00+03:00"})
        with self.assertRaises(google.GoogleError):
            self.cal.prepare_create("x", "tomorrow", "later")


class GoogleToolTest(unittest.TestCase):
    def test_tools_end_to_end_with_fake(self):
        http = Router()
        vault = TokenVault(os.path.join(tempfile.mkdtemp(), "tok.json"), key="k" * 32)
        ctx = make_ctx(http, token_vault=vault)
        env = {"GOOGLE_OAUTH_CLIENT_ID": "cid", "GOOGLE_OAUTH_CLIENT_SECRET": "cs",
               "GOOGLE_OAUTH_REDIRECT_URI": "https://ex.com/cb"}
        from unittest import mock
        with mock.patch.dict(os.environ, env):
            t = tool_map(ctx)
            self.assertIn("NOT CONFIGURED", t["gmail_list"](query="", max_results=1))
            start = json.loads(t["google_oauth_start"]())
            self.assertTrue(start["url"].startswith(google.AUTH_URL))
            json.loads(t["google_oauth_finish"](code="good-code", state_value=start["state"]))
            self.assertEqual(json.loads(t["gmail_list"](query="", max_results=1))[0]["id"], "m1")
            n_calls = len(http.calls)
            self.assertIn("DENIED", t["gmail_send"](to="b@ex.com", subject="s", body="b"))
            denied = core_map(ctx, approve=lambda n, a: False)
            self.assertIn("DENIED", denied["gmail_send"](to="b@ex.com", subject="s", body="b"))
            self.assertEqual(len(http.calls), n_calls)  # no send without a human yes
            c = core_map(ctx)
            sent = json.loads(c["gmail_send"](to="b@ex.com", subject="s", body="b"))
            self.assertTrue(sent["sent"])
            ev = json.loads(c["gcal_create"](summary="x", start="2026-12-21",
                                             end="2026-12-22", attendees=""))
            self.assertIn("sendUpdates=none", http.calls[-1]["url"])
            self.assertTrue(ev["created"])


if __name__ == "__main__":
    unittest.main()
