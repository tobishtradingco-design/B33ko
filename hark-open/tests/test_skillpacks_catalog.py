try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import re
import subprocess
import unittest

from agent.skillpacks import SkillPacks, validate, DEFAULT_CATALOG, DEFAULT_SCHEMA, live_tool_names

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


BRANDS = re.compile(r"\b(mira|lapa|lapa2ai|fabrika|fabrica|tonyx|tinyverse|kira)\b", re.I)


class CatalogSchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = _load(DEFAULT_CATALOG)
        cls.schema = _load(DEFAULT_SCHEMA)
        cls.live = live_tool_names()

    def test_schema_valid(self):
        self.assertEqual(validate(self.data, self.schema), [])

    def test_validator_catches_bad_entries(self):
        bad = json.loads(json.dumps(self.data))
        bad["skills"][0]["status"] = "implemented"
        del bad["skills"][1]["required_tools"]
        errs = validate(bad, self.schema)
        self.assertTrue(any("status" in e for e in errs))
        self.assertTrue(any("required_tools" in e for e in errs))

    def test_unique_ids_and_counts(self):
        ids = [s["id"] for s in self.data["skills"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.data["total_skills"], len(ids))
        counts = {}
        for s in self.data["skills"]:
            counts[s["status"]] = counts.get(s["status"], 0) + 1
        self.assertEqual(self.data["status_counts"], counts)
        self.assertEqual(sorted(self.data["categories"]),
                         sorted({s["category"] for s in self.data["skills"]}))

    def test_legacy_42_backward_compatible(self):
        try:
            old = json.loads(subprocess.run(["git", "show", "HEAD:skills/catalog.json"], cwd=REPO,
                                            capture_output=True, text=True, check=True).stdout)
        except Exception:
            self.skipTest("git history not available")
        if old.get("version", "").startswith("2"):
            self.skipTest("HEAD already has v2")
        by_id = {s["id"]: s for s in self.data["skills"]}
        self.assertEqual(len(old["skills"]), 42)
        for s in old["skills"]:
            n = by_id[s["id"]]
            for k in ("name", "category", "description", "version", "created"):
                self.assertEqual(n[k], s[k], (s["id"], k))
            self.assertEqual(n["legacy_status"], s["status"])
        for c in old["categories"]:
            self.assertIn(c, self.data["categories"])

    def test_seed_103_preserved(self):
        seed = _load(os.path.join(REPO, "seed_catalog.json"))
        rows = [s for s in self.data["skills"] if s["id"].startswith("seed_")]
        self.assertEqual(len(rows), 103)
        self.assertEqual({(r["category"], r["name"]) for r in seed},
                         {(r["category"], r["name"]) for r in rows})
        self.assertEqual(len({r["category"] for r in rows}), 17)
        legacy = {}
        for r in rows:
            legacy[r["legacy_status"]] = legacy.get(r["legacy_status"], 0) + 1
        self.assertEqual(legacy, {"In v1.0": 6, "Record only": 11, "Blueprint": 86})
        # Record only / Blueprint rows are never shown as built unless this pass implemented them
        for r in rows:
            if r["legacy_status"] == "Record only":
                self.assertEqual(r["status"], "planned", r["id"])

    def test_status_honesty(self):
        for s in self.data["skills"]:
            if s["status"] == "built":
                self.assertEqual(s["missing_tools"], [], s["id"])
                for t in s["required_tools"]:
                    self.assertIn(t, self.live, f"{s['id']} claims built but {t} is not in the live registry")
                if s["kind"] == "prompt":
                    self.assertTrue(s.get("prompt"), s["id"])
            elif s["status"] == "planned":
                self.assertTrue(s["missing_tools"] or s.get("blocker"), s["id"])
                for t in s["missing_tools"]:
                    self.assertNotIn(t, self.live, f"{s['id']} names {t} missing but it exists")
            else:
                self.assertTrue(s["missing_tools"], s["id"])

    def test_b33ko_identity_and_ascii(self):
        for s in self.data["skills"]:
            text = " ".join([s["name"], s["description"], s.get("prompt", "")])
            self.assertIsNone(BRANDS.search(text), s["id"])
            text.encode("ascii")

    def test_inventory_categories_imported(self):
        cats = set(self.data["categories"])
        for c in ("Productivity", "Entertainment", "Content and Media", "Marketing", "Analytics",
                  "Education", "Finance", "Development", "Sales", "Communication", "AI Tools",
                  "Health and Personal", "Software Factory"):
            self.assertIn(c, cats)
        sf = [s for s in self.data["skills"] if s["id"].startswith("b33ko_sf_")]
        self.assertEqual(len(sf), 35)

    def test_loader_list_and_describe(self):
        p = SkillPacks()
        built = p.list(status="built")
        self.assertTrue(all(r["status"] == "built" for r in built))
        d = p.describe("b33ko_wallet_balance")
        self.assertFalse(d["live"]["runnable"])
        self.assertIn("chain_rpc", d["live"]["tools_missing"])
        self.assertTrue(p.list(q="email triage"))


if __name__ == "__main__":
    unittest.main()
