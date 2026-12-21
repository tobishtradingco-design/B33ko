"""Vector memory with local deterministic/provider embeddings + SQLite keyword fallback."""
import hashlib
import json
import math
import os
import sqlite3
import threading
import time


class VectorMemory:
    def __init__(self, db_path=None, dim=64):
        self.db_path = db_path or os.getenv("MEMORY_DB", "./data/memory.sqlite")
        self.dim = int(dim)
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
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS vector_facts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    ts REAL NOT NULL)"""
            )
            self.conn.commit()

    def embed(self, text: str):
        tokens = [t.strip(".,!?;:\"'()[]").lower() for t in str(text or "").split() if t.strip()]
        vec = [0.0] * self.dim
        if not tokens:
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    @staticmethod
    def _cosine(a, b):
        if len(a) != len(b):
            return 0.0
        return sum(x * y for x, y in zip(a, b))

    def remember(self, content):
        content = (content or "").strip()
        if not content:
            raise ValueError("empty memory")
        now = time.time()
        vec = self.embed(content)
        with self._lock:
            self.conn.execute("INSERT INTO facts(content, ts) VALUES(?,?)", (content, now))
            self.conn.execute(
                "INSERT INTO vector_facts(content, embedding_json, ts) VALUES(?,?,?)",
                (content, json.dumps(vec), now),
            )
            self.conn.commit()

    def recall(self, query, limit=10):
        q = (query or "").strip()
        if not q:
            return []
        q_vec = self.embed(q)
        with self._lock:
            vrows = self.conn.execute("SELECT content, embedding_json, ts FROM vector_facts").fetchall()
        scored = []
        for content, emb_json, ts in vrows:
            try:
                emb = json.loads(emb_json)
                score = self._cosine(q_vec, emb)
            except Exception:
                score = 0.0
            if q.lower() in content.lower():
                score += 0.35
            scored.append((score, ts, content))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        hits = [c for score, _, c in scored if score > 0.05][: int(limit)]
        if hits:
            return hits
        # Keyword SQLite fallback
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        with self._lock:
            rows = self.conn.execute(
                "SELECT content FROM facts WHERE content LIKE ? ESCAPE '\\' ORDER BY ts DESC LIMIT ?",
                (like, int(limit)),
            ).fetchall()
        return [r[0] for r in rows]

    def all_facts(self, limit=50):
        with self._lock:
            rows = self.conn.execute("SELECT content FROM facts ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [r[0] for r in rows]
