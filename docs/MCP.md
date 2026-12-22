# MCP client (hark-open/agent/mcp)

Status: implemented and tested offline against MOCK servers only. No real MCP
server has been contacted from this repo. No connector is "connected" until a
real handshake and tools/list succeed at runtime (state VERIFIED).

Standard library only. Python 3.10+.

## What it does

- Transports
  - stdio: launches the server as a subprocess. JSON-RPC 2.0, one JSON object
    per line on stdin/stdout. stderr is drained into a bounded buffer and is
    never parsed as protocol. Non-JSON stdout lines are counted and ignored.
    Shutdown: close stdin, wait, SIGTERM, wait, SIGKILL.
  - Streamable HTTP: every message is a POST to one endpoint with
    `Accept: application/json, text/event-stream`. Replies may be a JSON body
    or an SSE stream; the client reads SSE events until the response with the
    matching id arrives. Server notifications in the stream are kept; a server
    `ping` request is answered with a POST. Notifications expect 202.
    `Mcp-Session-Id` from the initialize reply is echoed on every later request.
    `MCP-Protocol-Version` (the negotiated version) is sent after initialize.
    HTTP 404 on a request carrying a session id = session expired. 401/403 =
    AUTHENTICATION REQUIRED. close() sends DELETE to end the session.
    Loopback URLs (127.0.0.1, localhost, ::1) never go through a proxy.
- Lifecycle (in this order)
  1. `initialize` offering protocol version 2025-06-18, empty client
     capabilities, clientInfo hark-open/1.0.
  2. Version negotiation: the server's answer must be one of 2025-06-18,
     2025-03-26, 2024-11-05, otherwise the client disconnects (no retry).
  3. Session id tracking (HTTP).
  4. `notifications/initialized` before any other request.
  5. `tools/list`, following `nextCursor` (max 100 pages, repeated cursor is
     an error).
  6. Argument validation against the tool's `inputSchema` before sending
     (type incl. unions, required, properties, additionalProperties, items,
     enum, const, min/max length, min/max, exclusive bounds, min/max items,
     anyOf/oneOf). Invalid arguments are never sent.
  7. `tools/call`. JSON-RPC errors raise McpRpcError; tool failures come back
     as `isError: true` and are rendered as `ERROR: MCP tool reported an
     error: ...`.
  8. Timeouts raise McpTimeout and send `notifications/cancelled`.
  9. Safe reconnect with exponential backoff (0.2s, 0.4s, 0.8s ... cap 5s,
     `max_retries` per server). `initialize` and `tools/list` are retried after
     any transport failure. `tools/call` is retried only when the request
     provably never reached the server (send failure, HTTP 404 session
     expiry). A timeout or a crash mid-call is NOT retried, because the tool
     may already have run.
  10. Audit log: JSONL of connect, connect_failed, reconnect, tools_list and
      tool_call events. Tool arguments are never written raw: only argument
      names and a SHA-256 digest. Results keep a 300-char preview and isError.
- Connector states: NOT CONFIGURED, DISCONNECTED, CONNECTING, CONNECTED
  (handshake done), AUTHENTICATION REQUIRED, ERROR, VERIFIED (handshake plus
  tools/list done). A config entry alone is at most DISCONNECTED.

## Configuration

Path comes from `HARK_MCP_CONFIG`. No variable or no file: no MCP tools at all
(`tools(ctx)` returns []). An invalid file also yields no tools; run
`python3 -m agent.mcp check` to see the error.

    {
      "audit_log": "mcp_audit.jsonl",
      "servers": {
        "files": {
          "transport": "stdio",
          "command": "python3",
          "args": ["server.py"],
          "cwd": "/srv/mcp",
          "env": {"LOG_LEVEL": "info"},
          "secret_env": {"API_TOKEN": "HOST_ENV_VAR"},
          "allow_tools": ["read_file", "write_file"],
          "read_only_tools": ["read_file"],
          "timeout": 30,
          "max_retries": 3,
          "enabled": true
        },
        "github": {
          "transport": "http",
          "url_env": "GITHUB_MCP_URL",
          "auth_env": "GITHUB_MCP_KEY",
          "secret_headers": {"X-Api-Key": {"env": "OTHER_VAR", "prefix": ""}},
          "headers": {"X-Client": "hark"},
          "allow_tools": "*"
        }
      }
    }

Notes:

- `mcpServers` is accepted as an alias of `servers`. `transport` is inferred
  from `command` (stdio) or `url`/`url_env` (http) when absent.
- Secrets are referenced by env var NAME only (`secret_env`, `auth_env`,
  `secret_headers`). Literal values under env/header names that look like
  secrets (key, token, secret, password, auth, cookie, credential, bearer,
  session) are rejected.
- A stdio child gets only PATH, HOME, LANG, LC_*, TMP dirs, SYSTEMROOT, USER,
  LOGNAME, SHELL, TERM plus what the entry gives it. Other host secrets do not
  leak into MCP servers.
- Missing referenced secret: AUTHENTICATION REQUIRED (not contacted). Missing
  `url_env` value or `enabled: false`: NOT CONFIGURED.
- `audit_log` is relative to the config file. `HARK_MCP_AUDIT` overrides it.
  Default: `$HARK_DATA_DIR/mcp_audit.jsonl`, else `./data/mcp_audit.jsonl`.
- Unknown keys in a server entry are an error (catches typos).

## Allow-list and approval (default deny)

