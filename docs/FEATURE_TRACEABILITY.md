# Feature Traceability
Written 2026-12-22 from local verification on branch feat/knowledge-audit. Status labels: VERIFIED LOCAL (offline tests), VERIFIED MOCK, NOT VERIFIED LIVE, BLOCKED, NOT IMPLEMENTED, NOT PORTED.

| Requirement (source) | Implementation | Test |
|---|---|---|
| Fail-closed auth, admin key, CORS (directives) | api/_lib.js, api/*.js | tests/production-security.test.js |
| Telegram Mini App skill send (directive) | src/pages/Catalog.tsx, api/telegram.js, agent/integrations/telegram_webapp.py | production-security, test_web_hooks |
| Approval default deny (all sources) | agent/core.py _invoke_token_gated | test_integrations_*, test_mcp_tools |
| 24 runtime tools + extended (pasted-text-3 s3) | agent/tools/*, toolkit/runtime_ext.py | test_toolkit_registry |
| Master tool families (inventory s7) | agent/toolkit/ | test_toolkit_* |
| Plugin/MCP layer (pasted-text-3 s4) | agent/mcp/ | test_mcp_* |
| 103 skill baseline, 17 categories | skills/catalog.json (seed_* ids, legacy_status kept) | test_skillpacks_catalog |
| 20 agent roster (pasted-text-3 s5) | agents_roster/definitions/01-20 | definitions only |
| Software factory (pasted-text-3 s6) | NOT IMPLEMENTED | - |
| Publish site (G34) | agent/publish/ | test_publish_* |
| Gateway worker (G19) | cloudflare-worker-gateway/, deploy/gateway_hmac.py | worker tests 11, test_deploy_hmac |
| Docker/systemd (G22) | hark-open/Dockerfile, docker-compose.yml, deploy/systemd | test_deploy_compose |

## Build package 2026-12-22 (knowledge/sources/build-package-2026-12-22)
| Package item | Decision |
|---|---|
| env_compat.py (legacy TELEGRAM_ALLOWED_USER_IDS alias, fail-closed) | PORTED, wired into telegram_bot.py, test_env_compat (3) |
| skills_md/morning_briefing, ops_copilot, research_desk | PORTED as prompt files in hark-open/skills_md (not yet in catalog) |
| catalog.json 103 entries | already present as seed_* entries |
| secrets_desk.py | NOT PORTED: XOR with a local key is obfuscation, not encryption; it also ships demo values shaped like real keys. Live code keeps secrets in env / host secret stores. |
| router.py, learning.py, tools/ops_kernel.py, tools/extended.py | NOT PORTED: require httpx and the package's own memory schema; overlap with live providers/llm_chain and toolkit. Candidate for a later adapter. |
| core.py, web.py, memory.py, telegram_bot.py, jobs.py, scheduler.py | NOT REPLACED: live versions are further along (more routes, approvals, tests). |
| package_release.py | NOT PORTED yet; mascot 941959.png still not in the repo. |
| Build package 2026-12-21 zip | archived at hark-open/recovered/build-package-2026-12-21 |

## Intelligence blueprint 2026-12-31 (knowledge/sources/intelligence-blueprint-2026-12-31)
| Blueprint item | Decision |
|---|---|
| Phase 0 existing-system audit | DONE: docs/INTELLIGENCE.md; app_settings finding fixed (schema pointer + schema-coverage test) |
| 3 Model gateway (registry, capability routing, cost/latency, failover, privacy log, comparison) | BUILT: agent/intelligence/registry.py, gateway.py; VERIFIED LOCAL, NOT VERIFIED LIVE |
| 4 Agent roles (21) and task contract | BUILT as definitions + durable contracts: roles.py, contracts.py; orchestrator NOT IMPLEMENTED |
| 5 Model factory, provenance, manifest | Manifest validation, lineage and promotion gate BUILT (lineage.py); training NOT IMPLEMENTED |
| 6 Data factory | NOT IMPLEMENTED |
| 7 Evolution engine, evaluation dimensions, lineage | Dimensions and lineage BUILT; evolution cycles NOT IMPLEMENTED |
| 8 Hybrid infrastructure, compute scheduler | NOT IMPLEMENTED (needs compute and budget) |
| 9 Governance, four autonomy levels, forbidden self-actions | BUILT: governance.py; append-only audit in store.py |
| 10 Knowledge stores, tool-call lessons | BUILT: knowledge.py (retrieval records, no weight updates) |
| 11 Repository structure (separate services, FastAPI) | ADAPTED: stays inside hark-open (stdlib) behind a flag, to avoid a second backend before Phase 2; FastAPI not added |
| 12 Database entities and /api/v1 | Subset built in SQLite (models, model_lineage, evaluations, agent_runs, approval_requests, audit_events, resource_usage, knowledge_records); /api/v1/intelligence/status only |
| 13 Intelligence dashboard | NOT IMPLEMENTED |
| 15 Acceptance: unauthorized promotion blocked; failed candidates cannot reach production | VERIFIED LOCAL (test_intelligence) |

## Autonomous AI Agent spec v2.0 (knowledge/sources/agent-spec-v2-2026-12-31), reconciled 2026-12-31
- Sec 15 command interface on Telegram: BUILT /help /status /status <id> /capabilities /tools /integrations /task /tasks /report /cancel /priority /approvals /approve /reject /research /knowledge /automations /history. NOT BUILT: /sources /project /build /test /audit /learn /schedule /monitor.
- /research is an LLM brief from model knowledge (labelled, not live web). /capabilities reports only what it checks.
- Sec 19 master directive folded into the agent system prompt (api/_routes/_llm.js).
- Task states: existing set (draft, queued, running, needs_approval, done, failed, cancelled) kept; spec states not migrated (would change live data).
- Sec 6 multi-agent orchestration, Sec 16 autonomy levels at runtime: NOT BUILT in the web stack (governance levels exist in hark-open/agent/intelligence).
- 2026-12-31 later: BUILT /sources /project /build (queues an LLM planning job) /test (latest GitHub Actions runs) /audit (live checks) /learn (approval-gated knowledge proposal) /schedule /monitor (schedules) /tick. Worker now runs from Vercel Cron daily 06:00 UTC (Hobby limit) via CRON_SECRET, and on demand with /tick.
