"""Shared helpers for toolkit families: metadata-tagged tools, safe wrappers,
token-gated (approval) tools, and a database handle for the app's SQLite."""
import json
import sqlite3
import threading

from ..integrations.approval import GATE, ApprovalError
from ..tools.registry import tool

S = {"type": "string"}
I = {"type": "integer"}


def out(v):
    return v if isinstance(v, str) else json.dumps(v, default=str)


def safe(fn):
    """Return a string; never crash the agent loop. TypeError (bad args) propagates so
    core can report 'bad arguments'."""
    def wrapped(**kw):
        try:
            return out(fn(**kw))
        except TypeError:
            raise
        except ApprovalError as e:
            return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
        except Exception as e:
            return f"ERROR: {e}"
    wrapped.__name__ = getattr(fn, "__name__", "tool")
    wrapped.__wrapped__ = fn
    return wrapped


def mk(name, desc, params, fn, family, risk, env=(), env_any=()):
    t = tool(name, desc, params, safe(fn))
    t.update(family=family, risk=risk, env=list(env), env_any=[list(g) for g in env_any])
    return t


def gated(ctx, name, desc, params, family, risk, summarize, run, env=()):
    """Approval-gated tool using the single-use token gate (default deny).

    summarize(**args) -> human summary string (or raises for invalid input).
    run(**args) -> result; only called after gate.verify() of a core-minted token bound
    to exactly these args. Called directly (no core), it returns DENIED."""
    gate = getattr(ctx, "approval_gate", None) or GATE
    action = "toolkit." + name

    def prepare(**kw):
        try:
            summary = summarize(**kw)
        except TypeError:
            raise
        except Exception as e:
            return f"ERROR: {e}"
        return gate.prepare(action, dict(kw), summary)

    def execute(preview_id, approval_token, **kw):
        try:
            gate.verify(approval_token, action, dict(kw))
            return out(run(**kw))
        except ApprovalError as e:
            return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
        except Exception as e:
            return f"ERROR: {e}"

    def direct(**kw):
        prev = prepare(**kw)
        if isinstance(prev, dict) and prev.get("preview_id"):
            gate.deny(prev["preview_id"], "no-approver")
            return "DENIED: approval token required (default deny)"
        return prev
    direct.__name__ = name

    t = tool(name, desc, params, direct, needs_approval=True, prepare=prepare,
             execute=execute, gate=gate)
    t.update(family=family, risk=risk, env=list(env), env_any=[])
    return t


class Db:
    """The app's SQLite: ctx.memory's connection when present, else a private
    in-memory database (so tools still work in a bare Context)."""

    def __init__(self, ctx):
        m = getattr(ctx, "memory", None)
        if m is not None and getattr(m, "conn", None) is not None:
            self.conn, self.lock = m.conn, m._lock
            self.path = getattr(m, "db_path", ":memory:")
        else:
            st = getattr(ctx, "_toolkit_db", None)
            if st is None:
                c = sqlite3.connect(":memory:", check_same_thread=False)
                c.row_factory = sqlite3.Row
                st = (c, threading.Lock())
                try:
                    ctx._toolkit_db = st
                except Exception:
                    pass
            self.conn, self.lock = st
            self.path = ":memory:"

    def execute(self, sql, args=(), commit=False):
        with self.lock:
            cur = self.conn.execute(sql, args)
            rows = cur.fetchall()
            if commit:
                self.conn.commit()
            return rows, cur
