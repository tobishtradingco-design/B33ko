try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import unittest
from agent.telegram_bot import TelegramGateway, DEEPLINKS


class FakeGW(TelegramGateway):
    def __init__(self):
        super().__init__(token="x", allowed="111")
        self.sent = []
        self.files = {}

    def api(self, method, **params):
        if method == "sendMessage":
            self.sent.append(params)
            return {"ok": True}
        if method == "getFile":
            return {"result": {"file_path": "docs/f.pdf"}}
        if method == "answerCallbackQuery":
            return {"ok": True}
        raise AssertionError(method)


class DeeplinkTest(unittest.TestCase):
    def test_all_deeplinks_greet(self):
        gw = FakeGW()
        for payload in list(DEEPLINKS) + ["unknown-payload"]:
            gw.handle_message({"chat": {"id": 111}, "from": {"id": 111},
                               "message_id": 1, "text": f"/start {payload}"})
        self.assertEqual(len(gw.sent), len(DEEPLINKS) + 1)
        self.assertIn("bee", gw.sent[0]["text"])

    def test_allow_list_enforced(self):
        gw = FakeGW()
        gw.handle_message({"chat": {"id": 999}, "from": {"id": 999},
                           "message_id": 2, "text": "hi"})
        self.assertEqual(gw.sent, [])

    def test_refuses_without_allowlist(self):
        with self.assertRaises(SystemExit):
            TelegramGateway(token="x", allowed="")


class CallbackTest(unittest.TestCase):
    def test_yes_no_resolve(self):
        import threading
        gw = FakeGW()
        ev = threading.Event()
        box = {}
        gw.pending[111] = (ev, box)
        gw.handle_callback({"id": "q", "message": {"chat": {"id": 111}}, "data": "yes"})
        self.assertTrue(box["ok"])


class ProjectThreadTest(unittest.TestCase):
    def test_project_command(self):
        gw = FakeGW()
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111},
                           "message_id": 3, "text": "/project alpha"})
        self.assertEqual(gw.projects[111], "alpha")
        self.assertIn("alpha", gw.sent[-1]["text"])


class MediaTest(unittest.TestCase):
    def test_document_saved_confined(self):
        import urllib.request
        gw = FakeGW()

        class FakeFile:
            def read(self, *a):
                return b"PDFDATA"

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeFile()
        try:
            gw.handle_message({"chat": {"id": 111}, "from": {"id": 111}, "message_id": 9,
                               "document": {"file_id": "f1"}})
        finally:
            urllib.request.urlopen = orig
        self.assertIn("workspace", gw.sent[-1]["text"])

    def test_voice_notice(self):
        import urllib.request
        gw = FakeGW()

        class FakeFile:
            def read(self, *a):
                return b"OGG"

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeFile()
        try:
            gw.handle_message({"chat": {"id": 111}, "from": {"id": 111}, "message_id": 10,
                               "voice": {"file_id": "v1"}})
        finally:
            urllib.request.urlopen = orig
        self.assertIn("UNSUPPORTED here", gw.sent[-1]["text"])

    def test_unsupported_type_notice(self):
        gw = FakeGW()
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111}, "message_id": 11,
                           "sticker": {"file_id": "s"}})
        self.assertIn("Unsupported", gw.sent[-1]["text"])


class TopicsTest(unittest.TestCase):
    def test_thread_id_propagated(self):
        gw = FakeGW()
        gw.handle_message({"chat": {"id": 111}, "from": {"id": 111}, "message_id": 12,
                           "message_thread_id": 5, "text": "/start"})
        self.assertEqual(gw.sent[-1].get("message_thread_id"), 5)


if __name__ == "__main__":
    unittest.main()
