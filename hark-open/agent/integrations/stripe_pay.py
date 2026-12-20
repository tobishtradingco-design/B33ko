"""Stripe payments (G6/G7): PaymentIntent and Checkout Session over the REST API.

- Key: STRIPE_SECRET_KEY (env only). Webhooks: STRIPE_WEBHOOK_SECRET.
- prepare_*() has no effect and returns a preview naming payee and amount.
- create_*() needs an approval token for exactly that preview (default deny),
  and sends a deterministic Idempotency-Key so a retry never double-charges.
- Amount cap: STRIPE_MAX_AMOUNT_CENTS (default 50000 = 500.00 in the currency).
"""
import hashlib
import hmac
import json
import os
import re
import time
import urllib.parse

from .approval import GATE, ApprovalError
from .status import NotConfigured, status_of
from .transport import default_transport

API = "https://api.stripe.com/v1"
CURRENCY_RE = re.compile(r"^[a-z]{3}$")
ZERO_DECIMAL = {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf",
                "ugx", "vnd", "vuv", "xaf", "xof", "xpf"}


class StripeError(Exception):
    pass


def form_encode(params, prefix=""):
    """Stripe bracket encoding: {"a": {"b": 1}, "l": [{"x": 2}]} -> a[b]=1&l[0][x]=2."""
    pairs = []

    def walk(val, key):
        if isinstance(val, dict):
            for k, v in val.items():
                walk(v, f"{key}[{k}]" if key else str(k))
        elif isinstance(val, (list, tuple)):
            for i, v in enumerate(val):
                walk(v, f"{key}[{i}]")
        elif val is None:
            return
        elif isinstance(val, bool):
            pairs.append((key, "true" if val else "false"))
        else:
            pairs.append((key, str(val)))
    walk(params, prefix)
    return urllib.parse.urlencode(pairs)


def to_minor_units(amount, currency):
    """'12.34' USD -> 1234. Rejects non-positive, NaN, more decimals than allowed."""
    cur = str(currency or "").lower()
    if not CURRENCY_RE.match(cur):
        raise StripeError("currency must be a 3-letter ISO code")
    s = str(amount).strip()
    if not re.match(r"^\d+(\.\d{1,2})?$", s):
        raise StripeError("amount must be a positive number with at most 2 decimals")
    if cur in ZERO_DECIMAL:
        if "." in s and int(s.split(".")[1]) != 0:
            raise StripeError(f"{cur.upper()} has no minor unit")
        minor = int(s.split(".")[0])
    else:
        whole, _, frac = s.partition(".")
        minor = int(whole) * 100 + int((frac + "00")[:2])
    if minor <= 0:
        raise StripeError("amount must be positive")
    return minor, cur


def fmt_amount(minor, cur):
    return f"{minor} {cur.upper()}" if cur in ZERO_DECIMAL else f"{minor / 100:.2f} {cur.upper()}"


def idempotency_key(preview_id, action):
    return "hark-" + hashlib.sha256(f"{action}:{preview_id}".encode()).hexdigest()[:40]


