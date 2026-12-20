"""Stripe adapter: previews, approval tokens, idempotency, webhook signatures (offline)."""
import hashlib
import hmac
import json
import os
import time
import unittest
import urllib.parse
from unittest import mock

from agent.integrations import stripe_pay
from agent.integrations.approval import ApprovalGate, ApprovalError
from agent.integrations.status import NotConfigured
from tests.test_integrations_fakes import FakeTransport, make_ctx, tool_map, core_map


def pi_ok(*a):
    return (200, {"id": "pi_123", "status": "requires_payment_method", "client_secret": "cs_x"})


class StripeClientTest(unittest.TestCase):
    def setUp(self):
        self.gate = ApprovalGate(secret="t")
        self.http = FakeTransport([pi_ok()])
        self.c = stripe_pay.StripeClient("sk_test_fake", self.http, self.gate, max_amount=100000)

    def test_preview_shows_payee_amount_and_no_call(self):
        p = self.c.prepare_payment_intent("12.34", "USD", "Acme Coffee", "beans")
        self.assertIn("12.34 USD", p["summary"])
        self.assertIn("Acme Coffee", p["summary"])
        self.assertEqual(self.http.calls, [])

    def test_create_requires_token_then_posts_with_idempotency(self):
        p = self.c.prepare_payment_intent("12.34", "usd", "Acme Coffee")
        with self.assertRaises(ApprovalError):
            self.c.create_payment_intent(p["preview_id"], None)
        self.assertEqual(self.http.calls, [])
        tok = self.gate.approve(p["preview_id"], "user")
        out = self.c.create_payment_intent(p["preview_id"], tok)
        self.assertEqual(out["id"], "pi_123")
        call = self.http.calls[0]
        self.assertEqual(call["url"], "https://api.stripe.com/v1/payment_intents")
        self.assertEqual(call["headers"]["Authorization"], "Bearer sk_test_fake")
        self.assertEqual(call["headers"]["Idempotency-Key"],
                         stripe_pay.idempotency_key(p["preview_id"], "stripe.payment_intent"))
        form = dict(urllib.parse.parse_qsl(call["body"].decode()))
        self.assertEqual(form["amount"], "1234")
        self.assertEqual(form["currency"], "usd")
        self.assertEqual(form["automatic_payment_methods[enabled]"], "true")
        with self.assertRaises(ApprovalError):  # token single use
            self.c.create_payment_intent(p["preview_id"], tok)

    def test_retry_reuses_idempotency_key(self):
        http = FakeTransport([(500, {"error": {"message": "boom"}}), pi_ok()])
        c = stripe_pay.StripeClient("sk_test_fake", http, self.gate)
        p = c.prepare_payment_intent("5", "usd", "Shop")
        c.create_payment_intent(p["preview_id"], self.gate.approve(p["preview_id"], "u"))
        self.assertEqual(len(http.calls), 2)
        self.assertEqual(http.calls[0]["headers"]["Idempotency-Key"],
                         http.calls[1]["headers"]["Idempotency-Key"])

    def test_checkout_session_and_connect_destination(self):
        http = FakeTransport([(200, {"id": "cs_1", "url": "https://checkout.stripe.com/x"})])
        c = stripe_pay.StripeClient("sk_test_fake", http, self.gate)
        p = c.prepare_checkout_session("20.00", "eur", "acct_1ABC", "Pizza",
                                       "https://ex.com/ok", "https://ex.com/no", 2)
        self.assertIn("40.00 EUR", p["summary"])
        out = c.create_checkout_session(p["preview_id"], self.gate.approve(p["preview_id"], "u"))
        self.assertEqual(out["url"], "https://checkout.stripe.com/x")
        form = dict(urllib.parse.parse_qsl(http.calls[0]["body"].decode()))
        self.assertEqual(form["line_items[0][price_data][unit_amount]"], "2000")
        self.assertEqual(form["line_items[0][quantity]"], "2")
        self.assertEqual(form["payment_intent_data[transfer_data][destination]"], "acct_1ABC")
        self.assertEqual(form["mode"], "payment")

    def test_validation_and_cap(self):
        for bad in ["-1", "0", "abc", "1.234", "nan"]:
            with self.assertRaises(stripe_pay.StripeError, msg=bad):
                self.c.prepare_payment_intent(bad, "usd", "X")
        with self.assertRaises(stripe_pay.StripeError):
            self.c.prepare_payment_intent("1", "dollars", "X")
        with self.assertRaises(stripe_pay.StripeError):
            self.c.prepare_payment_intent("1001", "usd", "X")  # cap 100000 cents
        with self.assertRaises(stripe_pay.StripeError):
            with mock.patch.dict(os.environ, {"STRIPE_PAYEE_NAME": ""}):
                self.c.prepare_payment_intent("1", "usd", "")
        self.assertEqual(stripe_pay.to_minor_units("500", "jpy"), (500, "jpy"))

    def test_not_configured_and_api_error(self):
        c = stripe_pay.StripeClient("", FakeTransport([]), self.gate)
        with mock.patch.dict(os.environ, {"STRIPE_SECRET_KEY": ""}):
            c.key = ""
            p = c.prepare_payment_intent("1", "usd", "X")
            with self.assertRaises(NotConfigured):
                c.create_payment_intent(p["preview_id"], self.gate.approve(p["preview_id"], "u"))
        http = FakeTransport([(402, {"error": {"message": "card declined"}})])
        c2 = stripe_pay.StripeClient("sk_test_fake", http, self.gate)
        p = c2.prepare_payment_intent("1", "usd", "X")
        with self.assertRaisesRegex(stripe_pay.StripeError, "card declined"):
            c2.create_payment_intent(p["preview_id"], self.gate.approve(p["preview_id"], "u"))


