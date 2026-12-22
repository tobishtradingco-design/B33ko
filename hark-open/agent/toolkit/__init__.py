"""Master tool registry families (b33ko / hark-open).

The registry (agent/tools/registry.py) loads, in order:
  1. builtin groups (agent/tools/*): the 24 baseline tools and extended tools
  2. real execution paths for the flag-gated baseline tools (runtime_ext)
  3. integrations (agent/integrations/tools.py)
  4. the toolkit families below
  5. publish tools (agent/publish/tools.py) and MCP tools (agent/mcp/tools.py) when present
Earlier names win (setdefault), so no existing tool name or contract changes.

Public helpers for /api/status and the CLI (python3 -m agent.toolkit):
  listing(ctx=None)  -> [{name, family, risk, approval, status, missing_env, description}]
  summary(ctx=None)  -> counts by family / status / risk
"""
import tempfile

from . import ai, automation, control, database, files, memory_ops, ops, security_ops

# modules whose tools(ctx) take only ctx
FAMILY_MODULES = [files, memory_ops, ai, database, automation, control]
# modules whose tools(ctx, registry) also need the registry
REGISTRY_MODULES = [security_ops, ops]


def tools(ctx, registry=None):
    out = []
    for m in FAMILY_MODULES:
        out += m.tools(ctx)
    for m in REGISTRY_MODULES:
        out += m.tools(ctx, registry)
    return out


def _registry(ctx=None):
    from ..tools.registry import ToolRegistry
    if ctx is None:
        from ..memory import Memory
        from ..tools.context import Context
        ctx = Context(memory=Memory(":memory:"), workspace=tempfile.mkdtemp(prefix="b33ko-ls-"))
    return ToolRegistry(ctx)


def listing(ctx=None):
    """Every registered tool with family, risk, approval and env-derived status."""
    return _registry(ctx).list_tools()


def summary(ctx=None):
    return _registry(ctx).summary()
