# B33KO Intelligence Core

Source: knowledge/sources/intelligence-blueprint-2026-12-31 (owner directive 2026-12-31).
Status labels as in FINAL_SYSTEM_AUDIT.md. VERIFIED LOCAL here means offline unit tests with
fake model clients; no live model was called.

## Phase 0: existing-system audit (done 2026-12-31)
- Existing app (dashboard, api/, Telegram, worker gateway, hark-open agent) kept unchanged in
  behaviour. The new subsystem lives in hark-open/agent/intelligence/ and is OFF unless
  B33KO_INTELLIGENCE=1.
- Integration boundary: the core calls models only through agent/providers.make_llm (the same
  adapters the agent already uses) and exposes one read-only route,
  GET /api/v1/intelligence/status (same bearer-token auth as every /api route; 404 when off).
- Finding, fixed: the blueprint's warning about a missing app_settings table is real for one
  path. api/ uses 14 tables (app_settings, queue_jobs, app_users, audit_logs, ...). They are all
  created by migrations/001_init.sql, but SETUP_GUIDE.md told operators to apply the older
  supabase/migrations/001_initial_schema.sql, which has none of them. SETUP_GUIDE now points at
  migrations/001_init.sql, the old file carries a LEGACY header, and
  tests/schema-coverage.test.mjs fails if api/ ever uses a table the migration does not create.
- Baseline before changes: python 374 OK (skipped 1), npm 5 + 38 pass (2026-12-22 results).

## Phase 1: intelligence foundation (built, VERIFIED LOCAL)
| Module | What it does |
|---|---|
| store.py | One SQLite file (INTELLIGENCE_DB), versioned migrations, foreign keys, append-only audit_events (update/delete blocked by triggers) |
| registry.py | Model catalogue: provider, kind (external, local, fine_tuned, adapter, distilled, ...), capabilities, context window, cost, locality, license, manifest, health. Capability routing per the blueprint table; ranks by eval score, then cost, then context. Never by parameter count. seed_from_env registers only providers that are configured |
| gateway.py | complete(task_kind, messages): select, failover, token/latency/cost ledger per attempt, health marking after 3 straight failures, prompts stored only as SHA-256 unless INTELLIGENCE_LOG_PROMPTS=1, per-model comparison |
| contracts.py | Task contracts in the blueprint JSON shape; durable state machine (pending, running, submitted, accepted, rejected, failed, cancelled); results need evidence, model, history, confidence, unresolved; an agent cannot review its own work |
| governance.py | Four autonomy levels; role caps; spend limit; approval requests; requester cannot approve itself; level 4 needs a human; forbidden: remove own approval, disable monitoring, expand own permissions, conceal experiments, delete audit; unknown actions denied |
| roles.py | The 21 blueprint roles in four divisions (definitions, not running agents) |
| lineage.py | Manifest validation (license, provenance, datasets, code commit for derivatives), license must match parent, generation depth and tree, 12 evaluation dimensions, producer cannot evaluate, promotion gate (3+ dimensions, not below baseline, Independent Auditor sign-off, human level-4 approval), rejected models kept and recorded |
| knowledge.py | Five stores and the ten-field tool-call lesson record |
| core.py | IntelligenceCore wiring plus run_task (governance -> gateway -> contract) and status() |

Tests: hark-open/tests/test_intelligence.py, 27 tests, all offline.

## Not built yet (Phases 2 to 7)
- Orchestrator that runs roles as agents and durable multi-step workflows (Phase 2).
- Data factory (ingest, PII, dedupe, contamination, splits) and model factory (LoRA, distillation,
  checkpoints) (Phase 3). Needs GPU compute and owner budget.
- Evaluation suites with real benchmarks (Phase 4); compute scheduler and cloud workers (Phase 5);
  evolution cycles (Phase 6+).
- Versioned API beyond the status route; dashboard pages for the intelligence modules.
- Exit criterion for Phase 1 ("multiple external and internal models through one controlled
  interface") is met in code and tests. LIVE CHECK 2026-12-31 04:31 EAT: one Groq call through
  IntelligenceCore.run_task (model openai/gpt-oss-20b) returned the expected text in 242 ms and
  was logged in resource_usage. A second live call through Cloudflare Workers AI
  (@cf/meta/llama-3.1-8b-instruct) returned the expected text in 320 ms. A third live call through
  OpenRouter (free tier, nvidia/nemotron-3.5-lightning:free) returned the expected text in
  2890 ms. OpenRouter dropped the free gpt-oss-20b slug, so OpenRouter is seeded only when
  OPENROUTER_MODEL names a model. A fourth live call through Gemini
  (gemini-flash-lite-latest) returned the expected text in 0.58 s. Google retired gemini-2.5-flash
  for new keys and gemini-flash-latest timed out (504), so the default GEMINI_MODEL is now
  gemini-flash-lite-latest. Local Ollama is still NOT VERIFIED LIVE. The same check showed Groq no longer serves llama-3.1-8b-instant, so the
  default GROQ_MODEL is now openai/gpt-oss-20b (hark-open providers and api/_routes/worker.js).

## Turning it on
B33KO_INTELLIGENCE=1, optional INTELLIGENCE_DB path, provider keys as already documented
(GROQ_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY, CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN, or
a local Ollama). Then GET /api/v1/intelligence/status with the HARK_API_TOKEN bearer.
