<!-- Page 1 -->

# Telegram AI OS — build plan

## Goal

Create one private Telegram-based AI assistant from the supplied blueprints. “OS” here means an integrated assistant system, not a replacement computer operating system. The deployment target is a portable Python application that can run on the user's Linux machine for testing and later on an always-on Linux host.

## Product scope

### Included in the first runnable build

- Private Telegram bot using long polling. • Fail-closed Telegram user allowlist; private chats only.
- Configurable OpenAI-compatible LLM endpoint/model (no provider lock-in). • Tool-calling loop with bounded rounds and bounded history.
- SQLite conversation memory and explicitly stored facts. • Markdown skill packs with /skills and /run <skill>.
- Web search via optional Tavily API key and cautious HTTPS page extraction.
- Sandboxed workspace file read/write, including uploaded TXT/MD/PDF documents.
- Durable one-time reminders stored in SQLite and delivered by a background scheduler.
- Dockerfile/Compose, health checks, environment template, operational docs, and tests.
### Explicitly deferred

- Arbitrary shell/code execution, autonomous outbound messages, purchases, publishing, destructive actions, broad admin/plugin loading, and multi-agent orchestration.
- Local Ollama setup and model selection (deployment option, not bundled into the bot image).
- Image, video, and speech generation (provider-specific APIs/quotas need a deliberate choice).
- Recurring reminders, group chats, webhooks, dashboards, and cloud deployment.
- Manus API bridging—the uploaded code will act as its own Telegram assistant.

<!-- Page 2 -->

## Architecture

Telegram → aiogram dispatcher → allowlist middleware → LLM/tool router → SQLite + scoped tools → Telegram reply The bot is a single Python service. SQLite and user files live in a persistent mounted data directory. Provider keys and the Telegram token are environment secrets and are not stored in the repository. Skills are plain Markdown files shipped with the application.

## Delivery stages

1. Foundation (built here): project layout, configuration, allowlist, database, LLM tool loop, core tools, skills, reminders, Docker packaging, and tests.
2. Local acceptance: install Docker or Python 3.12 on the user's Linux machine; create a Telegram bot with BotFather; configure the bot token, Telegram user ID, and chosen LLM endpoint; run smoke tests in a private chat.
3. Capability expansion: add recurring reminders, additional document formats, image/audio providers, and selected integrations only after setting quotas and permissions.
4. Production hardening: choose an always-on host; use a separate production token; persistent encrypted backups; log rotation; health monitoring; pinned dependencies; upgrade/rollback procedure; verify restore.
## Acceptance checklist

Bot refuses to start with an empty user allowlist or missing secrets. Unauthorized users and group chats receive no response. /start, normal text, tool calls, /remember, /forget, /skills, and /run work. Conversation history and facts survive process restarts. Uploaded files remain under the workspace and are size/type limited. Web tools reject non-HTTPS and local/private host targets. Reminder persists across restarts and fires once. Docker mounts the data directory and restarts the service. No secrets are committed; backups are not stored beside the only live database.

## Not yet deployed

<!-- Page 3 -->

The source project is assembled and can be syntax/test checked in this environment. A live Telegram test and deployment cannot be completed until the user supplies credentials through a secure environment and selects the target host. Do not paste Telegram or provider tokens into chat.
