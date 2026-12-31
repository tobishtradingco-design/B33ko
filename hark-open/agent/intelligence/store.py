"""SQLite store for the Intelligence Core. Versioned migrations, foreign keys on.

Agents never change the schema: only migrate() does, from the MIGRATIONS list.
"""
import json
import os
import sqlite3
import threading
import time

MIGRATIONS = [
    # 1: catalogue, lineage, evaluations
    """
    CREATE TABLE models(
        id TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'external', capabilities TEXT NOT NULL DEFAULT '[]',
        context_window INTEGER NOT NULL DEFAULT 8192,
        cost_in_per_1k REAL NOT NULL DEFAULT 0, cost_out_per_1k REAL NOT NULL DEFAULT 0,
        locality TEXT NOT NULL DEFAULT 'cloud', status TEXT NOT NULL DEFAULT 'registered',
        license TEXT NOT NULL DEFAULT '', manifest TEXT NOT NULL DEFAULT '{}',
        healthy INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL);
    CREATE TABLE model_lineage(
        child_id TEXT NOT NULL REFERENCES models(id), parent_id TEXT NOT NULL,
        method TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(child_id, parent_id));
    CREATE TABLE evaluations(
        id INTEGER PRIMARY KEY AUTOINCREMENT, model_id TEXT NOT NULL REFERENCES models(id),
        suite TEXT NOT NULL, dimension TEXT NOT NULL, score REAL NOT NULL,
        baseline REAL, evaluator TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '',
        created REAL NOT NULL);
    """,
    # 2: agents, runs, approvals, audit, usage, knowledge
    """
    CREATE TABLE agent_runs(
        task_id TEXT PRIMARY KEY, agent_role TEXT NOT NULL, contract TEXT NOT NULL,
        status TEXT NOT NULL, result TEXT NOT NULL DEFAULT '{}',
        created REAL NOT NULL, updated REAL NOT NULL);
    CREATE TABLE approval_requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, level INTEGER NOT NULL,
        requested_by TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT NOT NULL DEFAULT '',
        created REAL NOT NULL, decided REAL);
    CREATE TABLE audit_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL,
        detail TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL);
    CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_events
        BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END;
    CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_events
        BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END;
    CREATE TABLE resource_usage(
        id INTEGER PRIMARY KEY AUTOINCREMENT, model_id TEXT NOT NULL, task_kind TEXT NOT NULL,
        tokens_in INTEGER NOT NULL, tokens_out INTEGER NOT NULL, latency_ms INTEGER NOT NULL,
        cost REAL NOT NULL, outcome TEXT NOT NULL, prompt_hash TEXT NOT NULL DEFAULT '',
        prompt_text TEXT, created REAL NOT NULL);
    CREATE TABLE knowledge_records(
        id INTEGER PRIMARY KEY AUTOINCREMENT, store TEXT NOT NULL, record TEXT NOT NULL,
        created REAL NOT NULL);
    """,
]


class Store:
    def __init__(self, path=None):
        self.path = path or os.getenv("INTELLIGENCE_DB", "./data/intelligence.sqlite")
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._lock = threading.RLock()
        self.migrate()

    def schema_version(self):
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def migrate(self):
        with self._lock:
            v = self.schema_version()
            for i, sql in enumerate(MIGRATIONS[v:], start=v + 1):
                self.conn.executescript(sql)
                self.conn.execute(f"PRAGMA user_version={i}")
            self.conn.commit()

    def execute(self, sql, params=()):
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def rows(self, sql, params=()):
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params)]

    def audit(self, actor, action, detail=None):
        self.execute("INSERT INTO audit_events(actor, action, detail, created) VALUES(?,?,?,?)",
                     (actor, action, json.dumps(detail or {})[:4000], time.time()))
