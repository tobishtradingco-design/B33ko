<!-- Page 1 -->

# Telegram AI OS

A unified, self-hosted Telegram AI assistant based on the supplied architecture. “OS” here means one integrated assistant system, not a new computer operating system. It is a separate Telegram AI agent; it does not forward messages into this Manus chat.

## Skills

The library includes Coordinator, Ops Copilot, Research Desk, Developer, QA Engineer, Security Analyst, Knowledge Librarian, Operations Agent, Business Assistant, Media Assistant, and Morning Briefing. Use /skills to list them and /run <skill-slug> <request> to activate one. Skills guide behavior; they do not bypass tool permissions.

## Tools

Research tools are web_search (Tavily) and read_page (public HTTPS only). Knowledge tools search and read documents saved in the private workspace; list_files, read_file, and write_file handle TXT/MD/CSV/JSON/PDF inputs and supported text outputs. Coding tools read and write a project workspace and run a Python AST syntax check without executing code. audit_project passively scans project files for common secret patterns. The operations tool schedules durable one-time or recurring reminders. Configured OpenAI-compatible media endpoints can generate images and speech, which the bot sends in Telegram. Optional remote MCP tools can extend the system.

Video, CRM, email, computer vision, and provider-specific integrations can be connected with reviewed MCP servers. MCP is disabled by default; the operator must configure server URLs and allowlist exact tool names. Arbitrary shell execution, purchases, publishing, destructive actions, offensive security, and automatic contact with other people are not included.

## Requirements • Python 3.12+ or Docker Engine + Docker Compose.

- Telegram bot token from the verified @BotFather account and your numeric Telegram user ID.
- An OpenAI-compatible LLM endpoint, key, and model. Ollama can be used locally if its endpoint is reachable by the bot.
- Optional Tavily, compatible image/TTS provider, and reviewed MCP servers.

||Bash||Quick start (Python)||||||||
|---|---|---|---|---|---|---|---|---|---|---|
|cd pip cp|python3.12 source python|install .env.example -m|telegram-ai-os -m -r|venv .venv/bin/activate app.main|.venv .env|requirements.txt|# Edit .env locally; never commit it or share its secrets.||||
||Bash||Quick start (Docker)||||||||
|cd cp|docker docker|.env.example|telegram-ai-os # Edit .env locally. compose compose|up logs|.env --build -f|bot|-d||||
|empty), • • •|Required:|Optional integrations: TAVILY_API_KEY|Environment settings LLM_BASE_URL, MEDIA_API_BASE_URL, /images/generations MCP_SERVERS_JSON|because it may contain private information. TELEGRAM_BOT_TOKEN, comma-separated allowlist of exact|SQLite, uploads, projects, and media persist under and|enables web search. (HTTP is accepted only on loopback for development).|LLM_API_KEY, and MEDIA_API_KEY, /audio/speech.|TELEGRAM_ALLOWED_USER_IDS LLM_MODEL. IMAGE_MODEL, enable image and speech generation using a compatible API implementing alias.tool_name are exposed to the model. Review their permissions first; this initial client does not launch arbitrary stdio subprocess servers or configure per-server OAuth headers.|is a JSON object mapping short aliases to remote HTTPS MCP URLs|./data. Back up the folder securely (numeric IDs; cannot be TTS_MODEL, and TTS_VOICE is a MCP_ALLOWED_TOOLS entries. Only the listed MCP tools|

<!-- Page 3 -->

- DATA_DIR selects persistent storage; TIMEZONE sets the timezone for recurring reminders and scheduled skills.
- ENABLED_SKILL_CRONS is an opt-in comma-separated list of skill slugs with cron metadata. Leave it empty to disable scheduled skills; morning_briefing runs daily at 07:00 in TIMEZONE. Startup fails clearly for an unknown skill or one without a cron definition.
## Telegram commands

|/start|/skills|/run skill-slug request|
|---|---|---|
|/remember key = value /remind ISO-8601-with-offset text|/forget|/reset|

and /help show usage; lists workflows; activates one; saves a fact; clears facts; clears history and facts; schedules a one-time reminder; /reminders lists pending reminders. For recurring reminders, ask in plain language and specify a schedule; the system uses five-field crontab interpreted in TIMEZONE.

The bot only responds in private chats to allowlisted Telegram user IDs. TXT, Markdown, CSV, JSON, and PDF uploads are saved to the private workspace. Ask the assistant to read a document by its displayed filename.

## Local model note

The bot does not install or run Ollama inside its container. Install Ollama separately on the host and set LLM_BASE_URL to an address reachable from the bot. From Docker, localhost means the container itself. Keep model endpoints private; do not expose them to the public internet.

## Operations and safety

Only one long-polling process should use each Telegram bot token. Keep.env private and rotate exposed credentials. The assistant can write inside its workspaces, access public HTTPS pages, and schedule reminders, but has no shell tool. Project syntax checks parse code without execution. The passive security audit is not a penetration test. Review every MCP server and exact tool before allowlisting it; an allowlisted server can still have side- effecting tools. Configure media providers only after reviewing their data handling, quotas, and cost. Back up data/ to encrypted off-host storage and test restoration.

See BUILD_PLAN.md for scope and acceptance stages and TEST_REPORT.md for validation status.

The optional MCP integration uses the official Python SDK v2 client API. Reference: MCP Python SDK client documentation and SDK source repository.
