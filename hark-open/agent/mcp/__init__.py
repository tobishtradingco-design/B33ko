"""Model Context Protocol client for hark-open (stdlib only).

  config.load_config()   server config from HARK_MCP_CONFIG (secrets by env name)
  client.McpClient       lifecycle, tools/list pagination, validated tools/call
  transport              StdioTransport, HttpTransport (Streamable HTTP)
  tools.tools(ctx)       (agent.mcp.tools.tools) registry-format tools named mcp__<server>__<tool>
See docs/MCP.md."""
from .protocol import (LATEST_VERSION, SUPPORTED_VERSIONS, STATES, McpError,  # noqa: F401
                       McpAuthRequired, McpConfigError, McpNotAllowed, McpProtocolError,
                       McpRpcError, McpSessionExpired, McpTimeout, McpTransportError,
                       McpValidationError)
from .client import McpClient  # noqa: F401
from .config import load_config, templates_to_config, template_status  # noqa: F401
from .manager import McpManager  # noqa: F401


__all__ = ["LATEST_VERSION", "SUPPORTED_VERSIONS", "STATES", "McpError", "McpAuthRequired",
           "McpConfigError", "McpNotAllowed", "McpProtocolError", "McpRpcError",
           "McpSessionExpired", "McpTimeout", "McpTransportError", "McpValidationError",
           "McpClient", "load_config", "templates_to_config", "template_status",
           "McpManager"]
