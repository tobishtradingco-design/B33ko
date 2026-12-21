<!-- Page 1 -->

# Telegram AI OS — full build plan and capability map

## Product definition

“OS” means a unified Telegram AI assistant system, not a replacement desktop/mobile operating system. This codebase combines one private Telegram interface, one configurable coordinator/model runtime, SQLite memory, Markdown skills, scoped tools, optional media providers, and optional MCP integrations.

## Skills included

The skill library now covers Coordinator, Ops Copilot, Research Desk, Developer, QA Engineer, Security Analyst, Knowledge Librarian, Operations Agent, Business Assistant, Media Assistant, and Morning Briefing. Skills are prompt/workflow guidance; they do not create permissions by themselves. /skills lists the installed skills and /run <skill-slug> <request> activates one.

## Built-in tools

|Area|Tools|Scope / limit|
|---|---|---|
|Research|web_search, search_knowledge,|Tavily key required for search; public HTTPS page extraction only|
|Knowledg e|read_file, uploaded TXT/MD/CSV/JSON/PDF|Reads only the assistant's private workspace|
|Document s|write_file read_project_file,|TXT/MD/CSV/JSON in private workspace; no PDF writes|
|Coding|write_project_file, check_python_syntax|Project workspace only; syntax check parses but does not execute code|
|Defensive||Passive scan for common hard-coded secret|
|security|audit_project|patterns in the projects workspace; no network probing or exploitation|
|Operation s|set_reminder|Durable one-time or five-field cron recurring reminders in configured timezone|

read_page

list_files,

<!-- Page 2 -->

|Media|generate_image,|Requires a compatible provider base URL, API key,|
|---|---|---|
|||and model; generated files are delivered in Telegram|
|Extension s|Optional remote MCP tools|HTTPS or loopback only; each individual must be explicitly allowlisted by the operator|

generate_voice

alias.tool

Video-generation services, email/CRM, computer-vision, and other vendor-specific capabilities can be connected through reviewed MCP servers. Their credentials and tool names are not guessed or enabled by default. Arbitrary shell execution, purchases, publishing, destructive actions, and offensive security are intentionally excluded.

## Architecture

Telegram → aiogram → private user allowlist → OpenAI-compatible model/tool loop → built-in tools + optional exact-allowlisted MCP → SQLite/workspace → Telegram text/media response

The bot runs as a single Python service, stores SQLite and work files on a persistent mounted data directory, and accepts provider credentials through environment variables only. This supports a local Linux test installation and portable Docker deployment. For a local Ollama model, configure a reachable OpenAI-compatible endpoint; the bot image does not install or host Ollama.

## Delivered build stages

1. Unified foundation: private Telegram handlers, configurable model provider, conversation/fact memory, skill loader, and tool-call loop.
2. Research and knowledge: optional Tavily, safe public-page extraction, document uploads, workspace search/read/write.
3. Coding, QA, and defensive security: project-scoped read/write, Python AST syntax check without execution, passive secret-pattern audit, and corresponding specialist skills.
4. Operations and automation: persistent reminder records, one-time delivery, recurring cron reminders, retry after delivery failure, timezone handling.
5. Media and extensibility: configured compatible image/TTS routes with direct Telegram delivery; optional remote MCP discovery/calls behind exact tool-name allowlists.
6. Packaging and quality: Dockerfile, Compose, persistent volume, non-root container, tests, setup and operational documentation.

<!-- Page 3 -->

## Validation status

Expanded build validation passed: Python compilation, all 12 unit tests, an aiogram dispatcher smoke test with 13 message handlers, and opt-in morning_briefing cron registration. The dependency set resolved with aiogram 3.34.0 and MCP SDK 2.4.0. Live Telegram/provider/MCP connectivity and Docker deployment were not tested because credentials and deployment services were not configured. See TEST_REPORT.md.

## Deployment/acceptance sequence

1. Select the LLM endpoint/model and create a Telegram bot with the verified BotFather account.
2. Set the bot token, numeric user allowlist, LLM key/model, and optional Tavily/media/MCP settings in a private.env file.
3. Run locally or with Docker Compose; verify /start, normal chat, file upload, skills, reminders, and unauthorized-user rejection.
4. Configure media/MCP only when needed. Review every MCP server and explicitly allowlist individual tools—some servers may expose tools with external side effects.
5. For 24/7 use, run one production polling instance with a separate Telegram token, persistent storage, encrypted off-host backups, log rotation, monitoring, and a tested rollback/restore process.
The checked-in project is built but not deployed. Keep secrets out of Git and chat.
