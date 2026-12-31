# B33KO Full Production Setup Guide

## 📦 Complete Deployment Instructions

### Environment Variables Required

Set these before deployment:

```bash
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_ANON_KEY="your-anon-key"
export SUPABASE_SERVICE_ROLE_KEY="your-service-key"
export TELEGRAM_BOT_TOKEN="your-bot-token"
export TELEGRAM_ALLOWED_IDS="your-telegram-id"
export VERCEL_TOKEN="your-vercel-token"
export APP_URL="https://YOUR-APP.vercel.app"
```

### 🚀 Quick Deploy Command

```bash
# One-command full deployment
cd /home/suts/b33ko-hark && \
chmod +x scripts/full-deploy.sh && \
./scripts/full-deploy.sh
```

### Or Manual Step-by-Step:

```bash
# 1. Build frontend
npm run build

# 2. Build mobile app
cd web-engineering/b33ko-mobile-skill && npm run build

# 3. Deploy to Vercel
npx vercel --token=$VERCEL_TOKEN --cwd=/home/suts/b33ko-hark --prod --confirm

# 4. Set webhook
curl -X POST "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook?url=$APP_URL/api/telegram"

# 5. Run database migration (copy SQL to Supabase dashboard)
cat migrations/001_init.sql   # the schema the API uses (supabase/migrations/001_initial_schema.sql is legacy)
```

### 📊 Components Built

| Component | Status | Location |
|-----------|--------|----------|
| Frontend SPA | ✅ Built | `/dist/` (640KB JS) |
| Mobile App | ✅ Built | `web-engineering/b33ko-mobile-skill/dist/` |
| 23 API Endpoints | ✅ Ready | `api/` |
| GitHub Actions | ✅ Config | `.github/workflows/deploy.yml` |
| Database Schema | ✅ SQL | `migrations/001_init.sql` (API schema; supabase/migrations/001_initial_schema.sql is legacy) |
| OM Agent | ✅ Python | `om_agent.py` |
| Skills Catalog | ✅ 103 skills | Various locations |

### 🔧 Post-Deployment

1. **Add env vars in Vercel**: Settings → Environment Variables
2. **Run SQL migration**: Supabase → SQL Editor → paste migration
3. **Verify webhook**: `curl "https://api.telegram.org/bot$TOKEN/getWebhookInfo"`
4. **Test bot**: Send `/start` to your Telegram bot

### 🎨 Brand Compliance

- ✅ B33KO logo: `/public/brand/b33ko-logo.png`
- ✅ Colors: Black `#141414`, Gold `#FFC800`, Cream `#FAF6F0`
- ✅ Tagline: "busy as a bee"
- ✅ Honeycomb navigation pattern