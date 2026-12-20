"""Slack (post gated, signed events, allow-list) and Twilio SMS (gated) offline."""
import base64
import hashlib
import hmac
import json
import os
import time
import unittest
import urllib.parse
from unittest import mock

from agent.integrations import slack, twilio_sms
from agent.integrations.approval import ApprovalGate, ApprovalError
from agent.integrations.status import NotConfigured
from tests.test_integrations_fakes import FakeTransport, make_ctx, tool_map, core_map

SECRET = "slack-signing-test"


def signed(body, ts=None, secret=SECRET):
    ts = str(ts or int(time.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:".encode() + body, hashlib.sha256).hexdigest()
    return {"X-Slack-Request-Timestamp": ts, "X-Slack-Signature": sig}


class SlackPostTest(unittest.TestCase):
    def test_post_requires_token_and_sends_bearer(self):
        gate = ApprovalGate(secret="s")
        http = FakeTransport([(200, {"ok": True, "channel": "C1", "ts": "1.2"})])
        c = slack.SlackClient("test-bot-token", http, gate)
        p = c.prepare_post("C1", "hello team")
        self.assertIn("C1", p["summary"])
        with self.assertRaises(ApprovalError):
            c.post(p["preview_id"], None)
        self.assertEqual(http.calls, [])
        out = c.post(p["preview_id"], gate.approve(p["preview_id"], "user"))
        self.assertTrue(out["posted"])
        self.assertEqual(http.calls[0]["url"], "https://slack.com/api/chat.postMessage")
        self.assertEqual(http.calls[0]["headers"]["Authorization"], "Bearer test-bot-token")
        self.assertEqual(json.loads(http.calls[0]["body"])["text"], "hello team")

    def test_slack_ok_false_is_error_and_not_configured(self):
        gate = ApprovalGate(secret="s")
        c = slack.SlackClient("test-bot-token", FakeTransport([(200, {"ok": False,
                                                                       "error": "channel_not_found"})]), gate)
        p = c.prepare_post("C9", "x")
        with self.assertRaisesRegex(slack.SlackError, "channel_not_found"):
            c.post(p["preview_id"], gate.approve(p["preview_id"], "u"))
        c2 = slack.SlackClient("", FakeTransport([]), gate)
        c2.token = ""
        p2 = c2.prepare_post("C9", "x")
        with self.assertRaises(NotConfigured):
            c2.post(p2["preview_id"], gate.approve(p2["preview_id"], "u"))
        with self.assertRaises(slack.SlackError):
            c.prepare_post("bad channel!", "x")


class SlackEventsTest(unittest.TestCase):
    def setUp(self):
        self.queued = []
        self.ev = slack.SlackEvents(lambda t, m: self.queued.append((t, m)) or len(self.queued),
                                    secret=SECRET, allowed="U1")

    def body(self, user="U1", eid="Ev1", text="<@B0T> summarize inbox"):
        return json.dumps({"type": "event_callback", "event_id": eid,
                           "event": {"type": "app_mention", "user": user, "text": text,
                                     "channel": "C1", "ts": "1.1"}}).encode()

    def test_signature_required(self):
        b = self.body()
        self.assertEqual(self.ev.handle(b, {})[0], 401)
        self.assertEqual(self.ev.handle(b, signed(b, secret="wrong"))[0], 401)
        self.assertEqual(self.ev.handle(b, signed(b, ts=int(time.time()) - 900))[0], 401)

    def test_challenge_allowlist_dedupe_route(self):
        ch = json.dumps({"type": "url_verification", "challenge": "abc"}).encode()
        self.assertEqual(self.ev.handle(ch, signed(ch)), (200, {"challenge": "abc"}))
        other = self.body(user="U2", eid="Ev2")
        self.assertTrue(self.ev.handle(other, signed(other))[1]["ignored"])
        b = self.body()
        code, res = self.ev.handle(b, signed(b))
        self.assertEqual(res, {"queued": 1})
        self.assertEqual(self.queued[0][0], "summarize inbox")
        self.assertEqual(self.ev.handle(b, signed(b))[1], {"duplicate": True})
        empty = slack.SlackEvents(lambda t, m: 1, secret=SECRET, allowed="")
        self.assertIn("refusing", empty.handle(b, signed(b))[1]["reason"])


class TwilioTest(unittest.TestCase):
    def test_send_gated_basic_auth_form(self):
        gate = ApprovalGate(secret="s")
        http = FakeTransport([(201, {"sid": "SM1", "status": "queued"})])
        c = twilio_sms.TwilioSms("AC123", "authtok", "+15550001111", http, gate, allowed_to="")
        p = c.prepare("+254700000001", "Your order is ready")
        with self.assertRaises(ApprovalError):
            c.send(p["preview_id"], "a.b.c")
        out = c.send(p["preview_id"], gate.approve(p["preview_id"], "user"))
        self.assertEqual(out["sid"], "SM1")
        call = http.calls[0]
        self.assertEqual(call["url"],
                         "https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json")
        self.assertEqual(call["headers"]["Authorization"],
                         "Basic " + base64.b64encode(b"AC123:authtok").decode())
        form = dict(urllib.parse.parse_qsl(call["body"].decode()))
        self.assertEqual(form, {"To": "+254700000001", "From": "+15550001111",
                                "Body": "Your order is ready"})

    def test_validation_allowlist_not_configured(self):
        gate = ApprovalGate(secret="s")
        c = twilio_sms.TwilioSms("AC1", "t", "+15550001111", FakeTransport([]), gate,
                                 allowed_to="+254700000001")
        with self.assertRaises(twilio_sms.SmsError):
            c.prepare("0700000001", "x")
        with self.assertRaises(twilio_sms.SmsError):
            c.prepare("+254700000002", "x")
        c2 = twilio_sms.TwilioSms("", "", "", FakeTransport([]), gate, allowed_to="")
        c2.sid = c2.token = c2.from_number = ""
        p = c2.prepare("+254700000001", "x")
        with self.assertRaises(NotConfigured):
            c2.send(p["preview_id"], gate.approve(p["preview_id"], "u"))

    def test_inbound_signature(self):
        url, params = "https://ex.com/sms", {"Body": "hi", "From": "+1555"}
        data = url + "Bodyhi" + "From+1555"
        sig = base64.b64encode(hmac.new(b"tok", data.encode(), hashlib.sha1).digest()).decode()
        self.assertTrue(twilio_sms.verify_twilio_signature(url, params, sig, "tok"))
        self.assertFalse(twilio_sms.verify_twilio_signature(url, params, sig, "other"))


class MessagingToolsTest(unittest.TestCase):
    def test_tools_after_core_approval(self):
        http = FakeTransport([(200, {"ok": True, "channel": "C1", "ts": "1"}),
                              (201, {"sid": "SM9", "status": "queued"})])
        env = {"SLACK_BOT_TOKEN": "test-bot-token", "TWILIO_ACCOUNT_SID": "AC1",
               "TWILIO_AUTH_TOKEN": "t", "TWILIO_FROM_NUMBER": "+15550001111",
               "HARK_SMS_ALLOWED_TO": ""}
        with mock.patch.dict(os.environ, env):
            ctx = make_ctx(http)
            direct = tool_map(ctx)
            self.assertIn("DENIED", direct["slack_post"](channel="C1", text="hi"))
            self.assertIn("DENIED", direct["sms_send"](to="+254700000001", body="hi"))
            self.assertEqual(http.calls, [])  # handlers never mint their own token
            t = core_map(ctx)
            self.assertTrue(json.loads(t["slack_post"](channel="C1", text="hi"))["posted"])
            self.assertEqual(json.loads(t["sms_send"](to="+254700000001", body="hi"))["sid"], "SM9")
        with mock.patch.dict(os.environ, {"SLACK_BOT_TOKEN": ""}):
            t = core_map(make_ctx(FakeTransport([])))
            self.assertIn("NOT CONFIGURED", t["slack_post"](channel="C1", text="hi"))


if __name__ == "__main__":
    unittest.main()
