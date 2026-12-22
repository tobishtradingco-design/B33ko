"""MCP Streamable HTTP against a MOCK local server (127.0.0.1, offline).

The mock reuses FakeMcp from test_mcp_fake_server.py and adds the HTTP rules:
session ids, MCP-Protocol-Version header checks, JSON or SSE replies, 202 for
notifications, 404 for unknown sessions, 401 without the bearer token, DELETE."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import shutil
import socket
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from .test_mcp_fake_server import FakeMcp
except ImportError:
    from test_mcp_fake_server import FakeMcp

from agent.mcp.audit import AuditLog
from agent.mcp.client import McpClient, result_text
from agent.mcp.protocol import (AUTH_REQUIRED, ERROR, VERIFIED, McpAuthRequired,
                                McpTimeout, McpTransportError)
from agent.mcp.transport import HttpTransport, iter_sse


class FakeHttp(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, notes):
        super().__init__(("127.0.0.1", 0), Handler)
        self.notes = notes
        self.sessions = {}
        self.versions = {}
        self.mode = "json"
        self.token = None
        self.log = []            # (verb, method, session, protocol header)
        self.lock = threading.Lock()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}/mcp"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="application/json", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        if body:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _auth_ok(self):
        tok = self.server.token
        return not tok or self.headers.get("Authorization") == f"Bearer {tok}"

    def do_DELETE(self):
        sid = self.headers.get("Mcp-Session-Id")
        with self.server.lock:
            self.server.log.append(("DELETE", None, sid,
                                    self.headers.get("MCP-Protocol-Version")))
            self.server.sessions.pop(sid, None)
        self._send(200)

    def do_POST(self):
        s = self.server
        if not self._auth_ok():
            return self._send(401, b'{"error":"unauthorized"}')
        msg = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        sid = self.headers.get("Mcp-Session-Id")
        pver = self.headers.get("MCP-Protocol-Version")
        accept = self.headers.get("Accept", "")
        with s.lock:
            s.log.append(("POST", msg.get("method"), sid, pver))
        if "application/json" not in accept or "text/event-stream" not in accept:
            return self._send(406)
        if msg.get("method") == "initialize":
            fake = FakeMcp(notes=s.notes)
            resp = fake.handle(msg)
            new = uuid.uuid4().hex
            with s.lock:
                s.sessions[new] = fake
                s.versions[new] = resp["result"]["protocolVersion"]
            return self._send(200, json.dumps(resp).encode(), headers={"Mcp-Session-Id": new})
        if not sid:
            return self._send(400, b'{"error":"missing session"}')
        with s.lock:
            fake = s.sessions.get(sid)
        if fake is None:
            return self._send(404, b'{"error":"unknown session"}')
        if pver != s.versions[sid]:
            return self._send(400, b'{"error":"bad MCP-Protocol-Version"}')
        if "method" not in msg:  # client's reply to our ping
            return self._send(202)
        resp = fake.handle(msg)
        if resp is None:
            return self._send(202)
        if s.mode == "sse":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            events = [": keep-alive\n\n",
                      "event: message\ndata: " + json.dumps(
                          {"jsonrpc": "2.0", "method": "notifications/message",
                           "params": {"level": "info", "data": "working"}}) + "\n\n",
                      "data: " + json.dumps({"jsonrpc": "2.0", "id": "srv-1",
                                             "method": "ping"}) + "\n\n",
                      "id: ev-9\ndata: " + json.dumps(resp) + "\n\n"]
            for e in events:
                self.wfile.write(e.encode())
                self.wfile.flush()
            self.close_connection = True
            return
        self._send(200, json.dumps(resp).encode())


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="mcp-http-")
        self.notes = os.path.join(self.dir, "notes.txt")
        self.srv = FakeHttp(self.notes)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.dir, True)

    def make(self, url=None, headers=None, timeout=5, max_retries=2):
        self.sleeps = []
        c = McpClient("web", lambda: HttpTransport(url or self.srv.url, headers=headers),
                      timeout=timeout, max_retries=max_retries,
                      audit=AuditLog(os.path.join(self.dir, "audit.jsonl")),
                      sleep=self.sleeps.append)
        self.clients.append(c)
        return c

    def posts(self, method):
        return [r for r in self.srv.log if r[0] == "POST" and r[1] == method]

    def test_json_lifecycle_session_and_headers(self):
        c = self.make()
        self.assertEqual(len(c.list_tools()), 6)
        self.assertEqual(c.state, VERIFIED)
        sid = c.session_id
        self.assertTrue(sid)
        init = self.posts("initialize")[0]
        self.assertIsNone(init[2])  # no session id before initialize
        for r in self.posts("notifications/initialized") + self.posts("tools/list"):
            self.assertEqual(r[2], sid)
            self.assertEqual(r[3], "2025-06-18")
        self.assertEqual(result_text(c.call_tool("add", {"a": 1, "b": 2})), "3")

    def test_sse_reply_notifications_and_ping(self):
        c = self.make()
        c.list_tools()
        self.srv.mode = "sse"
        self.assertEqual(result_text(c.call_tool("echo", {"text": "hi"})), "hi")
        self.assertEqual(c.transport.notifications[-1]["method"], "notifications/message")
        replies = [r for r in self.srv.log if r[0] == "POST" and r[1] is None]
        self.assertEqual(len(replies), 1)  # the client answered the server's ping

    def test_session_expiry_reconnects_and_retries_once(self):
        c = self.make()
        c.list_tools()
        old = c.session_id
        with self.srv.lock:
            self.srv.sessions.clear()  # server forgets every session
        self.assertEqual(result_text(c.call_tool("write_note", {"note": "once"})), "noted")
        self.assertNotEqual(c.session_id, old)
        self.assertEqual(len(self.posts("initialize")), 2)
        with open(self.notes) as f:
            self.assertEqual(f.read(), "once\n")  # executed exactly once

    def test_auth_required(self):
        self.srv.token = "t0ken"
        c = self.make()
        with self.assertRaises(McpAuthRequired):
            c.connect()
        self.assertEqual(c.state, AUTH_REQUIRED)
        self.assertEqual(self.sleeps, [])
        ok = self.make(headers={"Authorization": "Bearer t0ken"})
        self.assertEqual(len(ok.list_tools()), 6)

    def test_close_deletes_session(self):
        c = self.make()
        c.connect()
        sid = c.session_id
        c.close()
        self.assertIn(("DELETE", None, sid, "2025-06-18"), self.srv.log)
        self.assertNotIn(sid, self.srv.sessions)

    def test_unreachable_backoff_then_error(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        c = self.make(url=f"http://127.0.0.1:{port}/mcp", max_retries=2)
        with self.assertRaises(McpTransportError):
            c.connect()
        self.assertEqual(self.sleeps, [0.2, 0.4])
        self.assertEqual(c.state, ERROR)
        self.assertIn("cannot reach", c.last_error)

    def test_timeout(self):
        c = self.make()
        c.list_tools()
        with self.assertRaises(McpTimeout):
            c.call_tool("slow", {"seconds": 2}, timeout=0.5)

    def test_sse_parser(self):
        lines = iter([b": c\n", b"data: a\n", b"data: b\n", b"\n", b"event: x\n",
                      b"data:c\n", b"\n", b""])
        self.assertEqual(list(iter_sse(lambda: next(lines))), ["a\nb", "c"])

    def test_rejects_non_http_url(self):
        with self.assertRaises(ValueError):
            HttpTransport("file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