class WebhookTest(unittest.TestCase):
    def sign(self, body, secret="whsec_test", ts=None):
        ts = ts or int(time.time())
        sig = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    def test_valid_tampered_stale(self):
        body = json.dumps({"id": "evt_1", "type": "payment_intent.succeeded"}).encode()
        ev = stripe_pay.verify_webhook(body, self.sign(body), "whsec_test")
        self.assertEqual(ev["type"], "payment_intent.succeeded")
        with self.assertRaises(stripe_pay.StripeError):
            stripe_pay.verify_webhook(body + b" ", self.sign(body), "whsec_test")
        with self.assertRaises(stripe_pay.StripeError):
            stripe_pay.verify_webhook(body, self.sign(body, "other"), "whsec_test")
        with self.assertRaises(stripe_pay.StripeError):
            stripe_pay.verify_webhook(body, self.sign(body, ts=int(time.time()) - 1000), "whsec_test")
        with self.assertRaises(stripe_pay.StripeError):
            stripe_pay.verify_webhook(body, "garbage", "whsec_test")
        with mock.patch.dict(os.environ, {"STRIPE_WEBHOOK_SECRET": ""}):
            with self.assertRaises(NotConfigured):
                stripe_pay.verify_webhook(body, self.sign(body))


class StripeToolTest(unittest.TestCase):
    def test_prepare_then_execute_matches_preview(self):
        http = FakeTransport([pi_ok()])
        ctx = make_ctx(http)
        t = tool_map(ctx)
        with mock.patch.dict(os.environ, {"STRIPE_SECRET_KEY": "sk_test_fake"}):
            prev = json.loads(t["stripe_payment_prepare"](amount="9.99", currency="usd",
                                                          payee="Shop", description="x",
                                                          kind="payment_intent"))
            bad = t["stripe_payment_execute"](preview_id=prev["preview_id"], amount="99.99",
                                              currency="usd", payee="Shop")
            self.assertIn("DENIED", bad)
            self.assertEqual(http.calls, [])
            self.assertIn("DENIED", t["stripe_payment_execute"](
                preview_id=prev["preview_id"], amount="9.99", currency="usd", payee="Shop"))
            self.assertEqual(http.calls, [])  # direct call: no token, no charge
            c = core_map(ctx)
            self.assertIn("DENIED", c["stripe_payment_execute"](
                preview_id=prev["preview_id"], amount="99.99", currency="usd", payee="Shop"))
            ok = json.loads(c["stripe_payment_execute"](preview_id=prev["preview_id"],
                                                        amount="9.99", currency="usd",
                                                        payee="Shop"))
        self.assertEqual(ok["id"], "pi_123")
        self.assertEqual(ok["amount"], 999)


if __name__ == "__main__":
    unittest.main()
