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
     | Verified: Built-verified
     | agent/memory.py project_* tables; /api/projects in agent/web.py (test_web
     | test_projects_endpoint); Telegram /project (test_telegram test_project_command);
     | restart persistence (test_migration test_persistence_across_restart). The original
     | agent/projects.py ProjectStore was recovered byte-exact and is tested
     | (tests/test_recovered_modules.py) but is NOT wired into core/web/telegram.

G3   | Scheduled / proactive tasks (APScheduler)
     | Claimed: Built (Local/Mock Tested)
     | Verified: Partial
     | agent/scheduler.py, agent/job_runner.py, agent/jobs.py, cron_add/queue_add in
     | agent/tools/ext_tools.py; tests test_scheduler, test_extensions_p1_p3 (cron reschedule,
     | runner executes), test_delta (retry, idempotency, unattended fails closed). No
     | APScheduler; in-process thread only, started by main.py when PROACTIVE_MINUTES is set.
     | No resident daemon or restart-recovery of a running scheduler was verified.

G4   | Panels / action buttons (approve/deny)
     | Claimed: Built (Local/Mock Tested)
     | Verified: Built-verified (local/mock)
     | agent/approvals.py; /api/approvals (test_web test_request_and_decide); Telegram
     | inline/yes-no (test_telegram test_yes_no_resolve); default deny (test_agent
     | test_approval_deny_default, test_nested_never_approves). Telegram API not polled live.

G5   | Personal assistant: email, calendar
     | Claimed: Built (Config/Local Tested)
     | Verified: Partial
     | agent/tools/comms.py has send_email (smtplib), read_inbox (imaplib), local ICS
     | add/list calendar. Only test_agent test_unconfigured_email_errors exercises it; no test
     | of a send/read round trip or of the ICS calendar.

G6   | Personal assistant: ordering
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Partial
     | agent/tools/commerce.py stripe_order (21 lines): HARK_ENABLE_PAYMENTS gate,
     | needs_approval=True, returns an "ORDER PREVIEW (not charged)". No Stripe client code at
     | all. Gate covered by test_security test_irreversible_all_gated and test_extensions.

G7   | Payments (Stripe + approval gate)
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Partial
     | Same file as G6. Approval gate verified; the Stripe adapter itself does not exist.

G8   | Slack / SMS channels
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Partial
     | agent/channels_p3.py (28 lines): Slack posts to SLACK_WEBHOOK_URL when enabled; SMS
     | returns a mock string. Inbound channels and allow-list reuse are not implemented here.
     | Gate tested in test_extensions_p1_p3 (test_gated).

G9   | Google Calendar and Gmail OAuth, two-way
     | Claimed: Built (Flag-Gated / Mock Tested)
     | Verified: Partial
     | agent/google_oauth.py (28 lines): flag gate + returns "MOCK-QUEUED ..." strings. No
     | OAuth flow, no token handling, no sync in either direction.

G10  | Image generation for design subagent
     | Claimed: Built (Optional/Local Tested)
     | Verified: Partial
     | generate_image_asset in agent/tools/design.py behind HARK_ENABLE_IMAGE_GEN; only the
     | disabled path is tested (test_extensions_p1_p3 line 143). Enabled path not exercised.

G11  | Vector memory instead of keyword SQLite
     | Claimed: Built (Local Tested)
     | Verified: Built-verified (local)
     | agent/vector_memory.py: stdlib hashed-token cosine with keyword fallback;
     | test_extensions_p1_p3 test_ranked_and_fallback. Not semantic embeddings; no provider
     | embedding client present.

G12  | Coding agent, docs/sheets/decks, app builder, subagents, arena, SVG, landing, specialties
     | Claimed: Built
     | Verified: Built-verified (tools); Partial (subagents, arena)
     | Agent() registers 31 tools (create_doc, create_sheet, create_deck, scaffold_app,
     | generate_svg, build_landing_page, run_code, run_tests, save/run_specialty, ...);
     | test_agent test_24_baseline_tools, test_registry. agent/subagents.py and agent/arena.py
     | exist but no test exercises Orchestrator or Arena.

G13  | Never refuse URLs; fetch in code
     | Claimed: Built
     | Verified: Partial
     | agent/urlreader.py fetch_url + agent/tools/netsafe.py SSRF guard with redirect
     | re-checks; test_security test_blocks_private_and_creds, test_untrusted_prefix_present.
     | The original auto-attach of URL content to the user message (attach_urls/extract_urls)
     | is absent from the live core; the agent must call web_fetch itself.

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
     | Verified: Partial
     | agent/llm_chain.py FallbackLLM with backoff and circuit breaker (test_delta
     | test_breaker_opens_and_skips, test_extensions test_falls_through_and_reports).
     | agent/llm.py only knows ollama, groq, openrouter (+ generic LLM_BASE_URL). No Gemini or
     | Cloudflare adapter.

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
     | Verified: Partial
     | app.html contains sendData and clipboard code. The live backend has no handler for
     | web_app_data (the original TelegramGateway.parse_miniapp is absent from live
     | agent/telegram_bot.py), so Send-to-Telegram has no receiving end.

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
     | Verified: Partial
     | agent/telegram_bot.py lines 140-156 save media into the workspace and say plainly that
     | transcription (voice) and vision/OCR (photo) are UNSUPPORTED. test_telegram
     | test_document_saved_confined, test_voice_notice. Storage yes, understanding no.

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
     | Verified: Partial
     | agent/objectstore.py: local and EFS-path drivers work (test_extensions
     | test_gated_local_driver, test_delta); r2/s3 return "driver not implemented in this
     | build" (objectstore.py line 58-62). Recovered storage_p3.ObjectStoreAdapter is local only.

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
     | Verified: Missing
     | No source listing for either file exists in any handoff extract (only mentions). Not
     | recovered and not invented. main.py is the working entry point (now has --help).

X2   | Mock provider (--provider mock)
     | Claimed: only provider that passed the clock handshake
     | Verified: Missing
     | No mock provider in live agent/llm.py or in the recovered original llm.py. Tests use
     | in-test fake LLMs instead.

X3   | 151-test suite
     | Claimed: 151 passed
     | Verified: Missing
     | Live suite is 96 tests (89 + 3 recovered rating tests + 4 recovered-module tests). The
     | recovered original suite has 32. The 151-test build is not in the handoff.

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
     | Verified: Partial
     | A full test run writes into hark-open/data/memory.sqlite (adds projects "alpha",
     | "test_b33ko") and hark-open/workspace/tg-9.bin, tg-10.ogg. Some test uses the default
     | MEMORY_DB / workspace instead of a temp dir. Not fixed in this audit.

------------------------------------------------------------------------------------------
SUMMARY
Built-verified (incl. local/mock/file qualifiers): G1 G2 G4 G11 G14 G15 G16 G17 G20 G21 G23
  G24 G25 G26 G29 G30 G31 G33 G36, X4 X5 X6 (G12 tools part)
Partial: G3 G5 G6 G7 G8 G9 G10 G12(subagents/arena) G13 G18 G19 G22 G27 G28 G32 G34 G35 X7
Missing: G37 (mitigated), X1 hark.py/build.py, X2 mock provider, X3 151-test build
