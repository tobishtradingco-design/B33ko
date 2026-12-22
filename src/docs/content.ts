export const BUILD_ID = 'b33ko-ops-20261218-01';

export interface DocPage { id: string; title: string; body: string }

export const DOCS: DocPage[] = [
  {
    id: 'recovery-state',
    title: 'Recovery: real project state',
    body: `# Recovery: real project state (18 Dec 2026)

This platform is a NEW, INDEPENDENT build. It does not claim to be the
original dashboard or Python suite, whose full source cannot currently be
transferred or verified.

## Preserved reference (untouched)
- Preview: https://b33ko-hark-open-preview-1f8w.arcada.app/ (HTTP 200, React
  SPA, client-rendered; static fetch exposes only the title
  "b33ko — busy as a bee"). It is preserved as a recovery reference and
  this deployment does not overwrite it.

## Inspected inputs
- input 1 (39 pages): Hark Open suite spec + Python source listing. 24 tools
  in 7 groups, Telegram gateway, landing site, Web Engineering skill,
  18 unit tests. Telegram/email/Playwright paths NOT run against live services.
- input 2 (24 pages): B33KO Agent OS v1.0 (FastAPI) full documentation +
  source appendix. Companion ZIP b33ko-agent-os-v1.zip was NOT supplied.
- input 3 (92 pages): complete package incl. gap audit G1..G36 (9 Built,
  19 Missing, 7 Partial, 1 Not built), builder prompt, full source,
  catalog.json, plugins/examples.json, site, skill.
- input 4 (HTML): exhaustive build & audit report G1..G37; states archive
  b33ko-hark-suite.zip was NOT present; 29 mock tests passed; live external
  services NOT executed.
- brand images: campaign collage, master logo, business flyer
  (charles-tobiko.surge.sh, Nairobi, Kenya).

## Reconciled without invention
- Skill catalog: all 103 entries / 17 categories recovered exactly
  (6 In v1.0, 11 Record only, 86 Blueprint) with the 6 tool mappings
  (build_landing_page x1, create_sheet x1, create_doc x3, create_deck x1).
- 24 baseline tools + 5 extended tools + 20 plugin templates recorded as
  specified; only implemented runners are executable here (note, web_fetch,
  llm, telegram_notify).
- Telegram deeplinks (godmode, github, cron, skydive, files, home) and the
  /yes /no approval pattern preserved.
- Safety invariants preserved: default-deny approvals, allow-listed
  Telegram, SSRF-guarded fetch, no secrets in prompts/logs/downloads.

## Missing inputs (reported, not claimed)
- b33ko-hark-suite.zip and b33ko-agent-os-v1.zip (no transferable source).
- Preview dashboard source (separate creation, not transferable).
- TELEGRAM_BOT_TOKEN for @b33ko_bot + TELEGRAM_ALLOWED_IDS.
- OPENROUTER_API_KEY, GROQ_API_KEY, GEMINI_API_KEY, OLLAMA_BASE_URL.
- CLOUDFLARE_API_TOKEN, CLOUDFLARE_ZONE_ID.
- ADMIN_API_KEY bootstrap secret (operator must set) and production
  hosting credentials beyond this Vercel + Supabase project.
`,
  },
  {
    id: 'architecture',
    title: 'Architecture',
    body: `# Architecture (${BUILD_ID})

## Layers
- Web dashboard: Vite + React + TypeScript + Tailwind. Accessible,
  responsive, no secrets in the bundle. All data via /api/*.
- API: Vercel serverless functions (api/*.js, Node). Every route:
  CORS, instance-local rate limit (120 req/min/IP), auth
  (Supabase JWT role or ADMIN_API_KEY bootstrap), input validation,
  audit + activity writes, sanitized errors.
- Database: Supabase Postgres, 15 tables (see migrations/001_init.sql).
  The database holds no credentials by design; settings/integration
  writes reject secret-like keys.
- Worker: POST /api/worker tick (Vercel Cron, dashboard button, or API).
  Fires due schedules, claims jobs with 5-minute leases, executes by kind:
  note (bookkeeping), web_fetch (real SSRF-guarded fetch), llm (live
  provider only, else honest failure), telegram_notify (token + allow-list
  + optional approval gate, else honest failure/held).

## Task lifecycle
- draft -> queued -> running -> done | failed | cancelled
- running -> needs_approval -> done requires an approved approval record.
- Queued tasks auto-enqueue one worker job (idempotent).
- Failed jobs retry with backoff to max_attempts, then dead-letter.
- Approvals: requesters cannot self-approve (admin override only);
  denied task approvals fail the task.

## Provider routing
- Order: ollama -> openrouter -> groq -> gemini. Active provider stored in
  app_settings. Integrations show live / mock / unavailable; mode=live is
  set ONLY by a passing probe, never manually.
- Telegram: webhook (?webhook=1&secret=...) with allow-list, /start deeplinks,
  /status /tasks /task /approvals /yes /no, outbound allow-listed sends.
`,
  },
  {
    id: 'api',
    title: 'API reference',
    body: `# API reference

Auth: Authorization: Bearer <supabase JWT> (role from app_users) or
X-API-Key: <ADMIN_API_KEY> (admin automation). Default deny otherwise.

- GET  /api/health            public liveness + build id
- GET  /api/status            live counts, integrations, recent activity
- CRUD /api/agents            agents (+ heartbeat, memory/task counts)
- CRUD /api/agent-memory      remember / recall / forget (?agent_id, ?q)
- CRUD /api/tasks             + action=transition | request_approval
- CRUD /api/queue             + action=requeue | cancel
- POST /api/worker            {action:'tick'} schedules + job execution
- CRUD /api/schedules         persistent schedules (interval minutes)
- CRUD /api/catalog           skill catalog (In v1.0 promotion: admin)
- CRUD /api/workflows         + action=run (fans out to tasks+jobs)
- GET  /api/activity          activity history (?action, ?entity_type)
- GET  /api/audit             audit log, operator+ (?allowed, ?action)
- CRUD /api/integrations      + action=probe (live check, sets mode)
- GET  /api/providers         routing table + credential presence (no values)
- POST /api/providers         {action:'set_active', provider}
- GET  /api/approvals         list (?status)
- POST /api/approvals         {action:'request'} | {action:'decide'}
- GET  /api/diagnostics       past check results
- POST /api/diagnostics       {action:'run', check?} run checks
- GET  /api/users             ?me=1 self | list (admin)
- POST /api/users             {action:'register'} self-register viewer
- PUT  /api/users             role/active (admin, last-admin guard)
- CRUD /api/settings          non-secret settings (secrets refused)
- GET  /api/backups           list | ?id=&download=1 JSON export
- POST /api/backups           {action:'create'} | {action:'restore'}
- GET  /api/telegram          config status (+?live=1 getMe, operator+)
- POST /api/telegram          {action:'parse_test'} MOCKED | {action:'send'}
- POST /api/telegram?webhook=1&secret=...  Telegram updates (secret-gated)

Errors: {error, message} with 400 validation, 401 auth, 403 default-deny,
409 conflict, 429 rate limit, 503 unavailable (missing credential/config).
`,
  },
  {
    id: 'install',
    title: 'Installation',
    body: `# Installation (clean, reproducible)

## Prerequsites
- Node 20+, a Supabase project, Vercel account (or any Node host).

## Steps
1. npm ci
2. cp .env.example .env and fill server values (never commit .env).
   Required for full function: VITE_SUPABASE_URL,
   VITE_SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, ADMIN_API_KEY.
   Optional: OLLAMA_BASE_URL, OPENROUTER_API_KEY, GROQ_API_KEY,
   GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS,
   TELEGRAM_WEBHOOK_SECRET, CLOUDFLARE_API_TOKEN, CLOUDFLARE_ZONE_ID.
3. Apply migrations/001_init.sql to Supabase (SQL editor), or create the
   15 tables with the documented columns.
4. node scripts/seed.mjs (baseline agents, integrations, workflows,
   schedule, settings, 103 catalog rows).
5. npm run build, then deploy (Vercel: import repo, set env vars).
6. Sign in: first registered user becomes admin (documented bootstrap).
7. Run Diagnostics, probe each integration, run a worker tick.

## Telegram webhook
Set TELEGRAM_WEBHOOK_SECRET, deploy, then:
https://api.telegram.org/bot<TOKEN>/setWebhook?url=<APP>/api/telegram?webhook=1&secret=<SECRET>
`,
  },
  {
    id: 'operations',
    title: 'Operations',
    body: `# Operations

## Daily
- Overview: open tasks, pending jobs, pending approvals, integration modes.
- Queue: dead jobs need triage (view last_error, fix cause, requeue).
- Approvals: pending items are default-deny; decide explicitly.

## Worker & scheduler
- Serverless has no daemon: schedule POST /api/worker {action:'tick'}
  via Vercel Cron (see deploy/vercel.example.json) or press Run tick.
- Expired leases auto-release; retries back off; dead-letter is terminal
  until requeued.

## Backups & recovery
- Backups page: Create backup (JSON snapshot of 14 tables, no secrets
  exist to leak), Download JSON, Restore (admin; restores only
  agents/schedules/catalog/workflows/integrations/settings).
- Database recovery: re-apply migrations/001_init.sql, re-seed, restore a
  downloaded backup JSON via the API, re-run diagnostics.
- Rollback: redeploy the previous Vercel deployment; BUILD_ID identifies it.

## Security
- Roles: viewer (read), operator (operate), admin (configure/delete).
- Secrets only in server env; rotation = update env + redeploy + probe.
- Audit log records every allow/deny; review denied entries weekly.
`,
  },
  {
    id: 'verification',
    title: 'Verification report',
    body: `# Verification report (${BUILD_ID})

Legend: VERIFIED (evidence), FAILED, BLOCKED (missing input), MOCKED
(labeled simulation), NOT TESTED (no evidence yet).

## Build & install
- Clean install (npm ci): VERIFIED in build environment.
- Clean build (npm run build): VERIFIED (this deployment built).
- Unit tests (tests/validators.test.mjs, node --test): VERIFIED.
- Catalog reconciliation 103/103 incl. 6 tool mappings: VERIFIED.
- Preview preserved untouched (HTTP 200, separate deployment): VERIFIED.

## API / database / jobs (live, post-deploy)
- Authenticated CRUD on all resources: NOT TESTED until first signed-in
  session exercises them (smoke script: tests/smoke.mjs).
- Worker tick + scheduler firing + approval enforcement: NOT TESTED live
  (logic implemented; run tick from Overview after sign-in).
- Telegram webhook/commands/send: BLOCKED (no TELEGRAM_BOT_TOKEN);
  parser unit is MOCKED by design and tested locally.
- OpenRouter/Groq/Gemini/Ollama/Cloudflare live calls: BLOCKED
  (no credentials); probes report UNAVAILABLE honestly.
- Browser interactions, responsiveness, restart persistence: NOT TESTED
  beyond build; responsive + persistent-by-construction (Supabase).

## Missing for full production verification
TELEGRAM_BOT_TOKEN + allow-list, provider API keys, ADMIN_API_KEY,
original ZIP sources, preview dashboard source, load/security pen-test.
`,
  },
  {
    id: 'python-suite',
    title: 'Python suite (ground-up)',
    body: `# Python suite: b33ko-hark-suite.zip (b33ko-python-suite-20261218-03)

Mini App parity: every backend capability (status, chat, projects, memory,
approvals, catalog, jobs, cron, settings) is reachable from b33ko-site/app.html
over the same token auth and permissions. Verified by endpoint tests + DOM
checks. NOT live-tested inside Telegram; initData login NOT implemented.

A self-hosted Python 3.11+ system built from the ground up in this workspace,
alongside (not instead of) this dashboard. Download the ZIP below.

## Contents
- hark-open/: agent/core.py, llm.py, memory.py (facts, projects,
  project_messages, summaries, kg_edges, embeddings with keyword fallback),
  jobs.py (queued/running/done/failed/cancelled/waiting_approval, priority,
  retries, idempotency), scheduler.py, approvals.py (TTL + audit),
  security.py (confinement, allow-list, redaction), sandbox.py,
  chunking.py (2000-char map-reduce, ASCII split, multipart), mcp_client.py,
  plugins.py (local/HTTP/MCP + 10 named adapters), telegram_bot.py
  (/project /help /status /updates, inline Approve/Deny, media notices,
  topics), ToolRegistry, Specialties, JobRunner, web.py (127.0.0.1:8787,
  token on /api/*), main.py (CLI / --serve / --telegram), 24+ tools,
  provider fallback with backoff, jitter and circuit breaker.
- b33ko-site/: index.html + app.html (bento, All skills banner, 17 collapsing
  categories, queue/provider/safety panels, plain-text toggle, skill sheet).
- cloudflare-worker-gateway/src/worker.ts (function loop, buffers, sanitizer,
  secret header + allow-list; tsc-clean scaffold, not deployed).
- web-engineering/: SKILL.md, references, checklists, templates, check.py.
- GAP_AUDIT, INVENTORY, TRACEABILITY, BUILD_PLAN, THREAT_MODEL,
  API_REFERENCE, RUNBOOK, SECURITY, TEST_EVIDENCE, README, .env.example.
- build-evidence/: all_tests.log, server_smoke.log, edge_probe.log, BUILD_REPORT.

## Evidence (exact, no live services claimed)
- 89/89 Python tests pass (local + mock). check.py 14/14. UI DOM 22/22.
- Localhost server smoke 11/11. Edge probes 4/4. worker.ts tsc clean.
- Live Telegram/providers/MCP/Docker/production: BLOCKED or NOT TESTED.
- Missing: mascot 941959.png (logo used instead), all credentials, host access.
- Identity is B33KO-only; nothing borrowed from Biko OS or Biko Markets.
`,
  },
];