- `allow_tools` absent or `[]`: the server exposes nothing. `"*"` exposes all
  of its tools. The allow-list is checked at listing time and again at call
  time.
- Only tools named in the LOCAL `read_only_tools` run without approval.
  Server-provided annotations such as `readOnlyHint` never waive approval,
  because a remote server can claim anything (same rule as agent/plugins.py).
- Every other tool is token-gated exactly like agent/integrations/tools.py:
  - `prepare(**args)`: validates the arguments and creates a preview with the
    approval gate (`GATE.prepare("mcp.<server>.<tool>", args, summary)`); no
    effect.
  - core (`Agent._invoke_token_gated`) asks the human; only on a yes it mints
    the single-use token with `gate.approve()`.
  - `execute(preview_id, approval_token, **args)` calls `gate.verify()`, which
    refuses a forged, expired, reused or argument-mismatched token, then runs
    the tool.
  - Called directly without core, a gated tool returns
    `DENIED: approval token required (default deny)` and nothing runs.
  - Nested/unattended runs are refused by core (DENIED_NO_APPROVER).

## Agent tools

`agent.mcp.tools.tools(ctx)` returns registry-format tool dicts (same shape as
agent/tools/registry.py `tool()`):

- `mcp__<server>__<tool>` per allowed tool. Characters outside
  `[A-Za-z0-9_-]` become `_`; names over 64 chars are truncated with a hash.
  `params` is the tool's `inputSchema.properties`; the full schema is attached
  as `input_schema`. Tools whose schema uses `preview_id` or `approval_token`
  as argument names are skipped (they would collide with the gate).
- `mcp_status`: JSON state of every configured server (no secret values).

ctx attributes read (all optional): `approval_gate`, `mcp_config_path`,
`mcp_manager`. One manager (and so one set of server processes/sessions) is
shared per config file and rebuilt when the file changes; all are closed at
exit.

Discovery happens when `tools(ctx)` is called: runnable servers are connected
and listed then. A server that is down at that moment contributes no tools
(its error is visible in `mcp_status`); calls to listed tools reconnect as
needed.

## Plugin templates

plugins/examples.json holds 20 templates; 10 are `type: "mcp"` (Hermes,
OpenClaw, OpenHands, Agent Zero, Cline / Roo Code, Playwright, GitHub MCP,
Filesystem, Memory, Cron + Queue). They are preserved unchanged.
`agent.mcp.config.templates_to_config()` maps those 10 to Streamable HTTP
server entries (`url_env` = template `endpoint_env`, `auth_env` when the
template has one) with `enabled: false` and `allow_tools: []`, because the
templates do not say which tools are safe. `template_status()` reports
NOT CONFIGURED / AUTHENTICATION REQUIRED / DISCONNECTED and never CONNECTED.
The 10 `type: "http"` templates are not MCP and are not mapped.

    python3 -m agent.mcp templates > mcp.json   # starter file, edit it
    HARK_MCP_CONFIG=mcp.json python3 -m agent.mcp check    # static states
    HARK_MCP_CONFIG=mcp.json python3 -m agent.mcp status   # connects + lists

To use one: set `enabled: true`, set its URL (and key) env vars, list the
tools you want in `allow_tools`, and mark only truly read-only ones in
`read_only_tools`.

## Tests (offline, mock servers clearly marked)

- tests/test_mcp_fake_server.py: MOCK MCP server (stdio script + reusable
  logic). Contains no test cases.
- tests/test_mcp_schema.py: validator.
- tests/test_mcp_stdio.py: handshake order, version negotiation (accept older
  supported, reject unknown without retry), pagination, server ping answered,
  calls, validation blocks sending, tool error, unknown method, timeout plus
  cancel without retry, crash mid-call not retried then reconnect, list
  reconnect after process death, start-failure backoff, audit has no raw args.
- tests/test_mcp_http.py: MOCK Streamable HTTP server on 127.0.0.1: session id
  and protocol header, SSE reply with notification and server ping, session
  expiry reconnect with exactly-once execution, 401, DELETE on close,
  unreachable backoff, timeout, SSE parser.
- tests/test_mcp_tools.py: config parsing and secret rules, states, allow-list,
  template mapping, registry tools, gated flow (forged / mismatched / reused
  tokens denied), core `_invoke_token_gated` path.

Run: `cd hark-open && NO_PROXY=127.0.0.1,localhost python3 -m unittest discover -s tests`

## Not done / limits

- Not wired into ToolRegistry yet (agent/tools/registry.py is owned elsewhere).
  One line is needed there, after the integrations block:
  `from ..mcp import tools as mcp_tools` then
  `for t in mcp_tools.tools(ctx): self._tools.setdefault(t["name"], t)`.
- ToolRegistry.schemas() marks every param as required; MCP optional
  arguments will look required to the model until schemas() uses
  `input_schema` when present.
- Client capabilities are empty: no sampling, elicitation or roots (roots/list
  is answered with an empty list). Resources and prompts are not exposed.
- No standalone HTTP GET SSE stream for unsolicited server messages, no SSE
  resumption (Last-Event-ID), no OAuth 2.1 authorization flow (bearer tokens
  from env only), no legacy HTTP+SSE (2024-11-05 two-endpoint) transport.
- `notifications/tools/list_changed` is recorded but does not trigger a
  re-list; call `list_tools(refresh=True)` or rebuild the registry.
- No real server has been tested; the 10 MCP templates are unverified.
- agent/mcp_client.py and agent/plugins.py (the older minimal client) are left
  as they were.
