"""MCP protocol constants, connector states and the error hierarchy.

JSON-RPC 2.0 over either stdio (newline-delimited) or Streamable HTTP.
Version negotiation: the client offers LATEST_VERSION; the server answers with the
version it will speak. If that answer is not in SUPPORTED_VERSIONS the client
disconnects (spec: "the client SHOULD disconnect")."""

LATEST_VERSION = "2025-06-18"
SUPPORTED_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
CLIENT_INFO = {"name": "hark-open", "version": "1.0"}

# Connector states (shown to the user; never inferred from configuration alone).
NOT_CONFIGURED = "NOT CONFIGURED"
DISCONNECTED = "DISCONNECTED"
CONNECTING = "CONNECTING"
CONNECTED = "CONNECTED"          # initialize handshake done
AUTH_REQUIRED = "AUTHENTICATION REQUIRED"
ERROR = "ERROR"
VERIFIED = "VERIFIED"            # handshake done AND tools/list succeeded
STATES = (NOT_CONFIGURED, DISCONNECTED, CONNECTING, CONNECTED, AUTH_REQUIRED, ERROR,
          VERIFIED)

# JSON-RPC error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class McpError(Exception):
    """Base class for every MCP failure."""


class McpConfigError(McpError):
    pass


class McpProtocolError(McpError):
    """Malformed message, unsupported protocol version, unexpected reply."""


class McpRpcError(McpError):
    """The server answered with a JSON-RPC error object."""

    def __init__(self, code, message, data=None):
        super().__init__(f"rpc error {code}: {message}")
        self.code, self.message, self.data = code, message, data


class McpTimeout(McpError):
    """No reply within the deadline. The request MAY have run on the server."""


class McpTransportError(McpError):
    """The connection failed. `sent` says whether the request may have reached the
    server; a request that was never sent is always safe to retry."""

    def __init__(self, msg, sent=True):
        super().__init__(msg)
        self.sent = sent


class McpSessionExpired(McpTransportError):
    """HTTP 404 for a request carrying Mcp-Session-Id: the server dropped the session
    and did not process the request, so re-initialise and retry is safe."""

    def __init__(self, msg="session expired"):
        super().__init__(msg, sent=False)


class McpAuthRequired(McpTransportError):
    def __init__(self, msg="authentication required"):
        super().__init__(msg, sent=False)


class McpValidationError(McpError):
    """Tool arguments do not satisfy the tool's inputSchema. Nothing was sent."""


class McpNotAllowed(McpError):
    """Tool is not on the server's allow-list. Nothing was sent."""
