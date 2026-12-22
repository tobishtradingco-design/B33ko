"""Tool metadata for the master registry: family, risk, approval, env, status.

Every tool in the registry gets the same metadata record, whether it came from the
builtin groups, the integrations, the toolkit families or the publish module:

  family      one of FAMILIES (the unified tool families from the knowledge base)
  risk        read | write | external | money   (worst effect the tool can have)
  approval    True when the tool is approval-gated (taken from the tool itself)
  env         env vars that must ALL be set for the tool to be usable
  env_any     groups where at least ONE var of each group must be set
  status      "configured" / "not configured", computed from env presence only.
              No network call is ever made to decide status.
"""
import os

CONFIGURED = "configured"
NOT_CONFIGURED = "not configured"

RISKS = ("read", "write", "external", "money")

FAMILIES = {
    "messaging": "Messaging: email, Slack, SMS, Telegram",
    "web": "Web and research: search, fetch, browser",
    "files": "Files and documents: read/write/edit/search, PDF/DOCX/XLSX/CSV",
    "memory": "Memory and knowledge: save, recall, consolidate, expire, export, delete",
    "ai": "AI models: embeddings, vector search, speech, media understanding",
    "media": "Media: image generation, SVG",
    "developer": "Developer environment: code, commands, tests, GitHub",
    "database": "Database: read-only SQL, schema, backup/restore",
    "automation": "Automation: scheduler, queues, workflows, event bus, webhooks",
    "business": "Business systems: calendar, payments, Google account",
    "security": "Security: policy engine, secret scanner, audit log",
    "deployment": "Deployment and observability: publish, health, logs, metrics",
    "agents": "Agent control plane: create, delegate, message, status, cancel, collect",
    "mcp": "MCP: tools exposed by configured MCP servers (external, approval per agent/mcp)",
    "utility": "Utility: time and other small helpers",
}

# Metadata for tools that existed before the master registry (names unchanged).
# name -> (family, risk, env, env_any)
_G = ["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET", "GOOGLE_OAUTH_REDIRECT_URI",
      "HARK_TOKEN_KEY"]
_TW = ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"]
EXISTING = {
    # assistant
    "remember": ("memory", "write", [], []),
    "recall": ("memory", "read", [], []),
    "current_time": ("utility", "read", [], []),
    "read_file": ("files", "read", [], []),
    "run_code": ("developer", "write", [], []),
    # comms
    "send_email": ("messaging", "external", ["SMTP_HOST"], []),
    "read_inbox": ("messaging", "read", ["IMAP_HOST"], []),
    "add_calendar_event": ("business", "write", [], []),
    "list_calendar_events": ("business", "read", [], []),
    # web
    "browser": ("web", "read", [], []),
    "web_fetch": ("web", "read", [], []),
    "web_research": ("web", "read", [], []),
    # coding
    "write_code": ("developer", "write", [], []),
    "run_tests": ("developer", "write", [], []),
    "run_command": ("developer", "write", [], []),
    "scaffold_app": ("developer", "write", [], []),
    # docs / design
    "create_doc": ("files", "write", [], []),
    "create_sheet": ("files", "write", [], []),
    "create_deck": ("files", "write", [], []),
    "generate_svg": ("media", "write", [], []),
    "build_landing_page": ("files", "write", [], []),
    "generate_image_asset": ("media", "external", ["HARK_ENABLE_IMAGE_GEN"], []),
    "publish_site": ("deployment", "external", ["HARK_ENABLE_PUBLISH"], []),
    # workflows / ext
    "list_specialties": ("automation", "read", [], []),
    "save_specialty": ("automation", "write", [], []),
    "run_specialty": ("automation", "read", [], []),
    "github_read": ("developer", "read", [], []),
    "skydive_inspect": ("deployment", "read", ["SKYDIVE_URL"], []),
    "cron_add": ("automation", "write", [], []),
    "queue_add": ("automation", "write", [], []),
    # commerce
    "stripe_order": ("business", "money", ["HARK_ENABLE_PAYMENTS"], []),
    # integrations
    "integrations_status": ("deployment", "read", [], []),
    "stripe_payment_prepare": ("business", "read", ["STRIPE_SECRET_KEY"], []),
    "stripe_payment_execute": ("business", "money", ["STRIPE_SECRET_KEY"], []),
    "google_oauth_start": ("business", "read", _G, []),
    "google_oauth_finish": ("business", "write", _G, []),
    "gmail_list": ("messaging", "read", _G, []),
    "gmail_read": ("messaging", "read", _G, []),
    "gmail_draft": ("messaging", "write", _G, []),
    "gmail_send": ("messaging", "external", _G, []),
    "gcal_list": ("business", "read", _G, []),
    "gcal_create": ("business", "external", _G, []),
    "slack_post": ("messaging", "external", ["SLACK_BOT_TOKEN"], []),
    "sms_send": ("messaging", "external", _TW, []),
    "image_generate": ("media", "external", [],
                       [["OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN"]]),
    "media_understand": ("ai", "read", [], []),
}

# Tools from optional modules written elsewhere (agent/publish/tools.py). Used only
# when the tool dict carries no family of its own. site_publish needs a configured
# host: VERCEL_TOKEN, or CLOUDFLARE_API_TOKEN + CLOUDFLARE_ACCOUNT_ID (shown here as
# one-of; the publish module reports the exact per-host status).
EXISTING.update({
    "site_build": ("deployment", "write", [], []),
    "site_preview": ("deployment", "write", [], []),
    "site_publish": ("deployment", "external", [], [["VERCEL_TOKEN", "CLOUDFLARE_API_TOKEN"]]),
    "site_publish_status": ("deployment", "read", [], []),
})

# Name-prefix fallback for tools registered later (e.g. publish tools) that carry no
# metadata of their own.
_PREFIX = [("mcp__", "mcp"), ("publish", "deployment"), ("deploy", "deployment"), ("gmail", "messaging"),
           ("slack", "messaging"), ("sms", "messaging"), ("telegram", "messaging"),
           ("stripe", "business"), ("gcal", "business"), ("memory", "memory"),
           ("db_", "database"), ("site_", "deployment"), ("fs_", "files"), ("agent_", "agents")]


def status_for(env=(), env_any=()):
    """Return (status, missing) from env presence only."""
    miss = [n for n in env if not os.getenv(n)]
    for group in env_any or ():
        if not any(os.getenv(n) for n in group):
            miss.append(" or ".join(group))
    return (CONFIGURED if not miss else NOT_CONFIGURED), miss


def describe(t):
    """Metadata record for one registered tool dict."""
    name = t["name"]
    approval = bool(t.get("needs_approval"))
    if t.get("family"):
        fam, risk = t["family"], t.get("risk") or ("external" if approval else "write")
        env, env_any = list(t.get("env") or []), list(t.get("env_any") or [])
    elif name in EXISTING:
        fam, risk, env, env_any = EXISTING[name]
    else:
        fam = next((f for p, f in _PREFIX if name.startswith(p)), "utility")
        risk = "external" if approval else "write"  # conservative default
        env, env_any = [], []
    status, miss = status_for(env, env_any)
    return {"name": name, "family": fam, "risk": risk, "approval": approval,
            "env": list(env), "env_any": [list(g) for g in env_any],
            "status": status, "missing_env": miss,
            "description": t.get("description", "")}
