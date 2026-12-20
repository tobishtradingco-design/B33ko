"""Backend for the skill sheet's "Send to Telegram" (G28).

Accepts either
  (a) an HTTP POST body {"initData": "<Telegram.WebApp.initData>", "data": "<json>"}, or
  (b) a bot update message carrying web_app_data (from WebApp.sendData), whose JSON
      payload includes "initData" (the sheet must send it; see report hook).
Steps: validate initData HMAC with TELEGRAM_BOT_TOKEN (Telegram's WebAppData scheme),
check auth_date freshness, check the user id is on the owner allow-list
(TELEGRAM_ALLOWED_IDS), then enqueue a job on the JobStore. Default refuse."""
import hashlib
import hmac
import json
import os
import re
import time
import urllib.parse

from .status import NotConfigured, status_of

MAX_AGE = 24 * 3600
SKILL_RE = re.compile(r"^[\w .:/()+&'-]{1,120}$")


class WebAppError(Exception):
    pass


def validate_init_data(init_data, bot_token=None, max_age=MAX_AGE, now=None):
    """Return the parsed fields (user decoded) or raise WebAppError."""
    bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not bot_token:
        raise NotConfigured("TELEGRAM_BOT_TOKEN not configured")
    if not init_data or len(init_data) > 8192:
        raise WebAppError("initData missing or too long")
    pairs = urllib.parse.parse_qsl(init_data, keep_blank_values=True, strict_parsing=False)
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise WebAppError("duplicate initData keys")
    got = fields.pop("hash", "")
    if not got:
        raise WebAppError("initData has no hash")
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, got):
        raise WebAppError("initData HMAC mismatch")
    auth = fields.get("auth_date", "")
    if not auth.isdigit():
        raise WebAppError("initData has no auth_date")
    now = time.time() if now is None else now
    if now - int(auth) > max_age or int(auth) - now > 300:
        raise WebAppError("initData is stale")
    out = dict(fields)
    if "user" in out:
        try:
            out["user"] = json.loads(out["user"])
        except ValueError:
            raise WebAppError("initData user is not JSON")
    return out


def sign_init_data(fields, bot_token):
    """Build a valid initData string (used by tests and local tooling)."""
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    h = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode({**fields, "hash": h})


def owner_ids(raw=None):
    raw = os.getenv("TELEGRAM_ALLOWED_IDS", "") if raw is None else raw
    out = set()
    for x in str(raw).replace(" ", "").split(","):
        if x.lstrip("-").isdigit():
            out.add(int(x))
    return out


class WebAppDataHandler:
    """enqueue(kind, payload, idempotency_key) -> job id. Pass JobStore(memory).add."""

    def __init__(self, enqueue, bot_token=None, allowed=None, clock=time.time):
        self.enqueue = enqueue
        self.bot_token = bot_token
        self.allowed = owner_ids(allowed)
        self.clock = clock

    @staticmethod
    def status():
        return status_of("telegram_webapp")

    def _route(self, init_data, data_raw, sender_id=None):
        if not self.allowed:
            return {"ok": False, "error": "TELEGRAM_ALLOWED_IDS empty: refusing (default deny)"}
        try:
            fields = validate_init_data(init_data, self.bot_token, now=self.clock())
        except (WebAppError, NotConfigured) as e:
            return {"ok": False, "error": str(e)}
        uid = (fields.get("user") or {}).get("id")
        if not isinstance(uid, int) or uid not in self.allowed:
            return {"ok": False, "error": "user not on owner allow-list"}
        if sender_id is not None and sender_id != uid:
            return {"ok": False, "error": "initData user does not match message sender"}
        try:
            data = json.loads(data_raw) if isinstance(data_raw, str) else dict(data_raw or {})
        except (ValueError, TypeError):
            return {"ok": False, "error": "data is not JSON"}
        skill = str(data.get("skill", "")).strip()
        if not SKILL_RE.match(skill):
            return {"ok": False, "error": "skill name missing or invalid"}
        prompt = str(data.get("prompt", ""))[:4000]
        task = f"Run skill '{skill}'." + (f" Details: {prompt}" if prompt else "")
        idem = "tgwa-" + hashlib.sha256(
            f"{uid}|{fields.get('auth_date')}|{fields.get('query_id', '')}|{skill}|{prompt}"
            .encode()).hexdigest()[:32]
        jid = self.enqueue("task", {"task": task, "source": "telegram_webapp",
                                    "skill": skill, "user_id": uid}, idempotency_key=idem)
        return {"ok": True, "queued": jid, "skill": skill}

    def handle_http(self, body):
        """(a) JSON body from the Mini App. Returns (status, dict)."""
        try:
            req = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        except (ValueError, UnicodeDecodeError):
            return 400, {"ok": False, "error": "bad json"}
        res = self._route(req.get("initData", ""), req.get("data", "{}"))
        return (200 if res["ok"] else 403), res

    def handle_update(self, msg):
        """(b) A Telegram message dict with web_app_data. Returns dict or None if n/a."""
        wad = (msg or {}).get("web_app_data")
        if not wad:
            return None
        try:
            data = json.loads(wad.get("data", ""))
        except ValueError:
            return {"ok": False, "error": "web_app_data is not JSON"}
        init = data.pop("initData", "") if isinstance(data, dict) else ""
        sender = (msg.get("from") or {}).get("id")
        return self._route(init, data, sender_id=sender)
