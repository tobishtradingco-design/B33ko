"""MCP client: lifecycle, tool discovery, validated tool calls, safe reconnect.

Lifecycle (spec order):
  1. initialize: offer LATEST_VERSION, empty client capabilities, clientInfo.
  2. negotiate: accept the server's protocolVersion only if it is in
     SUPPORTED_VERSIONS; otherwise disconnect with McpProtocolError.
  3. session id: HTTP transport captures Mcp-Session-Id and echoes it.
  4. notifications/initialized is sent before any other request.
  5. tools/list follows nextCursor until exhausted (bounded, loop-guarded).
  6. tools/call validates arguments against the tool's inputSchema first.
  7. JSON-RPC errors raise McpRpcError; tool-level failures come back isError=true.
  8. timeouts raise McpTimeout and send notifications/cancelled.
  9. reconnect: exponential backoff. Idempotent methods (initialize, tools/list) are
     retried after any transport failure; tools/call is retried ONLY when the request
     provably never reached the server (send failure, HTTP 404 session expiry).
 10. every call is recorded in the audit log."""
import itertools
import threading
import time

from . import schema
from .audit import AuditLog, digest
from .protocol import (AUTH_REQUIRED, CLIENT_INFO, CONNECTED, CONNECTING, DISCONNECTED,
                       ERROR, LATEST_VERSION, SUPPORTED_VERSIONS, VERIFIED, McpAuthRequired,
                       McpError, McpProtocolError, McpRpcError, McpTimeout,
                       McpTransportError, McpValidationError)

MAX_PAGES = 100


def result_text(result, limit=None):
    """Flatten a tools/call result into text for the agent."""
    parts = []
    for c in (result or {}).get("content") or []:
        t = c.get("type") if isinstance(c, dict) else None
        if t == "text":
            parts.append(str(c.get("text", "")))
        elif t in ("image", "audio"):
            parts.append(f"[{t} {c.get('mimeType', '')}, {len(c.get('data') or '')} b64 chars]")
        elif t == "resource_link":
            parts.append(f"[resource {c.get('uri', '')}]")
        elif t == "resource":
            r = c.get("resource") or {}
            parts.append(r.get("text") or f"[resource {r.get('uri', '')}]")
        elif c is not None:
            parts.append(str(c))
    if not parts and (result or {}).get("structuredContent") is not None:
        import json
        parts.append(json.dumps(result["structuredContent"], default=str))
    out = "\n".join(parts)
    return out[:limit] if limit else out


