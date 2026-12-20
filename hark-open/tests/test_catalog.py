try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import unittest
from collections import Counter
from pathlib import Path


class CatalogTest(unittest.TestCase):
    def test_103_rows_17_categories_truthful_labels(self):
        p = Path(__file__).resolve().parent.parent / "catalog" / "catalog.json"
        rows = json.loads(p.read_text())
        self.assertEqual(len(rows), 103)
        self.assertEqual(len({r["category"] for r in rows}), 17)
        c = Counter(r["status"] for r in rows)
        self.assertEqual(c["In v1.0"], 6)
        self.assertEqual(c["Record only"], 11)
        self.assertEqual(c["Blueprint"], 86)
        for r in rows:
            self.assertIn(r["status"], ("In v1.0", "Record only", "Blueprint"))
            if r["status"] == "In v1.0":
                self.assertTrue(r["tool"], r["name"])
            else:
                self.assertIsNone(r["tool"])


if __name__ == "__main__":
    unittest.main()
