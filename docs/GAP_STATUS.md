GAP STATUS - B33KO x Hark Open (Python suite, hark-open/)
Verified: 2026-12-19 (EAT) by reading code and running tests. Not taken from handoff claims.

SCOPE AND METHOD
- Subject: the live suite in hark-open/agent, hark-open/tests, plus the repo files the gap
  list points at (b33ko-site/, cloudflare-worker-gateway/, web-engineering/, docker files).
- Claims come from the G1..G37 table in knowledge/sources/handoff/b33ko-hark-complete-text-pdf.txt
  (same table in b33ko-_-hark-open-exhaustive-build-audit-report.txt).
- Test run: cd hark-open && python3 -m unittest discover -s tests
    before this audit: 89 tests, 13 errors (all in tests/test_web.py)
    after this audit:  96 tests, 0 failures, 0 errors (with HTTP(S)_PROXY still set)
- Offline smoke: python3 main.py --help (exit 0); python3 main.py --serve on 127.0.0.1 answered
  /api/status 401 without token and 200 with HARK_API_TOKEN.
- Status words: Built-verified = code present and exercised by a passing test or a run in this
  audit. Partial = code present but incomplete versus the requirement, mock-only, or not
  exercised. Missing = no code for it.
- Live external services (Telegram API, Stripe, Slack, SMS, Google OAuth, Ollama, S3/R2,
  Cloudflare) were NOT contacted. Nothing below is "live verified".

IMPORTANT LINEAGE NOTE
The live hark-open/ code is a different build from the one the handoff hashes describe.
All 39 hashed source files in the audit manifest differ from the files on disk (different
sizes, APIs and env names, e.g. HARK_API_TOKEN vs HARK_WEB_TOKEN). The original suite was
reconstructed separately into hark-open/recovered/original-suite/ (20 files byte-exact by
SHA-256, 21 approximate; 31 of its 32 tests pass there). Claims below were checked against
the LIVE code, not the archive.

------------------------------------------------------------------------------------------
ID   | Item | Claimed | Verified now | Evidence
------------------------------------------------------------------------------------------
G1   | Persistent memory, auto-injected
     | Claimed: Built
     | Verified: Built-verified
     | agent/memory.py (SQLite facts); agent/core.py lines 37-46 inject facts into the system
     | prompt; tests/test_agent.py test_memory_injected, test_remember_recall.

G2   | Projects: long-running threads
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (local) - updated 2026-12-20
     | Recovered agent/projects.py ProjectStore is now wired in through agent/project_bridge.py
     | (ProjectBridge): main.py CLI (scope cli), /api/chat and /api/projects in agent/web.py
     | (scope web), Telegram /project (scope tg:<chat>). ProjectStore is the source of truth
     | (PROJECTS_DB, default projects.sqlite next to MEMORY_DB); writes are mirrored into
     | memory.py project tables so old callers keep working. The active project and the last 20
     | turns are restored after a restart. Tests: tests/test_projects_wiring.py (CLI, web and
     | Telegram restart resume, mirror, normalisation), test_cli_build
     | test_mock_chat_end_to_end_and_restart (two separate processes), plus the old
     | test_migration / test_web / test_telegram project tests.

