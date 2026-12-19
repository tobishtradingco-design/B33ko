"""Tool registry: builds every tool once and exposes OpenAI-style schemas."""
from .builtin import build_tools


class ToolRegistry:
    def __init__(self, ctx, plugins_dir=None):
        self.ctx = ctx
        self._tools = {t["name"]: t for t in build_tools(ctx)}
        self.warnings = []
        self.plugin_tools = []
        if ctx.depth == 0:
            from ..plugins import load_plugins

            extra, self.warnings = load_plugins(plugins_dir)
            for t in extra:
                if t["name"] in self._tools:
                    self.warnings.append(f"plugin tool name clashes with existing tool: {t['name']}")
                    continue
                self._tools[t["name"]] = t
                self.plugin_tools.append(t["name"])

    def get(self, name):
        return self._tools.get(name)

    def names(self):
        return sorted(self._tools)

    def schemas(self):
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in self._tools.values()
        ]
