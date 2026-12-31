# Deployment

## Vercel (dashboard + api)
Set: VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, ADMIN_API_KEY, SUPABASE_SERVICE_ROLE_KEY (server only),
TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS, optional ALLOWED_ORIGINS and UPSTASH_REDIS_REST_URL/TOKEN.
GitHub Actions secrets for deploy: VERCEL_TOKEN, VERCEL_ORG_ID, VERCEL_PROJECT_ID (deploy is skipped without them).

## Key rotation (required)
1. Supabase dashboard > Project settings > API: roll service_role and anon keys; update Vercel env.
2. BotFather: /revoke for the bot, then set the new TELEGRAM_BOT_TOKEN.

## Telegram webhook
setWebhook with secret_token. Through the Cloudflare worker: worker GATEWAY_HMAC_SECRET must equal
hark-open HARK_GATEWAY_HMAC_SECRET, and BACKEND_URL points at hark-open /api/telegram/update.

## hark-open host
Docker: cd hark-open && docker compose up -d (profiles: scheduler, ollama, browser). Ports bind to 127.0.0.1.
systemd: units in hark-open/deploy/systemd, env file /etc/hark/hark.env, user hark.
Set HARK_SERVE_SCHEDULER=0 when a separate scheduler process runs.
Cloudflare Pages publish needs the blake3 package, else use: npx wrangler pages deploy <dir>.

## Vercel project b33ko (team kayla7), 2026-12-31
- New project prj_Or3AT5Xm5zmVmG3zFzKv7ylSkCPp, production alias https://b33ko-kayla7.vercel.app,
  deployed from master by the Vercel files API (the Vercel GitHub app has no access to
  tobishtradingco-design/B33ko, so it is not git-linked yet). Deployment protection turned off so the
  dashboard is public like b33ko-ops was.
- Checked 2026-12-31: / 200, /app.html 200, /api/catalog 200, /api/status 401 (auth works),
  /api/health 503 listing SUPABASE_SERVICE_ROLE_KEY as missing.
- Env set by the build agent (non-secret or generated): VITE_SUPABASE_URL, SUPABASE_URL
  (https://bwhvqthbzsbzeyykvics.supabase.co), ALLOWED_ORIGINS, GROQ_MODEL, TELEGRAM_ALLOWED_IDS,
  ADMIN_API_KEY and TELEGRAM_WEBHOOK_SECRET (random, encrypted, never printed).
- Env the owner must add in Vercel: VITE_SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY,
  TELEGRAM_BOT_TOKEN, GROQ_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY, optional CLOUDFLARE_API_TOKEN.
  Then redeploy.
- New Supabase project bwhvqthbzsbzeyykvics is empty: apply migrations/001_init.sql.
