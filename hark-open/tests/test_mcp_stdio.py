"""MCP over stdio against the MOCK server tests/test_mcp_fake_server.py (offline)."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

from agent.mcp.audit import AuditLog
from agent.mcp.client import McpClient, result_text
from agent.mcp.protocol import (CONNECTED, ERROR, VERIFIED, McpProtocolError, McpRpcError,
                                McpTimeout, McpTransportError, McpValidationError)
from agent.mcp.transport import StdioTransport

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_mcp_fake_server.py")


class StdioBase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="mcp-stdio-")
        self.trace = os.path.join(self.dir, "trace.jsonl")
        self.notes = os.path.join(self.dir, "notes.txt")
        self.audit = AuditLog(os.path.join(self.dir, "audit.jsonl"))
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        shutil.rmtree(self.dir, True)

    def make(self, timeout=10, max_retries=2, **env):
        e = {"PATH": os.environ.get("PATH", ""), "FAKE_MCP_TRACE": self.trace,
             "FAKE_MCP_NOTES": self.notes}
        e.update(env)
        self.sleeps = []
        c = McpClient("fake", lambda: StdioTransport([sys.executable, FAKE], env=e),
                      timeout=timeout, max_retries=max_retries, audit=self.audit,
                      sleep=self.sleeps.append)
        self.clients.append(c)
        return c

    def traced(self):
        with open(self.trace) as f:
            return [json.loads(x) for x in f if x.strip()]


class LifecycleTest(StdioBase):
    def test_handshake_order_and_version(self):
        c = self.make().connect()
        self.assertEqual(c.state, CONNECTED)
        self.assertEqual(c.protocol_version, "2025-06-18")
        self.assertEqual(c.server_info["name"], "fake-mcp")
        c.list_tools()
        methods = [m["method"] for m in self.traced()]
        self.assertEqual(methods[:3], ["initialize", "notifications/initialized", "tools/list"])
        init = self.traced()[0]
        self.assertEqual(init["params"]["protocolVersion"], "2025-06-18")
        self.assertIn("clientInfo", init["params"])
        self.assertIsNone(self.traced()[1]["id"])  # notification carries no id

    def test_older_supported_version_accepted(self):
        c = self.make(FAKE_MCP_VERSION="2024-11-05").connect()
        self.assertEqual(c.protocol_version, "2024-11-05")

    def test_unsupported_version_disconnects(self):
        c = self.make(FAKE_MCP_VERSION="1999-01-01")
        with self.assertRaises(McpProtocolError):
            c.connect()
        self.assertEqual(c.state, ERROR)
        self.assertIsNone(c.transport)
        self.assertEqual(self.sleeps, [])  # incompatible: not retried

    def test_pagination_and_verified(self):
        c = self.make()
        names = [t["name"] for t in c.list_tools()]
        self.assertEqual(names, ["echo", "add", "write_note", "fail", "slow", "crash"])
        self.assertEqual(c.state, VERIFIED)
        cursors = [m["params"] and m["params"].get("cursor") for m in self.traced()
                   if m["method"] == "tools/list"]
        self.assertEqual(cursors, [None, "2", "4"])

    def test_server_ping_is_answered(self):
        c = self.make(FAKE_MCP_PING="1")
        self.assertEqual(len(c.list_tools()), 6)
        replies = [m for m in self.traced() if m["id"] == "srv-ping-1" and not m["method"]]
        self.assertEqual(replies[0]["result"], {})


class CallTest(StdioBase):
    def test_call_and_structured(self):
        c = self.make()
        res = c.call_tool("add", {"a": 2, "b": 40})
        self.assertEqual(result_text(res), "42")
        self.assertEqual(res["structuredContent"], {"sum": 42})

    def test_validation_blocks_before_send(self):
        c = self.make()
        c.list_tools()
        for bad in ({"a": 1}, {"a": "1", "b": 2}, {"a": 1, "b": 2, "c": 3}):
            with self.assertRaises(McpValidationError):
                c.call_tool("add", bad)
        with self.assertRaises(McpValidationError):
            c.call_tool("write_note", {"note": "x" * 51})
        self.assertNotIn("tools/call", [m["method"] for m in self.traced()])

    def test_tool_error_and_unknown(self):
        c = self.make()
        self.assertTrue(c.call_tool("fail", {})["isError"])
        with self.assertRaises(McpRpcError):
            c.call_tool("nope", {})
        with self.assertRaises(McpRpcError) as cm:
            c.request("resources/list")
        self.assertEqual(cm.exception.code, -32601)

    def test_timeout_sends_cancel_and_is_not_retried(self):
        c = self.make()
        c.list_tools()
        t0 = time.monotonic()
        with self.assertRaises(McpTimeout):
            c.call_tool("slow", {"seconds": 3}, timeout=0.5)
        self.assertLess(time.monotonic() - t0, 2.5)
        time.sleep(3)  # let the server finish sleeping and read the cancel
        cancels = [m for m in self.traced() if m["method"] == "notifications/cancelled"]
        self.assertEqual(len(cancels), 1)
        self.assertEqual(cancels[0]["params"]["reason"], "timeout")
        calls = [m for m in self.traced() if m["method"] == "tools/call"]
        self.assertEqual(len(calls), 1)

    def test_crash_mid_call_not_retried_then_reconnects(self):
        c = self.make()
        c.list_tools()
        with self.assertRaises(McpTransportError):
            c.call_tool("crash", {})
        self.assertEqual(len([m for m in self.traced() if m["method"] == "tools/call"]), 1)
        # next call reconnects with a fresh process and handshake
        self.assertEqual(result_text(c.call_tool("echo", {"text": "back"})), "back")
        self.assertEqual([m["method"] for m in self.traced()].count("initialize"), 2)

    def test_idempotent_list_reconnects_after_process_death(self):
        c = self.make()
        c.list_tools()
        c.transport.proc.kill()
        c.transport.proc.wait()
        time.sleep(0.2)
        self.assertEqual(len(c.list_tools(refresh=True)), 6)
        self.assertGreaterEqual(c.connects, 2)

    def test_start_failure_backoff(self):
        sleeps = []
        c = McpClient("bad", lambda: StdioTransport(["/nonexistent/mcp-binary"]),
                      max_retries=3, sleep=sleeps.append)
        with self.assertRaises(McpTransportError):
            c.connect()
        self.assertEqual(sleeps, [0.2, 0.4, 0.8])
        self.assertEqual(c.state, ERROR)

    def test_audit_has_no_raw_args(self):
        c = self.make()
        c.call_tool("echo", {"text": "secret-value-123"})
        rows = self.audit.read()
        events = [r["event"] for r in rows]
        self.assertIn("connect", events)
        self.assertIn("tools_list", events)
        call = [r for r in rows if r["event"] == "tool_call"][-1]
        self.assertEqual(call["outcome"], "ok")
        self.assertEqual(call["arg_keys"], ["text"])
        self.assertEqual(len(call["args_sha256"]), 64)
        with open(self.audit.path) as f:
            raw = f.read()
        self.assertNotIn('"text": "secret-value-123"', raw)


if __name__ == "__main__":
    unittest.main()
