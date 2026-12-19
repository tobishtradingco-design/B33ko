"""Dashboard backend for the b33ko app / Telegram Mini App."""
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .core import Agent
from .jobs import JobStore
from .projects import ProjectStore
from .scheduler import JobRunner
from .specialties import Specialties

VERSION = "1.1"
MAX_BODY = 64 * 1024
MAX_MESSAGE = 8000
APPROVAL_TIMEOUT = 120
CATALOG_STATUSES = ("In v1.0", "Record only", "Blueprint")
HERE = Path(__file__).resolve().parent.parent


def load_catalog(path=None):
    p = Path(path or os.getenv("HARK_CATALOG_FILE", HERE / "catalog" /
 "catalog.json"))
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for r in raw if isinstance(raw, list) else []:
        if isinstance(r, dict) and r.get("status") in CATALOG_STATUSES and r.get("name") and r.get("category"):
            out.append({k: r.get(k) for k in ("category", "about", "name", "status", "tool")})
    return out


class Backend:
    """Holds shared agent, runner, projects, pending approvals and stores."""

    def __init__(self, agent=None, jobs=None, token=None, projects=None, enable_runner=None):
        self.token = token or os.getenv("HARK_WEB_TOKEN") or secrets.token_urlsafe(24)
        self.pending = {}
        self.plock = threading.Lock()
        self.chat_lock = threading.Lock()
        self.started = time.time()
        self.projects = projects or ProjectStore()
        self.jobs = jobs or JobStore()
        self.agent = agent or Agent(approve=self._approve, jobs=self.jobs, projects=self.projects)
        self.agent.approve = self._approve
        self.agent.ctx.jobs = self.jobs
        self.agent.ctx.projects = self.projects
        self.executes_jobs = (os.getenv("HARK_JOB_RUNNER", "1") == "1") if enable_runner is None else bool(enable_runner)
        self.runner = (
            JobRunner(
                self.jobs,
                lambda: Agent(
                    approve=lambda n, a: False,
                    llm=self.agent.llm,
                    memory=self.agent.memory,
                    workspace=self.agent.ctx.workspace,
                    jobs=self.jobs,
                    projects=self.projects,
                    interactive_approval=False,
                ),
            )
            if self.executes_jobs
            else None
        )
        if self.runner:
            self.runner.start()

    def _approve(self, name, args):
        aid = uuid.uuid4().hex[:12]
        entry = {
            "event": threading.Event(),
            "ok": False,
            "name": name,
            "args": json.dumps(args, ensure_ascii=False)[:1500],
            "created": time.time(),
        }
        with self.plock:
            self.pending[aid] = entry
        entry["event"].wait(APPROVAL_TIMEOUT)
        with self.plock:
            self.pending.pop(aid, None)
        return entry["ok"]

    def list_approvals(self):
        with self.plock:
            return [
                {"id": k, "tool": v["name"], "args": v["args"], "created": v["created"]}
                for k, v in self.pending.items()
            ]

    def answer(self, aid, ok):
        with self.plock:
            e = self.pending.get(aid)
        if not e:
            return False
        e["ok"] = bool(ok)
        e["event"].set()
        return True

    def status(self):
        a = self.agent
        chain = getattr(a.llm, "chain", [getattr(a.llm, "provider", "ollama")])
        active_provider = getattr(a.llm, "last_provider", None) or getattr(a.llm, "provider", "ollama")
        return {
            "version": VERSION,
            "model": getattr(a.llm, "model", "unknown"),
            "provider": active_provider,
            "provider_chain": list(chain),
            "uptime_s": int(time.time() - self.started),
            "tools": len(a.tools.names()),
            "plugin_tools": len(a.tools.plugin_tools),
            "plugin_warnings": len(a.tools.warnings),
            "pending_approvals": len(self.list_approvals()),
            "jobs": self.jobs.counts(),
            "auto_fetch": a.auto_fetch,
            "plain_ascii": a.plain_ascii,
            "executes_jobs": bool(self.executes_jobs),
            "active_project": a.project_name,
            "safety": {
                "default_deny_approvals": True,
                "unattended_denies_irreversible": True,
                "workspace_confined": True,
                "ssrf_guarded": True,
                "localhost_default_bind": True,
            },
            "note": "Background job runner active." if self.executes_jobs else "Queue entries are records. Nothing executes them.",
        }

    def plugins(self):
        a = self.agent
        return {
            "tools": [
                {
                    "name": n,
                    "needs_approval": bool(a.tools.get(n)["needs_approval"]),
                    "description": a.tools.get(n)["description"],
                }
                for n in sorted(a.tools.plugin_tools)
            ],
            "warnings": list(a.tools.warnings),
        }

    def catalog(self):
        a = self.agent
        tools = []
        for n in a.tools.names():
            if n in a.tools.plugin_tools:
                continue
            t = a.tools.get(n)
            tools.append(
                {
                    "name": n,
                    "description": t["description"],
                    "params": sorted(t["parameters"].get("properties", {})),
                    "needs_approval": bool(t["needs_approval"]),
                }
            )
        specs = [{"name": k, "description": v.get("description", "")} for k, v in Specialties().all().items()]
        return {"tools": tools, "specialties": specs, "skills": load_catalog()}

    def chat(self, message, project=None):
        if not self.chat_lock.acquire(blocking=False):
            return None
        try:
            if project:
                self.agent.load_project(project)
            return self.agent.run(message)
        finally:
            self.chat_lock.release()
