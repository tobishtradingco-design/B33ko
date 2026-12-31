# Integration Gap Analysis (2026-12-31)

| Integration | Code | Tests | What is missing to go live |
|---|---|---|---|
| Supabase | api/, migrations/001_init.sql | schema coverage, security | Rotated keys (old ones leaked in public history); the paused project may need restoring or recreating, then apply migrations/001_init.sql; set VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY in Vercel |
| Vercel deploy | .github/workflows/deploy.yml | CI build green | GitHub Actions secrets VERCEL_TOKEN, VERCEL_ORG_ID, VERCEL_PROJECT_ID; ADMIN_API_KEY in Vercel env |
| Telegram bot and Mini App | api/_routes/telegram.js, hark-open telegram_bot | local | New token from BotFather after /revoke; TELEGRAM_ALLOWED_IDS; webhook set to the deployed URL |
| Model providers (Groq, Gemini, OpenRouter, Cloudflare AI, Ollama) | hark-open/agent/providers.py | fake server; LIVE 2026-12-31 for Groq, Cloudflare Workers AI, OpenRouter and Gemini | Keys on the B33KO host itself (the live checks ran from the build workspace); Ollama unchecked; set OPENROUTER_MODEL |
| Cloudflare worker gateway | cloudflare-worker-gateway/ | 11 local; token valid, no workers deployed on the account (2026-12-31) | wrangler deploy with CLOUDFLARE_API_TOKEN and HARK_GATEWAY_HMAC_SECRET |
| Upstash Redis rate limit | api/_routes/_lib.js | local fallback | UPSTASH_REDIS_REST_URL and token (optional) |
| Stripe, Slack, Google, Twilio, S3/R2 | hark-open/agent/integrations | fakes | Owner accounts and keys; approval gates stay on |
| MCP servers | hark-open/agent/mcp | mock server | Choose servers, enable templates; resources, prompts, sampling and OAuth not built |
| Intelligence Core | hark-open/agent/intelligence | 27 offline | B33KO_INTELLIGENCE=1 and at least one provider key; GPU compute only for Phase 3+ |
