try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import tempfile
import unittest
from agent.memory import Memory, SCHEMA_VERSION


class MigrationTest(unittest.TestCase):
    def test_fresh_schema_version(self):
        m = Memory(":memory:")
        v = m.conn.execute("SELECT v FROM meta WHERE k='schema'").fetchone()["v"]
        self.assertEqual(int(v), SCHEMA_VERSION)

    def test_persistence_across_restart(self):
        p = os.path.join(tempfile.mkdtemp(), "m.sqlite")
        m1 = Memory(p)
        m1.remember("restart fact")
        m1.project_get_or_create("proj1")
        m1.project_add_message("proj1", "user", "hello")
        del m1
        m2 = Memory(p)
        self.assertEqual(m2.recall("restart"), ["restart fact"])
        self.assertEqual(len(m2.project_messages("proj1")), 1)
        self.assertEqual(m2.project_list()[0]["name"], "proj1")


if __name__ == "__main__":
    unittest.main()
