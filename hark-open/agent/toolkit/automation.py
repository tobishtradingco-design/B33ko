"""Automation family: in-process event bus, outbound webhook sender (approval-gated,
HMAC-SHA256 signed, SSRF-guarded), and an inbound webhook registry whose verified
deliveries are published on the bus.

Signature scheme (both directions):
  X-B33ko-Timestamp: <unix seconds>
  X-B33ko-Signature: sha256=<hex HMAC-SHA256(secret, "<timestamp>.<raw body>")>
Outbound secret: HARK_WEBHOOK_SECRET. Inbound secrets are generated per hook; HMAC
verification needs the secret itself, so it is kept in the app DB and returned only
once, at registration (listing never shows it)."""
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from collections import deque

from ..integrations.status import NotConfigured
from ..integrations.transport import default_transport
from .common import I, S, Db, gated, mk

SIG_HEADER = "X-B33ko-Signature"
TS_HEADER = "X-B33ko-Timestamp"
TOLERANCE = 300


class EventBus:
    """Thread-safe publish/subscribe. Topics match exactly or with a trailing '*'."""

    def __init__(self, keep=500):
        self._subs = {}
        self._hist = deque(maxlen=keep)
        self._lock = threading.Lock()
        self._seq = 0

    def subscribe(self, topic, fn):
        with self._lock:
            self._subs.setdefault(topic, []).append(fn)
        return lambda: self.unsubscribe(topic, fn)

    def unsubscribe(self, topic, fn):
        with self._lock:
            if fn in self._subs.get(topic, []):
                self._subs[topic].remove(fn)

    def publish(self, topic, payload=None):
        with self._lock:
            self._seq += 1
            ev = {"seq": self._seq, "topic": str(topic), "payload": payload, "ts": time.time()}
            self._hist.append(ev)
            handlers = [f for t, fs in self._subs.items() for f in fs
                        if t == topic or (t.endswith("*") and str(topic).startswith(t[:-1]))]
        errors = 0
        for f in handlers:
            try:
                f(ev)
            except Exception:
                errors += 1
        return {"seq": ev["seq"], "delivered": len(handlers) - errors, "errors": errors}

    def history(self, topic="", limit=50):
        with self._lock:
            evs = [e for e in self._hist if not topic or e["topic"] == topic
                   or (topic.endswith("*") and e["topic"].startswith(topic[:-1]))]
        return evs[-max(1, min(int(limit), 500)):]


BUS = EventBus()


