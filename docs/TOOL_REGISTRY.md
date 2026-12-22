# Tool registry

Generated from the live registry: `cd hark-open && python3 -m agent.toolkit --markdown`.
Do not edit by hand; regenerate after adding tools.

Every tool carries: family, risk (read < write < external < money), whether it is
approval-gated, the env it needs, and a status computed from env presence only
(`configured` / `not configured`; no network call). The Status column below is the
status with no optional env set; at runtime use `ToolRegistry(ctx).list_tools()`,
`agent.toolkit.listing()`, or `python3 -m agent.toolkit --json`.

Approval-gated tools use the single-use approval token flow (preview, human yes,
core-minted token bound to the exact arguments). Called without an approver they
return DENIED (default deny).

## Totals

- Tools: 94
- Approval-gated: 12
- Configured with no env set: 72; needs env: 22

| Family | Tools |
|---|---|
| messaging | 8 |
| web | 3 |
| files | 14 |
| memory | 8 |
| ai | 6 |
| media | 3 |
| developer | 6 |
| database | 4 |
| automation | 11 |
| business | 9 |
| security | 5 |
| deployment | 10 |
| agents | 6 |
| utility | 1 |

## messaging

Messaging: email, Slack, SMS, Telegram

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| gmail_draft | write | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Create a Gmail draft (not sent). |
| gmail_list | read | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | List Gmail messages matching a query. |
| gmail_read | read | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Read one Gmail message. |
| gmail_send | external | yes | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Send an email via Gmail (approval). |
| read_inbox | read | no | IMAP_HOST | not configured | Read inbox headers. |
| send_email | external | yes | SMTP_HOST | not configured | Send email. IRREVERSIBLE: needs approval. |
| slack_post | external | yes | SLACK_BOT_TOKEN | not configured | Post a Slack message with the bot token (approval). |
| sms_send | external | yes | TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER | not configured | Send an SMS via Twilio (approval). |

## web

Web and research: search, fetch, browser

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| browser | read | no | - | configured | Open a page (playwright or fallback). |
| web_fetch | read | no | - | configured | Fetch a public page. |
| web_research | read | no | - | configured | Quick web search. |

## files

Files and documents: read/write/edit/search, PDF/DOCX/XLSX/CSV

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| build_landing_page | write | no | - | configured | Build landing HTML. |
| create_deck | write | no | - | configured | Create a deck (slides as JSON). |
| create_doc | write | no | - | configured | Create a document. |
| create_sheet | write | no | - | configured | Create a spreadsheet (rows as JSON). |
| csv_generate | write | no | - | configured | Generate a CSV from rows (JSON list of lists). |
| docx_generate | write | no | - | configured | Generate a Word .docx ('# ' lines become headings). |
| fs_edit | write | no | - | configured | Replace exact text in a workspace file (unique unless replace_all). |
| fs_list | read | no | - | configured | List a workspace directory. |
| fs_read | read | no | - | configured | Read a workspace text file (offset/limit in bytes). |
| fs_search | read | no | - | configured | Search workspace text files (substring or regex). |
| fs_write | write | no | - | configured | Write (or append to) a workspace file. |
| pdf_generate | write | no | - | configured | Generate a PDF in the workspace from a title and text body. |
| read_file | read | no | - | configured | Read a workspace file. |
| xlsx_generate | write | no | - | configured | Generate an Excel .xlsx from rows (JSON list of lists). |

## memory

Memory and knowledge: save, recall, consolidate, expire, export, delete

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| memory_consolidate | write | no | - | configured | Merge duplicate memories (keeps newest copy). |
| memory_delete | write | yes | - | configured | Delete memories by id or text match (user approval). |
| memory_expire | write | no | - | configured | Remove memories whose TTL has passed. |
| memory_export | write | no | - | configured | Export memories, projects, summaries and graph to a workspace JSON. |
| memory_list | read | no | - | configured | List stored memories with ids and expiry. |
| memory_remember_ttl | write | no | - | configured | Save a memory that expires after ttl_days. |
| recall | read | no | - | configured | Search memory. |
| remember | write | no | - | configured | Save a durable user fact. |

## ai

AI models: embeddings, vector search, speech, media understanding

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| embed_text | read | no | - | configured | Embed text with the configured provider (local fallback). |
| media_understand | read | no | - | configured | Transcribe voice, describe photo, or extract document text from a workspace file. |
| tts_speak | external | no | HARK_TTS_API_KEY or OPENAI_API_KEY | not configured | Text-to-speech to a workspace audio file (OpenAI-compatible). |
| vector_delete | write | no | - | configured | Remove one document from the vector store. |
| vector_search | read | no | - | configured | Cosine-similarity search over stored embeddings. |
| vector_upsert | write | no | - | configured | Store a document embedding in the SQLite vector store. |

