"""Five knowledge stores and tool-call lessons (blueprint section 10).

Lessons are retrieval records, not weight updates.
"""
import json
import time

STORES = ("operational", "research", "engineering", "training", "model")
LESSON_FIELDS = ("tool", "task", "environment", "error", "diagnosis", "fix",
                 "verification", "lesson", "docs", "commit")


class KnowledgeError(ValueError):
    pass


class Knowledge:
    def __init__(self, store):
        self.s = store

    def add(self, store, record):
        if store not in STORES:
            raise KnowledgeError(f"unknown store {store}")
        cur = self.s.execute("INSERT INTO knowledge_records(store, record, created)"
                             " VALUES(?,?,?)", (store, json.dumps(record), time.time()))
        return cur.lastrowid

    def add_lesson(self, **fields):
        missing = [f for f in ("tool", "task", "error", "fix", "verification", "lesson")
                   if not fields.get(f)]
        if missing:
            raise KnowledgeError(f"lesson missing: {missing}")
        unknown = set(fields) - set(LESSON_FIELDS)
        if unknown:
            raise KnowledgeError(f"unknown lesson fields: {sorted(unknown)}")
        return self.add("operational", dict({f: "" for f in LESSON_FIELDS}, **fields,
                                            kind="tool_lesson"))

    def search(self, text, store=None, limit=20):
        q = "SELECT * FROM knowledge_records WHERE record LIKE ?"
        p = [f"%{text}%"]
        if store:
            q += " AND store=?"
            p.append(store)
        rows = self.s.rows(q + " ORDER BY id DESC LIMIT ?", (*p, int(limit)))
        for r in rows:
            r["record"] = json.loads(r["record"])
        return rows
