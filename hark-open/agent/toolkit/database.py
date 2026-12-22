"""Database family over the app's SQLite (MEMORY_DB / ctx.memory):
read-only query (statement allowlist + SQLite authorizer), schema inspection,
backup to the workspace, and approval-gated restore."""
import os
import re
import sqlite3
import time

from .common import I, S, Db, gated, mk

ALLOWED_START = ("select", "with", "explain")
ALLOWED_PRAGMAS = {"table_info", "table_xinfo", "index_list", "index_info", "foreign_key_list",
                   "user_version", "schema_version", "page_count", "page_size"}
_READ_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                 sqlite3.SQLITE_PRAGMA, getattr(sqlite3, "SQLITE_RECURSIVE", 33)}
MAX_ROWS = 1000


def check_sql(sql):
    """Statement allowlist. Returns normalised sql or raises ValueError."""
    s = re.sub(r"--[^\n]*|/\*.*?\*/", " ", str(sql or ""), flags=re.S).strip().rstrip(";").strip()
    if not s:
        raise ValueError("empty statement")
    if ";" in s:
        raise ValueError("one statement only")
    low = s.lower()
    if low.startswith("pragma"):
        m = re.match(r"pragma\s+(\w+)\s*(\(\s*['\"]?\w+['\"]?\s*\))?$", low)
        if not m or m.group(1) not in ALLOWED_PRAGMAS:
            raise ValueError("pragma not allowed")
        return s
    if not low.startswith(ALLOWED_START):
        raise ValueError("only SELECT / WITH / EXPLAIN / read-only PRAGMA are allowed")
    return s


def _authorizer(action, a1, a2, db, trigger):
    if action in _READ_ACTIONS:
        if action == sqlite3.SQLITE_PRAGMA and a1 not in ALLOWED_PRAGMAS:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


class Database:
    def __init__(self, ctx):
        self.ctx = ctx
        self.db = Db(ctx)

    def query(self, sql, max_rows=200):
        s = check_sql(sql)
        cap = max(1, min(int(max_rows or 200), MAX_ROWS))
        with self.db.lock:
            conn = self.db.conn
            conn.set_authorizer(_authorizer)
            try:
                cur = conn.execute(s)
                cols = [d[0] for d in cur.description or []]
                rows = cur.fetchmany(cap + 1)
            finally:
                conn.set_authorizer(None)
        return {"columns": cols, "rows": [list(r) for r in rows[:cap]],
                "truncated": len(rows) > cap}

    def schema(self):
        with self.db.lock:
            tables = [r[0] for r in self.db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name")]
            out = {}
            for t in tables:
                cols = self.db.conn.execute(f'PRAGMA table_info("{t}")').fetchall()
                n = self.db.conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                out[t] = {"rows": n, "columns": [{"name": c[1], "type": c[2], "pk": bool(c[5])}
                                                 for c in cols]}
        return out

    def backup(self, path=""):
        name = path or f"backups/db-{time.strftime('%Y%m%d-%H%M%S')}-{int(time.time()*1000)%1000}.sqlite"
        p = self.ctx.confine(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        dst = sqlite3.connect(str(p))
        try:
            with self.db.lock:
                self.db.conn.commit()
                self.db.conn.backup(dst)
        finally:
            dst.close()
        return {"path": str(p.relative_to(self.ctx.workspace)), "bytes": p.stat().st_size}

    def check_backup(self, path):
        p = self.ctx.confine(path)
        if not p.is_file():
            raise ValueError("backup file not found in workspace")
        src = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            ok = src.execute("PRAGMA integrity_check").fetchone()[0]
            tables = [r[0] for r in src.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")]
        finally:
            src.close()
        if ok != "ok":
            raise ValueError(f"backup failed integrity check: {ok}")
        return p, tables

    def restore(self, path):
        p, tables = self.check_backup(path)
        src = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            with self.db.lock:
                self.db.conn.commit()
                src.backup(self.db.conn)
        finally:
            src.close()
        return {"restored_from": str(p.relative_to(self.ctx.workspace)), "tables": len(tables)}


def tools(ctx):
    def d():
        return Database(ctx)

    def db_query(sql, max_rows=200):
        return d().query(sql, max_rows)

    def db_schema():
        return d().schema()

    def db_backup(path=""):
        return d().backup(path)

    def restore_summary(path):
        p, tables = d().check_backup(path)
        return (f"Replace the live database with backup {path} "
                f"({os.path.getsize(p)} bytes, {len(tables)} tables). Current data is overwritten.")

    def restore_run(path):
        return d().restore(path)

    D = "database"
    return [
        mk("db_query", "Read-only SQL on the app database (SELECT/WITH/EXPLAIN/PRAGMA info).",
           {"sql": S, "max_rows": I}, db_query, D, "read"),
        mk("db_schema", "List tables, columns and row counts of the app database.", {},
           db_schema, D, "read"),
        mk("db_backup", "Back up the app database to a workspace file.", {"path": S},
           db_backup, D, "write"),
        gated(ctx, "db_restore", "Restore the app database from a workspace backup (approval).",
              {"path": S}, D, "write", restore_summary, restore_run),
    ]