## media

Media: image generation, SVG

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| generate_image_asset | external | no | HARK_ENABLE_IMAGE_GEN, OPENAI_API_KEY or CLOUDFLARE_API_TOKEN | not configured | Flag-gated image generation (cost-capped provider). |
| generate_svg | write | no | - | configured | Script-free SVG. |
| image_generate | external | no | OPENAI_API_KEY or CLOUDFLARE_API_TOKEN | not configured | Generate an image for design work (cost-capped). |

## developer

Developer environment: code, commands, tests, GitHub

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| github_read | read | no | - | configured | Read-only GitHub file read. |
| run_code | write | no | - | configured | Run Python in sandbox. |
| run_command | write | no | - | configured | Allow-listed command, no shell. |
| run_tests | write | no | - | configured | Run unittest discovery. |
| scaffold_app | write | no | - | configured | Scaffold a tiny app. |
| write_code | write | no | - | configured | Write a workspace file. |

## database

Database: read-only SQL, schema, backup/restore

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| db_backup | write | no | - | configured | Back up the app database to a workspace file. |
| db_query | read | no | - | configured | Read-only SQL on the app database (SELECT/WITH/EXPLAIN/PRAGMA info). |
| db_restore | write | yes | - | configured | Restore the app database from a workspace backup (approval). |
| db_schema | read | no | - | configured | List tables, columns and row counts of the app database. |

## automation

Automation: scheduler, queues, workflows, event bus, webhooks

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| cron_add | write | no | - | configured | Schedule recurring task. |
| event_history | read | no | - | configured | Recent bus events (topic filter, '*' suffix allowed). |
| event_publish | write | no | - | configured | Publish an event on the in-process event bus. |
| list_specialties | read | no | - | configured | List workflows. |
| queue_add | write | no | - | configured | Queue background task; replies 'queued'. |
| run_specialty | read | no | - | configured | Render a workflow. |
| save_specialty | write | no | - | configured | Save a workflow template. |
| webhook_list_inbound | read | no | - | configured | List inbound webhooks (no secrets). |
| webhook_register_inbound | write | no | - | configured | Register an inbound webhook; returns its signing secret once. |
| webhook_remove_inbound | write | no | - | configured | Remove an inbound webhook. |
| webhook_send | external | yes | HARK_WEBHOOK_SECRET | not configured | Send an HMAC-signed JSON webhook to an https URL (approval). |

## business

Business systems: calendar, payments, Google account

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| add_calendar_event | write | no | - | configured | Add local calendar event. |
| gcal_create | external | yes | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Create a Google Calendar event (approval). RFC3339 times. |
| gcal_list | read | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | List Google Calendar events for the next N days. |
| google_oauth_finish | write | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Finish Google OAuth with the redirect's code and state. |
| google_oauth_start | read | no | GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI, HARK_TOKEN_KEY | not configured | Get the Google consent URL (OAuth code + PKCE). |
| list_calendar_events | read | no | - | configured | List local events. |
| stripe_order | money | yes | HARK_ENABLE_PAYMENTS, STRIPE_SECRET_KEY | not configured | Flag-gated Stripe payment (preview, then approval). |
| stripe_payment_execute | money | yes | STRIPE_SECRET_KEY | not configured | Create the previewed Stripe PaymentIntent/Checkout Session (approval). |
| stripe_payment_prepare | read | no | STRIPE_SECRET_KEY | not configured | Preview a Stripe charge (no effect). kind: payment_intent or checkout_session. |

## security

Security: policy engine, secret scanner, audit log

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| audit_append | write | no | - | configured | Append an entry to the audit log (secrets redacted). |
| audit_query | read | no | - | configured | Query the audit log (actor, action with * wildcard). |
| policy_check | read | no | - | configured | Would this role be allowed to use this tool? (no side effects) |
| policy_roles | read | no | - | configured | Show the role policy (families, max risk, deny lists). |
| secret_scan | read | no | - | configured | Scan workspace files for leaked secrets (never prints values). |

## deployment

Deployment and observability: publish, health, logs, metrics

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| health_check | read | no | - | configured | Health of database, workspace, disk and tool registry. |
| integrations_status | read | no | - | configured | Each integration: configured / not configured (env only). |
| logs_recent | read | no | - | configured | Recent log lines (in-process ring, plus HARK_LOG_FILE), redacted. |
| metrics_snapshot | read | no | - | configured | Counters: tool calls, errors and denials by tool. |
| publish_site | external | yes | HARK_ENABLE_PUBLISH | not configured | Publish a site (flag-gated, approval). |
| site_build | write | no | - | configured | Render a static website from a JSON spec into workspace sites/<name>/ (escaped text, https/mailto links only). |
| site_preview | write | no | - | configured | Serve sites/<name>/ on 127.0.0.1 at a free port; returns the URL. |
| site_publish | external | yes | VERCEL_TOKEN or CLOUDFLARE_API_TOKEN | not configured | Publish sites/<name>/ to a public host (vercel or cloudflare_pages) under a project name. Needs the user's approval; the approved content digest is re-checked before upload. |
| site_publish_status | read | no | - | configured | Publish hosts: configured / not configured (env only). |
| skydive_inspect | read | no | SKYDIVE_URL | not configured | Inspect a topology target (needs SKYDIVE_URL). |

