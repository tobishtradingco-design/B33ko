"""Registry-format agent tools for configured MCP servers.

tools(ctx) returns [] when HARK_MCP_CONFIG is unset or the file is missing.
Otherwise it connects to each runnable server, lists its tools, and returns one
registry tool per ALLOWED tool, named mcp__<server>__<tool> (sanitised, <= 64 chars),
plus mcp_status.

Approval: a tool listed in the server's local read_only_tools is a plain tool. Every
other tool is token-gated like agent/integrations/tools.py: prepare() validates the
arguments and creates a preview with the approval gate (no effect); core asks the
human and, only on a yes, mints the single-use token and calls execute(), which
verifies the token against the exact arguments before calling the server. Called
directly (no core approval) a gated tool is DENIED. Default deny."""
import hashlib
import json
import re

from ..integrations.approval import GATE, ApprovalError
from .client import result_text
from .config import McpConfigError, load_config
from .manager import McpManager, shared_manager
from .protocol import (McpAuthRequired, McpError, McpNotAllowed, McpTimeout,
                       McpValidationError)
from . import schema

MAX_RESULT = 20000
RESERVED_ARGS = ("preview_id", "approval_token")


def mcp_tool_name(server, tool):
    clean = lambda s: re.sub(r"[^A-Za-z0-9_-]", "_", s)
    name = f"mcp__{clean(server)}__{clean(tool)}"
    if len(name) > 64:
        h = hashlib.sha256(name.encode()).hexdigest()[:8]
        name = name[:55] + "_" + h
    return name


def _err(e):
    if isinstance(e, McpNotAllowed):
        return f"DENIED: {e}"
    if isinstance(e, ApprovalError):
        return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
    if isinstance(e, McpAuthRequired):
        return f"AUTHENTICATION REQUIRED: {e}"
    if isinstance(e, McpValidationError):
        return f"ERROR: {e}"
    if isinstance(e, McpTimeout):
        return f"ERROR: MCP timeout: {e}"
    if isinstance(e, McpConfigError):
        return f"NOT CONFIGURED: {e}"
    return f"ERROR: MCP: {e}"


def _render(res):
    text = result_text(res, MAX_RESULT)
    if res.get("isError"):
        return "ERROR: MCP tool reported an error: " + (text or "(no detail)")
    return text or "(empty result)"


def build_tools(manager, gate=None):
    from ..tools.registry import tool
    gate = gate or GATE
    out = []

    def mcp_status():
        return json.dumps(manager.status(), default=str)

    out.append(tool("mcp_status", "MCP servers: state (NOT CONFIGURED / DISCONNECTED / "
                    "CONNECTED / VERIFIED / AUTHENTICATION REQUIRED / ERROR), tools, errors.",
                    {}, mcp_status))
    seen = set()
    for sname, sc in manager.config.servers.items():
        if not sc.runnable():
            continue
        try:
            defs = manager.discover(sname)
        except McpError:
            continue  # state/last_error is visible via mcp_status
        for tdef in defs:
            name = mcp_tool_name(sname, tdef["name"])
            ischema = tdef.get("inputSchema") or {"type": "object"}
            props = ischema.get("properties") or {}
            if name in seen or any(k in props for k in RESERVED_ARGS):
                continue  # name clash, or args that would collide with the gate
            seen.add(name)
            out.append(_make(tool, manager, gate, sname, sc, tdef, name, ischema, props))
    return out


def _make(tool, manager, gate, sname, sc, tdef, name, ischema, props):
    tname = tdef["name"]
    desc = (tdef.get("description") or tdef.get("title") or tname).strip()[:500]
    action = f"mcp.{sname}.{tname}"

    def call(args):
        try:
            return _render(manager.call(sname, tname, args))
        except (McpError, ApprovalError) as e:
            return _err(e)

    if sc.is_read_only(tname):
        def handler(**kw):
            return call(kw)
        handler.__name__ = name
        t = tool(name, f"[mcp:{sname}] {desc}", props, handler)
        t["input_schema"] = ischema
        return t

    def prepare(**kw):
        if not sc.allows(tname):
            return f"DENIED: tool {tname} is not on the allow-list for server {sname}"
        try:
            schema.validate(kw, ischema)
        except McpValidationError as e:
            return _err(e)
        shown = json.dumps(kw, default=str, sort_keys=True)
        summary = f"Run MCP tool {tname} on server {sname} with {shown[:600]}"
        return gate.prepare(action, kw, summary)

    def execute(preview_id, approval_token, **kw):
        try:
            gate.verify(approval_token, action, kw)
        except ApprovalError as e:
            return _err(e)
        return call(kw)

    def direct(**kw):
        prev = prepare(**kw)
        if isinstance(prev, dict) and prev.get("preview_id"):
            return "DENIED: approval token required (default deny)"
        return prev

    prepare.__name__ = execute.__name__ = direct.__name__ = name
    t = tool(name, f"[mcp:{sname}] {desc} (needs approval)", props, direct,
             needs_approval=True, prepare=prepare, execute=execute, gate=gate)
    t["input_schema"] = ischema
    return t


def tools(ctx=None):
    path = getattr(ctx, "mcp_config_path", None)
    try:
        cfg = load_config(path)
    except McpConfigError:
        return []  # invalid config: surfaced by `python3 -m agent.mcp check`
    if cfg is None or not cfg.servers:
        return []
    manager = getattr(ctx, "mcp_manager", None)
    if not isinstance(manager, McpManager):
        manager = shared_manager(cfg)
    return build_tools(manager, getattr(ctx, "approval_gate", None) or GATE)