G3   | Scheduled / proactive tasks (APScheduler)
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (local, offline) - updated 2026-12-20; not run as a service on a host
     | New agent/standing_scheduler.py StandingScheduler (re-exported from agent/scheduler.py):
     | jobs and run history in SQLite (SCHEDULER_DB, default scheduler.sqlite next to
     | MEMORY_DB); leases; on start recovers in-flight jobs left 'running' by a dead process
     | (run closed as 'interrupted', job re-run) and missed runs (run once, coalesced, missed
     | slot count recorded). Kinds: task (Agent unattended, fails closed), job_queue (drains
     | JobStore: queue_add/cron_add//api/jobs), proactive, callable. Entry: hark.py --scheduler
     | (loop) and hark.py --tick (one pass). GET /api/scheduler lists jobs and runs when a
     | scheduler is attached to Backend (not attached by default --serve). Tests:
     | tests/test_standing_scheduler.py (10, incl. crash/restart recovery by reopening the DB),
     | test_cli_build test_tick_runs_queue_job and test_scheduler_loop_bounded (subprocesses).
     | Still no APScheduler, no OS service unit, and no live resident run on a server.

G4   | Panels / action buttons (approve/deny)
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (local/mock)
     | agent/approvals.py; /api/approvals (test_web test_request_and_decide); Telegram
     | inline/yes-no (test_telegram test_yes_no_resolve); default deny (test_agent
     | test_approval_deny_default, test_nested_never_approves). Telegram API not polled live.

G5   | Personal assistant: email, calendar
     | Claimed: Built (Config/Local Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | Old path unchanged: agent/tools/comms.py (smtplib/imaplib/ICS). New (2026-12-20 integrations pass): Gmail
     | list/read/draft/send and Calendar list/create over Google REST in
     | agent/integrations/google.py, tools gmail_* and gcal_* (send/create approval-gated).
     | tests/test_integrations_google.py. See G9.

G6   | Personal assistant: ordering
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) agent/integrations/stripe_pay.py: Checkout Session for orders (line_items,
     | quantity, success/cancel URLs), payee + amount in the preview, approval token, Idempotency-Key,
     | amount cap STRIPE_MAX_AMOUNT_CENTS. Tools stripe_payment_prepare (no effect) and
     | stripe_payment_execute (needs_approval). Old stripe_order preview tool left as is.
     | tests/test_integrations_stripe.py.

G7   | Payments (Stripe + approval gate)
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) PaymentIntent via POST /v1/payment_intents (STRIPE_SECRET_KEY, bracket form
     | encoding, Connect destination for acct_ payees), single-use approval token bound to the exact
     | params (agent/integrations/approval.py, default deny), deterministic Idempotency-Key reused on
     | retry, webhook Stripe-Signature verification with tolerance (STRIPE_WEBHOOK_SECRET).
     | No webhook HTTP route yet (core hook: agent/web.py). tests/test_integrations_stripe.py.

G8   | Slack / SMS channels
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) agent/integrations/slack.py: chat.postMessage with SLACK_BOT_TOKEN
     | (approval-gated), v0 signature verification (SLACK_SIGNING_SECRET, replay window), Events
     | intake with allow-list SLACK_ALLOWED_USERS (empty = refuse), retry de-dupe, routes to a
     | queue callback. agent/integrations/twilio_sms.py: Twilio Messages REST (approval-gated,
     | E.164, optional HARK_SMS_ALLOWED_TO), inbound X-Twilio-Signature check. Old
     | agent/channels_p3.py unchanged. No inbound HTTP route yet (core hook: agent/web.py).
     | tests/test_integrations_messaging.py.

G9   | Google Calendar and Gmail OAuth, two-way
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) agent/integrations/google.py: authorization code + PKCE (S256), server-side
     | single-use state, refresh with skew, tokens encrypted at rest (agent/integrations/
     | token_vault.py, HKDF + HMAC-CTR + encrypt-then-MAC, key HARK_TOKEN_KEY, file 0600, no key =
     | refuse). Tools google_oauth_start / google_oauth_finish. agent/google_oauth.py still returns
     | MOCK-QUEUED because tests/test_extensions_p1_p3.py line 133 asserts it (not owned by this
     | pass; core hook: delegate to integrations.google and update that test). No /oauth/callback
     | route yet (core hook). tests/test_integrations_google.py.

G10  | Image generation for design subagent
     | Claimed: Built (Optional/Local Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) agent/integrations/imagegen.py: ImageProvider interface, OpenAI images
     | (OPENAI_API_KEY) and Cloudflare Workers AI (CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN);
     | no approval; daily cost cap HARK_IMAGE_BUDGET_CENTS with reserve/refund ledger, refused
     | before any call when over. Tool image_generate. Old generate_image_asset (Pillow) unchanged.
     | tests/test_integrations_media.py.

G11  | Vector memory instead of keyword SQLite
     | Claimed: Built (Local Tested)
     | Verified: Built-verified (local)
     | agent/vector_memory.py: stdlib hashed-token cosine with keyword fallback;
     | test_extensions_p1_p3 test_ranked_and_fallback. Not semantic embeddings; no provider
     | embedding client present.

