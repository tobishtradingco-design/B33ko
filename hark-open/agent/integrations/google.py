"""Google OAuth (authorization code + PKCE, refresh), Gmail and Calendar (G5/G9).

Env: GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI,
HARK_TOKEN_KEY (encrypts tokens at rest), optional HARK_TOKEN_STORE.
Gmail send and Calendar create need an approval token (default deny).
Gmail list/read/draft and Calendar list have no outside effect."""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
from email.message import EmailMessage

from .approval import GATE, ApprovalError
from .status import NotConfigured, status_of
from .token_vault import TokenVault
from .transport import default_transport

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
CAL = "https://www.googleapis.com/calendar/v3/calendars"
DEFAULT_SCOPES = ["https://www.googleapis.com/auth/gmail.modify",
                  "https://www.googleapis.com/auth/calendar.events"]
EMAIL_RE = re.compile(r"^[^@\s,<>\"]+@[^@\s,<>\"]+\.[^@\s,<>\"]+$")
STATE_TTL = 600
TOKEN_NAME = "google"


class GoogleError(Exception):
    pass


def _b64url(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def pkce_pair():
    verifier = _b64url(secrets.token_bytes(48))  # 64 chars, within 43..128
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge


# Pending OAuth states are shared by every GoogleOAuth in this process, so a state issued
# by the google_oauth_start tool is accepted by the web /oauth/google/callback route.
# (They live in memory: start and callback must run in the same server process.)
_PENDING = {}
_PENDING_LOCK = threading.Lock()


class GoogleOAuth:
    def __init__(self, client_id=None, client_secret=None, redirect_uri=None,
                 transport=None, vault=None, clock=time.time, pending=None):
        self.client_id = client_id or os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
        self.redirect_uri = redirect_uri or os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "")
        self.http = transport or default_transport()
        self.vault = vault or TokenVault()
        self.clock = clock
        self._pending = _PENDING if pending is None else pending
        self._lock = _PENDING_LOCK if pending is None else threading.Lock()

    @staticmethod
    def status():
        return status_of("google")

    def _need(self):
        miss = [n for n, v in (("GOOGLE_OAUTH_CLIENT_ID", self.client_id),
                               ("GOOGLE_OAUTH_CLIENT_SECRET", self.client_secret),
                               ("GOOGLE_OAUTH_REDIRECT_URI", self.redirect_uri)) if not v]
        if miss:
            raise NotConfigured("Google OAuth not configured: set " + ", ".join(miss))

    def start(self, scopes=None):
        """Return the consent URL. State and PKCE verifier are kept server-side."""
        self._need()
        verifier, challenge = pkce_pair()
        state = secrets.token_urlsafe(24)
        with self._lock:
            now = self.clock()
            for k in [k for k, v in self._pending.items() if v["exp"] <= now]:
                del self._pending[k]
            self._pending[state] = {"verifier": verifier, "exp": now + STATE_TTL}
        q = {"client_id": self.client_id, "redirect_uri": self.redirect_uri,
             "response_type": "code", "scope": " ".join(scopes or DEFAULT_SCOPES),
             "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
             "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"}
        return {"url": AUTH_URL + "?" + urllib.parse.urlencode(q), "state": state}

    def _token_call(self, form):
        r = self.http("POST", TOKEN_URL,
                      {"Content-Type": "application/x-www-form-urlencoded"},
                      urllib.parse.urlencode(form).encode(), 30)
        data = r.json() or {}
        if not r.ok or "access_token" not in data:
            raise GoogleError(f"token endpoint HTTP {r.status}: "
                              f"{data.get('error', '')} {data.get('error_description', '')}".strip())
        return data

    def exchange(self, code, state):
        """Handle the redirect: verify state (single use), swap code+verifier for tokens."""
        self._need()
        with self._lock:
            pend = self._pending.pop(state or "", None)
        if not pend or pend["exp"] <= self.clock():
            raise GoogleError("unknown or expired OAuth state (possible CSRF)")
        data = self._token_call({"grant_type": "authorization_code", "code": code,
                                 "redirect_uri": self.redirect_uri,
                                 "client_id": self.client_id,
                                 "client_secret": self.client_secret,
                                 "code_verifier": pend["verifier"]})
        tok = {"access_token": data["access_token"],
               "refresh_token": data.get("refresh_token", ""),
               "expires_at": self.clock() + int(data.get("expires_in", 3600)),
               "scope": data.get("scope", ""), "token_type": data.get("token_type", "Bearer")}
        self.vault.put(TOKEN_NAME, tok)
        return {"connected": True, "scope": tok["scope"],
                "has_refresh_token": bool(tok["refresh_token"])}

    def access_token(self):
        tok = self.vault.get(TOKEN_NAME)
        if not tok:
            raise NotConfigured("Google account not connected: run google_oauth_start")
        if tok["expires_at"] - 60 > self.clock():
            return tok["access_token"]
        if not tok.get("refresh_token"):
            raise GoogleError("access token expired and no refresh token; reconnect")
        self._need()
        data = self._token_call({"grant_type": "refresh_token",
                                 "refresh_token": tok["refresh_token"],
                                 "client_id": self.client_id,
                                 "client_secret": self.client_secret})
        tok["access_token"] = data["access_token"]
        tok["expires_at"] = self.clock() + int(data.get("expires_in", 3600))
        if data.get("refresh_token"):
            tok["refresh_token"] = data["refresh_token"]
        self.vault.put(TOKEN_NAME, tok)
        return tok["access_token"]

    def disconnect(self):
        return self.vault.delete(TOKEN_NAME)


