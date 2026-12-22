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
