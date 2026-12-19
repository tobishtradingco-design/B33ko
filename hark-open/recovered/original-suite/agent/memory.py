"""Persistent memory backed by SQLite (swap for a vector store in production)."""
import os
import sqlite3
import threading
import time


class Memory:
    def __init__(self, db_path=None):
        self.db_path = db_path or os.getenv("MEMORY_DB", "./data/memory.sqlite")
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._lock = threading.Lock()
        self._init()

    def _init(self):
        with self._lock:
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS facts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL, ts REAL NOT NULL)"""
            )
            self.conn.commit()

    def remember(self, content):
        content = (content or "").strip()
        if not content:
            raise ValueError("empty memory")
        with self._lock:
            self.conn.execute("INSERT INTO facts(content, ts) VALUES(?,?)", (content, time.time()))
            self.conn.commit()

    def recall(self, query, limit=10):
        like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        with self._lock:
            rows = self.conn.execute(
                "SELECT content FROM facts WHERE content LIKE ? ESCAPE '\\' ORDER BY ts DESC LIMIT ?",
                (like, limit),
            ).fetchall()
        return [r[0] for r in rows]

    def all_facts(self, limit=50):
        with self._lock:
            rows = self.conn.execute("SELECT content FROM facts ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [r[0] for r in rows]
