# Existing Capabilities (2026-12-31)

What the repo does today, by area, with where it lives and how it is checked. Labels as in
FINAL_SYSTEM_AUDIT.md.

| Area | Where | Check | Label |
|---|---|---|---|
| Ops dashboard (React, code-split, skill sheet) | src/ | tsc -p tsconfig.app.json, vite build | VERIFIED LOCAL |
| Vercel API, 23 functions, role checks, audit | api/ | tests/production-security.test.js (38) | VERIFIED LOCAL |
| Knowledge index and search | api/_routes/knowledge.js, knowledge/ | tests/knowledge.test.mjs (5) | VERIFIED LOCAL |
| Database schema used by the API | migrations/001_init.sql | tests/schema-coverage.test.mjs (2) | VERIFIED LOCAL (static) |
| Telegram webhook and Mini App data | api/_routes/telegram.js, hark-open/agent/integrations | python tests | VERIFIED LOCAL; NOT VERIFIED LIVE |
| Cloudflare worker gateway (HMAC) | cloudflare-worker-gateway/ | worker tests (11) | VERIFIED LOCAL |
| hark-open agent loop, memory, vector memory | hark-open/agent | python unittest | VERIFIED LOCAL |
| Model providers with fallback | hark-open/agent/providers.py, llm_chain.py | test_providers_fallback | VERIFIED MOCK |
| Tool registry, 94 tools, 12 approval-gated | hark-open/agent/toolkit | test_toolkit_* | VERIFIED LOCAL |
| MCP client (stdio, Streamable HTTP) | hark-open/agent/mcp | test_mcp_* against a mock server | VERIFIED MOCK |
| Skill catalog v2, 273 skills | skills/catalog.json, docs/SKILL_REGISTRY.md | test_skillpacks_* | VERIFIED LOCAL (148 built run offline with the mock provider) |
| Scheduler, jobs, approvals | hark-open/agent | test_scheduler, test_standing_scheduler | VERIFIED LOCAL |
| Integrations: Stripe, Google, Slack, Twilio, S3/R2, image, media | hark-open/agent/integrations | test_integrations_* with fakes | VERIFIED MOCK; NOT VERIFIED LIVE |
| Publish to Vercel and Cloudflare Pages | hark-open/agent/publish | test_publish_* | VERIFIED MOCK |
| Intelligence Core (new) | hark-open/agent/intelligence | test_intelligence (27) | VERIFIED LOCAL; off by default |
| Roster of 20 agent definitions | hark-open/agent/agents_roster | definitions only | DEFINED; runtime NOT IMPLEMENTED |
| Production site | b33ko-ops.vercel.app | HTTP check | Up, but serves an older build; /api/health 503 (no DB credentials) |
