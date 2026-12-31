"""Stdlib dashboard API: 127.0.0.1:8787 default, token on every /api route.

Routes that cannot carry the dashboard bearer token verify their own signature instead
(default deny: a missing secret answers 503, a bad signature 401/403):
  POST /webhooks/stripe        Stripe-Signature (STRIPE_WEBHOOK_SECRET)
  POST /webhooks/slack         Slack v0 signature (SLACK_SIGNING_SECRET) + SLACK_ALLOWED_USERS
  GET  /oauth/google/callback  single-use OAuth state issued by google_oauth_start
  POST /api/webapp-data        Telegram Mini App initData HMAC + TELEGRAM_ALLOWED_IDS
  POST /api/telegram/update    Cloudflare gateway HMAC (HARK_GATEWAY_HMAC_SECRET)
"""
import importlib.util
import json
import os
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def load_catalog(path):
    try:
        rows = json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        if r.get("status") not in ("In v1.0", "Record only", "Blueprint"):
            continue
        if not r.get("name") or not r.get("category"):
            continue
        out.append(r)
    return out


class Backend:
    def __init__(self, memory=None, plugins=None, catalog_path="./catalog/catalog.json",
                 projects=None, scheduler=None):
        from .memory import Memory
        from .plugins import PluginRegistry
        from .project_bridge import ProjectBridge
        self.memory = memory or Memory()
        self.projects = projects or ProjectBridge(self.memory)
        self.plugins = plugins or PluginRegistry()
        self.catalog_path = catalog_path
        self.pending_approvals = {}  # id -> {tool, args, by}
        self._next_approval = 1
        self.token = os.getenv("HARK_API_TOKEN", "")
        self.origin = os.getenv("HARK_CORS_ORIGIN", "")
        self.scheduler = scheduler  # optional StandingScheduler for /api/scheduler
        # Integration handlers, created lazily from env (tests inject fakes).
        self.slack_events = None
        self.google_oauth = None
        self.webapp = None
        self.telegram_gateway = None
        self.webhook_events = []  # recent verified Stripe events: {id, type}
        self._seen_updates = {}
        self._lock = threading.Lock()
        self.intelligence = None  # IntelligenceCore, created lazily when enabled

    def get_intelligence(self):
        """Opt-in Intelligence Core (B33KO_INTELLIGENCE=1). None when disabled."""
        from .intelligence import enabled
        if not enabled():
            return None
        if self.intelligence is None:
            from .intelligence.core import IntelligenceCore
            self.intelligence = IntelligenceCore()
        return self.intelligence

    # -- integration plumbing --
    def enqueue_task(self, task, meta=None, idempotency_key=""):
        from .jobs import JobStore
        return JobStore(self.memory).add("task", {"task": task, **(meta or {})},
                                         idempotency_key=idempotency_key)

    def get_slack_events(self):
        if self.slack_events is None:
            from .integrations.slack import SlackEvents
            self.slack_events = SlackEvents(
                lambda text, meta: self.enqueue_task(
                    text, meta, idempotency_key="slack-" + str(meta.get("event_id") or "")
                    if meta.get("event_id") else ""))
        return self.slack_events

    def get_google_oauth(self):
        if self.google_oauth is None:
            from .integrations.google import GoogleOAuth
            self.google_oauth = GoogleOAuth()
        return self.google_oauth

    def get_webapp(self):
        if self.webapp is None:
            from .integrations.telegram_webapp import WebAppDataHandler
            from .jobs import JobStore
            self.webapp = WebAppDataHandler(JobStore(self.memory).add)
        return self.webapp

    def get_telegram_gateway(self):
        """TelegramGateway for gateway-forwarded updates; None when not configured."""
        if self.telegram_gateway is None:
            if not os.getenv("TELEGRAM_BOT_TOKEN") or not os.getenv("TELEGRAM_ALLOWED_IDS"):
                return None
            from .telegram_bot import TelegramGateway
            try:
                self.telegram_gateway = TelegramGateway()
            except SystemExit:
                return None
        return self.telegram_gateway

    def seen_update(self, update_id):
        """True when this Telegram update_id was already accepted (gateway retries)."""
        import time as _t
        now = _t.time()
        with self._lock:
            self._seen_updates = {k: v for k, v in self._seen_updates.items() if v > now - 3600}
            if update_id in self._seen_updates:
                return True
            self._seen_updates[update_id] = now
        return False

    def record_stripe_event(self, event):
        with self._lock:
            eid = str(event.get("id", ""))
            if eid and any(e["id"] == eid for e in self.webhook_events):
                return False
            self.webhook_events.append({"id": eid, "type": str(event.get("type", ""))})
            del self.webhook_events[:-200]
        return True

    # -- approval helpers used by tests and UI --
    def request_approval(self, tool, args, by="api"):
        aid = self._next_approval
        self._next_approval += 1
        self.pending_approvals[aid] = {"tool": tool, "args": args, "by": by}
        return aid

    def decide(self, aid, ok, by="api"):
        if aid not in self.pending_approvals:
            return None
        rec = self.pending_approvals.pop(aid)
        self.memory.audit_approval(rec["tool"], rec["args"],
                                   "approved" if ok else "denied", by)
        return ok