G12  | Coding agent, docs/sheets/decks, app builder, subagents, arena, SVG, landing, specialties
     | Claimed: Built
     | Verified: Built-verified (tools); Built-verified (mock) for subagents and arena - 2026-12-20
     | Agent() registers the builtin tools (create_doc, create_sheet, create_deck, scaffold_app,
     | generate_svg, build_landing_page, run_code, run_tests, save/run_specialty, ...);
     | test_agent test_24_baseline_tools, test_registry. agent/subagents.py Orchestrator and
     | agent/arena.py Arena now build their clients through agent/providers.py (make_llm /
     | default_llm), so --provider mock runs them offline. Orchestrator.delegate_detailed
     | returns plan, per-subagent ok/error/latency, merged answer; one failing subagent does not
     | sink the rest. Arena takes provider:model specs; compare_many runs a blind round robin
     | and ranks by wins. Tests: tests/test_subagents_arena.py (8). Only the mock provider
     | was used; no real model has judged or delegated.

G13  | Never refuse URLs; fetch in code
     | Claimed: Built
     | Verified: Built-verified (local server) - updated 2026-12-20
     | agent/urlreader.py fetch_url + agent/tools/netsafe.py SSRF guard with redirect
     | re-checks; test_security test_blocks_private_and_creds, test_untrusted_prefix_present.
     | New agent/url_attach.py, called from Agent.run before the model call (depth 0,
     | HARK_AUTO_URLS=0 disables): up to 3 URLs per message, page cap HARK_URL_PAGE_CHARS and
     | byte cap, content wrapped in UNTRUSTED markers, long pages chunked (2000-char chunks,
     | map_reduce per G15, model summariser with extractive fallback) with the cut disclosed;
     | a blocked or failed URL is noted inline and the turn continues. Tests:
     | tests/test_url_attach.py (7) against a local http server on 127.0.0.1 with the proxy
     | bypassed and a test-only loopback validator; the production guard still blocks
     | 127.0.0.1 (asserted). No public site was fetched in tests.

G14  | github_read, cron_add, queue_add, skydive_inspect
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (mock)
     | agent/tools/ext_tools.py; test_extensions_p1_p3 test_github_validates,
     | test_skydive_config_error, test_cron_reschedules, test_queue_add_replies_queued.

G15  | Read long input fully: chunk, summarize recursively, disclose cuts
     | Claimed: Built (Local Tested)
     | Verified: Built-verified
     | agent/chunking.py map_reduce (2000-char chunks, cut disclosure), agent/long_input.py;
     | test_delta test_map_reduce_discloses, test_extensions test_chunks_and_discloses.

G16  | Queue long jobs, reply queued, deliver result
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (local)
     | queue_add + agent/job_runner.py; test_extensions test_runner_executes_and_notifies,
     | test_web test_jobs_enqueue_ack.

G17  | Plain ASCII output mode
     | Claimed: Built
     | Verified: Built-verified
     | to_ascii in agent/urlreader.py, HARK_PLAIN_ASCII in agent/core.py, /api/settings toggle;
     | test_web test_ascii_toggle, test_extensions test_to_ascii. Note: live to_ascii maps
     | non-ASCII to "?"; the original suite stripped markdown and transliterated (cafe).

G18  | Provider fallback chain (Ollama, then Groq / Gemini / Cloudflare)
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (fake HTTP) - updated 2026-12-20; no real provider called
     | agent/providers.py adds GeminiLLM (generateContent, key in x-goog-api-key header) and
     | CloudflareLLM (Workers AI accounts/<id>/ai/run/<model>), stdlib urllib, env-only keys
     | (GEMINI_API_KEY, CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN); text only, no tool calls.
     | agent/llm_chain.py FallbackLLM: ordered chain (LLM_FALLBACK list, or auto = ollama,
     | groq, gemini, cloudflare), unset providers skipped without a call, per-provider timeout
     | (HARK_TIMEOUT_<PROVIDER>, hard deadline), error classes config/auth/rate_limit/timeout/
     | server/bad_request/network/unknown, backoff only after retryable errors, circuit
     | breaker kept. Tests: tests/test_providers_fallback.py (15) with a local fake server,
     | plus the older test_delta / test_extensions fallback tests. Model defaults
     | (now gemini-flash-lite-latest, @cf/meta/llama-3.1-8b-instruct) were checked live on 2026-12-31.

G19  | Cloudflare Worker (TypeScript) gateway
     | Claimed: Built (Scaffold / Not Live-Deployed)
     | Verified: Partial
     | cloudflare-worker-gateway/src/worker.ts (136 lines) with bearer check (line 119-120).
     | Not compiled, not deployed, no tests.