def sign(secret, body, ts=None):
    ts = str(int(ts if ts is not None else time.time()))
    raw = body if isinstance(body, bytes) else str(body).encode()
    mac = hmac.new(secret.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return {TS_HEADER: ts, SIG_HEADER: "sha256=" + mac}


def verify(secret, body, headers, now=None, tolerance=TOLERANCE):
    h = {k.lower(): v for k, v in (headers or {}).items()}
    ts, sig = h.get(TS_HEADER.lower(), ""), h.get(SIG_HEADER.lower(), "")
    if not ts.isdigit() or not sig.startswith("sha256="):
        return False
    if abs((now or time.time()) - int(ts)) > tolerance:
        return False
    expect = sign(secret, body, ts)[SIG_HEADER]
    return hmac.compare_digest(expect, sig)


class WebhookRegistry:
    NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")

    def __init__(self, ctx, bus=None):
        self.db = Db(ctx)
        self.bus = bus or getattr(ctx, "event_bus", None) or BUS
        self.db.execute("""CREATE TABLE IF NOT EXISTS webhooks_inbound(
            name TEXT PRIMARY KEY, topic TEXT NOT NULL, secret TEXT NOT NULL,
            created REAL NOT NULL, hits INTEGER NOT NULL DEFAULT 0)""", commit=True)

    def register(self, name, topic=""):
        if not self.NAME.match(name or ""):
            raise ValueError("name must be lowercase letters, digits, - or _ (max 48)")
        secret = secrets.token_hex(24)
        self.db.execute("INSERT INTO webhooks_inbound(name, topic, secret, created) "
                        "VALUES(?,?,?,?)", (name, topic or f"webhook.{name}", secret, time.time()),
                        commit=True)
        return {"name": name, "topic": topic or f"webhook.{name}", "secret": secret,
                "path": f"/hooks/{name}",
                "note": "secret is shown once; senders sign with it (see docs/TOOL_REGISTRY.md)"}

    def list(self):
        rows, _ = self.db.execute("SELECT name, topic, created, hits FROM webhooks_inbound "
                                  "ORDER BY name")
        return [dict(r) for r in rows]

    def remove(self, name):
        _, cur = self.db.execute("DELETE FROM webhooks_inbound WHERE name=?", (name,), commit=True)
        return {"removed": cur.rowcount}

    def handle(self, name, body, headers, now=None):
        """For an HTTP route: verify and publish. Returns (status_code, dict)."""
        rows, _ = self.db.execute("SELECT topic, secret FROM webhooks_inbound WHERE name=?",
                                  (name,))
        if not rows:
            return 404, {"error": "unknown webhook"}
        if not verify(rows[0]["secret"], body, headers, now=now):
            return 401, {"error": "bad signature"}
        try:
            payload = json.loads(body.decode() if isinstance(body, bytes) else body)
        except (ValueError, UnicodeDecodeError):
            payload = {"raw": (body.decode("utf-8", "replace") if isinstance(body, bytes)
                               else str(body))[:10000]}
        self.db.execute("UPDATE webhooks_inbound SET hits=hits+1 WHERE name=?", (name,),
                        commit=True)
        return 200, {"ok": True, **self.bus.publish(rows[0]["topic"], payload)}


def send_webhook(url, payload, secret, transport=None, check_url=True):
    if not secret:
        raise NotConfigured("outbound webhooks not configured: set HARK_WEBHOOK_SECRET")
    if check_url:
        from ..tools.netsafe import validate_url
        validate_url(url)
        if not url.startswith("https://"):
            raise ValueError("outbound webhooks must use https")
    body = json.dumps(payload, separators=(",", ":"), default=str).encode()
    headers = {"Content-Type": "application/json", **sign(secret, body)}
    r = (transport or default_transport())("POST", url, headers, body, 20)
    return {"status": r.status, "ok": r.ok}


def tools(ctx):
    import os
    bus = getattr(ctx, "event_bus", None) or BUS
    http = getattr(ctx, "integration_transport", None)

    def event_publish(topic, payload="{}"):
        try:
            data = json.loads(payload) if isinstance(payload, str) else payload
        except ValueError:
            data = payload
        return bus.publish(topic, data)

    def event_history(topic="", limit=50):
        return bus.history(topic, limit)

    def webhook_register_inbound(name, topic=""):
        return WebhookRegistry(ctx, bus).register(name, topic)

    def webhook_list_inbound():
        return WebhookRegistry(ctx, bus).list()

    def webhook_remove_inbound(name):
        return WebhookRegistry(ctx, bus).remove(name)

    def _payload(payload):
        return json.loads(payload) if isinstance(payload, str) and payload else (payload or {})

    def send_summary(url, payload="{}"):
        from ..tools.netsafe import validate_url
        if not os.getenv("HARK_WEBHOOK_SECRET"):
            raise NotConfigured("outbound webhooks not configured: set HARK_WEBHOOK_SECRET")
        if not str(url).startswith("https://"):
            raise ValueError("outbound webhooks must use https")
        if http is None:  # an injected transport (tests) has no network to guard
            validate_url(url)
        body = json.dumps(_payload(payload))
        return f"POST signed webhook to {url} ({len(body)} bytes): {body[:200]}"

    def send_run(url, payload="{}"):
        return send_webhook(url, _payload(payload), os.getenv("HARK_WEBHOOK_SECRET", ""),
                            transport=http, check_url=http is None)

    A = "automation"
    return [
        mk("event_publish", "Publish an event on the in-process event bus.",
           {"topic": S, "payload": S}, event_publish, A, "write"),
        mk("event_history", "Recent bus events (topic filter, '*' suffix allowed).",
           {"topic": S, "limit": I}, event_history, A, "read"),
        mk("webhook_register_inbound", "Register an inbound webhook; returns its signing secret once.",
           {"name": S, "topic": S}, webhook_register_inbound, A, "write"),
        mk("webhook_list_inbound", "List inbound webhooks (no secrets).", {},
           webhook_list_inbound, A, "read"),
        mk("webhook_remove_inbound", "Remove an inbound webhook.", {"name": S},
           webhook_remove_inbound, A, "write"),
        gated(ctx, "webhook_send", "Send an HMAC-signed JSON webhook to an https URL (approval).",
              {"url": S, "payload": S}, A, "external", send_summary, send_run,
              env=["HARK_WEBHOOK_SECRET"]),
    ]
