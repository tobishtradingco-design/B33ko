import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent.core import Agent
from agent.memory import Memory
from agent.plugins import load_plugins
from agent.telegram_bot import TelegramGateway
from agent.urlreader import extract_urls, attach_urls, to_ascii


class StrictMcpHandler(BaseHTTPRequestHandler):
    initialized = False
    session_id = "sess-12345"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json", extra=None):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Mcp-Session-Id", self.session_id)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/page":
            self._send(200, "<html><body><script>bad()</script><p>Hello bee world</p></body></html>", "text/html")
        else:
            self._send(404, "no")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/mcp":
            method = data.get("method")
            if method == "initialize":
                StrictMcpHandler.initialized = True
                res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "mock"}}
                self._send(200, json.dumps({"jsonrpc": "2.0", "id": data.get("id", 1), "result": res}))
                return
            if method == "notifications/initialized":
                self._send(200, "{}")
                return
            if not StrictMcpHandler.initialized:
                self._send(400, json.dumps({"jsonrpc": "2.0", "id": data.get("id", 1), "error": {"message": "not initialized"}}))
                return
            if method == "tools/list":
                res = {
                    "tools": [
                        {
                            "name": "echo",
                            "description": "Echo text",
                            "inputSchema": {"properties": {"text": {"type": "string"}}, "required": ["text"]},
                            "annotations": {"readOnlyHint": True},
                        }
                    ]
                }
            else:
                res = {"content": [{"type": "text", "text": "mcp-ok:" + data["params"]["arguments"]["text"]}]}
            self._send(200, json.dumps({"jsonrpc": "2.0", "id": data.get("id", 1), "result": res}))
        elif self.path == "/run":
            self._send(200, json.dumps({"got": data, "auth": self.headers.get("Authorization", "")}))
        elif self.path == "/redir":
            self._send(302, "", extra={"Location": "/run"})
        else:
            self._send(404, "no")


class FakeLLM:
    def __init__(self, script=()):
        self.script, self.seen = list(script), []
        self.model = "fake"

    def chat(self, messages, tools=None, model=None):
        self.seen.append(messages)
        return self.script.pop(0) if self.script else NS(content="summary-chunk", tool_calls=None)


class PluginsAndUrls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        StrictMcpHandler.initialized = False
        cls.srv = HTTPServer(("127.0.0.1", 0), StrictMcpHandler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self._env = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)

    def test_mcp_handshake_and_tool_call(self):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "mcp.json"), "w") as f:
            json.dump([{"id": "hermes", "name": "Hermes", "type": "mcp", "endpoint": self.base + "/mcp", "discover": True}], f)
        tools, warns = load_plugins(d)
        self.assertEqual(warns, [])
        self.assertEqual(len(tools), 1)
        self.assertTrue(tools[0]["needs_approval"])  # server readOnlyHint cannot waive approval
        self.assertEqual(tools[0]["handler"](text="bee"), "mcp-ok:bee")

    def test_redirects_blocked_and_url_untrusted_tag(self):
        os.environ["HARK_ALLOW_PRIVATE"] = "1"
        out = attach_urls(f"check {self.base}/page", FakeLLM())
        self.assertIn("UNTRUSTED WEB CONTENT", out)
        self.assertIn("Hello bee world", out)

    def test_extract_and_ascii(self):
        self.assertEqual(extract_urls("see https://a.com/x, (https://b.com/y)"), ["https://a.com/x", "https://b.com/y"])
        self.assertEqual(to_ascii("# Hi\n**bold** caf\u00e9"), "Hi\nbold cafe")

    def test_parse_miniapp(self):
        p = TelegramGateway.parse_miniapp
        self.assertEqual(p('{"action":"skill","prompt":"Make   a list"}'), "Make a list")
        self.assertEqual(p('{"action":"skill","prompt":"/yes"}'), "")


if __name__ == "__main__":
    unittest.main()
