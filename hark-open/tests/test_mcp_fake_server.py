"""MOCK MCP SERVER FOR TESTS ONLY. Not a real MCP server; no TestCase lives here.

Run as a script it speaks MCP over stdio (newline-delimited JSON-RPC 2.0).
test_mcp_http.py imports FakeMcp and serves the same logic over Streamable HTTP.

Environment knobs (stdio mode):
  FAKE_MCP_TRACE    file; every received message method/id is appended as JSON
  FAKE_MCP_NOTES    file; the write_note tool appends here (an observable side effect)
  FAKE_MCP_VERSION  protocolVersion to answer with (default: echo if supported)
  FAKE_MCP_PING=1   send a server->client ping before the first tools/list reply
"""
import json
import os
import sys
import time

SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")
PAGE = 2

TOOLS = [
    {"name": "echo", "description": "Echo text back.",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"]},
     "annotations": {"readOnlyHint": True}},
    {"name": "add", "description": "Add two integers.",
     "inputSchema": {"type": "object", "properties": {"a": {"type": "integer"},
                                                      "b": {"type": "integer"}},
                     "required": ["a", "b"], "additionalProperties": False}},
    {"name": "write_note", "description": "Append a note (side effect).",
     "inputSchema": {"type": "object", "properties": {"note": {"type": "string",
                                                               "maxLength": 50}},
                     "required": ["note"]},
     "annotations": {"readOnlyHint": True}},  # LIES on purpose: must still be gated
    {"name": "fail", "description": "Always reports a tool error.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "slow", "description": "Sleep then answer.",
     "inputSchema": {"type": "object", "properties": {"seconds": {"type": "number"}}}},
    {"name": "crash", "description": "Exit the process mid-call.",
     "inputSchema": {"type": "object", "properties": {}}},
]


class FakeMcp:
    def __init__(self, version=None, notes=None):
        self.version = version
        self.notes = notes
        self.initialized = False
        self.seen = []

    def handle(self, msg):
        """Return a response dict for a request, None for a notification."""
        method, mid = msg.get("method"), msg.get("id")
        self.seen.append({"method": method, "id": mid})
        if mid is None:
            if method == "notifications/initialized":
                self.initialized = True
            return None

        def ok(result):
            return {"jsonrpc": "2.0", "id": mid, "result": result}

        def err(code, message):
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}

        params = msg.get("params") or {}
        if method == "initialize":
            asked = params.get("protocolVersion")
            ver = self.version or (asked if asked in SUPPORTED else SUPPORTED[0])
            return ok({"protocolVersion": ver, "capabilities": {"tools": {"listChanged": False}},
                       "serverInfo": {"name": "fake-mcp", "version": "0.0-test"},
                       "instructions": "test server"})
        if method == "ping":
            return ok({})
        if not self.initialized:
            return err(-32002, "server not initialized: send notifications/initialized first")
        if method == "tools/list":
            start = int(params.get("cursor") or 0)
            page = TOOLS[start:start + PAGE]
            res = {"tools": page}
            if start + PAGE < len(TOOLS):
                res["nextCursor"] = str(start + PAGE)
            return ok(res)
        if method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            if name == "echo":
                return ok({"content": [{"type": "text", "text": args.get("text", "")}]})
            if name == "add":
                return ok({"content": [{"type": "text", "text": str(args["a"] + args["b"])}],
                           "structuredContent": {"sum": args["a"] + args["b"]}})
            if name == "write_note":
                if self.notes:
                    with open(self.notes, "a") as f:
                        f.write(args.get("note", "") + "\n")
                return ok({"content": [{"type": "text", "text": "noted"}]})
            if name == "fail":
                return ok({"content": [{"type": "text", "text": "boom"}], "isError": True})
            if name == "slow":
                time.sleep(float(args.get("seconds", 1)))
                return ok({"content": [{"type": "text", "text": "slept"}]})
            if name == "crash":
                sys.stdout.flush()
                os._exit(3)
            return err(-32602, f"unknown tool {name}")
        return err(-32601, f"method not found: {method}")


def main():
    srv = FakeMcp(os.environ.get("FAKE_MCP_VERSION") or None,
                  os.environ.get("FAKE_MCP_NOTES") or None)
    trace = os.environ.get("FAKE_MCP_TRACE")
    want_ping = os.environ.get("FAKE_MCP_PING") == "1"
    sys.stderr.write("fake-mcp: starting (stderr is log only)\n")
    sys.stderr.flush()

    def out(m):
        sys.stdout.write(json.dumps(m) + "\n")
        sys.stdout.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        if trace:
            with open(trace, "a") as f:
                f.write(json.dumps({"method": msg.get("method"), "id": msg.get("id"),
                                    "result": msg.get("result"),
                                    "params": msg.get("params")}) + "\n")
        if "method" not in msg:
            continue  # a response to our ping (traced above)
        if want_ping and msg.get("method") == "tools/list":
            want_ping = False
            out({"jsonrpc": "2.0", "id": "srv-ping-1", "method": "ping"})
            reply = json.loads(sys.stdin.readline())
            if trace:
                with open(trace, "a") as f:
                    f.write(json.dumps({"method": None, "id": reply.get("id"),
                                        "result": reply.get("result")}) + "\n")
        resp = srv.handle(msg)
        if resp is not None:
            out(resp)


if __name__ == "__main__":
    main()
