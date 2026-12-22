# Implementation Status
Written 2026-12-22 from local verification on branch feat/knowledge-audit. Status labels: VERIFIED LOCAL (offline tests), VERIFIED MOCK, NOT VERIFIED LIVE, BLOCKED, NOT IMPLEMENTED, NOT PORTED.

| Area | Status | Evidence |
|---|---|---|
| Security fixes S2-S6 | VERIFIED LOCAL | tests/production-security.test.js 38 pass |
| S1 leaked keys in public history | BLOCKED (owner must rotate) | commits 9f3a866, e05a871 |
| Dashboard build and types | VERIFIED LOCAL | npm run build, tsc -p tsconfig.app.json |
| Knowledge index | VERIFIED LOCAL | npm test knowledge 5 pass |
| hark-open core, providers, scheduler | VERIFIED LOCAL / MOCK | python unittest (see PRODUCTION_READINESS) |
| Tool registry (94 tools) | VERIFIED LOCAL | test_toolkit_* (55) |
| MCP client | VERIFIED MOCK | test_mcp_* (42) against a labelled mock server |
| Skill catalog v2 (273: 148 built, 19 partial, 106 planned) | VERIFIED LOCAL | test_skillpacks_* |
| 20 roster agent definitions | DEFINED; runtime NOT IMPLEMENTED | agents_roster/definitions |
| Software factory pipeline | NOT IMPLEMENTED | design in skills report |
| Publish (G34) | VERIFIED MOCK | test_publish_* (16) |
| Webhooks, OAuth callback, gateway HMAC | VERIFIED LOCAL | test_web_hooks (14), test_deploy_hmac (4) |
| Docker / compose | static checks only | test_deploy_compose (5); no docker run |
| All external services | NOT VERIFIED LIVE | no owner credentials used |

## Not yet done
- Roster runtime and orchestrator; software-factory workflow.
- Role and rate policy enforced inside core.py loop (today only via registry.call()).
- /api/status does not yet include the toolkit listing; no HTTP route for toolkit inbound webhooks.
- Catalog page styling for built/partial/planned; docs/SKILL_REGISTRY.md still describes 42 skills.
- scripts/build-knowledge.py not rerun with the 2026-12-21/22 sources.
- MCP: resources, prompts, sampling, OAuth sign-in not implemented.