_GATEWAY_HMAC = None


def gateway_hmac():
    """Load hark-open/deploy/gateway_hmac.py (stdlib, not a package) once."""
    global _GATEWAY_HMAC
    if _GATEWAY_HMAC is None:
        path = Path(__file__).resolve().parent.parent / "deploy" / "gateway_hmac.py"
        spec = importlib.util.spec_from_file_location("hark_gateway_hmac", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _GATEWAY_HMAC = mod
    return _GATEWAY_HMAC


# /api routes that authenticate with their own signature instead of the bearer token
SIGNED_API = ("/api/webapp-data", "/api/telegram/update")
MAX_WEBHOOK_BODY = 1_000_000


def make_handler(backend):
    catalog_cache = {}

    class H(BaseHTTPRequestHandler):
        server_version = "hark-open/1.0"

        def log_message(self, *a):
            pass

        def _cors(self):
            origin = self.headers.get("Origin", "")
            if backend.origin and origin == backend.origin:
                self.send_header("Access-Control-Allow-Origin", origin)

        def _send(self, code, obj, ctype="application/json"):
            body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            self._cors()
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _auth(self):
            if not backend.token:
                return False
            auth = self.headers.get("Authorization", "")
            return auth == "Bearer " + backend.token

        def _read_json(self):
            try:
                ln = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return {}
            if ln <= 0 or ln > 1_000_000:
                return {}
            try:
                return json.loads(self.rfile.read(ln).decode())
            except Exception:
                return {}

        def _read_raw(self):
            """Raw body bytes for signature checks. None when too large or malformed."""
            try:
                ln = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None
            if ln < 0 or ln > MAX_WEBHOOK_BODY:
                return None
            return self.rfile.read(ln) if ln else b""

        def _hdrs(self):
            return {k: v for k, v in self.headers.items()}

        def _html(self, code, text):
            import html as _h
            body = ("<!doctype html><meta charset=\"utf-8\"><title>Hark</title><p>"
                    + _h.escape(text) + "</p>").encode()
            return self._send(code, body, "text/html; charset=utf-8")

        def _signed_post(self, path):
            raw = self._read_raw()
            if raw is None:
                return self._send(413, {"error": "body too large or bad Content-Length"})
            if path == "/webhooks/stripe":
                from .integrations.stripe_pay import StripeError, verify_webhook
                from .integrations.status import NotConfigured
                try:
                    event = verify_webhook(raw, self.headers.get("Stripe-Signature", ""))
                except NotConfigured as e:
                    return self._send(503, {"error": str(e)})
                except StripeError as e:
                    return self._send(400, {"error": str(e)})
                fresh = backend.record_stripe_event(event)
                return self._send(200, {"received": True, "type": event.get("type"),
                                        "duplicate": not fresh})
            if path == "/webhooks/slack":
                code, out = backend.get_slack_events().handle(raw, self._hdrs())
                return self._send(code, out)
            if path == "/api/webapp-data":
                code, out = backend.get_webapp().handle_http(raw)
                return self._send(code, out)
            if path == "/api/telegram/update":
                return self._telegram_update(raw)
            return self._send(404, {"error": "not found"})

        def _telegram_update(self, raw):
            secret = os.getenv("HARK_GATEWAY_HMAC_SECRET", "")
            if not secret:
                return self._send(503, {"error": "HARK_GATEWAY_HMAC_SECRET not configured"})
            if not gateway_hmac().verify_request(secret, self.headers, "POST", self.path, raw):
                return self._send(401, {"error": "bad or stale gateway signature"})
            try:
                update = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return self._send(400, {"error": "bad json"})
            if not isinstance(update, dict):
                return self._send(400, {"error": "update must be an object"})
            uid = update.get("update_id")
            if isinstance(uid, int) and backend.seen_update(uid):
                return self._send(200, {"ok": True, "duplicate": True})
            gw = backend.get_telegram_gateway()
            if gw is None:
                return self._send(503, {"error": "TELEGRAM_BOT_TOKEN / TELEGRAM_ALLOWED_IDS "
                                                 "not configured"})
            if "callback_query" in update:
                fn, arg = gw.handle_callback, update["callback_query"]
            elif "message" in update:
                fn, arg = gw.handle_message, update["message"]
            else:
                return self._send(200, {"ok": True, "handled": False})

            def run():
                try:  # the allow-list is enforced inside the gateway handlers
                    fn(arg)
                except Exception:
                    pass
            threading.Thread(target=run, daemon=True).start()
            return self._send(200, {"ok": True, "accepted": True})

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self._cors()
            self.end_headers()

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/":
                return self._send(200, b"<h1>b33ko x Hark Open backend. Use the dashboard app.</h1>",
                                  "text/html")
            if parsed.path == "/oauth/google/callback":
                return self._google_callback(parsed)
            if not parsed.path.startswith("/api/"):
                return self._send(404, {"error": "not found"})
            if not self._auth():
                return self._send(401, {"error": "missing or bad token"})
            if parsed.path == "/api/v1/intelligence/status":
                core = backend.get_intelligence()
                if core is None:
                    return self._send(404, {"error": "intelligence core disabled",
                                            "enable": "set B33KO_INTELLIGENCE=1"})
                return self._send(200, core.status())
            if parsed.path == "/api/status":
                from .llm_chain import resolve_chain
                _prov = os.getenv("LLM_PROVIDER", "ollama")
                chain = resolve_chain() or [
                    (_prov, "mock-1" if _prov == "mock" else os.getenv("LLM_MODEL", "llama3.1"))]
                return self._send(200, {
                    "ok": True, "provider_chain": [f"{p}:{m}" for p, m in chain],
                    "ascii": os.getenv("HARK_PLAIN_ASCII") == "1",
                    "pending_approvals": len(backend.pending_approvals),
                    "safety": {"approval_default": "deny", "workspace_confined": True,
                               "ssrf_guard": True},
                    "limits": {"tool_result_chars": 8000, "history": 40}})
            if parsed.path == "/api/plugins":
                return self._send(200, {"tools": sorted(backend.plugins.tools),
                                        "warnings": [] if backend.plugins.servers else
                                        ["no plugin endpoints configured"]})
            if parsed.path == "/api/catalog":
                if "rows" not in catalog_cache:
                    catalog_cache["rows"] = load_catalog(backend.catalog_path)
                return self._send(200, {"items": catalog_cache["rows"]})
            if parsed.path == "/api/projects":
                return self._send(200, {"projects": backend.projects.list()})
            if parsed.path == "/api/scheduler":
                if backend.scheduler is None:
                    return self._send(200, {"enabled": False, "jobs": [], "runs": []})
                return self._send(200, {"enabled": True,
                                        "jobs": backend.scheduler.jobs(),
                                        "runs": backend.scheduler.runs(limit=50)})
            if parsed.path == "/api/approvals":
                return self._send(200, {"pending": [
                    {"id": k, **v} for k, v in backend.pending_approvals.items()]})
            if parsed.path == "/api/jobs":
                from .jobs import JobStore
                return self._send(200, {"jobs": JobStore(backend.memory).pending()})
            if parsed.path == "/api/memory":
                qs = urllib.parse.parse_qs(parsed.query)
                q = (qs.get("q", [""])[0] or "")[:200]
                facts = backend.memory.recall(q, 50) if q else backend.memory.all_facts(50)
                return self._send(200, {"facts": facts})
            return self._send(404, {"error": "not found"})

        def _google_callback(self, parsed):
            from .integrations.google import GoogleError
            from .integrations.status import NotConfigured
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("error"):
                return self._html(400, "Google sign-in was not completed: "
                                  + qs["error"][0][:100])
            code = (qs.get("code") or [""])[0]
            state = (qs.get("state") or [""])[0]
            if not code or not state:
                return self._html(400, "Missing code or state.")
            try:
                backend.get_google_oauth().exchange(code[:2000], state[:200])
            except NotConfigured as e:
                return self._html(503, f"Not configured: {e}")
            except GoogleError as e:
                return self._html(400, f"Google sign-in failed: {e}")
            except Exception as e:
                return self._html(502, f"Google sign-in failed: {type(e).__name__}")
            return self._html(200, "Google account connected. You can close this tab.")

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/webhooks/stripe", "/webhooks/slack") + SIGNED_API:
                return self._signed_post(parsed.path)
            if not parsed.path.startswith("/api/"):
                return self._send(404, {"error": "not found"})
            if not self._auth():
                return self._send(401, {"error": "missing or bad token"})
            body = self._read_json()
            if parsed.path == "/api/chat":
                from .core import Agent
                msg = str(body.get("message", ""))[:20000]
                if not msg:
                    return self._send(400, {"error": "message required"})
                proj = backend.projects.open(str(body.get("project", "default"))[:60],
                                             scope="web")
                agent = Agent(memory=backend.memory, plugins=backend.plugins)
                agent.history = backend.projects.history(proj, 20)  # resume the thread
                backend.projects.add(proj, "user", msg)
                reply = agent.run(msg)
                backend.projects.add(proj, "assistant", reply)
                return self._send(200, {"reply": reply, "project": proj,
                                        "provider": getattr(agent.llm, "last_provider", None)})
            if parsed.path == "/api/approve":
                try:
                    aid = int(body.get("id"))
                except (TypeError, ValueError):
                    return self._send(400, {"error": "id required"})
                res = backend.decide(aid, bool(body.get("ok")), "api")
                if res is None:
                    return self._send(404, {"error": "unknown approval"})
                return self._send(200, {"ok": res})
            if parsed.path == "/api/settings":
                if "plain_ascii" in body:
                    os.environ["HARK_PLAIN_ASCII"] = "1" if body["plain_ascii"] else ""
                return self._send(200, {"ascii": os.getenv("HARK_PLAIN_ASCII") == "1"})
            if parsed.path == "/api/memory":
                fact = str(body.get("fact", "")).strip()[:2000]
                if not fact:
                    return self._send(400, {"error": "fact required"})
                backend.memory.remember(fact)
                return self._send(200, {"ok": True})
            if parsed.path == "/api/jobs":
                task = str(body.get("task", "")).strip()[:5000]
                if not task:
                    return self._send(400, {"error": "task required"})
                from .jobs import JobStore
                try:
                    prio = int(body.get("priority", 10))
                except (TypeError, ValueError):
                    return self._send(400, {"error": "priority must be an integer"})
                jid = JobStore(backend.memory).add(
                    "task", {"task": task}, priority=max(1, min(prio, 100)),
                    idempotency_key=str(body.get("idempotency_key", ""))[:120])
                return self._send(200, {"ok": True, "job_id": jid, "ack": "queued"})
            if parsed.path == "/api/cron":
                import time as _time
                name = str(body.get("name", "")).strip()[:120]
                task = str(body.get("task", "")).strip()[:5000]
                try:
                    mins = int(body.get("every_minutes", 0))
                except (TypeError, ValueError):
                    return self._send(400, {"error": "every_minutes must be an integer"})
                if not name or not task or mins < 1:
                    return self._send(400, {"error": "name, task and every_minutes>=1 required"})
                from .jobs import JobStore
                jid = JobStore(backend.memory).add(
                    "cron", {"name": name, "every_minutes": mins, "task": task})
                return self._send(200, {"ok": True, "job_id": jid})
            if parsed.path == "/api/auth/google":
                if os.getenv("HARK_ENABLE_GOOGLE_SIGNIN") != "1":
                    return self._send(403, {"error": "google sign-in disabled (flag-gated, unverified)"})
                cid = os.getenv("GOOGLE_SIGNIN_CLIENT_ID", "")
                if not cid:
                    return self._send(503, {"error": "GOOGLE_SIGNIN_CLIENT_ID not configured"})
                id_token = str(body.get("id_token", ""))
                if not id_token or id_token.count(".") != 2:
                    return self._send(400, {"error": "id_token required"})
                try:
                    with urllib.request.urlopen(
                            "https://oauth2.googleapis.com/tokeninfo?id_token=" +
                            urllib.parse.quote(id_token), timeout=10) as r:
                        info = json.loads(r.read().decode())
                except Exception:
                    return self._send(401, {"error": "token verification failed"})
                if info.get("aud") != cid:
                    return self._send(401, {"error": "audience mismatch"})
                if info.get("email_verified") not in ("true", True):
                    return self._send(401, {"error": "email not verified"})
                return self._send(200, {"ok": True, "email": info.get("email"),
                                        "sub": info.get("sub")})
            return self._send(404, {"error": "not found"})

    return H


def serve(host=None, port=None, backend=None):
    host = host or os.getenv("HARK_HOST", "127.0.0.1")
    port = int(port or os.getenv("HARK_PORT", "8787"))
    srv = ThreadingHTTPServer((host, port), make_handler(backend or Backend()))
    print(f"Hark backend on http://{host}:{port} (token auth on /api/*)")
    srv.serve_forever()
