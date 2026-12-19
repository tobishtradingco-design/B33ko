"""Aggregates all tool groups. BASELINE_GROUPS = 24 built-in tools; EXTENDED_GROUPS adds P1/P3 tools."""
import os
from . import assistant, comms, web, coding, docs, design, workflows, ext_tools

BASELINE_GROUPS = [assistant, comms, web, coding, docs, design, workflows]
EXTENDED_GROUPS = [ext_tools]


def build_tools(ctx, include_extended=None):
    tools = []
    for g in BASELINE_GROUPS:
        tools.extend(g.tools(ctx))
    use_ext = (os.getenv("HARK_INCLUDE_EXTENDED_TOOLS", "1") == "1") if include_extended is None else bool(include_extended)
    if use_ext:
        for g in EXTENDED_GROUPS:
            tools.extend(g.tools(ctx))
    names = [t["name"] for t in tools]
    assert len(names) == len(set(names)), "duplicate tool names"
    return tools
