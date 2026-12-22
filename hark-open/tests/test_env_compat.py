import os, unittest
from unittest import mock
from agent import env_compat as ec

class EnvCompatTests(unittest.TestCase):
    def test_canonical_wins(self):
        with mock.patch.dict(os.environ, {"TELEGRAM_ALLOWED_IDS": "1,2", "TELEGRAM_ALLOWED_USER_IDS": "9"}, clear=False):
            self.assertEqual(ec.parse_allowed_ids(), {1, 2})
    def test_legacy_alias(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TELEGRAM_ALLOWED")}
        env["TELEGRAM_ALLOWED_USER_IDS"] = "7, x ,8"
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(ec.parse_allowed_ids(), {7, 8})
    def test_fail_closed(self):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("TELEGRAM_ALLOWED")}
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SystemExit):
                ec.require_allowed_ids()

if __name__ == "__main__":
    unittest.main()
