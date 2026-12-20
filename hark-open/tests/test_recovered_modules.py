"""Tests for modules recovered from the original-suite source listing (Dec 2026 audit).

The two test bodies marked "verbatim" are copied from the original suite's
tests/test_extensions_p1_p3.py (recovered byte-exact, see
recovered/original-suite/RECOVERY_MANIFEST.txt). The remaining cases are new
and only pin behaviour the recovered code already documents.
"""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import tempfile
import unittest
from pathlib import Path

from agent.projects import ProjectStore
from agent.storage_p3 import ObjectStoreAdapter, publish_enabled, publish_site


class RecoveredProjectsTest(unittest.TestCase):
    def test_persistent_projects_across_restarts(self):  # verbatim
        db = os.path.join(tempfile.mkdtemp(), "proj.sqlite")
        p1 = ProjectStore(db)
        p1.set_active("cli", "roadmap")
        p1.append_message("roadmap", "user", "remember milestone A")
        p1.append_message("roadmap", "assistant", "noted milestone A")
        p2 = ProjectStore(db)
        self.assertEqual(p2.get_active("cli"), "roadmap")
        msgs = p2.messages("roadmap")
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["content"], "remember milestone A")

    def test_rejects_bad_project_names(self):
        p = ProjectStore(":memory:")
        for bad in ("", "../x", "a b", "x" * 65):
            with self.assertRaises(ValueError):
                p.create_or_open(bad)
        self.assertEqual(p.create_or_open("ok_name-1"), "ok_name-1")
        self.assertEqual([r["name"] for r in p.list_projects()], ["ok_name-1"])


class RecoveredStorageTest(unittest.TestCase):
    def test_publish_and_object_store(self):  # verbatim (storage part of test_p3_*)
        ws = Path(tempfile.mkdtemp())
        (ws / "index.html").write_text("<h1>Hi</h1>")
        os.environ["HARK_ENABLE_PUBLISH"] = "1"
        try:
            pub = publish_site(ws, "index.html", target_dir=str(ws / "out"))
            self.assertTrue(pub["ok"])
        finally:
            os.environ.pop("HARK_ENABLE_PUBLISH", None)

        obj = ObjectStoreAdapter(root_dir=tempfile.mkdtemp())
        meta = obj.put_bytes("large_log", b"line\n" * 100)
        self.assertEqual(obj.get_bytes(meta["path"]), b"line\n" * 100)

    def test_publish_off_by_default_and_confined(self):
        os.environ.pop("HARK_ENABLE_PUBLISH", None)
        self.assertFalse(publish_enabled())
        ws = Path(tempfile.mkdtemp()).resolve()
        self.assertFalse(publish_site(ws, "index.html")["ok"])
        os.environ["HARK_ENABLE_PUBLISH"] = "1"
        try:
            with self.assertRaises(ValueError):
                publish_site(ws, "../../etc/passwd", target_dir=str(ws / "out"))
        finally:
            os.environ.pop("HARK_ENABLE_PUBLISH", None)
        obj = ObjectStoreAdapter(root_dir=tempfile.mkdtemp())
        with self.assertRaises(ValueError):
            obj.get_bytes("/etc/passwd")


if __name__ == "__main__":
    unittest.main()