class _Api:
    def __init__(self, oauth, transport=None, gate=None):
        self.oauth = oauth
        self.http = transport or oauth.http
        self.gate = gate or GATE

    def _call(self, method, url, body=None):
        headers = {"Authorization": f"Bearer {self.oauth.access_token()}",
                   "Accept": "application/json"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        r = self.http(method, url, headers, data, 30)
        out = r.json()
        if not r.ok:
            msg = ((out or {}).get("error") or {}).get("message", "") if isinstance(out, dict) else ""
            raise GoogleError(f"Google API HTTP {r.status}: {msg or r.text()[:200]}")
        return out or {}

    def _consume(self, preview_id, action, token):
        prev = self.gate.get(preview_id)
        if not prev or prev["action"] != action:
            raise ApprovalError("DENIED: unknown or expired preview")
        self.gate.verify(token, action, prev["params"])
        return prev["params"]


def _clean_header(v, name):
    v = str(v or "")
    if "\r" in v or "\n" in v:
        raise GoogleError(f"{name} must not contain line breaks")
    return v


def _recipients(to):
    addrs = [a.strip() for a in str(to or "").split(",") if a.strip()]
    if not addrs or len(addrs) > 20 or not all(EMAIL_RE.match(a) for a in addrs):
        raise GoogleError("recipient(s) must be 1..20 plain email addresses")
    return addrs


def build_raw(to, subject, body, sender=None):
    msg = EmailMessage()
    msg["To"] = ", ".join(_recipients(to))
    msg["Subject"] = _clean_header(subject, "subject")[:300]
    if sender:
        msg["From"] = _clean_header(sender, "sender")
    msg.set_content(str(body or "")[:100000])
    return _b64url(msg.as_bytes())


def _decode_part(data):
    return base64.urlsafe_b64decode((data or "") + "=" * (-len(data or "") % 4)).decode(
        "utf-8", "replace")


def _body_text(payload):
    """Prefer text/plain, fall back to text/html stripped of tags."""
    plain, html = [], []

    def walk(p):
        mt = p.get("mimeType", "")
        data = (p.get("body") or {}).get("data")
        if data and mt == "text/plain":
            plain.append(_decode_part(data))
        elif data and mt == "text/html":
            html.append(_decode_part(data))
        for sub in p.get("parts") or []:
            walk(sub)
    walk(payload or {})
    if plain:
        return "\n".join(plain)
    return re.sub(r"<[^>]+>", " ", "\n".join(html))


class GmailClient(_Api):
    def list(self, query="", max_results=10):
        q = urllib.parse.urlencode({"q": query, "maxResults": max(1, min(int(max_results), 50))})
        ids = self._call("GET", f"{GMAIL}/messages?{q}").get("messages") or []
        out = []
        for m in ids:
            meta = self._call("GET", f"{GMAIL}/messages/{urllib.parse.quote(m['id'])}?format=metadata"
                              "&metadataHeaders=From&metadataHeaders=Subject&metadataHeaders=Date")
            h = {x["name"].lower(): x["value"] for x in (meta.get("payload") or {}).get("headers", [])}
            out.append({"id": m["id"], "from": h.get("from", ""), "subject": h.get("subject", ""),
                        "date": h.get("date", ""), "snippet": meta.get("snippet", "")})
        return out

    def read(self, message_id):
        m = self._call("GET", f"{GMAIL}/messages/{urllib.parse.quote(str(message_id))}?format=full")
        h = {x["name"].lower(): x["value"] for x in (m.get("payload") or {}).get("headers", [])}
        return {"id": m.get("id"), "thread_id": m.get("threadId"), "from": h.get("from", ""),
                "to": h.get("to", ""), "subject": h.get("subject", ""), "date": h.get("date", ""),
                "body": _body_text(m.get("payload"))[:20000]}

    def draft(self, to, subject, body):
        """Creates a draft in the user's own mailbox; nothing is sent."""
        d = self._call("POST", f"{GMAIL}/drafts", {"message": {"raw": build_raw(to, subject, body)}})
        return {"draft_id": d.get("id"), "message_id": (d.get("message") or {}).get("id")}

    def prepare_send(self, to, subject, body):
        p = {"to": ", ".join(_recipients(to)), "subject": _clean_header(subject, "subject"),
             "body": str(body or "")}
        summary = f"Send email to {p['to']} | subject: {p['subject'][:120]}"
        return self.gate.prepare("gmail.send", p, summary)

    def send(self, preview_id, approval_token):
        p = self._consume(preview_id, "gmail.send", approval_token)
        r = self._call("POST", f"{GMAIL}/messages/send",
                       {"raw": build_raw(p["to"], p["subject"], p["body"])})
        return {"sent": True, "id": r.get("id"), "to": p["to"]}


def _event_time(v):
    v = str(v or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        return {"date": v}
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?(Z|[+-]\d{2}:\d{2})$", v):
        return {"dateTime": v}
    raise GoogleError("times must be YYYY-MM-DD or RFC3339 with offset, e.g. 2026-12-21T09:00:00+03:00")


class CalendarClient(_Api):
    def list(self, time_min=None, time_max=None, max_results=20, calendar_id="primary"):
        now = time.time()
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        q = {"singleEvents": "true", "orderBy": "startTime",
             "maxResults": max(1, min(int(max_results), 100)),
             "timeMin": time_min or time.strftime(fmt, time.gmtime(now)),
             "timeMax": time_max or time.strftime(fmt, time.gmtime(now + 7 * 86400))}
        data = self._call("GET", f"{CAL}/{urllib.parse.quote(calendar_id)}/events?"
                          + urllib.parse.urlencode(q))
        return [{"id": e.get("id"), "summary": e.get("summary", ""),
                 "start": (e.get("start") or {}).get("dateTime") or (e.get("start") or {}).get("date"),
                 "end": (e.get("end") or {}).get("dateTime") or (e.get("end") or {}).get("date"),
                 "attendees": [a.get("email") for a in e.get("attendees") or []]}
                for e in data.get("items") or []]

    def prepare_create(self, summary, start, end, attendees="", description="",
                       calendar_id="primary"):
        _event_time(start)
        _event_time(end)
        att = _recipients(attendees) if str(attendees or "").strip() else []
        p = {"summary": _clean_header(summary, "summary")[:300], "start": start, "end": end,
             "attendees": att, "description": str(description or "")[:5000],
             "calendar_id": calendar_id}
        who = f" with {', '.join(att)} (invites will be emailed)" if att else ""
        return self.gate.prepare("calendar.create", p,
                                 f"Create event '{p['summary']}' {start} -> {end}{who}")

    def create(self, preview_id, approval_token):
        p = self._consume(preview_id, "calendar.create", approval_token)
        body = {"summary": p["summary"], "description": p["description"],
                "start": _event_time(p["start"]), "end": _event_time(p["end"])}
        if p["attendees"]:
            body["attendees"] = [{"email": a} for a in p["attendees"]]
        send = "all" if p["attendees"] else "none"
        e = self._call("POST", f"{CAL}/{urllib.parse.quote(p['calendar_id'])}/events?sendUpdates={send}",
                       body)
        return {"created": True, "id": e.get("id"), "link": e.get("htmlLink", "")}
