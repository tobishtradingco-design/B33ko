# Implementation Status
Updated 2026-12-31 on master. Status labels:
- VERIFIED LOCAL: offline tests in this repo pass; external services were not contacted.
- VERIFIED MOCK: tested against a labelled fake server or fake client only.
- NOT VERIFIED LIVE: no real credentials were used; nothing has been proven against the live service.
- DEFINED: data or definitions exist, no runtime uses them yet.
- BLOCKED / NOT IMPLEMENTED / NOT PORTED: as named.

| Area | Status | Evidence |
|---|---|---|
| Security fixes S2-S6 | VERIFIED LOCAL | tests/production-security.test.js 38 pass |
| S1 leaked keys in public history | BLOCKED (owner must rotate) | commits 9f3a866, e05a871 |
| Dashboard build and types | VERIFIED LOCAL | npm run build, tsc -p tsconfig.app.json |
| Knowledge index | VERIFIED LOCAL | tests/knowledge.test.mjs 5 pass |
| API table coverage vs migrations/001_init.sql | VERIFIED LOCAL (static) | tests/schema-coverage.test.mjs 2 pass |
| hark-open core, providers, scheduler | VERIFIED LOCAL; providers VERIFIED MOCK | python unittest |
| Tool registry (94 tools) | VERIFIED LOCAL | test_toolkit_* |
| MCP client | VERIFIED MOCK | test_mcp_* against a labelled mock server |
| Skill catalog v2 (273: 148 built, 19 partial, 106 planned) | VERIFIED LOCAL for the 148 built, run offline with the mock provider only | test_skillpacks_*; docs/SKILL_REGISTRY.md |
| Intelligence Core (blueprint Phase 0-1) | VERIFIED LOCAL; NOT VERIFIED LIVE; off by default | test_intelligence 27 pass; docs/INTELLIGENCE.md |
| 20 roster agents and 21 intelligence roles | DEFINED; runtime NOT IMPLEMENTED | agents_roster/definitions, agent/intelligence/roles.py |
| Software factory pipeline | NOT IMPLEMENTED | design in skills report |
| Publish (G34) | VERIFIED MOCK | test_publish_* |
| Webhooks, OAuth callback, gateway HMAC | VERIFIED LOCAL (signature logic); NOT VERIFIED LIVE | test_web_hooks, test_deploy_hmac |
| Docker / compose | static checks only | test_deploy_compose; no docker run |
| Production deploy | older build live; /api/health 503 | Vercel secrets missing in GitHub Actions |
| All external services | NOT VERIFIED LIVE | no owner credentials used |

## Not yet done
- Roster and intelligence orchestrator; software-factory workflow; blueprint Phases 2-7.
- Role and rate policy enforced inside core.py loop (today only via registry.call()).
- Catalog page styling for built/partial/planned.
- scripts/build-knowledge.py not rerun with the 2026-12-21/22/31 sources.
- MCP: resources, prompts, sampling, OAuth sign-in not implemented.
