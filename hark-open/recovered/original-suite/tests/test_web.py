import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent.core import Agent
from agent.jobs import JobStore
from agent.memory import Memory
from agent.web import Backend, make_handler, load_catalog, CATALOG_STATUSES

TOKEN = "t0ken-for-tests"


def say(t):
    return NS(content=t, tool_calls=None)


class FakeLLM:
    model = "fake-model"

    def __init__(self, script):
        self.script = list(script)

    def chat(self, messages, tools=None, model=None):
        return self.script.pop(0) if self.script else say("ok")


class WebApiTests(unittest.TestCase):
    def start(self, script, origin="", enable_runner=False):
        os.environ["HARK_PLUGINS_DIR"] = tempfile.mkdtemp()
        agent = Agent(llm=FakeLLM(script), memory=Memory(":memory:"), workspace=tempfile.mkdtemp(), auto_fetch=False)
        self.be = Backend(agent=agent, jobs=JobStore(":memory:"), token=TOKEN, enable_runner=enable_runner)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.be, origin))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"

    def tearDown(self):
        if getattr(self, "be", None) and self.be.runner:
            self.be.runner.stop()
        if getattr(self, "srv", None):
            self.srv.shutdown()
            self.srv.server_close()

    def req(self, path, method="GET", body=None, token=TOKEN, headers=None, raw=None):
        h = dict(headers or {})
        if token:
            h["Authorization"] = "Bearer " + token
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.Request(self.url + path, data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"{}"), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}"), e.headers

    def test_auth_required_everywhere(self):
        self.start([])
        for p in ("/api/status", "/api/memory", "/api/jobs", "/api/catalog", "/api/plugins", "/api/approvals", "/api/projects"):
            self.assertEqual(self.req(p, token=None)[0], 401)
            self.assertEqual(self.req(p, token="wrong")[0], 401)

    def test_status_catalog_and_projects(self):
        self.start([say("hello proj")], enable_runner=False)
        code, d, h = self.req("/api/status")
        self.assertEqual(code, 200)
        self.assertFalse(d["executes_jobs"])
        self.assertEqual(h["X-Content-Type-Options"], "nosniff")
        cat = self.req("/api/catalog")[1]
        self.assertEqual(len(cat["skills"]), 103)
        for s in cat["skills"]:
            self.assertIn(s["status"], CATALOG_STATUSES)
        pcode, pd, _ = self.req("/api/projects", "POST", {"name": "alpha-proj"})
        self.assertEqual(pcode, 201)
        self.assertEqual(pd["project"], "alpha-proj")
        ccode, cd, _ = self.req("/api/chat", "POST", {"message": "ping", "project": "alpha-proj"})
        self.assertEqual(ccode, 200)
        self.assertEqual(cd["reply"], "hello proj")


if __name__ == "__main__":
    unittest.main()
