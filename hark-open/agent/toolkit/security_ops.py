"""Security family: per-tool policy engine (allow/deny by role, rate limits), secret
scanner (reports kind/location/fingerprint, never the value), and an append-only
audit log in the app's SQLite."""
import fnmatch
import hashlib
import json
import os
import re
import threading
import time
from collections import deque

from ..security import redact
from .common import I, S, Db, mk

RISK_ORDER = {"read": 0, "write": 1, "external": 2, "money": 3}

# Least-privilege defaults (knowledge base: "recommended agent-to-tool permissions").
DEFAULT_ROLES = {
    "admin": {"families": ["*"], "max_risk": "money"},
    "assistant": {"families": ["messaging", "business", "memory", "web", "files", "ai",
                               "media", "utility", "automation", "agents"],
                  "max_risk": "money"},
    "research": {"families": ["web", "files", "memory", "ai", "utility"], "max_risk": "read"},
    "developer": {"families": ["developer", "files", "database", "web", "ai", "utility"],
                  "max_risk": "write", "deny": ["db_restore"]},
    "qa": {"families": ["developer", "files", "web", "database", "deployment", "utility"],
           "max_risk": "write", "deny": ["db_restore"]},
    "security": {"families": ["security", "files", "database", "deployment", "automation",
                              "utility"], "max_risk": "write"},
    "operations": {"families": ["automation", "deployment", "database", "security", "agents",
                                "utility"], "max_risk": "external"},
}
DEFAULT_RATE = {"read": 120, "write": 60, "external": 10, "money": 3}  # calls per window
WINDOW = 60.0


class PolicyEngine:
    def __init__(self, roles=None, rate_limits=None, window=WINDOW, clock=time.monotonic):
        cfg = {}
        path = os.getenv("HARK_TOOL_POLICY", "")
        if roles is None and path and os.path.isfile(path):
            with open(path) as f:
                cfg = json.load(f)
        self.roles = roles or cfg.get("roles") or DEFAULT_ROLES
        self.rate = {**DEFAULT_RATE, **(rate_limits or cfg.get("rate_limits") or {})}
        self.window, self.clock = float(window), clock
        self._calls = {}
        self._lock = threading.Lock()

    def evaluate(self, role, meta):
        """meta: a registry metadata record (name, family, risk). No side effects."""
        r = self.roles.get(role)
        if r is None:
            return {"allowed": False, "reason": f"unknown role {role!r}"}
        name, fam, risk = meta["name"], meta.get("family", ""), meta.get("risk", "external")
        if any(fnmatch.fnmatch(name, p) for p in r.get("deny", [])):
            return {"allowed": False, "reason": f"{name} denied for role {role}"}
        explicit = any(fnmatch.fnmatch(name, p) for p in r.get("allow", []))
        fams = r.get("families", [])
        if not explicit and "*" not in fams and fam not in fams:
            return {"allowed": False, "reason": f"family {fam} not granted to role {role}"}
        if RISK_ORDER.get(risk, 3) > RISK_ORDER.get(r.get("max_risk", "read"), 0):
            return {"allowed": False, "reason": f"risk {risk} above role {role} limit "
                                                f"{r.get('max_risk', 'read')}"}
        return {"allowed": True, "reason": "ok"}

    def check(self, role, meta, consume=True):
        d = self.evaluate(role, meta)
        if not d["allowed"]:
            return d
        limit = int(self.rate.get(meta["name"], self.rate.get(meta.get("risk"), 60)))
        key = (role, meta["name"])
        now = self.clock()
        with self._lock:
            q = self._calls.setdefault(key, deque())
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= limit:
                return {"allowed": False,
                        "reason": f"rate limit: {limit} calls per {int(self.window)}s"}
            if consume:
                q.append(now)
        return d


