"""ToolRegistry: schema building, dispatch metadata, approval flags."""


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


class ToolRegistry:
    def __init__(self, ctx):
        self.ctx = ctx
        self._tools = {}
        from . import builtin
        for mod in builtin.MODULES:
            for t in mod.tools(ctx):
                self._tools[t["name"]] = t
        from ..integrations import tools as integration_tools  # Stripe/Google/Slack/SMS/...
        for t in integration_tools.tools(ctx):
            self._tools.setdefault(t["name"], t)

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
