"""Telegram WebApp.sendData backend: initData HMAC, allow-list, routing to JobStore."""
import json
import time
import unittest

from agent.integrations import telegram_webapp as tw
from agent.integrations.telegram_hooks import web_app_data_reply
from agent.jobs import JobStore
from agent.memory import Memory

TOKEN = "4242:TESTTOKEN"


def init_data(uid=7, auth=None, token=TOKEN, extra=None):
    f = {"auth_date": str(auth or int(time.time())), "query_id": "AAQ1",
         "user": json.dumps({"id": uid, "first_name": "K"})}
    f.update(extra or {})
    return tw.sign_init_data(f, token)


class InitDataTest(unittest.TestCase):
    def test_valid_and_tampered(self):
        good = init_data()
        self.assertEqual(tw.validate_init_data(good, TOKEN)["user"]["id"], 7)
        with self.assertRaises(tw.WebAppError):
            tw.validate_init_data(good.replace("AAQ1", "AAQ2"), TOKEN)
        with self.assertRaises(tw.WebAppError):
            tw.validate_init_data(init_data(token="9999:OTHER"), TOKEN)
        with self.assertRaises(tw.WebAppError):
            tw.validate_init_data(init_data(auth=int(time.time()) - 200000), TOKEN)
        with self.assertRaises(tw.WebAppError):
            tw.validate_init_data("auth_date=1&user=x", TOKEN)

    def test_known_vector_shape(self):
        # data-check-string is sorted key=value joined by \n; key = HMAC("WebAppData", token)
        import hashlib
        import hmac
        f = {"auth_date": "1700000000", "query_id": "Q", "user": '{"id":1}'}
        dcs = "auth_date=1700000000\nquery_id=Q\nuser={\"id\":1}"
        key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        h = hmac.new(key, dcs.encode(), hashlib.sha256).hexdigest()
        self.assertIn("hash=" + h, tw.sign_init_data(f, TOKEN))
        self.assertEqual(tw.validate_init_data(tw.sign_init_data(f, TOKEN), TOKEN,
                                               now=1700000100)["query_id"], "Q")


class HandlerTest(unittest.TestCase):
    def setUp(self):
        self.mem = Memory(":memory:")
        self.jobs = JobStore(self.mem)
        self.h = tw.WebAppDataHandler(self.jobs.add, bot_token=TOKEN, allowed="7")

    def test_http_route_queues_job_idempotently(self):
        body = json.dumps({"initData": init_data(), "data": json.dumps({"skill": "Daily brief"})})
        code, res = self.h.handle_http(body.encode())
        self.assertEqual(code, 200)
        job = self.jobs.get(res["queued"])
        payload = json.loads(job["payload"])
        self.assertEqual(payload["source"], "telegram_webapp")
        self.assertIn("Daily brief", payload["task"])
        self.assertEqual(self.h.handle_http(body.encode())[1]["queued"], res["queued"])

    def test_rejects_non_owner_bad_hmac_bad_skill_empty_allowlist(self):
        b = json.dumps({"initData": init_data(uid=8), "data": '{"skill":"x"}'})
        self.assertEqual(self.h.handle_http(b.encode())[0], 403)
        b = json.dumps({"initData": init_data() + "0", "data": '{"skill":"x"}'})
        self.assertEqual(self.h.handle_http(b.encode())[0], 403)
        b = json.dumps({"initData": init_data(), "data": '{"skill":"<script>"}'})
        self.assertEqual(self.h.handle_http(b.encode())[0], 403)
        empty = tw.WebAppDataHandler(self.jobs.add, bot_token=TOKEN, allowed="")
        b = json.dumps({"initData": init_data(), "data": '{"skill":"x"}'})
        self.assertIn("default deny", empty.handle_http(b.encode())[1]["error"])
        self.assertEqual(self.jobs.pending(), [])

    def test_update_path_sender_must_match(self):
        msg = {"from": {"id": 7}, "chat": {"id": 7}, "web_app_data": {
            "data": json.dumps({"skill": "SEO audit", "initData": init_data()})}}
        self.assertTrue(self.h.handle_update(msg)["ok"])
        msg["from"]["id"] = 9
        self.assertFalse(self.h.handle_update(msg)["ok"])
        nohmac = {"from": {"id": 7}, "web_app_data": {"data": '{"skill":"x"}'}}
        self.assertFalse(self.h.handle_update(nohmac)["ok"])
        self.assertIsNone(self.h.handle_update({"text": "hi"}))

    def test_hook_reply(self):
        msg = {"from": {"id": 7}, "web_app_data": {
            "data": json.dumps({"skill": "SEO audit", "initData": init_data()})}}
        self.assertIn("Queued skill 'SEO audit'", web_app_data_reply(msg, self.mem, self.h))
        self.assertIsNone(web_app_data_reply({"text": "x"}, self.mem, self.h))


if __name__ == "__main__":
    unittest.main()