# ------------------------------------------------------------------ secret scanner
PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("stripe_key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("telegram_bot_token", re.compile(r"\b[0-9]{6,12}:AA[A-Za-z0-9_-]{30,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("generic_assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d)\b\s*[:=]\s*['\"]?([A-Za-z0-9_\-/+=.]{12,})")),
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def scan_text(text):
    """Yield findings: kind, line, fingerprint (sha256 prefix), length. Never the value."""
    out = []
    for i, line in enumerate(str(text).splitlines(), 1):
        for kind, rx in PATTERNS:
            for m in rx.finditer(line):
                val = m.group(1) if m.groups() else m.group(0)
                if kind == "generic_assignment" and re.fullmatch(r"[a-z_]+(\.[a-z_]+)*", val):
                    continue  # identifiers like os.environ, not literal values
                out.append({"kind": kind, "line": i, "length": len(val),
                            "fingerprint": hashlib.sha256(val.encode()).hexdigest()[:12]})
    return out


def scan_path(root, base, max_files=5000, max_bytes=1_000_000):
    findings, files = [], 0
    targets = [root] if os.path.isfile(root) else None
    walker = ([(os.path.dirname(root), [], [os.path.basename(root)])] if targets
              else os.walk(root, followlinks=False))
    for dp, dns, fns in walker:
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            fp = os.path.join(dp, fn)
            if os.path.islink(fp) or os.path.getsize(fp) > max_bytes:
                continue
            files += 1
            if files > max_files:
                return findings, files - 1, True
            try:
                with open(fp, "rb") as f:
                    data = f.read()
                if b"\0" in data[:4096]:
                    continue
                for h in scan_text(data.decode("utf-8", "replace")):
                    h["path"] = os.path.relpath(fp, base)
                    findings.append(h)
            except OSError:
                continue
    return findings, files, False


# ------------------------------------------------------------------ audit log
class AuditLog:
    def __init__(self, ctx):
        self.db = Db(ctx)
        self.db.execute("""CREATE TABLE IF NOT EXISTS audit_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, actor TEXT NOT NULL,
            action TEXT NOT NULL, target TEXT NOT NULL DEFAULT '',
            outcome TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '')""", commit=True)

    def append(self, actor, action, target="", outcome="", detail=""):
        if not actor or not action:
            raise ValueError("actor and action are required")
        _, cur = self.db.execute(
            "INSERT INTO audit_log(ts, actor, action, target, outcome, detail) VALUES(?,?,?,?,?,?)",
            (time.time(), str(actor)[:100], str(action)[:100], redact(target)[:300],
             str(outcome)[:60], redact(detail)[:2000]), commit=True)
        return {"id": cur.lastrowid}

    def query(self, actor="", action="", since=0, limit=100):
        q, a = "SELECT * FROM audit_log WHERE ts>=?", [float(since or 0)]
        if actor:
            q += " AND actor=?"
            a.append(actor)
        if action:
            q += " AND action LIKE ?"
            a.append(action.replace("*", "%"))
        q += " ORDER BY id DESC LIMIT ?"
        a.append(max(1, min(int(limit or 100), 1000)))
        rows, _ = self.db.execute(q, a)
        return [dict(r) for r in rows]


def tools(ctx, registry=None):
    engine = getattr(ctx, "policy_engine", None) or PolicyEngine()
    try:
        ctx.policy_engine = engine
    except Exception:
        pass

    def policy_check(role, tool):
        if registry is None or not registry.get(tool):
            return {"allowed": False, "reason": f"unknown tool {tool!r}"}
        return engine.evaluate(role, registry.meta(tool))

    def policy_roles():
        return {r: {k: v for k, v in c.items()} for r, c in engine.roles.items()}

    def secret_scan(path="."):
        root = ctx.confine(path)
        findings, files, truncated = scan_path(str(root), str(ctx.workspace))
        return {"files_scanned": files, "findings": findings[:500], "count": len(findings),
                "truncated": truncated, "note": "values are never shown; fingerprint = sha256 prefix"}

    def audit_append(actor, action, target="", outcome="", detail=""):
        return AuditLog(ctx).append(actor, action, target, outcome, detail)

    def audit_query(actor="", action="", limit=100):
        return AuditLog(ctx).query(actor, action, 0, limit)

    X = "security"
    return [
        mk("policy_check", "Would this role be allowed to use this tool? (no side effects)",
           {"role": S, "tool": S}, policy_check, X, "read"),
        mk("policy_roles", "Show the role policy (families, max risk, deny lists).", {},
           policy_roles, X, "read"),
        mk("secret_scan", "Scan workspace files for leaked secrets (never prints values).",
           {"path": S}, secret_scan, X, "read"),
        mk("audit_append", "Append an entry to the audit log (secrets redacted).",
           {"actor": S, "action": S, "target": S, "outcome": S, "detail": S},
           audit_append, X, "write"),
        mk("audit_query", "Query the audit log (actor, action with * wildcard).",
           {"actor": S, "action": S, "limit": I}, audit_query, X, "read"),
    ]