class McpClient:
    def __init__(self, name, transport_factory, timeout=30.0, max_retries=3,
                 backoff_base=0.2, backoff_cap=5.0, sleep=time.sleep, audit=None):
        self.name = name
        self.factory = transport_factory
        self.timeout = float(timeout)
        self.max_retries = int(max_retries)
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.sleep = sleep
        self.audit = audit or AuditLog()
        self.transport = None
        self.state = DISCONNECTED
        self.protocol_version = None
        self.server_info = {}
        self.server_capabilities = {}
        self.instructions = ""
        self.last_error = ""
        self.connects = 0
        self._tools = None
        self._ids = itertools.count(1)
        self._lock = threading.RLock()

    # ------------------------------------------------------------ connection
    @property
    def session_id(self):
        return getattr(self.transport, "session_id", None)

    def _alive(self):
        return bool(self.transport) and bool(self.transport.alive) and self.state in (
            CONNECTED, VERIFIED)

    def _drop(self):
        t, self.transport = self.transport, None
        if t:
            try:
                t.close()
            except Exception:
                pass

    def _handshake(self):
        self.state = CONNECTING
        self.transport = self.factory()
        self.transport.open()
        resp = self.transport.request(
            {"jsonrpc": "2.0", "id": next(self._ids), "method": "initialize",
             "params": {"protocolVersion": LATEST_VERSION, "capabilities": {},
                        "clientInfo": dict(CLIENT_INFO)}}, self.timeout)
        if "error" in resp:
            e = resp["error"] or {}
            raise McpRpcError(e.get("code"), e.get("message", ""), e.get("data"))
        res = resp.get("result") or {}
        ver = res.get("protocolVersion")
        if ver not in SUPPORTED_VERSIONS:
            raise McpProtocolError(f"server protocol version {ver!r} not supported "
                                   f"(client supports {', '.join(SUPPORTED_VERSIONS)})")
        self.protocol_version = ver
        if hasattr(self.transport, "protocol_version"):
            self.transport.protocol_version = ver
        self.server_info = res.get("serverInfo") or {}
        self.server_capabilities = res.get("capabilities") or {}
        self.instructions = res.get("instructions") or ""
        self.transport.notify({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.state = CONNECTED
        self.connects += 1
        self.audit.record("connect", server=self.name, protocol=ver,
                          server_info=self.server_info,
                          session=bool(self.session_id), attempt=self.connects)

    def connect(self):
        """Connect (or reconnect) with exponential backoff. Idempotent."""
        with self._lock:
            if self._alive():
                return self
            last = None
            for attempt in range(self.max_retries + 1):
                if attempt:
                    self.sleep(min(self.backoff_cap, self.backoff_base * (2 ** (attempt - 1))))
                self._drop()
                try:
                    self._handshake()
                    self.last_error = ""
                    return self
                except McpAuthRequired as e:
                    self._drop()
                    self._fail(AUTH_REQUIRED, e)
                    raise
                except (McpProtocolError, McpRpcError) as e:
                    self._drop()  # incompatible server: retrying will not help
                    self._fail(ERROR, e)
                    raise
                except (McpTransportError, McpTimeout) as e:
                    last = e
                    self.audit.record("connect_failed", server=self.name,
                                      attempt=attempt + 1, error=str(e)[:300])
            self._drop()
            self._fail(ERROR, last)
            raise last

    def _fail(self, state, exc):
        self.state = state
        self.last_error = str(exc)[:500]

    def close(self):
        with self._lock:
            self._drop()
            self.state = DISCONNECTED
            self._tools = None

    # ------------------------------------------------------------ rpc
    def _send_request(self, method, params, timeout):
        rid = next(self._ids)
        msg = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        try:
            resp = self.transport.request(msg, timeout)
        except McpTimeout:
            try:
                self.transport.notify({"jsonrpc": "2.0", "method": "notifications/cancelled",
                                       "params": {"requestId": rid, "reason": "timeout"}})
            except Exception:
                pass
            raise
        if "error" in resp:
            e = resp["error"] or {}
            raise McpRpcError(e.get("code"), e.get("message", ""), e.get("data"))
        return resp.get("result") or {}

    def request(self, method, params=None, idempotent=True, timeout=None):
        """One JSON-RPC request with safe reconnect (see module docstring, step 9)."""
        timeout = float(timeout or self.timeout)
        self.connect()
        try:
            return self._send_request(method, params, timeout)
        except McpAuthRequired as e:
            self._drop()
            self._fail(AUTH_REQUIRED, e)
            raise
        except McpTimeout as e:
            self.last_error = str(e)
            if not idempotent:
                raise  # may have executed: never re-run a tool call blindly
            retry_err = e
        except McpTransportError as e:
            self.last_error = str(e)
            if e.sent and not idempotent:
                self._drop()
                self.state = DISCONNECTED
                raise
            retry_err = e
        self.audit.record("reconnect", server=self.name, method=method,
                          reason=str(retry_err)[:200])
        with self._lock:
            self._drop()
            self.state = DISCONNECTED
        self.connect()
        return self._send_request(method, params, timeout)

    def ping(self):
        return self.request("ping")

    # ------------------------------------------------------------ tools
    def list_tools(self, refresh=False):
        if self._tools is not None and not refresh and self._alive():
            return list(self._tools)
        tools, cursor, seen = [], None, set()
        for _ in range(MAX_PAGES):
            res = self.request("tools/list", {"cursor": cursor} if cursor else None)
            for t in res.get("tools") or []:
                if isinstance(t, dict) and isinstance(t.get("name"), str):
                    tools.append(t)
            cursor = res.get("nextCursor")
            if not cursor:
                break
            if cursor in seen:
                raise McpProtocolError("tools/list returned a repeated cursor")
            seen.add(cursor)
        else:
            raise McpProtocolError(f"tools/list exceeded {MAX_PAGES} pages")
        self._tools = tools
        self.state = VERIFIED
        self.audit.record("tools_list", server=self.name, count=len(tools))
        return list(tools)

    def tool_def(self, name):
        for t in self._tools if self._tools is not None else self.list_tools():
            if t["name"] == name:
                return t
        return None

    def call_tool(self, name, arguments=None, timeout=None):
        """Validate then call. Returns the raw result dict (content/isError/...)."""
        args = {} if arguments is None else arguments
        started = time.monotonic()
        row = {"server": self.name, "tool": name, "arg_keys": sorted(args) if
               isinstance(args, dict) else None, "args_sha256": digest(args)}
        try:
            if not isinstance(args, dict):
                raise McpValidationError("tool arguments must be an object")
            tdef = self.tool_def(name)
            if tdef is None:
                raise McpRpcError(-32602, f"unknown tool: {name}")
            schema.validate(args, tdef.get("inputSchema") or {"type": "object"})
            res = self.request("tools/call", {"name": name, "arguments": args},
                               idempotent=False, timeout=timeout)
        except McpError as e:
            self.audit.record("tool_call", outcome="failed", error=type(e).__name__ + ": "
                              + str(e)[:300], ms=int((time.monotonic() - started) * 1000), **row)
            raise
        self.audit.record("tool_call", outcome="error" if res.get("isError") else "ok",
                          is_error=bool(res.get("isError")), preview=result_text(res, 300),
                          ms=int((time.monotonic() - started) * 1000), **row)
        return res

    def status(self):
        return {"server": self.name, "state": self.state,
                "protocol_version": self.protocol_version,
                "server_info": self.server_info, "session": bool(self.session_id),
                "tools": None if self._tools is None else len(self._tools),
                "last_error": self.last_error}
