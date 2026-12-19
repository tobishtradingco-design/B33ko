"""Persistent named projects and resumable conversation threads stored in SQLite."""
import os
import re
import sqlite3
import threading
import time

NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


class ProjectStore:
    def __init__(self, db_path=None):
        self.db_path = db_path or os.getenv("PROJECTS_DB", "./data/projects.sqlite")
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._lock = threading.Lock()
        self._init()

    def _init(self):
        with self._lock:
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS projects(
                    name TEXT PRIMARY KEY,
                    summary TEXT NOT NULL DEFAULT '',
                    updated REAL NOT NULL
                )"""
            )
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS project_messages(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    ts REAL NOT NULL
                )"""
            )
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS active_project(
                    scope TEXT PRIMARY KEY,
                    project TEXT NOT NULL
                )"""
            )
            self.conn.commit()

    def create_or_open(self, name, summary=""):
        name = (name or "").strip()
        if not NAME_RE.match(name):
            raise ValueError("project name must match [a-zA-Z0-9_-]{1,64}")
        now = time.time()
        with self._lock:
            self.conn.execute(
                """INSERT INTO projects(name, summary, updated) VALUES(?,?,?)
                   ON CONFLICT(name) DO UPDATE SET updated=excluded.updated,
                   summary=CASE WHEN excluded.summary != '' THEN excluded.summary ELSE projects.summary END""",
                (name, str(summary or "")[:400], now),
            )
            self.conn.commit()
        return name

    def set_active(self, scope, project_name):
        name = self.create_or_open(project_name)
        with self._lock:
            self.conn.execute(
                """INSERT INTO active_project(scope, project) VALUES(?,?)
                   ON CONFLICT(scope) DO UPDATE SET project=excluded.project""",
                (str(scope or "default"), name),
            )
            self.conn.commit()
        return name

    def get_active(self, scope="default"):
        with self._lock:
            r = self.conn.execute("SELECT project FROM active_project WHERE scope=?", (str(scope or "default"),)).fetchone()
        return r[0] if r else None

    def append_message(self, project_name, role, content):
        name = self.create_or_open(project_name)
        now = time.time()
        with self._lock:
            self.conn.execute(
                "INSERT INTO project_messages(project, role, content, ts) VALUES(?,?,?,?)",
                (name, str(role), str(content)[:8000], now),
            )
            self.conn.execute("UPDATE projects SET updated=? WHERE name=?", (now, name))
            self.conn.commit()

    def messages(self, project_name, limit=100):
        with self._lock:
            rows = self.conn.execute(
                """SELECT role, content, ts FROM project_messages
                   WHERE project=? ORDER BY id ASC LIMIT ?""",
                (project_name, int(limit)),
            ).fetchall()
        return [{"role": r[0], "content": r[1], "ts": r[2]} for r in rows]

    def list_projects(self):
        with self._lock:
            rows = self.conn.execute("SELECT name, summary, updated FROM projects ORDER BY updated DESC").fetchall()
        return [{"name": r[0], "summary": r[1], "updated": r[2]} for r in rows]
