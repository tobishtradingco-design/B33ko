"""Plugin/connector system with MCP initialize/session/initialized handshake +
 HTTP adapters."""
import json
import os
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from .tools import netsafe
from .tools.context import tool

MAX_BYTES = 1_000_000
MCP_PROTOCOL_VERSION = "2024-11-05"
ID_RE = re.compile(r"^[a-z0-9-]{1,24}$")
NAME_RE = re.compile(r"[^A-Za-z0-9_-]")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _post(url, payload, headers, timeout=20):
    if os.getenv("HARK_PLUGINS_PUBLIC_ONLY") == "1":
        netsafe.check_url(url)
    req = urllib.request.Request(url, json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as r:
            resp_headers = {k.lower(): v for k, v in r.headers.items()}
            body = r.read(MAX_BYTES).decode("utf-8", "replace")
            return body, resp_headers
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} from plugin") from None


def _headers(m, session_id=None):
    h = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": MCP_PROTOCOL_VERSION,
    }
    if session_id:
        h["Mcp-Session-Id"] = session_id
    key = os.getenv(m["auth_env"], "") if m.get("auth_env") else ""
    if key:
        h["Authorization"] = "Bearer " + key
    return h


def _parse_body(text):
    """Parse JSON response or SSE stream whose last data: line is JSON."""
    text = (text or "").strip()
    if not text:
        return {}
    if text.startswith(("event:", "data:")):
        datas = [l[5:].strip() for l in text.splitlines() if l.startswith("data:")]
        text = datas[-1] if datas else "{}"
    return json.loads(text)


class McpSessionClient:
    """Enforces MCP initialize -> notifications/initialized -> tools/list & tools/call."""

    def __init__(self, manifest, endpoint, timeout=20):
        self.manifest = manifest
        self.endpoint = endpoint
        self.timeout = timeout
        self.session_id = None
        self.initialized = False
        self._rpc_id = 0

    def _next_id(self):
        self._rpc_id += 1
        return self._rpc_id

    def ensure_initialized(self):
        if self.initialized:
            return
        init_payload = {
             "jsonrpc": "2.0",
             "id": self._next_id(),
             "method": "initialize",
             "params": {
                 "protocolVersion": MCP_PROTOCOL_VERSION,
                 "capabilities": {"tools": {}},
                 "clientInfo": {"name": "hark-open", "version": "1.0.0"},
             },
         }
        raw, resp_headers = _post(self.endpoint, init_payload, _headers(self.manifest), timeout=self.timeout)
        parsed = _parse_body(raw)
        if parsed.get("error"):
            raise RuntimeError(parsed["error"].get("message", "mcp initialize error"))
        res = parsed.get("result") or {}
        self.session_id = resp_headers.get("mcp-session-id") or res.get("sessionId") or self.session_id
        notif_payload = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        _post(self.endpoint, notif_payload, _headers(self.manifest, session_id=self.session_id), timeout=self.timeout)
        self.initialized = True

    def request(self, method, params=None):
        self.ensure_initialized()
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
            "params": params or {},
        }
        raw, resp_headers = _post(
            self.endpoint, payload, _headers(self.manifest, session_id=self.session_id), timeout=self.timeout
        )
        if resp_headers.get("mcp-session-id") and not self.session_id:
            self.session_id = resp_headers["mcp-session-id"]
        body = _parse_body(raw)
        if body.get("error"):
            raise RuntimeError(body["error"].get("message", "mcp error"))
        return body.get("result")


def mcp_request(m, endpoint, method, params, client=None):
    c = client or McpSessionClient(m, endpoint)
    return c.request(method, params)


def _mcp_text(result):
    if isinstance(result, dict) and isinstance(result.get("content"), list):
        text = "\n".join(c.get("text", "") for c in result["content"] if c.get("type") == "text")
        return ("ERROR: " + text) if result.get("isError") else text
    return result if isinstance(result, str) else json.dumps(result)


def _schema(params, required=None):
    if isinstance(params, dict):
        props = params
    else:
        props = {k: {"type": "string"} for k in (params or [])}
    return props, (required if required is not None else list(props))


def _make_tools(m, endpoint):
    # Remote server never waives approval; only operator manifest can waive
    manifest_approval = m.get("needs_approval", True)
    specs = list(m.get("tools", []))
    client = McpSessionClient(m, endpoint) if m["type"] == "mcp" else None
    if m["type"] == "mcp" and m.get("discover"):
        try:
            found = (client.request("tools/list", {}) or {}).get("tools", [])
            for t in found:
                specs.append(
                    {
                        "name": t["name"],
                        "description": t.get("description", ""),
                        "params": (t.get("inputSchema") or {}).get("properties", {}),
                        "required": (t.get("inputSchema") or {}).get("required", []),
                    }
                )
        except Exception as e:
            raise RuntimeError(f"discovery failed: {e}")
    out = []
    for spec in specs:
        name = spec["name"]
        full = NAME_RE.sub("_", f"{m['id']}__{name}")[:64]
        props, req = _schema(spec.get("params"), spec.get("required"))
        effective_approval = bool(spec.get("needs_approval", manifest_approval))
        out.append(
           tool(
               full,
               f"[{m['name']}] {spec.get('description', name)}",
               props,
               req,
               _handler(m, endpoint, name, spec, client=client),
               needs_approval=effective_approval,
            )
       )
    return out


def _handler(m, endpoint, name, spec, client=None):
    def handler(**args):
        try:
            if m["type"] == "mcp":
                c = client or McpSessionClient(m, endpoint)
                return _mcp_text(c.request("tools/call", {"name": name, "arguments": args}))
            path = spec.get("path", name)
            url = endpoint if path == "" else endpoint.rstrip("/") + "/" + path
            body, _ = _post(url, args, _headers(m))
            return body
        except Exception as e:
            return f"ERROR {m['id']}.{name}: {e}"

    return handler


def load_plugins(directory=None):
    """Return (tool dicts, warnings). Never raises on a bad manifest."""
    d = Path(directory or os.getenv("HARK_PLUGINS_DIR", "./plugins"))
    tools, warnings = [], []
    if not d.is_dir():
        return tools, warnings
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text())
        except Exception as e:
            warnings.append(f"{f.name}: invalid JSON ({e})")
            continue
        for m in data if isinstance(data, list) else [data]:
            try:
                if not ID_RE.match(m.get("id", "")):
                    raise ValueError("id must match [a-z0-9-]{1,24}")
                if m.get("type") not in ("mcp", "http"):
                    raise ValueError("type must be mcp or http")
                if m.get("enabled") is False:
                    continue
                endpoint = m.get("endpoint") or os.getenv(m.get("endpoint_env", ""), "")
                if not endpoint:
                    continue
                if not endpoint.startswith(("http://", "https://")):
                    raise ValueError("endpoint must be http(s)")
                tools.extend(_make_tools(m, endpoint))
            except Exception as e:
                warnings.append(f"{f.name}:{m.get('id', '?') if isinstance(m, dict) else '?'}: {e}")
    return tools, warnings
