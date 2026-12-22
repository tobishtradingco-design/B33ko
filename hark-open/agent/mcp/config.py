"""MCP server configuration.

The config is a JSON file whose path comes from HARK_MCP_CONFIG. No file, no MCP.
Secrets are NEVER written in the file: the file names environment variables, and
the values are read from the process environment at connect time.

{
  "audit_log": "data/mcp_audit.jsonl",            # optional; HARK_MCP_AUDIT overrides
  "servers": {                                     # "mcpServers" is accepted too
    "files": {
      "transport": "stdio",                        # inferred from command / url if absent
      "command": "python3", "args": ["server.py"], # or "command": ["python3", "server.py"]
      "cwd": "/srv/mcp",
      "env": {"LOG_LEVEL": "info"},               # non-secret literals only
      "secret_env": {"API_TOKEN": "HOST_VAR"},     # child var <- value of host env var
      "allow_tools": ["read_file", "write_file"],  # or "*"; absent / [] exposes nothing
      "read_only_tools": ["read_file"],            # only these skip approval
      "timeout": 30, "max_retries": 3, "enabled": true
    },
    "github": {
      "transport": "http",
      "url": "https://example.invalid/mcp",        # or "url_env": "GITHUB_MCP_URL"
      "auth_env": "GITHUB_MCP_KEY",                # -> Authorization: Bearer <value>
      "secret_headers": {"X-Api-Key": "OTHER_VAR"},
      "headers": {"X-Client": "hark"},             # non-secret literals only
      "allow_tools": "*"
    }
  }
}

Approval policy: only this LOCAL file can mark a tool read-only. Server-provided
annotations (readOnlyHint etc.) never waive approval, because a remote server could
lie. Everything not in read_only_tools is approval-gated (default deny)."""
import json
import os
import re
from pathlib import Path

from .protocol import DISCONNECTED, NOT_CONFIGURED, AUTH_REQUIRED, McpConfigError

CONFIG_ENV = "HARK_MCP_CONFIG"
AUDIT_ENV = "HARK_MCP_AUDIT"
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
SECRET_WORDS = re.compile(r"(key|token|secret|passw|auth|cookie|credential|bearer|session)",
                          re.I)
SAFE_CHILD_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TEMP", "TMP",
                  "SYSTEMROOT", "USER", "LOGNAME", "SHELL", "TERM")
KNOWN_KEYS = {"transport", "type", "command", "args", "cwd", "env", "secret_env", "url",
              "url_env", "auth_env", "secret_headers", "headers", "allow_tools",
              "read_only_tools", "timeout", "max_retries", "enabled", "description",
              "template"}


