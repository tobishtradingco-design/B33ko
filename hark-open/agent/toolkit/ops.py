"""Deployment/observability family: health check, recent logs tail, metrics counters.

Logs: an in-memory ring buffer handler is attached to the "hark" logger (and the
root logger's "hark.*" children propagate into it). HARK_LOG_FILE, when set, is also
tailed. Every line is passed through agent.security.redact before it is returned."""
import logging
import os
import shutil
import sqlite3
import threading
import time
from collections import deque

from ..security import redact
from .common import I, S, Db, mk

STARTED = time.time()


class Metrics:
    def __init__(self):
        self._c = {}
        self._lock = threading.Lock()

    def incr(self, name, n=1):
        with self._lock:
            self._c[name] = self._c.get(name, 0) + n

    def get(self, name):
        with self._lock:
            return self._c.get(name, 0)

    def snapshot(self, prefix=""):
        with self._lock:
            return {k: v for k, v in sorted(self._c.items()) if k.startswith(prefix)}

    def reset(self):
        with self._lock:
            self._c.clear()


METRICS = Metrics()


class RingHandler(logging.Handler):
    def __init__(self, cap=1000):
        super().__init__(logging.DEBUG)
        self.buf = deque(maxlen=cap)
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))

    def emit(self, record):
        try:
            self.buf.append((record.levelno, self.format(record)))
        except Exception:
            pass


RING = RingHandler()
_installed = threading.Lock()


def install_log_ring():
    lg = logging.getLogger("hark")
    with _installed:
        if RING not in lg.handlers:
            lg.addHandler(RING)
            if lg.level == logging.NOTSET or lg.level > logging.INFO:
                lg.setLevel(logging.INFO)
    return RING


def tail_file(path, lines=100, max_bytes=256 * 1024):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read().decode("utf-8", "replace")
    return data.splitlines()[-lines:]


def logs_tail(lines=100, level="INFO", contains=""):
    install_log_ring()
    n = max(1, min(int(lines or 100), 1000))
    lv = logging.getLevelName(str(level).upper())
    lv = lv if isinstance(lv, int) else logging.INFO
    mem = [t for l, t in list(RING.buf) if l >= lv and (not contains or contains in t)]
    out = {"memory": [redact(x) for x in mem[-n:]]}
    path = os.getenv("HARK_LOG_FILE", "")
    if path:
        try:
            fl = [x for x in tail_file(path, n * 4) if not contains or contains in x]
            out["file"] = [redact(x) for x in fl[-n:]]
        except OSError as e:
            out["file_error"] = f"{type(e).__name__}"
    return out


def health(ctx, registry=None):
    checks = {}
    try:
        rows, _ = Db(ctx).execute("SELECT 1")
        checks["database"] = {"ok": rows[0][0] == 1}
    except sqlite3.Error as e:
        checks["database"] = {"ok": False, "error": str(e)[:200]}
    ws = ctx.workspace
    probe = ws / f".health-{os.getpid()}-{threading.get_ident()}"
    try:
        probe.write_text("ok")
        probe.unlink()
        checks["workspace"] = {"ok": True}
    except OSError as e:
        checks["workspace"] = {"ok": False, "error": type(e).__name__}
    du = shutil.disk_usage(str(ws))
    checks["disk"] = {"ok": du.free > 100 * 1024 * 1024, "free_mb": du.free // (1024 * 1024)}
    if registry is not None:
        s = registry.summary()
        checks["tools"] = {"ok": s["total"] > 0, "total": s["total"],
                           "configured": s["by_status"].get("configured", 0),
                           "not_configured": s["by_status"].get("not configured", 0)}
    ok = all(c["ok"] for c in checks.values())
    return {"status": "ok" if ok else "degraded", "uptime_s": int(time.time() - STARTED),
            "checks": checks}


def tools(ctx, registry=None):
    install_log_ring()

    def health_check():
        return health(ctx, registry)

    def logs_recent(lines=100, level="INFO", contains=""):
        return logs_tail(lines, level, contains)

    def metrics_snapshot(prefix=""):
        return METRICS.snapshot(prefix)

    D = "deployment"
    return [
        mk("health_check", "Health of database, workspace, disk and tool registry.", {},
           health_check, D, "read"),
        mk("logs_recent", "Recent log lines (in-process ring, plus HARK_LOG_FILE), redacted.",
           {"lines": I, "level": S, "contains": S}, logs_recent, D, "read"),
        mk("metrics_snapshot", "Counters: tool calls, errors and denials by tool.",
           {"prefix": S}, metrics_snapshot, D, "read"),
    ]
