"""Tests for five-star quality evaluation and truth-labeled status classification."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent.rating_agent import classify_feature, evaluate_five_star, VALID_STATUSES


class RatingAgentTests(unittest.TestCase):
    def test_status_classification_honesty(self):
        s_local = classify_feature(implemented=True, tested_local=True)
        self.assertEqual(s_local, "TESTED")
        self.assertIn(s_local, VALID_STATUSES)

        s_live = classify_feature(implemented=True, tested_local=True, tested_live=True)
        self.assertEqual(s_live, "LIVE")

        s_cfg = classify_feature(implemented=True, missing_config=True)
        self.assertEqual(s_cfg, "CONFIGURATION REQUIRED")

        s_unavail = classify_feature(implemented=False, unavailable_env=True)
        self.assertEqual(s_unavail, "UNAVAILABLE")

        s_fail = classify_feature(implemented=True, tested_local=True, failed=True)
        self.assertEqual(s_fail, "FAILED")

    def test_five_star_report_tracks_unverified_live_services(self):
        report = evaluate_five_star(test_count=31, test_failures=0, live_external_verified=False)
        self.assertGreaterEqual(report.overall_stars, 4.7)
        self.assertTrue(len(report.unverified_live) >= 4)
        self.assertEqual(report.blockers, [])

    def test_mascot_and_site_files_exist(self):
        repo_root = Path(__file__).resolve().parents[2]
        self.assertTrue((repo_root / "b33ko-site/index.html").is_file())
        self.assertTrue((repo_root / "b33ko-site/app.html").is_file())


if __name__ == "__main__":
    unittest.main()
