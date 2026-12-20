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
        # The voice note is saved and routed through media understanding; with no
        # HARK_STT_API_KEY it says so honestly and invents no transcript.
        os.environ.pop("HARK_STT_API_KEY", None)
        self.assertIn("Saved to workspace", gw.sent[-1]["text"])
        self.assertIn("transcription not configured", gw.sent[-1]["text"])
        self.assertNotIn("Transcript", gw.sent[-1]["text"])

    def test_document_text_extracted(self):
        import urllib.request
        gw = FakeGW()

        class FakeFile:
            def read(self, *a):
                return b"hello honey bees"

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda *a, **k: FakeFile()
        try:
            gw.handle_message({"chat": {"id": 111}, "from": {"id": 111}, "message_id": 13,
                               "document": {"file_id": "d1", "file_name": "notes.txt"}})
        finally:
            urllib.request.urlopen = orig
        self.assertIn("Extracted text", gw.sent[-1]["text"])
        self.assertIn("honey bees", gw.sent[-1]["text"])


class WebAppDataTest(unittest.TestCase):
    def _msg(self, uid, data):
        import json
        return {"chat": {"id": 111}, "from": {"id": uid}, "message_id": 30,
                "web_app_data": {"data": json.dumps(data), "button_text": "Send"}}

    def setUp(self):
        self._env = {k: os.environ.get(k) for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS")}
        os.environ["TELEGRAM_BOT_TOKEN"] = "123:test"
        os.environ["TELEGRAM_ALLOWED_IDS"] = "111"

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_valid_init_data_queues_job(self):
        import json
        import time
        from agent.integrations.telegram_webapp import sign_init_data
        from agent.jobs import JobStore
        gw = FakeGW()
        init = sign_init_data({"auth_date": str(int(time.time())), "query_id": "q1",
                               "user": json.dumps({"id": 111})}, "123:test")
        gw.handle_message(self._msg(111, {"skill": "SEO audit", "initData": init}))
        self.assertIn("Queued skill 'SEO audit'", gw.sent[-1]["text"])
        agent = gw._agent(111)
        tasks = [j for j in JobStore(agent.memory).pending()
                 if "SEO audit" in json.dumps(j)]
        self.assertTrue(tasks)

    def test_forged_or_missing_init_data_refused(self):
        import json
        import time
        from agent.integrations.telegram_webapp import sign_init_data
        gw = FakeGW()
        gw.handle_message(self._msg(111, {"skill": "SEO audit"}))
        self.assertIn("Not queued", gw.sent[-1]["text"])
        forged = sign_init_data({"auth_date": str(int(time.time())),
                                 "user": json.dumps({"id": 111})}, "999:other-bot")
        gw.handle_message(self._msg(111, {"skill": "SEO audit", "initData": forged}))
        self.assertIn("HMAC mismatch", gw.sent[-1]["text"])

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
