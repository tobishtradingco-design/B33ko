"""Owns one McpClient per configured server, built lazily from McpConfig."""
import atexit
import os
import threading

from .audit import AuditLog
from .client import McpClient
from .protocol import McpConfigError, McpError, McpNotAllowed
from .transport import HttpTransport, StdioTransport


def default_audit_path():
    base = os.getenv("HARK_DATA_DIR") or os.path.join(
        os.getenv("HARK_TEST_ISOLATED") or ".", "data")
    return os.path.join(base, "mcp_audit.jsonl")


class McpManager:
    def __init__(self, config, audit=None, sleep=None):
        self.config = config
        self.audit = audit or AuditLog(config.audit_log or default_audit_path())
        self._sleep = sleep
        self._clients = {}
        self._lock = threading.Lock()

    def server(self, name):
        sc = self.config.servers.get(name)
        if sc is None:
            raise McpConfigError(f"unknown MCP server {name!r}")
        return sc

    def _factory(self, sc):
        if sc.transport == "stdio":
            return lambda: StdioTransport(sc.command, cwd=sc.cwd, env=sc.env)
        return lambda: HttpTransport(sc.url, headers=sc.headers)

    def client(self, name):
        sc = self.server(name)
        if not sc.runnable():
            raise McpConfigError(f"MCP server {name} is {sc.static_state()}"
                                 + (f": set {', '.join(sorted(set(sc.missing + sc.not_configured)))}"
                                    if sc.missing or sc.not_configured else ""))
        with self._lock:
            c = self._clients.get(name)
            if c is None:
                kw = {"sleep": self._sleep} if self._sleep else {}
                c = McpClient(name, self._factory(sc), timeout=sc.timeout,
                              max_retries=sc.max_retries, audit=self.audit, **kw)
                self._clients[name] = c
            return c

    def discover(self, name):
        """Allowed tool definitions for one server (connects + tools/list)."""
        sc = self.server(name)
        return [t for t in self.client(name).list_tools() if sc.allows(t["name"])]

    def call(self, name, tool, arguments, timeout=None):
        sc = self.server(name)
        if not sc.allows(tool):  # checked again at call time, never only at listing
            self.audit.record("tool_call", server=name, tool=tool, outcome="not_allowed")
            raise McpNotAllowed(f"tool {tool} is not on the allow-list for server {name}")
        return self.client(name).call_tool(tool, arguments, timeout=timeout)

    def status(self):
        out = {}
        for name, sc in self.config.servers.items():
            row = sc.public()
            c = self._clients.get(name)
            if c is not None and sc.runnable():
                row.update(c.status())
                row["name"] = name
            out[name] = row
        return out

    def close(self):
        with self._lock:
            clients, self._clients = list(self._clients.values()), {}
        for c in clients:
            try:
                c.close()
            except McpError:
                pass
            except Exception:
                pass


_MANAGERS = {}
_MLOCK = threading.Lock()


def shared_manager(config):
    """One manager per config file (re-created when the file changes)."""
    key = os.path.abspath(config.path) if config.path else id(config)
    try:
        stamp = os.path.getmtime(config.path) if config.path else 0
    except OSError:
        stamp = 0
    with _MLOCK:
        cur = _MANAGERS.get(key)
        if cur and cur[0] == stamp:
            return cur[1]
        if cur:
            cur[1].close()
        m = McpManager(config)
        _MANAGERS[key] = (stamp, m)
        return m


@atexit.register
def _close_all():
    for _, m in list(_MANAGERS.values()):
        m.close()
