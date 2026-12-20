"""Wires the recovered ProjectStore (agent/projects.py) into the live app.

ProjectStore is the source of truth for project threads and for the active project per
scope (CLI, web, Telegram chat), so a restart resumes the same thread. Every write is
mirrored into Memory's project tables so existing callers (/api/projects, startup
summary, older tests) keep working.

DB location: PROJECTS_DB, else projects.sqlite next to MEMORY_DB, else :memory: when the
memory DB is in-memory.
"""
import os
import re

from .projects import ProjectStore


def store_path_for(memory):
    env = os.getenv("PROJECTS_DB")
    if env:
        return env
    db = getattr(memory, "db_path", None) or ":memory:"
    if db == ":memory:":
        return ":memory:"
    return os.path.join(os.path.dirname(os.path.abspath(db)), "projects.sqlite")


def normalize(name):
    name = (name or "").strip().lower().replace(" ", "-")
    name = re.sub(r"[^a-z0-9_-]", "", name)[:60]
    return name or "default"


class ProjectBridge:
    def __init__(self, memory, store=None):
        self.memory = memory
        self.store = store or ProjectStore(store_path_for(memory))

    def open(self, name, scope=None):
        name = normalize(name)
        self.store.create_or_open(name)
        self.memory.project_get_or_create(name)
        if scope is not None:
            self.store.set_active(str(scope), name)
        return name

    def active(self, scope, default="default"):
        return self.store.get_active(str(scope)) or default

    def add(self, name, role, content):
        name = normalize(name)
        self.store.append_message(name, role, content)
        self.memory.project_get_or_create(name)
        self.memory.project_add_message(name, role, content)

    def recent(self, name, limit=20):
        name = normalize(name)
        with self.store._lock:
            rows = self.store.conn.execute(
                "SELECT role, content, ts FROM project_messages WHERE project=?"
                " ORDER BY id DESC LIMIT ?", (name, int(limit))).fetchall()
        return [{"role": r[0], "content": r[1], "ts": r[2]} for r in reversed(rows)]

    def history(self, name, limit=20):
        """Recent user/assistant turns in the shape Agent.history expects."""
        return [{"role": m["role"], "content": m["content"]} for m in self.recent(name, limit)
                if m["role"] in ("user", "assistant")]

    def list(self):
        seen, out = set(), []
        for p in self.store.list_projects():
            seen.add(p["name"])
            out.append({"name": p["name"], "summary": p["summary"], "updated": p["updated"],
                        "source": "project_store"})
        for p in self.memory.project_list():
            if p["name"] not in seen:
                out.append({"name": p["name"], "summary": p.get("summary") or "",
                            "updated": p["updated"], "source": "memory"})
        return out