G20  | Manifest plugins, MCP + HTTP, approval gate, env-only secrets
     | Claimed: Built
     | Verified: Built-verified (mock)
     | agent/plugins.py PluginRegistry; plugins/examples.json (23 entries); test_plugins
     | test_only_manifest_declares_approval, test_local_http_mcp_and_disabled_without_endpoint.

G21  | Real MCP protocol (initialize, version header, session id, initialized notification)
     | Claimed: Built (Mock Tested)
     | Verified: Built-verified (mock)
     | agent/mcp_client.py McpSessionClient; test_plugins test_full_lifecycle,
     | test_delta test_rejects_before_ready.

G22  | Docker Compose: Ollama + Hermes, OpenClaw, Agent Zero, OpenHands, Playwright/GitHub/
     | Filesystem/Memory MCP
     | Claimed: Built (Syntax/File Verified)
     | Verified: Partial
     | hark-open/docker-compose.yml has only hark + ollama (both bound to 127.0.0.1) and one
     | commented-out filesystem-mcp. The other named services are absent. Not started.

G23  | System prompt lists plugins and delegation hints
     | Claimed: Built (Local Tested)
     | Verified: Built-verified (ad-hoc run; no unit test)
     | agent/core.py lines 47-50 append PLUGIN_PROMPT_TEMPLATE with plugins.describe() and
     | delegation hints; schemas merged at lines 62-63. No unit test asserts this; an ad-hoc run
     | in this audit with a one-tool manifest showed the tool and the delegation hints in
     | Agent._system().

G24  | Landing page, deep links, QR, tg://
     | Claimed: Built
     | Verified: Built-verified (file inspection)
     | b33ko-site/index.html contains tg:// (1), t.me/b33ko_bot (6), QR (4). No browser test run.

G25  | BotFather setup, deep-link payload handlers
     | Claimed: Built (Local Tested)
     | Verified: Built-verified
     | agent/telegram_bot.py /start payloads; README.md BotFather steps; test_telegram
     | test_all_deeplinks_greet, test_refuses_without_allowlist, test_allow_list_enforced.

G26  | Catalog with search: 17 categories, 103 skills
     | Claimed: Built (Reconciled)
     | Verified: Built-verified
     | hark-open/catalog/catalog.json: 103 rows, 17 categories, In v1.0 6 / Record only 11 /
     | Blueprint 86; test_catalog test_103_rows_17_categories_truthful_labels. The original
     | catalog.json was recovered byte-exact and differs (16762 vs 15525 bytes).

G27  | Home bento cards
     | Claimed: Built (Browser/DOM Tested)
     | Verified: Partial
     | b33ko-site/app.html has Topics, Group work and 9 "Sample" labels. Not browser-tested in
     | this audit; several cards are placeholders by their own label.

G28  | Skill sheet: preview, Copy, Send to Telegram (WebApp.sendData)
     | Claimed: Built (Browser/DOM Tested)
     | Verified: Partial (backend built-verified offline; not wired)
     | (2026-12-20 integrations pass) agent/integrations/telegram_webapp.py: initData HMAC (WebAppData key from
     | TELEGRAM_BOT_TOKEN), auth_date freshness, owner allow-list TELEGRAM_ALLOWED_IDS (empty =
     | refuse), sender must match initData user, routes to JobStore.add with an idempotency key.
     | Hook helper agent/integrations/telegram_hooks.py web_app_data_reply(). Still needed: call it
     | from agent/telegram_bot.py handle_message (core), and app.html must include
     | Telegram.WebApp.initData in the sendData JSON. tests/test_integrations_telegram_webapp.py.

G29  | Queue view: provider chain, safety, limits
     | Claimed: Built (Local/API Tested)
     | Verified: Built-verified (API)
     | /api/status returns provider_chain, safety, limits (test_web test_status_reports_chain;
     | smoke run in this audit). app.html references /api/status and provider_chain.

G30  | Plain Text toggle in UI
     | Claimed: Built (Local/API Tested)
     | Verified: Built-verified (API)
     | /api/settings plain_ascii (test_web test_ascii_toggle); app.html references it. UI click
     | path not run.

G31  | Deep-launch buttons and Add Group
     | Claimed: Built (Browser/DOM Tested)
     | Verified: Built-verified (file inspection)
     | app.html contains "Add Group" and startgroup deep link. Not browser-tested here.

