# B33KO Architecture
Written 2026-12-22 from local verification on branch feat/knowledge-audit. Status labels: VERIFIED LOCAL (offline tests), VERIFIED MOCK, NOT VERIFIED LIVE, BLOCKED, NOT IMPLEMENTED, NOT PORTED.

## Layers
1. Dashboard (Vite + React + TS + Tailwind), served by Vercel. No secrets in the browser.
   Code-split routes; Catalog skill sheet can send a skill to the Telegram bot.
2. Vercel serverless API: one function, api/index.js, dispatching to 21 handlers in api/_routes/
   (fits the Vercel Hobby 12-function limit; URLs unchanged via a vercel.json rewrite). ADMIN_API_KEY (constant-time) or Supabase JWT role,
   CORS allow-list (ALLOWED_ORIGINS), Upstash rate limit with in-memory fallback,
   Telegram webhook with web_app_data verification and /start skill_<id> deep links,
   /api/status with runtime limits (names and configured flags only).
3. Supabase Postgres, schema migrations/001_init.sql (VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY on the client,
   service key only server side). Project was PAUSED; restore window passed 2026-12-24, so it may need recreating (owner action).
4. hark-open (Python 3.12, stdlib first): the agent runtime.
   - core.py agent loop; approvals minted only by core after a human yes.
   - providers / llm_chain: Ollama, OpenRouter, Groq, Gemini, Cloudflare, mock (labelled).
   - tools/registry.py: 94 tools in 14 families with risk, approval, env and status metadata;
     policy, rate limit, audit and metrics through registry.call().
   - toolkit/: files, docs (PDF/DOCX/XLSX/CSV), memory, embeddings/TTS, read-only SQL,
     event bus, signed webhooks, secret scanner, agent control, health/logs/metrics.
   - integrations/: Stripe, Google OAuth/Gmail/Calendar, Slack, Twilio, Telegram WebApp,
     S3/R2, image generation, media understanding. All approval-gated, deny by default.
   - mcp/: stdio and Streamable HTTP MCP client, allow-list, gated tools, no config = no tools.
   - skillpacks/: loads skills/catalog.json v2 (273 skills) and runs a skill with only its tools.
   - agents_roster/definitions: 20 agent definitions (runtime not yet built).
   - publish/: static site build, local preview, Vercel and Cloudflare Pages publish behind approval.
   - web.py: dashboard API plus /webhooks/stripe, /webhooks/slack, /oauth/google/callback,
     /api/webapp-data, /api/telegram/update (gateway HMAC).
   - intelligence/: Intelligence Core (off unless B33KO_INTELLIGENCE=1): model registry and
     capability routing, gateway with failover and cost ledger, task contracts, four autonomy
     levels, 21 role definitions, model lineage and promotion gate. Route
     GET /api/v1/intelligence/status. See docs/INTELLIGENCE.md.
   - standing scheduler (SQLite) attached to --serve unless HARK_SERVE_SCHEDULER=0.
5. Cloudflare Worker gateway: Telegram webhook secret check, HMAC-signed forward to hark-open.
6. Deployment: hark-open/Dockerfile (non-root), docker-compose.yml (profiles, loopback ports,
   read-only fs), systemd units. See docs/DEPLOYMENT.md.
