# Production Readiness
Written 2026-12-22 from local verification on branch feat/knowledge-audit. Status labels: VERIFIED LOCAL (offline tests), VERIFIED MOCK, NOT VERIFIED LIVE, BLOCKED, NOT IMPLEMENTED, NOT PORTED.

## Raw local results (2026-12-22)
See RESULTS block appended below by the verification run.

## Blockers needing the owner
1. Rotate Supabase service_role and anon keys (project ref lbcdnyexwwveanxdwfym) and revoke the
   Telegram bot token with BotFather /revoke. Old values remain in public git history.
2. Supabase project is paused; restore before the window closes (2026-12-24 19:07, per owner notice).
3. Vercel env: VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, ADMIN_API_KEY; optional ALLOWED_ORIGINS,
   UPSTASH_REDIS_REST_URL / UPSTASH_REDIS_REST_TOKEN. CI deploy needs VERCEL_TOKEN, VERCEL_ORG_ID,
   VERCEL_PROJECT_ID as GitHub Actions secrets.
4. Original mascot 941959.png not supplied.
5. History purge of leaked keys: not requested, needs explicit approval.

## Not verified live
Telegram, Stripe, Slack, Google, Twilio, Ollama, OpenRouter, Groq, Gemini, Cloudflare, S3/R2,
Vercel deploy, MCP servers, Docker image build.

## RESULTS (2026-12-22)
```
python: Ran 374 tests in 35.317s  OK (skipped=1) 
npm test: # pass 5 # fail 0 # pass 38 # fail 0 
tsc: clean
vite: built in 34.95s
worker: # pass 11 # fail 0 
secret hits in changed files: 0
```