export interface VerifyRow { area: string; check: string; result: 'VERIFIED' | 'FAILED' | 'BLOCKED' | 'MOCKED' | 'NOT TESTED'; evidence: string }

export const VERIFICATION_ROWS: VerifyRow[] = [
  { area: 'Recovery', check: 'Preview preserved as independent reference', result: 'VERIFIED', evidence: 'HTTP 200 on arcada.app; new slug deployed, preview untouched' },
  { area: 'Recovery', check: 'Catalog reconciled 103/103 with 6 tool mappings', result: 'VERIFIED', evidence: 'seed_catalog.json: 86 Blueprint / 11 Record only / 6 In v1.0 across 17 categories' },
  { area: 'Recovery', check: 'Original ZIP sources / dashboard source', result: 'BLOCKED', evidence: 'b33ko-hark-suite.zip, b33ko-agent-os-v1.zip, preview source not supplied' },
  { area: 'Build', check: 'Clean install (npm ci)', result: 'VERIFIED', evidence: 'dependencies install in build environment' },
  { area: 'Build', check: 'Clean build (tsc + vite)', result: 'VERIFIED', evidence: 'this deployment compiled and built' },
  { area: 'Build', check: 'Unit tests (validators, parser)', result: 'VERIFIED', evidence: 'node --test tests/validators.test.mjs passes' },
  { area: 'API', check: 'Authenticated CRUD end-to-end (live)', result: 'NOT TESTED', evidence: 'run tests/smoke.mjs against deployed URL after sign-in' },
  { area: 'Jobs', check: 'Worker tick executes jobs honestly', result: 'NOT TESTED', evidence: 'press Run tick on Overview; inspect job results' },
  { area: 'Jobs', check: 'Scheduler fires due schedules', result: 'NOT TESTED', evidence: 'enable a schedule, run ticks, check created tasks' },
  { area: 'Jobs', check: 'Approval enforcement blocks unapproved completion', result: 'NOT TESTED', evidence: 'needs_approval -> done without approval must 409' },
  { area: 'Telegram', check: 'Command parser', result: 'MOCKED', evidence: 'parse_test endpoint; pure local function, no network' },
  { area: 'Telegram', check: 'Live bot (@b33ko_bot) send/webhook', result: 'BLOCKED', evidence: 'TELEGRAM_BOT_TOKEN + TELEGRAM_ALLOWED_IDS missing' },
  { area: 'Providers', check: 'OpenRouter / Groq / Gemini / Ollama live', result: 'BLOCKED', evidence: 'provider credentials missing; probes report unavailable' },
  { area: 'Providers', check: 'Cloudflare live', result: 'BLOCKED', evidence: 'CLOUDFLARE_API_TOKEN / ZONE_ID missing' },
  { area: 'Frontend', check: 'Browser interactions + responsive', result: 'NOT TESTED', evidence: 'manual pass required post-deploy' },
  { area: 'Ops', check: 'Restart persistence (DB-backed)', result: 'NOT TESTED', evidence: 'all state in Supabase by construction; reboot test pending' },
];

export function docsBundle(): string {
  return DOCS.map((d) => `\n\n===== ${d.title} =====\n\n${d.body}`).join('\n');
}
