"""MCP inputSchema validator (pure, offline)."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import unittest

from agent.mcp import schema
from agent.mcp.protocol import McpValidationError

S = {"type": "object", "required": ["a"], "additionalProperties": False,
     "properties": {"a": {"type": "integer", "minimum": 0},
                    "b": {"type": ["string", "null"], "maxLength": 3},
                    "c": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
                    "d": {"enum": ["x", "y"]},
                    "e": {"type": "object", "properties": {"f": {"type": "boolean"}},
                          "required": ["f"]}}}


class SchemaTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(schema.errors({"a": 1, "b": None, "c": ["q"], "d": "x",
                                        "e": {"f": True}}, S), [])
        self.assertEqual(schema.errors({"a": 2.0}, S), [])  # integral float is integer

    def test_problems(self):
        cases = [({}, "missing required property 'a'"),
                 ({"a": "1"}, "expected integer"),
                 ({"a": True}, "expected integer"),       # bool is not an integer
                 ({"a": -1}, "below minimum"),
                 ({"a": 1, "b": "long"}, "longer than"),
                 ({"a": 1, "c": [1]}, "$.c[0]: expected string"),
                 ({"a": 1, "c": ["a", "b", "c"]}, "more than"),
                 ({"a": 1, "d": "z"}, "must be one of"),
                 ({"a": 1, "e": {}}, "missing required property 'f'"),
                 ({"a": 1, "zz": 1}, "unexpected property 'zz'")]
        for value, needle in cases:
            probs = schema.errors(value, S)
            self.assertTrue(any(needle in p for p in probs), (value, probs))

    def test_validate_raises_and_permissive_empty(self):
        with self.assertRaises(McpValidationError):
            schema.validate({"a": "x"}, S)
        self.assertTrue(schema.validate({"anything": 1}, {}))
        self.assertTrue(schema.validate({"n": 1}, {"type": "object"}))

    def test_anyof(self):
        s = {"anyOf": [{"type": "string"}, {"type": "integer"}]}
        self.assertEqual(schema.errors(3, s), [])
        self.assertTrue(schema.errors(1.5, s))


if __name__ == "__main__":
    unittest.main()
