"""Slack (G8): bot-token posting (approval-gated) and signed Events API intake.

Env: SLACK_BOT_TOKEN (post), SLACK_SIGNING_SECRET (verify events),
SLACK_ALLOWED_USERS (comma list of Slack user ids allowed to drive the agent;
empty = refuse all inbound, same rule as TELEGRAM_ALLOWED_IDS)."""
import hashlib
import hmac
import json
import os
import re
import time

from .approval import GATE, ApprovalError
from .status import NotConfigured, status_of
from .transport import default_transport

API = "https://slack.com/api"
CHANNEL_RE = re.compile(r"^[A-Za-z0-9#_.-]{1,80}$")


class SlackError(Exception):
    pass


def verify_signature(body, timestamp, signature, secret=None, tolerance=300, now=None):
    """Slack v0 signing: v0=HMAC_SHA256(secret, 'v0:{ts}:{body}'). Raises on failure."""
    secret = secret or os.getenv("SLACK_SIGNING_SECRET", "")
    if not secret:
        raise NotConfigured("SLACK_SIGNING_SECRET not configured")
    if isinstance(body, str):
        body = body.encode()
    if not str(timestamp or "").isdigit():
        raise SlackError("missing X-Slack-Request-Timestamp")
    now = time.time() if now is None else now
    if abs(now - int(timestamp)) > tolerance:
        raise SlackError("Slack request timestamp outside tolerance (replay?)")
    base = b"v0:" + str(timestamp).encode() + b":" + body
    expected = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, str(signature or "")):
        raise SlackError("Slack signature mismatch")
    return True


def allowed_users(raw=None):
    raw = os.getenv("SLACK_ALLOWED_USERS", "") if raw is None else raw
    return {x.strip() for x in str(raw).split(",") if x.strip()}


class SlackClient:
    def __init__(self, token=None, transport=None, gate=None):
        self.token = token or os.getenv("SLACK_BOT_TOKEN", "")
        self.http = transport or default_transport()
        self.gate = gate or GATE

    @staticmethod
    def status():
        return status_of("slack")

    def prepare_post(self, channel, text, thread_ts=None):
        channel = str(channel or "").strip()
        if not CHANNEL_RE.match(channel):
            raise SlackError("channel must be a Slack channel id or #name")
        text = str(text or "")
        if not text.strip():
            raise SlackError("text is empty")
        p = {"channel": channel, "text": text[:4000], "thread_ts": thread_ts or None}
        return self.gate.prepare("slack.post", p,
                                 f"Post to Slack {channel}: {text[:160]!r}")

    def post(self, preview_id, approval_token):
        if not self.token:
            raise NotConfigured("Slack not configured: set SLACK_BOT_TOKEN")
        prev = self.gate.get(preview_id)
        if not prev or prev["action"] != "slack.post":
            raise ApprovalError("DENIED: unknown or expired preview")
        self.gate.verify(approval_token, "slack.post", prev["params"])
        p = prev["params"]
        body = {"channel": p["channel"], "text": p["text"]}
        if p.get("thread_ts"):
            body["thread_ts"] = p["thread_ts"]
        r = self.http("POST", f"{API}/chat.postMessage",
                      {"Authorization": f"Bearer {self.token}",
                       "Content-Type": "application/json; charset=utf-8"},
                      json.dumps(body).encode(), 20)
        data = r.json() or {}
        if not r.ok or not data.get("ok"):
            raise SlackError(f"Slack error: {data.get('error', 'HTTP %s' % r.status)}")
        return {"posted": True, "channel": data.get("channel"), "ts": data.get("ts")}


class SlackEvents:
    """Verify, allow-list and route inbound Events API callbacks to a queue callback.
    enqueue(task_text, meta) -> job id. Returns (http_status, response_dict)."""

    def __init__(self, enqueue, secret=None, allowed=None, clock=time.time):
        self.enqueue = enqueue
        self.secret = secret
        self.allowed = allowed_users(allowed)
        self.clock = clock
        self._seen = {}

    def handle(self, body: bytes, headers: dict):
        h = {k.lower(): v for k, v in (headers or {}).items()}
        try:
            verify_signature(body, h.get("x-slack-request-timestamp"),
                             h.get("x-slack-signature"), self.secret, now=self.clock())
        except (SlackError, NotConfigured) as e:
            return 401, {"error": str(e)}
        try:
            data = json.loads(body.decode("utf-8"))
        except ValueError:
            return 400, {"error": "bad json"}
        if data.get("type") == "url_verification":
            return 200, {"challenge": data.get("challenge", "")}
        if data.get("type") != "event_callback":
            return 200, {"ignored": True}
        eid = data.get("event_id", "")
        now = self.clock()
        self._seen = {k: v for k, v in self._seen.items() if v > now - 3600}
        if eid and eid in self._seen:  # Slack retries; process once
            return 200, {"duplicate": True}
        ev = data.get("event") or {}
        if ev.get("bot_id") or ev.get("subtype"):
            return 200, {"ignored": True}
        if ev.get("type") not in ("message", "app_mention"):
            return 200, {"ignored": True}
        if not self.allowed:
            return 200, {"ignored": True, "reason": "SLACK_ALLOWED_USERS empty: refusing inbound"}
        if ev.get("user") not in self.allowed:
            return 200, {"ignored": True, "reason": "user not allow-listed"}
        text = re.sub(r"<@[A-Z0-9]+>", "", str(ev.get("text", ""))).strip()[:8000]
        if not text:
            return 200, {"ignored": True}
        if eid:
            self._seen[eid] = now
        jid = self.enqueue(text, {"source": "slack", "channel": ev.get("channel"),
                                  "user": ev.get("user"), "ts": ev.get("ts"),
                                  "event_id": eid})
        return 200, {"queued": jid}
