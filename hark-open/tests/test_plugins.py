try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import io
import json
import os
import tempfile
import unittest
from agent.plugins import McpSessionClient, PluginRegistry


class FakeResp:
    def __init__(self, payload, headers=None):
        self._payload = payload
        self.headers = headers or {}
    def read(self):
        return json.dumps(self._payload).encode()
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


class StrictMockServer:
    """Rejects any call before initialize; records headers."""
    def __init__(self):
        self.inited = False
        self.seen = []

    def __call__(self, req, timeout=None):
        body = json.loads(req.data.decode())
        self.seen.append(dict(req.header_items()))
        if body.get("method") == "initialize":
            self.inited = True
            return FakeResp({"result": {}}, {"Mcp-Session-Id": "sess-1"})
        if body.get("method") == "notifications/initialized":
            return FakeResp({})
        if not self.inited:
            raise ValueError("server rejected uninitialized call")
        if body.get("method") == "tools/list":
            return FakeResp({"result": {"tools": [{"name": "t"}]}})
        if body.get("method") == "tools/call":
            return FakeResp({"result": {"ok": True, "args": body["params"]}})
        raise ValueError("unknown method")


class McpSessionTest(unittest.TestCase):
    def test_full_lifecycle(self):
        srv = StrictMockServer()
        c = McpSessionClient("http://mock/mcp", opener=srv)
        c.initialize()
        self.assertEqual(c.session_id, "sess-1")
        self.assertIn("tools", c.list_tools()["result"])
        r = c.call_tool("t", {"a": "1"})
        self.assertTrue(r["result"]["ok"])
        # protocol-version header sent on every call
        for h in srv.seen:
            self.assertEqual(h.get("Mcp-protocol-version"), "2024-11-05")
        # session id sent after initialize
        self.assertEqual(srv.seen[-1].get("Mcp-session-id"), "sess-1")

    def test_rejects_uninitialized(self):
        from agent.mcp_client import McpNotReady
        srv = StrictMockServer()
        # call _rpc directly to simulate a client skipping initialize
        c = McpSessionClient("http://mock/mcp", opener=srv)
        with self.assertRaises(McpNotReady):
            c._rpc("tools/list")


class ManifestTest(unittest.TestCase):
    def _write(self, items):
        p = os.path.join(tempfile.mkdtemp(), "m.json")
        json.dump(items, open(p, "w"))
        return p

    def test_local_http_mcp_and_disabled_without_endpoint(self):
        p = self._write([
            {"id": "m1", "type": "mcp", "endpoint": "http://x/mcp", "enabled": True,
             "tools": [{"name": "mt", "params": ["q"]}]},
            {"id": "h1", "type": "http", "endpoint_env": "NOPE_MISSING_X", "enabled": True,
             "tools": [{"name": "ht", "params": ["q"]}]},
            {"id": "off", "type": "http", "endpoint": "http://y", "enabled": False,
             "tools": [{"name": "ot", "params": []}]},
        ])
        reg = PluginRegistry(p)
        self.assertTrue(reg.has("mt"))
        self.assertFalse(reg.has("ht"))  # endpoint env missing
        self.assertFalse(reg.has("ot"))  # not enabled
        # remote servers cannot waive approval: default True
        self.assertTrue(reg.meta("mt")["needs_approval"])

    def test_only_manifest_declares_approval(self):
        p = self._write([
            {"id": "m1", "type": "mcp", "endpoint": "http://x/mcp", "enabled": True,
             "tools": [{"name": "safe", "params": [], "needs_approval": False}]},
        ])
        reg = PluginRegistry(p)
        self.assertFalse(reg.meta("safe")["needs_approval"])


if __name__ == "__main__":
    unittest.main()
