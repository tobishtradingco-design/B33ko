"""Generate docs/TOOL_REGISTRY.md (plain ASCII) from the live registry."""
from . import listing
from .meta import FAMILIES


def _env(t):
    parts = list(t["env"]) + [" or ".join(g) for g in t["env_any"]]
    return ", ".join(parts) if parts else "-"


def bare_status(t):
    """Status in an environment with no optional env set: configured only when the
    tool needs no env at all. Runtime status is computed from the real env."""
    return "configured" if not t["env"] and not t["env_any"] else "not configured"


def markdown(items=None):
    items = items if items is not None else listing()
    fams, stat = {}, {}
    for t in items:
        fams.setdefault(t["family"], []).append(t)
        s = bare_status(t)
        stat[s] = stat.get(s, 0) + 1
    L = ["# Tool registry", "",
         "Generated from the live registry: `cd hark-open && python3 -m agent.toolkit --markdown`.",
         "Do not edit by hand; regenerate after adding tools.", "",
         "Every tool carries: family, risk (read < write < external < money), whether it is",
         "approval-gated, the env it needs, and a status computed from env presence only",
         "(`configured` / `not configured`; no network call). The Status column below is the",
         "status with no optional env set; at runtime use `ToolRegistry(ctx).list_tools()`,",
         "`agent.toolkit.listing()`, or `python3 -m agent.toolkit --json`.", "",
         "Approval-gated tools use the single-use approval token flow (preview, human yes,",
         "core-minted token bound to the exact arguments). Called without an approver they",
         "return DENIED (default deny).", "",
         "## Totals", "",
         f"- Tools: {len(items)}",
         f"- Approval-gated: {sum(1 for t in items if t['approval'])}",
         f"- Configured with no env set: {stat.get('configured', 0)}; "
         f"needs env: {stat.get('not configured', 0)}", "",
         "| Family | Tools |", "|---|---|"]
    order = list(FAMILIES) + sorted(f for f in fams if f not in FAMILIES)
    for f in order:
        if f in fams:
            L.append(f"| {f} | {len(fams[f])} |")
    for f in order:
        if f not in fams:
            continue
        L += ["", f"## {f}", "", FAMILIES.get(f, ""), "",
              "| Tool | Risk | Approval | Requires env | Status (no env) | Description |",
              "|---|---|---|---|---|---|"]
        for t in sorted(fams[f], key=lambda x: x["name"]):
            d = t["description"].replace("|", "/")
            L.append(f"| {t['name']} | {t['risk']} | {'yes' if t['approval'] else 'no'} | "
                     f"{_env(t)} | {bare_status(t)} | {d} |")
    L += ["", "## Policy roles (defaults)", "",
          "Per-tool allow/deny by role and per-tool rate limits: `agent/toolkit/security_ops.py`",
          "(`PolicyEngine`; override with a JSON file in HARK_TOOL_POLICY). Rate limits per",
          "60 s window by risk: read 120, write 60, external 10, money 3.", "",
          "| Role | Families | Max risk |", "|---|---|---|"]
    from .security_ops import DEFAULT_ROLES
    for r, c in DEFAULT_ROLES.items():
        L.append(f"| {r} | {', '.join(c['families'])} | {c['max_risk']} |")
    L += ["", "## Baseline reconciliation", "",
          "Documented baseline: 24 runtime tools in seven groups (assistant 5, communication 4,",
          "web 3, coding 3, documents 3, design 3, workflows 3), extended tools github_read,",
          "skydive_inspect, cron_add, queue_add, and flag-gated stripe_order and",
          "generate_image_asset. All 30 are registered under their original names and params",
          "(tests/test_toolkit_registry.py checks each). stripe_order and generate_image_asset",
          "now have real execution paths (agent/toolkit/runtime_ext.py): stripe_order is off",
          "unless HARK_ENABLE_PAYMENTS=1, then a token-gated Stripe PaymentIntent through",
          "agent/integrations/stripe_pay.py; generate_image_asset is off unless",
          "HARK_ENABLE_IMAGE_GEN=1, then agent/integrations/imagegen.py (OpenAI or Cloudflare,",
          "daily cost cap). The builtin modules commerce.py and design.py are unchanged; the",
          "registry installs these versions over them.", "",
          "## Load order", "",
          "1. builtin groups (agent/tools/*)  2. runtime_ext overrides for the two flag-gated",
          "tools  3. integrations (agent/integrations/tools.py)  4. toolkit families",
          "(agent/toolkit)  5. publish tools (agent/publish/tools.py) and MCP tools",
          "(agent/mcp/tools.py, named mcp__server__tool) when those modules exist. Steps 3-5",
          "never replace an earlier name. Publish and MCP tools appear in this file only when",
          "they were registered at generation time.", "",
          "## Reading the registry from code", "",
          "- `agent.toolkit.listing(ctx=None)`: list of {name, family, risk, approval, env,",
          "  status, missing_env, description} (for /api/status or the CLI).",
          "- `agent.toolkit.summary(ctx=None)`: counts by family, status and risk.",
          "- `ToolRegistry(ctx).meta(name)`, `.list_tools()`, `.summary()`.",
          "- `ToolRegistry(ctx).check(role, name)`: policy decision; `.call(name, args, role)`",
          "  runs a tool with policy, rate limit, audit log and metrics.",
          "- `python3 -m agent.toolkit [--json | --summary | --markdown]`.", "",
          "## Webhook signatures", "",
          "Outbound (webhook_send, secret HARK_WEBHOOK_SECRET) and inbound (per-hook secret",
          "returned once by webhook_register_inbound) use the same scheme:",
          "`X-B33ko-Timestamp: <unix seconds>` and",
          "`X-B33ko-Signature: sha256=<hex HMAC-SHA256(secret, timestamp + '.' + raw body)>`,",
          "with a 300 s replay window. An HTTP route can call",
          "`agent.toolkit.automation.WebhookRegistry(ctx).handle(name, body, headers)`, which",
          "verifies and publishes the payload on the event bus (topic webhook.<name>).",
          "No route is wired in web.py yet."]
    text = "\n".join(L) + "\n"
    return text.encode("ascii", "replace").decode("ascii")