def make_handler(be: Backend, allowed_origin=""):
    page = HERE.parent / "b33ko-site" / "app.html"
    if not page.exists():
        page = HERE / "app.html"

    class H(BaseHTTPRequestHandler):
        server_version = "HarkOpen"
        sys_version = ""

        def log_message(self, *a):
            pass

        def _headers(self, ctype, length):
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if ctype.startswith("text/html"):
                self.send_header(
                     "Content-Security-Policy",
                     "default-src 'none'; script-src 'self' 'unsafe-inline' https://telegram.org; "
                     "style-src 'unsafe-inline'; connect-src *; img-src data:; base-uri 'none'; "
                     "form-action 'none'; frame-ancestors https://web.telegram.org https://*.telegram.org",
                 )
            else:
                self.send_header("Content-Security-Policy", "default-src 'none'")
                self.send_header("X-Frame-Options", "DENY")
            if allowed_origin and self.headers.get("Origin") == allowed_origin:
                self.send_header("Access-Control-Allow-Origin", allowed_origin)
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
                self.send_header("Vary", "Origin")

        def _send(self, code, obj, ctype="application/json"):
            body = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
            self.send_response(code)
            self._headers(ctype, len(body))
            self.end_headers()
            self.wfile.write(body)

        def _err(self, code, msg):
            self._send(code, {"error": msg})
        def _authed(self):
            got = self.headers.get("Authorization", "")
            return got.startswith("Bearer ") and hmac.compare_digest(got[7:].encode(), be.token.encode())

        def _body(self):
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                self._err(413, "body too large")
                return None
            try:
                d = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                self._err(400, "invalid JSON")
                return None
            if not isinstance(d, dict):
                self._err(400, "JSON object required")
                return None
            return d

        def do_OPTIONS(self):
            self._send(204, b"", "text/plain")

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                try:
                    return self._send(200, page.read_bytes(), "text/html; charset=utf-8")
                except OSError:
                    return self._err(404, "app.html not found")
            if not path.startswith("/api/"):
                return self._err(404, "not found")
            if not self._authed():
                return self._err(401, "missing or wrong token")
            if path == "/api/jobs":
                return self._send(200, {"jobs": be.jobs.list(), "runs": be.jobs.runs(limit=30), "executes_jobs": be.executes_jobs})
            if path == "/api/projects":
                return self._send(
                    200,
                    {
                         "active_project": be.agent.project_name,
                         "projects": be.projects.list_projects(),
                         "messages": be.projects.messages(be.agent.project_name, 50) if be.agent.project_name else [],
                    },
                )
            routes = {
                "/api/status": be.status,
                "/api/plugins": be.plugins,
                "/api/catalog": be.catalog,
                "/api/approvals": lambda: {"approvals": be.list_approvals()},
                "/api/memory": lambda: {"facts": be.agent.memory.all_facts(100)},
            }
            fn = routes.get(path)
            return self._send(200, fn()) if fn else self._err(404, "not found")

        def do_POST(self):
            path = urlparse(self.path).path
            if not path.startswith("/api/"):
                return self._err(404, "not found")
            if not self._authed():
                return self._err(401, "missing or wrong token")
            d = self._body()
            if d is None:
                return
            if path == "/api/settings":
                if "plain_ascii" in d:
                    be.agent.plain_ascii = bool(d["plain_ascii"])
                if "auto_fetch" in d:
                    be.agent.auto_fetch = bool(d["auto_fetch"])
                return self._send(200, {"ok": True, "plain_ascii": be.agent.plain_ascii, "auto_fetch": be.agent.auto_fetch})
            if path == "/api/projects":
                try:
                    name = be.projects.create_or_open(d.get("name"), d.get("summary", ""))
                    be.agent.load_project(name)
                    return self._send(201, {"ok": True, "project": name})
                except ValueError as e:
                    return self._err(400, str(e))
            if path == "/api/chat":
                msg = d.get("message")
                if not isinstance(msg, str) or not msg.strip() or len(msg) > MAX_MESSAGE:
                    return self._err(400, f"message required (max {MAX_MESSAGE} chars)")
                proj = d.get("project")
                try:
                    reply = be.chat(msg.strip(), project=proj)
                except Exception as e:
                    return self._err(502, f"agent error: {type(e).__name__}")
                if reply is None:
                    return self._err(409, "agent is busy with another request")
                return self._send(200, {"reply": reply, "project": be.agent.project_name})
            if path.startswith("/api/approvals/"):
                aid = path.rsplit("/", 1)[1]
                if not isinstance(d.get("approve"), bool):
                    return self._err(400, "approve (true/false) required")
                return self._send(200, {"ok": True}) if be.answer(aid, d["approve"]) else self._err(404, "no such pending approval")
            if path == "/api/memory":
                try:
                    be.agent.memory.remember(str(d.get("content", ""))[:500])
                except ValueError as e:
                    return self._err(400, str(e))
                return self._send(201, {"ok": True})
            if path == "/api/jobs":
                try:
                    initial_status = "queued" if be.executes_jobs else "recorded"
                    jid = be.jobs.add(d.get("task"), d.get("schedule", ""), status=initial_status, run_immediately=True)
                except ValueError as e:
                    return self._err(400, str(e))
                return self._send(201, {"id": jid, "status": initial_status, "executes_jobs": be.executes_jobs})
            if path.startswith("/api/jobs/"):
                try:
                    jid = int(path.rsplit("/", 1)[1])
                    ok = be.jobs.set_status(jid, d.get("status"))
                except ValueError as e:
                    return self._err(400, str(e))
                return self._send(200, {"ok": True}) if ok else self._err(404, "no such job")
            return self._err(404, "not found")

        def do_DELETE(self):
            path = urlparse(self.path).path
            if not self._authed():
                return self._err(401, "missing or wrong token")
            if path.startswith("/api/jobs/"):
                try:
                    ok = be.jobs.delete(int(path.rsplit("/", 1)[1]))
                except ValueError:
                    return self._err(400, "bad id")
                return self._send(200, {"ok": True}) if ok else self._err(404, "no such job")
            return self._err(404, "not found")

    return H


def serve(host=None, port=None):
    host = host or os.getenv("HARK_WEB_HOST", "127.0.0.1")
    port = int(port or os.getenv("HARK_WEB_PORT", "8787"))
    be = Backend()

    srv = ThreadingHTTPServer((host, port), make_handler(be,
 os.getenv("HARK_WEB_ORIGIN", "")))
    print(f"b33ko dashboard backend on http://{host}:{port}/")
    print(f"Token (paste into the app): {be.token}")
    if host not in ("127.0.0.1", "localhost", "::1"):
        print("WARNING: not bound to localhost. Put it behind HTTPS and keep the token secret.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if be.runner:
            be.runner.stop()
