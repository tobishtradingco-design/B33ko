"""python3 -m agent.mcp [check|templates|status]

check      validate HARK_MCP_CONFIG and print each server's static state
templates  print a starter config mapped from plugins/examples.json (MCP entries)
status     connect to each runnable server, list tools, print live state"""
import json
import sys

from .config import load_config, templates_to_config
from .manager import McpManager
from .protocol import McpError


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "check"
    if cmd == "templates":
        print(json.dumps(templates_to_config(), indent=2))
        return 0
    try:
        cfg = load_config()
    except McpError as e:
        print(f"INVALID: {e}")
        return 2
    if cfg is None:
        print("NOT CONFIGURED: set HARK_MCP_CONFIG to a JSON config file")
        return 1
    if cmd == "check":
        print(json.dumps({n: s.public() for n, s in cfg.servers.items()}, indent=2))
        return 0
    m = McpManager(cfg)
    try:
        for n, sc in cfg.servers.items():
            if sc.runnable():
                try:
                    m.discover(n)
                except McpError:
                    pass
        print(json.dumps(m.status(), indent=2, default=str))
    finally:
        m.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
