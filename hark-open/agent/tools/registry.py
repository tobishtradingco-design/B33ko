"""ToolRegistry: schema building, dispatch metadata, approval flags.

Master registry: every tool also carries metadata (family, risk, approval, required
env, configured/not configured status). See agent/toolkit and docs/TOOL_REGISTRY.md."""
import functools
import logging

log = logging.getLogger("hark.tools")


def tool(name, description, params, handler, needs_approval=False, prepare=None,
         execute=None, gate=None):
    """prepare/execute make a token-gated tool (external effects, G-approval):
      prepare(**args) -> preview dict with "preview_id" (no effect), or an error string;
      execute(preview_id, approval_token, **args) -> result.
    Agent._invoke asks the human, and ONLY on a yes mints the single-use token with
    gate.approve() and passes it to execute. Handlers never mint tokens."""
    t = {"name": name, "description": description, "params": params,
         "handler": handler, "needs_approval": needs_approval or bool(execute)}
    if execute is not None:
        t.update(prepare=prepare, execute=execute, gate=gate)
    return t


def _counted(name, fn, kind):
    """Transparent wrapper: counts calls/errors/denials, re-raises everything."""
    if getattr(fn, "_b33ko_counted", False):
        return fn
    from ..toolkit.ops import METRICS

    @functools.wraps(fn)
    def wrapped(*a, **kw):
        METRICS.incr(f"tool.{name}.{kind}")
        try:
            out = fn(*a, **kw)
        except Exception:
            METRICS.incr(f"tool.{name}.errors")
            raise
        if isinstance(out, str):
            if out.startswith("ERROR") or out.startswith("NOT CONFIGURED"):
                METRICS.incr(f"tool.{name}.errors")
            elif out.startswith("DENIED") or out.startswith("DISABLED"):
                METRICS.incr(f"tool.{name}.denied")
        return out
    wrapped._b33ko_counted = True
    return wrapped


class ToolRegistry:
    def __init__(self, ctx):
        self.ctx = ctx
        self._tools = {}
        from . import builtin
        for mod in builtin.MODULES:
            for t in mod.tools(ctx):
                self._tools[t["name"]] = t
        # Flag-gated baseline tools (stripe_order, generate_image_asset): same names and
        # params, real execution paths over agent/integrations (stripe_pay, imagegen).
        try:
            from ..toolkit import runtime_ext
            for t in runtime_ext.tools(ctx):
                self._tools[t["name"]] = t
        except Exception as e:  # keep the builtin versions if the integrations fail
            log.warning("runtime_ext not loaded: %s", e)
        from ..integrations import tools as integration_tools  # Stripe/Google/Slack/SMS/...
        for t in integration_tools.tools(ctx):
            self._tools.setdefault(t["name"], t)
        # Master registry families (files, memory, ai, database, automation, security,
        # agents, deployment). Never override an existing name.
        # Loaded before the optional modules so core names cannot be shadowed by them.
        from .. import toolkit
        for t in toolkit.tools(ctx, self):
            self._tools.setdefault(t["name"], t)
        # Publish tools (agent/publish/tools.py, optional).
        try:
            from ..publish import tools as publish_tools
            for t in publish_tools.tools(ctx):
                self._tools.setdefault(t["name"], t)
        except ImportError:
            pass
        except Exception as e:  # a broken optional module must not take the registry down
            log.warning("publish tools not loaded: %s", e)
        # MCP client tools (agent/mcp/tools.py, optional).
        try:
            from ..mcp import tools as mcp_tools
            for t in mcp_tools.tools(ctx):
                self._tools.setdefault(t["name"], t)
        except ImportError:
            pass
        except Exception as e:  # a broken optional module must not take the registry down
            log.warning("mcp tools not loaded: %s", e)
        for name, t in self._tools.items():
            t["handler"] = _counted(name, t["handler"], "calls")
            if t.get("execute"):
                t["execute"] = _counted(name, t["execute"], "executes")

    def get(self, name):
        return self._tools.get(name)

    def names(self):
        return sorted(self._tools)

    def schemas(self):
        return [{"type": "function", "function": {
            "name": t["name"], "description": t["description"],
            "parameters": {"type": "object", "properties": t["params"],
                           "required": list(t["params"])}}}
                for t in self._tools.values()]

    # ---- master registry metadata ----
    def meta(self, name):
        from ..toolkit.meta import describe
        t = self._tools.get(name)
        return describe(t) if t else None

    def list_tools(self):
        """[{name, family, risk, approval, env, status, missing_env, description}]"""
        return [self.meta(n) for n in self.names()]

    def summary(self):
        items = self.list_tools()
        out = {"total": len(items), "by_family": {}, "by_status": {}, "by_risk": {},
               "approval_required": sum(1 for i in items if i["approval"])}
        for i in items:
            for key, val in (("by_family", i["family"]), ("by_status", i["status"]),
                             ("by_risk", i["risk"])):
                out[key][val] = out[key].get(val, 0) + 1
        return out

    def check(self, role, name, consume=False):
        """Policy decision for role -> tool (allow/deny by role, rate limit)."""
        from ..toolkit.security_ops import PolicyEngine
        m = self.meta(name)
        if m is None:
            return {"allowed": False, "reason": f"unknown tool {name!r}"}
        eng = getattr(self.ctx, "policy_engine", None) or PolicyEngine()
        return eng.check(role, m, consume=consume)

    def call(self, name, args=None, role="admin", actor=""):
        """Governed direct call: policy check (consumes rate limit), audit, metrics.
        Approval-gated tools called here are denied by their own handler (no approver);
        human approval only happens through Agent._invoke."""
        from ..toolkit.ops import METRICS
        from ..toolkit.security_ops import AuditLog
        args = dict(args or {})
        d = self.check(role, name, consume=True)
        audit = AuditLog(self.ctx)
        if not d["allowed"]:
            METRICS.incr(f"tool.{name}.denied")
            audit.append(actor or role, "tool.call", name, "denied", d["reason"])
            return f"DENIED: {d['reason']}"
        try:
            out = self._tools[name]["handler"](**args)
        except TypeError as e:
            audit.append(actor or role, "tool.call", name, "error", str(e))
            return f"ERROR: bad arguments for {name}: {e}"
        res = str(out)
        outcome = ("denied" if res.startswith(("DENIED", "DISABLED")) else
                   "error" if res.startswith(("ERROR", "NOT CONFIGURED")) else "ok")
        audit.append(actor or role, "tool.call", name, outcome, ", ".join(sorted(args)))
        return out