class ServerConfig:
    def __init__(self, name, raw, environ):
        if not NAME_RE.match(name or ""):
            raise McpConfigError(f"server name {name!r}: use 1-32 letters, digits, _ or -")
        if not isinstance(raw, dict):
            raise McpConfigError(f"server {name}: entry must be an object")
        unknown = set(raw) - KNOWN_KEYS
        if unknown:
            raise McpConfigError(f"server {name}: unknown keys {sorted(unknown)}")
        self.name = name
        self.raw = raw
        self.enabled = bool(raw.get("enabled", True))
        self.description = str(raw.get("description", ""))[:200]
        self.template = raw.get("template")
        self.timeout = float(raw.get("timeout", 30))
        self.max_retries = int(raw.get("max_retries", 3))
        if not (0 < self.timeout <= 600) or not (0 <= self.max_retries <= 10):
            raise McpConfigError(f"server {name}: timeout must be 0-600s, max_retries 0-10")
        t = raw.get("transport") or raw.get("type")
        if t in ("streamable-http", "streamable_http", "http"):
            t = "http"
        if not t:
            t = "stdio" if raw.get("command") else "http" if (
                raw.get("url") or raw.get("url_env")) else None
        if t not in ("stdio", "http"):
            raise McpConfigError(f"server {name}: transport must be stdio or http")
        self.transport = t
        self.allow = self._allow(raw.get("allow_tools"))
        ro = raw.get("read_only_tools") or []
        if not isinstance(ro, list) or not all(isinstance(x, str) for x in ro):
            raise McpConfigError(f"server {name}: read_only_tools must be a list of names")
        self.read_only = frozenset(ro)
        self.missing = []       # env var names that are referenced but unset
        self.not_configured = []
        if t == "stdio":
            self._stdio(raw, environ)
        else:
            self._http(raw, environ)

    def _allow(self, a):
        if a == "*":
            return "*"
        if a is None:
            return frozenset()
        if not isinstance(a, list) or not all(isinstance(x, str) for x in a):
            raise McpConfigError(f"server {self.name}: allow_tools must be \"*\" or a list")
        return frozenset(a)

    @staticmethod
    def _env_names(mapping, where, name):
        if not isinstance(mapping, dict):
            raise McpConfigError(f"server {name}: {where} must be an object")
        out = {}
        for k, v in mapping.items():
            if isinstance(v, dict):
                env, prefix = v.get("env"), str(v.get("prefix", ""))
            else:
                env, prefix = v, ""
            if not isinstance(env, str) or not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", env):
                raise McpConfigError(f"server {name}: {where}.{k} must name an env var")
            out[k] = (env, prefix)
        return out

    def _resolve(self, refs, environ):
        vals = {}
        for k, (env, prefix) in refs.items():
            v = environ.get(env)
            if not v:
                self.missing.append(env)
            else:
                vals[k] = prefix + v
        return vals

    def _stdio(self, raw, environ):
        cmd = raw.get("command")
        args = raw.get("args") or []
        if isinstance(cmd, str):
            cmd = [cmd] + list(args)
        elif isinstance(cmd, list):
            cmd = list(cmd) + list(args)
        if not cmd or not all(isinstance(x, str) and x for x in cmd):
            raise McpConfigError(f"server {self.name}: stdio needs a command")
        self.command = cmd
        self.cwd = raw.get("cwd")
        lit = raw.get("env") or {}
        if not isinstance(lit, dict):
            raise McpConfigError(f"server {self.name}: env must be an object")
        for k, v in lit.items():
            if SECRET_WORDS.search(k):
                raise McpConfigError(
                    f"server {self.name}: env.{k} looks like a secret; reference it by "
                    f"name with secret_env instead of writing the value in the file")
        child = {k: environ[k] for k in SAFE_CHILD_ENV if k in environ}
        child.update({k: str(v) for k, v in lit.items()})
        child.update(self._resolve(self._env_names(raw.get("secret_env") or {},
                                                   "secret_env", self.name), environ))
        self.env = child
        self.url = None
        self.headers = {}

    def _http(self, raw, environ):
        self.command, self.cwd, self.env = None, None, None
        url = raw.get("url")
        if not url and raw.get("url_env"):
            url = environ.get(raw["url_env"], "")
            if not url:
                self.not_configured.append(raw["url_env"])
        if url and not str(url).startswith(("http://", "https://")):
            raise McpConfigError(f"server {self.name}: url must be http(s)")
        if not url and not self.not_configured:
            raise McpConfigError(f"server {self.name}: http needs url or url_env")
        self.url = url or None
        lit = raw.get("headers") or {}
        if not isinstance(lit, dict):
            raise McpConfigError(f"server {self.name}: headers must be an object")
        for k in lit:
            if SECRET_WORDS.search(k):
                raise McpConfigError(
                    f"server {self.name}: header {k} looks like a secret; use "
                    f"secret_headers / auth_env to reference an env var")
        refs = self._env_names(raw.get("secret_headers") or {}, "secret_headers", self.name)
        if raw.get("auth_env"):
            self._env_names({"Authorization": raw["auth_env"]}, "auth_env", self.name)
            refs["Authorization"] = (raw["auth_env"], "Bearer ")
        h = {str(k): str(v) for k, v in lit.items()}
        h.update(self._resolve(refs, environ))
        self.headers = h

    # -------------------------------------------------------------- policy
    def allows(self, tool):
        return self.allow == "*" or tool in self.allow

    def is_read_only(self, tool):
        return tool in self.read_only

    def static_state(self):
        """State knowable without connecting. Never CONNECTED/VERIFIED from config."""
        if not self.enabled or self.not_configured:
            return NOT_CONFIGURED
        if self.missing:
            return AUTH_REQUIRED
        return DISCONNECTED

    def runnable(self):
        return self.static_state() == DISCONNECTED

    def public(self):
        """Safe description: no secret values, only env var names."""
        return {"name": self.name, "transport": self.transport, "enabled": self.enabled,
                "state": self.static_state(), "missing_env": sorted(set(
                    self.missing + self.not_configured)),
                "allow_tools": "*" if self.allow == "*" else sorted(self.allow),
                "read_only_tools": sorted(self.read_only), "template": self.template}


