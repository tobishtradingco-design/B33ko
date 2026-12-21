<!-- Page 1 -->

# Telegram AI OS

A self-hosted, private Telegram AI assistant built from the supplied architecture and code notes. It combines a Telegram bot, configurable OpenAI-compatible model, SQLite memory, Markdown skills, web research, workspace files, and durable one-time reminders in one maintainable Python project. This is an assistant service, not a replacement computer operating system. It is a separate Telegram AI agent; it does not forward messages into this Manus chat.

Features in this build

- Private-chat-only bot; access is restricted to an explicit Telegram user ID allowlist.
- OpenAI-compatible provider settings; choose a compatible endpoint and model.
- Bounded LLM tool loop, saved conversation history, and user-managed facts.
- /skills and /run <skill> Markdown skills.
- Optional Tavily web search and cautious page extraction.
- Workspace file tools plus TXT/Markdown/PDF uploads.
- Durable one-time reminders.
- Docker Compose deployment with a persistent data volume.
Shell execution, arbitrary plugins, automatic message sending, purchases, publishing, and media generation are intentionally not enabled in the initial build.

Requirements

- Python 3.12+ or Docker Engine + Docker Compose.
- A Telegram bot token from the verified @BotFather account.
- Your numeric Telegram user ID.
- An API key and model for an OpenAI-compatible LLM endpoint. Ollama can be used locally if its endpoint is reachable from the bot.
- Optional Tavily API key for web search.
Quick start (Python) Bash

|cd cp|python3.12 source pip python|install .env.example -m|telegram-ai-os -m -r|venv .venv/bin/activate app.main|.env|.venv requirements.txt # Edit .env locally; never commit it or share its secrets.|
|---|---|---|---|---|---|---|
||Bash||Quick start (Docker)||||
|cd cp|docker docker|.env.example|telegram-ai-os # Edit .env locally. compose compose|up logs|.env -f|--build -d bot|
|• • • • • • • • • • •|/start, /skills|Data is stored under|Environment settings closed; never leave empty. Telegram commands /help /run skill-slug your request|LLM_API_KEY : provider credential.|./data — show available skills.|and persists through container restarts. Back it up securely; the SQLite database and uploaded files may contain private information. TELEGRAM_BOT_TOKEN : secret issued by BotFather. TELEGRAM_ALLOWED_USER_IDS : comma-separated numeric IDs. Required and fail- LLM_BASE_URL : OpenAI-compatible API base URL. LLM_MODEL : exact model identifier supported by that endpoint. TAVILY_API_KEY : optional; enables web search. DATA_DIR : persistent database and files directory (defaults to ./data). TIMEZONE : IANA zone for displayed/scheduled time defaults. — usage and privacy notice. — run a skill with an instruction.|

<!-- Page 3 -->

|/remember key = value||
|---|---|
|/forget|— clear saved facts for this chat.|
|/reset|— clear chat history and saved facts.|
|/remind ISO-8601-datetime message||
|e.g.|/remind 2026-12-22T09:00:00+03:00 Call the customer.|

- — save a user fact. • •
- — create a one-time reminder. Include a UTC offset,
You can also ask the assistant in plain language. Tool-based reminders should include an unambiguous timezone/UTC offset.

Local model note The bot does not install or run Ollama inside its container. Install Ollama separately on the host, configure its model, and set LLM_BASE_URL to an address reachable from the bot. From Docker, localhost means the container itself; use a safe host/container network address and do not expose the model endpoint publicly.

Safety and operations

- Only allowlisted Telegram user IDs in private chats are processed.
- Keep.env private. Rotate tokens immediately if exposed.
- The LLM may search, read/write files inside the configured workspace, and schedule reminders; it has no shell tool or autonomous external-action tool.
- Web fetching is HTTPS-only and blocks obvious localhost/private-address targets. It is still not a substitute for a strict outbound network policy.
- Run only one polling instance per Telegram bot token.
- Back up data/ to encrypted off-host storage and test restoration.
- For production, use a separate bot token, a persistent host, log rotation, monitoring, and a tested rollback procedure.
Validation Bash

|python|-m compileall|-q|app|tests|
|---|---|---|---|---|
|python|-m unittest|discover||-s tests|

-v

See BUILD_PLAN.md for the implementation scope, staged rollout, and acceptance checklist.