class StripeClient:
    def __init__(self, secret_key=None, transport=None, gate=None, max_amount=None):
        self.key = secret_key or os.getenv("STRIPE_SECRET_KEY", "")
        self.http = transport or default_transport()
        self.gate = gate or GATE
        self.max_amount = int(max_amount or os.getenv("STRIPE_MAX_AMOUNT_CENTS", "50000"))

    @staticmethod
    def status():
        return status_of("stripe")

    def _need_key(self):
        if not self.key:
            raise NotConfigured("Stripe not configured: set STRIPE_SECRET_KEY")

    def _post(self, path, params, idem):
        self._need_key()
        headers = {"Authorization": f"Bearer {self.key}",
                   "Content-Type": "application/x-www-form-urlencoded",
                   "Idempotency-Key": idem, "Stripe-Version": "2024-06-20"}
        body = form_encode(params).encode()
        last = None
        for attempt in range(2):  # one retry on 5xx/network; same idempotency key
            try:
                r = self.http("POST", API + path, headers, body, 30)
            except OSError as e:
                last = StripeError(f"network error: {e}")
                continue
            if r.status >= 500:
                last = StripeError(f"Stripe HTTP {r.status}")
                continue
            data = r.json() or {}
            if not r.ok:
                err = (data.get("error") or {}).get("message", r.text()[:200])
                raise StripeError(f"Stripe HTTP {r.status}: {err}")
            return data
        raise last

    # ---- previews (no external effect) ----
    def _base(self, amount, currency, payee, description):
        minor, cur = to_minor_units(amount, currency)
        if minor > self.max_amount:
            raise StripeError(f"amount {fmt_amount(minor, cur)} is over the cap "
                              f"STRIPE_MAX_AMOUNT_CENTS={self.max_amount}")
        payee = str(payee or os.getenv("STRIPE_PAYEE_NAME", "")).strip()
        if not payee:
            raise StripeError("payee is required so the approval names who is paid")
        return {"amount": minor, "currency": cur, "payee": payee,
                "description": str(description or "")[:500]}

    def prepare_payment_intent(self, amount, currency, payee, description=""):
        p = self._base(amount, currency, payee, description)
        summary = f"Create PaymentIntent: {fmt_amount(p['amount'], p['currency'])} to {p['payee']}"
        return self.gate.prepare("stripe.payment_intent", p, summary)

    def prepare_checkout_session(self, amount, currency, payee, description="",
                                 success_url=None, cancel_url=None, quantity=1):
        p = self._base(amount, currency, payee, description)
        p["quantity"] = int(quantity)
        if p["quantity"] < 1 or p["quantity"] > 100:
            raise StripeError("quantity must be 1..100")
        p["success_url"] = success_url or os.getenv("STRIPE_SUCCESS_URL", "")
        p["cancel_url"] = cancel_url or os.getenv("STRIPE_CANCEL_URL", "")
        for k in ("success_url", "cancel_url"):
            if not p[k].startswith("https://"):
                raise StripeError(f"{k} must be an https URL (or set STRIPE_{k.upper()})")
        total = p["amount"] * p["quantity"]
        if total > self.max_amount:
            raise StripeError("total is over the cap STRIPE_MAX_AMOUNT_CENTS")
        summary = (f"Create Checkout Session: {fmt_amount(total, p['currency'])} "
                   f"({p['quantity']} x {fmt_amount(p['amount'], p['currency'])}) to {p['payee']}")
        return self.gate.prepare("stripe.checkout_session", p, summary)

    # ---- effects (approval token required) ----
    def _consume(self, preview_id, action, approval_token):
        prev = self.gate.get(preview_id)
        if not prev or prev["action"] != action:
            raise ApprovalError("DENIED: unknown or expired preview")
        self._need_key()
        self.gate.verify(approval_token, action, prev["params"])
        return prev["params"]

    def create_payment_intent(self, preview_id, approval_token):
        action = "stripe.payment_intent"
        p = self._consume(preview_id, action, approval_token)
        params = {"amount": p["amount"], "currency": p["currency"],
                  "description": p["description"] or None,
                  "automatic_payment_methods": {"enabled": True},
                  "metadata": {"hark_preview": preview_id, "payee": p["payee"]}}
        if p["payee"].startswith("acct_"):
            params["transfer_data"] = {"destination": p["payee"]}
        idem = idempotency_key(preview_id, action)
        data = self._post("/payment_intents", params, idem)
        return {"id": data.get("id"), "status": data.get("status"),
                "client_secret": data.get("client_secret"),
                "amount": p["amount"], "currency": p["currency"], "payee": p["payee"],
                "idempotency_key": idem}

    def create_checkout_session(self, preview_id, approval_token):
        action = "stripe.checkout_session"
        p = self._consume(preview_id, action, approval_token)
        params = {"mode": "payment", "success_url": p["success_url"],
                  "cancel_url": p["cancel_url"],
                  "line_items": [{"quantity": p["quantity"], "price_data": {
                      "currency": p["currency"], "unit_amount": p["amount"],
                      "product_data": {"name": p["description"] or f"Payment to {p['payee']}"}}}],
                  "metadata": {"hark_preview": preview_id, "payee": p["payee"]}}
        if p["payee"].startswith("acct_"):
            params["payment_intent_data"] = {"transfer_data": {"destination": p["payee"]}}
        idem = idempotency_key(preview_id, action)
        data = self._post("/checkout/sessions", params, idem)
        return {"id": data.get("id"), "url": data.get("url"), "status": data.get("status"),
                "amount_total": p["amount"] * p["quantity"], "currency": p["currency"],
                "payee": p["payee"], "idempotency_key": idem}


def verify_webhook(payload, sig_header, secret=None, tolerance=300, now=None):
    """Verify a Stripe-Signature header (t=..., v1=...). Returns the parsed event.
    Raises StripeError on any mismatch, stale timestamp or missing secret."""
    secret = secret or os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not secret:
        raise NotConfigured("STRIPE_WEBHOOK_SECRET not configured")
    if isinstance(payload, str):
        payload = payload.encode()
    ts, sigs = None, []
    for part in str(sig_header or "").split(","):
        k, _, v = part.strip().partition("=")
        if k == "t":
            ts = v
        elif k == "v1":
            sigs.append(v)
    if not ts or not sigs or not ts.isdigit():
        raise StripeError("bad Stripe-Signature header")
    now = time.time() if now is None else now
    if abs(now - int(ts)) > tolerance:
        raise StripeError("webhook timestamp outside tolerance")
    expected = hmac.new(secret.encode(), ts.encode() + b"." + payload,
                        hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s) for s in sigs):
        raise StripeError("webhook signature mismatch")
    try:
        return json.loads(payload.decode("utf-8"))
    except ValueError:
        raise StripeError("webhook body is not JSON")
