"""Memory and knowledge family, on top of agent.memory.Memory (facts table):
list with ids, remember with TTL, expire, consolidate (dedupe), export, and
user-authorised delete (approval-gated: single-use token, default deny)."""
import json
import re
import time

from .common import I, S, Db, gated, mk

TTL_TABLE = """CREATE TABLE IF NOT EXISTS fact_ttl(
    fact_id INTEGER PRIMARY KEY, expires REAL NOT NULL)"""


def _norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


class MemoryOps:
    def __init__(self, ctx, clock=time.time):
        self.ctx, self.clock = ctx, clock
        self.db = Db(ctx)
        self.db.execute("""CREATE TABLE IF NOT EXISTS facts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, ts REAL NOT NULL)""",
                        commit=True)
        self.db.execute(TTL_TABLE, commit=True)

    def list(self, limit=50):
        rows, _ = self.db.execute(
            "SELECT f.id, f.content, f.ts, t.expires FROM facts f LEFT JOIN fact_ttl t "
            "ON t.fact_id=f.id ORDER BY f.id DESC LIMIT ?", (max(1, min(int(limit), 1000)),))
        return [dict(r) for r in rows]

    def remember_ttl(self, fact, ttl_days):
        fact = str(fact or "").strip()
        if not fact:
            raise ValueError("empty memory")
        days = float(ttl_days)
        if days <= 0:
            raise ValueError("ttl_days must be > 0")
        now = self.clock()
        with self.db.lock:
            cur = self.db.conn.execute("INSERT INTO facts(content, ts) VALUES(?,?)", (fact, now))
            fid = cur.lastrowid
            self.db.conn.execute("INSERT OR REPLACE INTO fact_ttl(fact_id, expires) VALUES(?,?)",
                                 (fid, now + days * 86400))
            self.db.conn.commit()
        return {"id": fid, "expires": now + days * 86400}

    def expire(self):
        now = self.clock()
        with self.db.lock:
            ids = [r[0] for r in self.db.conn.execute(
                "SELECT fact_id FROM fact_ttl WHERE expires<=?", (now,))]
            for fid in ids:
                self.db.conn.execute("DELETE FROM facts WHERE id=?", (fid,))
                self.db.conn.execute("DELETE FROM fact_ttl WHERE fact_id=?", (fid,))
            self.db.conn.commit()
        return {"expired": len(ids)}

    def consolidate(self):
        """Remove duplicate facts (case/whitespace-insensitive), keeping the newest copy.
        Nothing distinct is lost; a kept fact inherits no TTL from removed copies."""
        with self.db.lock:
            rows = self.db.conn.execute("SELECT id, content FROM facts ORDER BY id DESC").fetchall()
            seen, drop = set(), []
            for r in rows:
                k = _norm(r[1])
                if k in seen:
                    drop.append(r[0])
                else:
                    seen.add(k)
            for fid in drop:
                self.db.conn.execute("DELETE FROM facts WHERE id=?", (fid,))
                self.db.conn.execute("DELETE FROM fact_ttl WHERE fact_id=?", (fid,))
            self.db.conn.commit()
        return {"removed": len(drop), "kept": len(seen)}

    def export(self):
        data = {"exported_at": self.clock(), "facts": self.list(100000)}
        for table, cols in (("projects", "name, summary, created, updated"),
                            ("summaries", "scope, content, ts"),
                            ("kg_edges", "src, rel, dst, ts")):
            try:
                rows, _ = self.db.execute(f"SELECT {cols} FROM {table}")
                data[table] = [dict(r) for r in rows]
            except Exception:
                data[table] = []
        return data

    def match(self, fact_id=None, query=None):
        if fact_id not in (None, "", 0, "0"):
            rows, _ = self.db.execute("SELECT id, content FROM facts WHERE id=?", (int(fact_id),))
        elif query:
            like = "%" + str(query).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows, _ = self.db.execute(
                "SELECT id, content FROM facts WHERE content LIKE ? ESCAPE '\\'", (like,))
        else:
            raise ValueError("give fact_id or query")
        return [dict(r) for r in rows]

    def delete(self, ids):
        with self.db.lock:
            for fid in ids:
                self.db.conn.execute("DELETE FROM facts WHERE id=?", (fid,))
                self.db.conn.execute("DELETE FROM fact_ttl WHERE fact_id=?", (fid,))
            self.db.conn.commit()
        return {"deleted": len(ids)}


def tools(ctx):
    state = {}

    def ops():
        if "o" not in state:
            state["o"] = MemoryOps(ctx)
        return state["o"]

    def memory_list(limit=50):
        return ops().list(limit)

    def memory_remember_ttl(fact, ttl_days):
        return ops().remember_ttl(fact, ttl_days)

    def memory_expire():
        return ops().expire()

    def memory_consolidate():
        return ops().consolidate()

    def memory_export(path="memory-export.json"):
        p = ctx.confine(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = ops().export()
        p.write_text(json.dumps(data, indent=1, default=str), "utf-8")
        return {"path": str(p.relative_to(ctx.workspace)), "facts": len(data["facts"])}

    def del_summary(fact_id="", query=""):
        hits = ops().match(fact_id or None, query or None)
        if not hits:
            raise ValueError("no matching memories")
        shown = "; ".join(f"#{h['id']}: {h['content'][:60]}" for h in hits[:10])
        return f"Delete {len(hits)} memory item(s): {shown}"

    def del_run(fact_id="", query=""):
        return ops().delete([h["id"] for h in ops().match(fact_id or None, query or None)])

    M = "memory"
    return [
        mk("memory_list", "List stored memories with ids and expiry.", {"limit": I},
           memory_list, M, "read"),
        mk("memory_remember_ttl", "Save a memory that expires after ttl_days.",
           {"fact": S, "ttl_days": {"type": "number"}}, memory_remember_ttl, M, "write"),
        mk("memory_expire", "Remove memories whose TTL has passed.", {}, memory_expire, M, "write"),
        mk("memory_consolidate", "Merge duplicate memories (keeps newest copy).", {},
           memory_consolidate, M, "write"),
        mk("memory_export", "Export memories, projects, summaries and graph to a workspace JSON.",
           {"path": S}, memory_export, M, "write"),
        gated(ctx, "memory_delete", "Delete memories by id or text match (user approval).",
              {"fact_id": S, "query": S}, M, "write", del_summary, del_run),
    ]
