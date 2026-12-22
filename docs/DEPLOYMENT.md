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
