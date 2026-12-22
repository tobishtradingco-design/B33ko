try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest

from tests.test_toolkit_common import agent_for, handlers, make_ctx


class MemoryOpsTest(unittest.TestCase):
    def setUp(self):
        self.ctx = make_ctx()
        self.f, _ = handlers(self.ctx)
        self.m = self.ctx.memory

    def test_consolidate_keeps_newest_distinct(self):
        for s in ["likes tea", "Likes  TEA", "likes coffee", "likes tea"]:
            self.m.remember(s)
        res = json.loads(self.f["memory_consolidate"]())
        self.assertEqual(res, {"removed": 2, "kept": 2})
        self.assertEqual(sorted(self.m.all_facts()), ["likes coffee", "likes tea"])

    def test_ttl_and_expire(self):
        from agent.toolkit.memory_ops import MemoryOps
        t = [1000.0]
        ops = MemoryOps(self.ctx, clock=lambda: t[0])
        ops.remember_ttl("temp code 1234", 1)
        self.m.remember("permanent")
        self.assertEqual(ops.expire(), {"expired": 0})
        t[0] += 86401
        self.assertEqual(ops.expire(), {"expired": 1})
        self.assertEqual(self.m.all_facts(), ["permanent"])
        self.assertIn("ERROR", self.f["memory_remember_ttl"](fact="x", ttl_days=0))

    def test_export(self):
        self.m.remember("fact one")
        self.m.project_get_or_create("Alpha")
        res = json.loads(self.f["memory_export"](path="exp/m.json"))
        data = json.loads((self.ctx.workspace / "exp/m.json").read_text())
        self.assertEqual(res["facts"], 1)
        self.assertEqual(data["facts"][0]["content"], "fact one")
        self.assertEqual(data["projects"][0]["name"], "alpha")

    def test_delete_requires_user_approval(self):
        self.m.remember("secret plan")
        self.m.remember("keep me")
        self.assertIn("DENIED", self.f["memory_delete"](fact_id="", query="secret"))
        self.assertEqual(len(self.m.all_facts()), 2)
        no = agent_for(self.ctx, approve=lambda n, a: False)
        self.assertIn("DENIED", no._invoke("memory_delete", {"fact_id": "", "query": "secret"}))
        self.assertEqual(len(self.m.all_facts()), 2)
        nested = agent_for(self.ctx, depth=1)
        self.assertIn("DENIED_NO_APPROVER",
                      nested._invoke("memory_delete", {"fact_id": "", "query": "secret"}))
        seen = []
        yes = agent_for(self.ctx, approve=lambda n, a: seen.append(a) or True)
        out = yes._invoke("memory_delete", {"fact_id": "", "query": "secret"})
        self.assertEqual(json.loads(out), {"deleted": 1})
        self.assertIn("secret plan", seen[0]["approval_summary"])
        self.assertEqual(self.m.all_facts(), ["keep me"])
        self.assertIn("no matching", yes._invoke("memory_delete", {"fact_id": "", "query": "zz"}))


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.db = os.path.join(tempfile.mkdtemp(), "app.sqlite")
        from agent.memory import Memory
        self.ctx = make_ctx(memory=Memory(self.db))
        self.f, _ = handlers(self.ctx)
        self.ctx.memory.remember("alpha")
        self.ctx.memory.remember("beta")

    def test_readonly_query(self):
        res = json.loads(self.f["db_query"](sql="SELECT content FROM facts ORDER BY id"))
        self.assertEqual(res["rows"], [["alpha"], ["beta"]])
        res = json.loads(self.f["db_query"](
            sql="WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c WHERE x<5) "
                "SELECT count(*) FROM c"))
        self.assertEqual(res["rows"], [[5]])
        self.assertIn("columns", self.f["db_query"](sql="PRAGMA table_info(facts)"))
        res = json.loads(self.f["db_query"](sql="SELECT * FROM facts", max_rows=1))
        self.assertTrue(res["truncated"])

    def test_writes_refused(self):
        for sql in ["DELETE FROM facts", "UPDATE facts SET content='x'", "DROP TABLE facts",
                    "INSERT INTO facts(content, ts) VALUES('x', 0)",
                    "SELECT 1; DELETE FROM facts", "ATTACH DATABASE '/tmp/x' AS x",
                    "PRAGMA writable_schema=1", "PRAGMA journal_mode=delete",
                    "WITH d AS (SELECT 1) DELETE FROM facts",
                    "SELECT load_extension('x')"]:
            out = self.f["db_query"](sql=sql)
            self.assertTrue(out.startswith("ERROR"), (sql, out))
        self.assertEqual(len(self.ctx.memory.all_facts()), 2)
        # authorizer is removed afterwards: normal writes still work
        self.ctx.memory.remember("gamma")
        self.assertEqual(len(self.ctx.memory.all_facts()), 3)

    def test_schema(self):
        s = json.loads(self.f["db_schema"]())
        self.assertEqual(s["facts"]["rows"], 2)
        self.assertIn("content", [c["name"] for c in s["facts"]["columns"]])

    def test_backup_and_gated_restore(self):
        b = json.loads(self.f["db_backup"](path="bk/one.sqlite"))
        self.assertEqual(b["path"], "bk/one.sqlite")
        self.ctx.memory.remember("after backup")
        self.assertIn("DENIED", self.f["db_restore"](path="bk/one.sqlite"))
        self.assertEqual(len(self.ctx.memory.all_facts()), 3)
        no = agent_for(self.ctx, approve=lambda n, a: False)
        self.assertIn("DENIED", no._invoke("db_restore", {"path": "bk/one.sqlite"}))
        yes = agent_for(self.ctx)
        out = json.loads(yes._invoke("db_restore", {"path": "bk/one.sqlite"}))
        self.assertEqual(out["restored_from"], "bk/one.sqlite")
        self.assertEqual(sorted(self.ctx.memory.all_facts()), ["alpha", "beta"])
        self.assertIn("ERROR", yes._invoke("db_restore", {"path": "../../etc/passwd"}))
        (self.ctx.workspace / "junk.sqlite").write_bytes(b"not a database" * 100)
        self.assertIn("ERROR", yes._invoke("db_restore", {"path": "junk.sqlite"}))
        self.assertEqual(sorted(self.ctx.memory.all_facts()), ["alpha", "beta"])

    def test_works_with_in_memory_db(self):
        f, _ = handlers(make_ctx())
        self.assertIn("rows", f["db_query"](sql="SELECT 1"))
        self.assertTrue(f["db_query"](sql="DELETE FROM facts").startswith("ERROR"))


if __name__ == "__main__":
    unittest.main()