G32  | Voice, photo and document understanding
     | Claimed: Built (Local Tested)
     | Verified: Partial (understanding built-verified offline; Telegram path not wired)
     | (2026-12-20 integrations pass) agent/integrations/media.py: voice -> OpenAI-compatible transcription
     | (HARK_STT_API_KEY, HARK_STT_BASE_URL, HARK_STT_MODEL), photo -> OpenAI-compatible vision
     | (HARK_VISION_*), documents -> local pdf (stdlib text-layer parser) / docx / txt extraction;
     | size limits voice 20 MB, photo 10 MB, document 10 MB; unconfigured or scanned input says so,
     | never fakes. Tool media_understand; hook helper telegram_hooks.media_note() for
     | agent/telegram_bot.py (core hook). tests/test_integrations_media.py.

G33  | Topics and group work (forum topics)
     | Claimed: Built (Local Tested)
     | Verified: Built-verified
     | message_thread_id propagation in agent/telegram_bot.py; test_telegram
     | test_thread_id_propagated, test_project_command.

G34  | Websites: build and publish
     | Claimed: Built (Flag-Gated / Local Tested)
     | Verified: Partial
     | Build: build_landing_page / scaffold_app tools. Publish: publish_site tool (flag-gated,
     | test_agent test_publish_flag_gated) and recovered agent/storage_p3.py publish_site
     | (local directory copy only, tests/test_recovered_modules.py). No remote host publish.

G35  | Large payloads in object store (R2 / S3 / EFS)
     | Claimed: Built (Flag-Gated / Local Tested)
     | Verified: Built-verified (offline, fake HTTP); not live. Status: configured / not configured
     | (2026-12-20 integrations pass) agent/integrations/object_store.py: S3-compatible client (path-style, SigV4,
     | checked against the AWS documented GET-object signature), PayloadStore with inline threshold
     | HARK_PAYLOAD_INLINE_MAX, S3/R2 when HARK_S3_* set, else local HARK_PAYLOAD_DIR, sha256 check,
     | hard cap. Old agent/objectstore.py (r2/s3 "not implemented") unchanged; core hook to delegate.
     | tests/test_integrations_storage.py.

G36  | Web Engineering skill: 17 documents
     | Claimed: Built (Reconciled)
     | Verified: Built-verified (file count)
     | web-engineering/: exactly 17 .md files outside node_modules (SKILL.md, 10 references,
     | 4 assets, 2 in b33ko-mobile-skill). Content not reviewed.

------------------------------------------------------------------------------------------
RECONCILED EXTRAS
------------------------------------------------------------------------------------------
G37  | Original b33ko-hark-suite.zip archive
     | Claimed: Documented gap
     | Verified: Missing (partially mitigated)
     | Still absent. Original source reconstructed from the PDF listing into
     | hark-open/recovered/original-suite/ (see RECOVERY_MANIFEST.txt there).