class McpConfig:
    def __init__(self, servers, audit_log=None, path=None):
        self.servers = servers
        self.audit_log = audit_log
        self.path = path


def parse(data, environ=None, path=None):
    environ = os.environ if environ is None else environ
    if not isinstance(data, dict):
        raise McpConfigError("MCP config must be a JSON object")
    servers = data.get("servers", data.get("mcpServers", {}))
    if not isinstance(servers, dict):
        raise McpConfigError("'servers' must be an object keyed by server name")
    parsed = {n: ServerConfig(n, raw, environ) for n, raw in servers.items()}
    audit = environ.get(AUDIT_ENV) or data.get("audit_log")
    if audit and path and not os.path.isabs(audit):
        audit = str(Path(path).resolve().parent / audit)
    return McpConfig(parsed, audit, path)


def load_config(path=None, environ=None):
    """Return McpConfig, or None when no config path is set or the file is absent.
    A present but invalid file raises McpConfigError (fail loudly, never half-load)."""
    environ = os.environ if environ is None else environ
    path = path or environ.get(CONFIG_ENV)
    if not path or not os.path.isfile(path):
        return None
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as e:
        raise McpConfigError(f"{path}: invalid JSON: {e}")
    return parse(data, environ, path)


# ------------------------------------------------------------------ plugin templates
def templates_to_config(manifest_path=None, environ=None):
    """Map plugins/examples.json entries of type "mcp" to server config entries.

    The templates only name env vars (endpoint_env, auth_env); they do not say which
    tools are safe, so every mapped server gets allow_tools [] (exposes nothing) and
    enabled false. Mapping a template never makes it connected: its state is
    NOT CONFIGURED until the env vars exist, and DISCONNECTED until a real handshake."""
    environ = os.environ if environ is None else environ
    path = manifest_path or environ.get("PLUGIN_MANIFESTS") or str(
        Path(__file__).resolve().parents[2] / "plugins" / "examples.json")
    try:
        items = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"servers": {}}
    servers = {}
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or it.get("type") != "mcp" or not it.get("id"):
            continue
        entry = {"transport": "http", "url_env": it.get("endpoint_env") or "",
                 "description": it.get("name", it["id"]), "template": it["id"],
                 "allow_tools": [], "read_only_tools": [], "enabled": False}
        if it.get("auth_env"):
            entry["auth_env"] = it["auth_env"]
        if not entry["url_env"]:
            continue
        servers[it["id"][:32]] = entry
    return {"servers": servers}


def template_status(manifest_path=None, environ=None):
    """State of each MCP template as if enabled: NOT CONFIGURED / AUTHENTICATION
    REQUIRED / DISCONNECTED. Never reports CONNECTED: nothing was contacted."""
    environ = os.environ if environ is None else environ
    out = {}
    for name, raw in templates_to_config(manifest_path, environ)["servers"].items():
        sc = ServerConfig(name, dict(raw, enabled=True), environ)
        out[name] = {"name": raw["description"], "state": sc.static_state(),
                     "missing_env": sorted(set(sc.missing + sc.not_configured))}
    return out


if __name__ == "__main__":  # print a starter config built from the templates
    print(json.dumps(templates_to_config(), indent=2))
