# b33ko x Hark Open Suite

Self-hosted personal AI agent (`hark-open/`), web dashboard / Telegram Mini App (`b33ko-site/`), Web Engineering skill kit (`web-engineering/`), optional Cloudflare Worker gateway (`cloudflare-worker-gateway/`), and audit/inventory reports (`INVENTORY.md`, `TRACEABILITY.md`, `GAP_AUDIT.md`, `BUILD_PLAN.md`).

## Reconciled Inventory & Honesty Rules
- **Baseline runtime tools**: 24 built-in tools across 7 groups (`assistant`, `comms`, `web`, `coding`, `docs`, `design`, `workflows`), with `send_email` requiring approval by default. Extended modules add `github_read`, `skydive_inspect`, `cron_add`, and `queue_add` (plus flag-gated `stripe_order` when `HARK_ENABLE_PAYMENTS=1`).
- **Catalog counts**: `catalog/catalog.json` ships 103 skills in 17 categories (`In v1.0`: 6, `Record only`: 11, `Blueprint`: 86). An external 131-skill / 21-category expectation is noted as a separate expectation rather than fabricated.
- **Skills reconciliation**: The supplied skills PDF contains inconsistent summary numbers (48 skills in the opening line vs. 47 in a later line; 18 reproduced in full, 30 indexed, 8 session-only with no `SKILL.md` file). Only files/skills present in the build or session environment are treated as available; missing `SKILL.md` texts are never invented.
- **Live vs. mock testing**: Automated tests run against local mock servers and in-memory/temp SQLite stores. Live Telegram bot polling, live Stripe/Slack/SMS/Google OAuth endpoints, live Ollama daemon, and live public internet/GitHub/Skydive hosts require real credentials and network access outside this sandbox.

## BotFather Setup & `/start` Deep-Link Behavior
1. Open `@BotFather` in Telegram, run `/newbot`, follow the name and username prompts (ending in `bot`), and copy the HTTP API token into `TELEGRAM_BOT_TOKEN`.
2. Enable inline/group features as needed (`/setjoingroups` for group chats, `/settopics` if using forum topics, and `/setmenubutton` pointing to your HTTPS `MINIAPP_URL` if using the Mini App).
3. Set `TELEGRAM_ALLOWED_IDS` to comma-separated numeric Telegram user/chat IDs (required; the gateway refuses to start without an allow-list).
4. `/start <payload>` supports payloads including `godmode`, `github`, `cron`, `skydive`, `files`, and `home`, setting active mode context and sending a tailored greeting while keeping command/approval boundaries intact.

## Safety & Execution Rules
- Approvals default to deny; nested and unattended runs never approve actions.
- Remote MCP/HTTP servers cannot waive `needs_approval`; only operator manifest configuration may waive when permitted.
- All `/api/*` dashboard endpoints require `Authorization: Bearer <token>` and bind to `127.0.0.1` by default.
- Web fetches, GitHub reads, and plugins enforce SSRF checks and wrap external text as untrusted data.

## Running Tests
```bash
cd hark-open
python3 -m unittest discover -s tests -v
```

## Local Dashboard Run

```bash
cd hark-open
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set HARK_WEB_TOKEN to a long random secret before exposing any API.
python main.py --web
```

Open `http://127.0.0.1:8787/`. The dashboard API requires the bearer token printed at startup (or configured with `HARK_WEB_TOKEN`). Keep the service on localhost unless it is placed behind HTTPS and an appropriate access-control layer.

## Telegram Run

Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ALLOWED_IDS` in `.env`, then run:

```bash
python main.py --telegram
```

The allow-list is required. Do not publish the bot token or web bearer token.

## Docker Notes

The compose file publishes the dashboard and Ollama ports on host loopback only. Inside the container, the dashboard binds to `0.0.0.0` so Docker port forwarding works; Ollama is reached through the compose service name `ollama`.