X1   | hark.py CLI entry point and build.py
     | Claimed: existed in a later build (b33ko-build-handoff.txt: "python hark.py --provider
     | mock", "python build.py --backend", 151 tests passed)
     | Verified: Built-verified (local) - 2026-12-20; NEW files, not recovered originals
     | No original listing exists, so both were written fresh. hark-open/hark.py: chat
     | [-m TEXT] [--project], --web/--serve, --tick, --scheduler, --telegram, --provider NAME,
     | --model, --help; hands off to main.py (run_cli, build_standing_scheduler) and agent/*.
     | hark-open/build.py: unittest discover in temp data dirs; --backend adds an in-process
     | HTTP smoke with the mock provider (401 without token, /api/status, /api/chat, projects).
     | requirements.txt pinned (openai==1.109.1 required for OpenAI-compatible endpoints; the
     | rest optional). The handoff's "--web --enhanced --pick" flags were not implemented
     | (no spec). Tests: tests/test_cli_build.py (9).

X2   | Mock provider (--provider mock)
     | Claimed: only provider that passed the clock handshake
     | Verified: Built-verified (local) - 2026-12-20
     | agent/mock_llm.py MockLLM, selected by --provider mock or LLM_PROVIDER=mock. Deterministic,
     | offline, every reply prefixed "[MOCK PROVIDER - deterministic offline stub, not a real
     | model]"; hark.py prints a MOCK banner on stderr. Knows the planner, judge, merge and
     | chunk-summary prompts so subagents, arena and URL chunking run end to end offline.

X3   | 151-test suite
     | Claimed: 151 passed
     | Verified: Missing (original); live suite now larger - 2026-12-20
     | The 151-test build is still not in the handoff. Live suite on 2026-12-20: 96 baseline tests +
     | 55 added in this pass (cli_build 9, projects_wiring 6, providers_fallback 15,
     | standing_scheduler 10, subagents_arena 8, url_attach 7) + the separate integrations
     | pass's tests; see the latest full-run count at the end of this file.

X4   | Five-star rating / truth-label classifier (agent/rating_agent.py)
     | Claimed: in source listing, not in gap table
     | Verified: Built-verified (recovered)
     | Reconstructed from b33ko-full-codebase.txt (line and byte counts match the listing
     | header; no hash available); tests/test_rating_agent.py 3/3 pass.

X5   | .env.example
     | Claimed: present (README says cp .env.example .env)
     | Verified: Built-verified (now)
     | Was missing from the snapshot. hark-open/.env.example written from the live code's
     | os.getenv calls (no values, no secrets). Original byte-exact template kept in
     | recovered/original-suite/.env.example.

X6   | Authenticated localhost HTTP API
     | Claimed: not verified in handoff ("localhost status requests were refused")
     | Verified: Built-verified (local)
     | main.py --serve bound 127.0.0.1, 401 without token, 200 with token (this audit).

X7   | Test hygiene
     | Verified: Built-verified - 2026-12-20
     | tests/_hark_test_env.py is imported first by every pre-existing and new test module and
     | points MEMORY_DB, PROJECTS_DB, SCHEDULER_DB and HARK_WORKSPACE at a per-run temp dir
     | (removed at exit). Subprocess tests pass their own temp dirs. Checked: sha256 of
     | hark-open/data/memory.sqlite and the hark-open/workspace files identical before and after
     | a full run, and no new files appear there. tests/test_cli_build HygieneTest asserts it.
     | The earlier pollution (projects "alpha", "test_b33ko", workspace/tg-9.bin, tg-10.ogg) is
     | still on disk from before; it was left in place, not deleted.

------------------------------------------------------------------------------------------
SUMMARY
Built-verified (incl. local/mock/file qualifiers): G1 G2 G4 G11 G14 G15 G16 G17 G20 G21 G23
  G24 G25 G26 G29 G30 G31 G33 G36, X4 X5 X6 (G12 tools part)
Built-verified offline/fake-HTTP, not live (2026-12-20): G5 G6 G7 G8 G9 G10 G35
Built-verified local/mock/fake-HTTP, not live (2026-12-20 core pass): G2 (ProjectStore
  wired) G3 G12 (subagents/arena) G13 G18 X1 X2 X7
Partial: G19 G22 G27 G28 G32 G34
Missing: G37 (mitigated), X3 151-test build (original)

INTEGRATIONS PASS 2026-12-20 (EAT)
- New package hark-open/agent/integrations/ (57 offline tests in tests/test_integrations_*.py).
- Registered via agent/tools/registry.py (setdefault, builtins win). integrations_status tool
  reports only "configured" / "not configured" from env presence; no service was contacted.
- Full suite after this pass: 208 tests, OK (NO_PROXY=127.0.0.1).

CORE PASS 2026-12-20 (EAT): X1 X2 X7, ProjectStore wiring (G2), G3, G18, G13, G12
- New: hark-open/hark.py, build.py, agent/mock_llm.py, agent/providers.py,
  agent/project_bridge.py, agent/standing_scheduler.py, agent/url_attach.py,
  tests/_hark_test_env.py and 6 test files (55 tests).
- Changed: agent/core.py, agent/llm_chain.py, agent/urlreader.py, agent/subagents.py,
  agent/arena.py, agent/web.py, agent/telegram_bot.py, agent/scheduler.py (re-export), main.py,
  requirements.txt, .env.example (appended names only), one import line in each old test file.
- Not touched: agent/tools/registry.py, agent/integrations/, src/, api/, git.
- Full suite: python3 -m unittest discover -s tests -> 208 tests, OK, both with HTTP(S)_PROXY
  set and unset. python3 build.py --backend -> unittest OK + backend smoke OK (mock provider).
  repo data/ and workspace/ unchanged by the run (sha256 compared).
- Nothing in this pass contacted Gemini, Cloudflare, Groq, Ollama or any public site.
