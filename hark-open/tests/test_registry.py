try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import unittest
from agent.memory import Memory
from agent.sandbox import Sandbox
from agent.tools.context import Context
from agent.tools.registry import ToolRegistry
from agent.web import load_catalog


class RegistryTest(unittest.TestCase):
    def test_all_handlers_callable_and_unique(self):
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        reg = ToolRegistry(ctx)
        self.assertGreaterEqual(len(reg.names()), 24)
        self.assertEqual(len(reg.names()), len(set(reg.names())))
        for n in reg.names():
            self.assertTrue(callable(reg.get(n)["handler"]))

    def test_schemas_shape(self):
        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox())
        for s in ToolRegistry(ctx).schemas():
            self.assertEqual(s["type"], "function")
            self.assertIn("name", s["function"])
            self.assertEqual(s["function"]["parameters"]["type"], "object")

    def test_load_catalog_rejects_bad_rows(self):
        p = os.path.join(tempfile.mkdtemp(), "c.json")
        json.dump([{"category": "A", "name": "ok", "status": "Blueprint"},
                   {"category": "A", "name": "bad", "status": "Live now!"}, "junk"], open(p, "w"))
        self.assertEqual([r["name"] for r in load_catalog(p)], ["ok"])
        self.assertEqual(load_catalog("/nonexistent.json"), [])


if __name__ == "__main__":
    unittest.main()