## agents

Agent control plane: create, delegate, message, status, cancel, collect

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| agent_cancel | write | no | - | configured | Cancel a run (queued: never starts; running: result discarded). |
| agent_collect | read | no | - | configured | Get a run's result, optionally waiting up to N seconds. |
| agent_create | write | no | - | configured | Start a specialist subagent (research/code/design/writer/browser). |
| agent_delegate | write | no | - | configured | Plan a goal and run specialists in parallel; returns a run id. |
| agent_message | write | no | - | configured | Send extra instructions to an active run. |
| agent_status | read | no | - | configured | Status of one run or all runs. |

## utility

Utility: time and other small helpers

| Tool | Risk | Approval | Requires env | Status (no env) | Description |
|---|---|---|---|---|---|
| current_time | read | no | - | configured | Current date/time. |

## Policy roles (defaults)

Per-tool allow/deny by role and per-tool rate limits: `agent/toolkit/security_ops.py`
(`PolicyEngine`; override with a JSON file in HARK_TOOL_POLICY). Rate limits per
60 s window by risk: read 120, write 60, external 10, money 3.

| Role | Families | Max risk |
|---|---|---|
| admin | * | money |
| assistant | messaging, business, memory, web, files, ai, media, utility, automation, agents | money |
| research | web, files, memory, ai, utility | read |
| developer | developer, files, database, web, ai, utility | write |
| qa | developer, files, web, database, deployment, utility | write |
| security | security, files, database, deployment, automation, utility | write |
| operations | automation, deployment, database, security, agents, utility | external |

## Baseline reconciliation

Documented baseline: 24 runtime tools in seven groups (assistant 5, communication 4,
web 3, coding 3, documents 3, design 3, workflows 3), extended tools github_read,
skydive_inspect, cron_add, queue_add, and flag-gated stripe_order and
generate_image_asset. All 30 are registered under their original names and params
(tests/test_toolkit_registry.py checks each). stripe_order and generate_image_asset
now have real execution paths (agent/toolkit/runtime_ext.py): stripe_order is off
unless HARK_ENABLE_PAYMENTS=1, then a token-gated Stripe PaymentIntent through
agent/integrations/stripe_pay.py; generate_image_asset is off unless
HARK_ENABLE_IMAGE_GEN=1, then agent/integrations/imagegen.py (OpenAI or Cloudflare,
daily cost cap). The builtin modules commerce.py and design.py are unchanged; the
registry installs these versions over them.

## Load order

1. builtin groups (agent/tools/*)  2. runtime_ext overrides for the two flag-gated
tools  3. integrations (agent/integrations/tools.py)  4. toolkit families
(agent/toolkit)  5. publish tools (agent/publish/tools.py) and MCP tools
(agent/mcp/tools.py, named mcp__server__tool) when those modules exist. Steps 3-5
never replace an earlier name. Publish and MCP tools appear in this file only when
they were registered at generation time.

## Reading the registry from code

- `agent.toolkit.listing(ctx=None)`: list of {name, family, risk, approval, env,
  status, missing_env, description} (for /api/status or the CLI).
- `agent.toolkit.summary(ctx=None)`: counts by family, status and risk.
- `ToolRegistry(ctx).meta(name)`, `.list_tools()`, `.summary()`.
- `ToolRegistry(ctx).check(role, name)`: policy decision; `.call(name, args, role)`
  runs a tool with policy, rate limit, audit log and metrics.
- `python3 -m agent.toolkit [--json | --summary | --markdown]`.

## Webhook signatures

Outbound (webhook_send, secret HARK_WEBHOOK_SECRET) and inbound (per-hook secret
returned once by webhook_register_inbound) use the same scheme:
`X-B33ko-Timestamp: <unix seconds>` and
`X-B33ko-Signature: sha256=<hex HMAC-SHA256(secret, timestamp + '.' + raw body)>`,
with a 300 s replay window. An HTTP route can call
`agent.toolkit.automation.WebhookRegistry(ctx).handle(name, body, headers)`, which
verifies and publishes the payload on the event bus (topic webhook.<name>).
No route is wired in web.py yet.
