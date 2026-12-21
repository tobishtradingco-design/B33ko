<!-- Page 1 -->

# Telegram AI Bot Materials — Combined File

This file combines the extracted text of the uploaded PDF and the contents of all eight uploaded text files. Original wording and code are preserved; source headings are added for navigation.

## 1. Open_Source_Telegram_AI_Bot_Combined_Architecture_

## and_Deployment_Guide.pdf — extracted text

--- [Page 1 / 8] [DENSE_TABLE] [TINY_TEXT] ---

### OPEN-SOURCE TELEGRAM AI

COMBINED BOT RESEARCH, ARCHITECTURE & DEPLOYMENT BLUEPRINT A practical synthesis of the Telegram AI projects discussed in this conversation: what each contributes, what can realistically be combined, and how to run a working system locally and in the cloud.

### [Table id=p1_t1 rows=6 cols=2]

Requi Target reme nt

User An already-developed, usable Telegram AI assistant with broad capabilities goal

Hosti Both: local Zorin OS iMac for development/testing and cloud VPS for 24/7 production ng

AI budg Free-first; local models preferred, hosted free tiers optional et

Hard iMac 13,1 class machine, Intel i5, 8 GB RAM; resource-constrained ware

Scope General assistant, research, coding, knowledge, plugins, MCP, automation, media and defensive security Core conclusion: Do not try to merge six repositories into one codebase. Select one mature Telegram-capable host platform, then integrate compatible capabilities

<!-- Page 2 -->

through supported adapters, plugins, MCP servers and isolated services. This preserves an installable system and avoids an unmaintainable fork.

Prepared 21 December 2026 | Verify current release, license, install instructions and feature support in each official repository before deployment.

[1] Combined Open-Source Telegram AI Blueprint | Page 1

--- [Page 2 / 8] [DENSE_TABLE] [TINY_TEXT] [MULTI_COL] ---

1. Executive recommendation Recommended starting host: AstrBot. It is the clearest Telegram-first foundation among the projects discussed, with a messaging-platform adapter model, web administration and an extension ecosystem. Start with AstrBot as the running Telegram bot, not with a custom rebuild. Use the other projects as capability references or optional components:
- PraisonAI: study its multi-agent orchestration patterns; use it only if a distinct agent workflow is needed and can be integrated cleanly.
- Manolo Bot: evaluate its personal-assistant, memory, MCP and document workflows as an alternative or source of design ideas.
- Golem: evaluate its agent/tool orchestration approach; do not assume it is a drop-in AstrBot plugin.
- TeleClaw / OpenClaw: evaluate as a hosted convenience option or a separate agent runtime; hosted TeleClaw is not the same thing as a fully open-source self-hosted deployment.
- Agents-Telegram: evaluate as a separate Telegram-agent implementation, not as an automatically compatible module. The correct outcome is one Telegram identity and user experience, with one primary runtime and carefully connected supporting services. Avoid multiple bots competing for the same Telegram token.
2. Projects researched in this conversation Project
### [Table id=p2_t1 rows=8 cols=4]

|Project|Role in the combined plan|Repository /|Integration decision|
|---|---|---|---|
|||service||
|AstrBot|Primary Telegram bot host; adapters, dashboard, plugins|github.com/Ast rBotDevs/AstrB|Install and run first; use as the main interface.|

<!-- Page 3 -->

### and AI providers

PraisonA Multi-agent framework and I orchestration patterns

Personal assistant patterns: Manolo memory, MCP, documents, Bot scheduled work

Multi-agent and tool-using Golem assistant concept

Hosted Telegram AI assistant TeleClaw offering based on OpenClaw technology

Agent runtime/foundation OpenCla associated with TeleClaw w discussion

Agents-Telegram-focused agent Telegra project mentioned as an m alternative

ot

github.com/Me rvinPraison/Pra isonAI

github.com/ccc aballero/manol o_bot

github.com/Avi vK5498/Golem

qualtir.com/hi/ products/telecl aw

github.com/op enclaw/opencl aw

github.com/h1 ntz0/Agents- Telegram

Optional separate agent service; connect through API/MCP only if needed.

Compare feature-by-feature; do not assume plugin compatibility.

Optional evaluation; test maturity, install path and permissions.

Convenience comparison only; verify provider terms, data handling and open-source scope.

Optional separate runtime; not automatically a Telegram bot replacement.

Optional experiment; verify current repository status before adopting.

security issues, license,

1. Capability comparison Capability
### [Table id=p2_t2 rows=2 cols=6]

### Capability AstrBot PraisonAI

Telegram-Primary first interface strength

Manolo

Telegram assistant project

Golem / OpenClaw / Agents-TeleClaw Telegram

Telegram-Depends on focused runtime/servic variants e

Repository links are discovery starting points, not a guarantee that every project is currently maintained, secure, compatible, or suitable for production. Before adoption, check recent commits, tagged releases, open

### dependencies, documentation and supported deployment method.

Integration may be available; verify

[1] Combined Open-Source Telegram AI Blueprint | Page 2

--- [Page 3 / 8] [DENSE_TABLE] [TINY_TEXT] [MULTI_COL] ---

||[Table id=p3_t1 rows=6 cols=6]|||||
|---|---|---|---|---|---|
|Capability|AstrBot|PraisonAI|Manolo|Golem / Agents- Telegram|OpenClaw / TeleClaw|
|Plugins / extensions Multi-agent orchestratio n Memory / knowledge Self-hosting Best role here by version and installed Layer|Core ecosystem Version/extensi ons dependent Configure provider/f eatures/plugins Yes Main Telegram gateway 1. Combined target architecture [Table id=p3_t2 rows=12 cols=3]|Framework/to ol integrations Core strength Build or connect memory layer Yes Specialist orchestration if required This table is an architectural comparison, not a verified benchmark. Exact features change extensions. Confirm each item against the current source and documentation.|MCP/tool integrations Evaluate implementati on Notable design focus Yes Feature reference / alternative|Agent tools Core design emphasis Varies by project Project dependent Experiment only|Skills/tools ecosystem Agent runtime capability Runtime/config dependent OpenClaw yes; TeleClaw hosted service Optional agent runtime|
|Layer|Selected responsibility||Candidate|||
|Telegram interface Primary runtime Local inference|One main bot identity; private user access and admin commands Message routing, provider selection, session handling, dashboard No per-token charge; small model for light tasks||AstrBot Ollama on iMac|Telegram Bot API + AstrBot adapter||
||Role||Tasks||Default access|
||Coordinator Research analyst|[Table id=p4_t1 rows=8 cols=3]|[1] Combined Open-Source Telegram AI Blueprint | Page 3|Classify requests, delegate, combine results Web research, source comparison, reports --- [Page 4 / 8] [DENSE_TABLE] [TINY_TEXT] [MULTI_COL] [HAS_LINKS:5] ---|No destructive tools Read-only internet/search|

<!-- Page 6 -->

|Role|Tasks|Default access|
|---|---|---|
|Developer|Code explanations, patches, tests|Isolated workspace; test branch only|
|QA engineer|Test execution, regression reports|Test environment only|
|Security analyst|Defensive checks, logs, hardening advice|Read-only by default|
|Knowledge librarian|Index approved docs, organize notes|Scoped knowledge store|
|Operations agent|Reminders, scheduled summaries, health checks|Allowlisted actions|
|Business assistant|Draft customer messages, proposals and summaries|Draft-only until approval Only approved providers and|

Media assistant Prepare image/audio/video/document tasks folders

Do not create every agent as a separate always-running model process on the 8 GB iMac. Use a single coordinator, low concurrency and on-demand specialist workflows. A multi-agent label does not guarantee better results; it adds latency, complexity and resource use.

1. What to install first: working local base
6.1 Prepare Zorin OS sudo apt update && sudo apt upgrade -y sudo apt install -y curl git ca-certificates Check memory and free disk before model installation: free -h df -h lscpu | head
6.2 Install AstrBot using its current official guide Use the official documentation as the authority for the exact installer command and release-specific steps:
- AstrBot repository
- AstrBot documentation
- AstrBot deployment guides Do not blindly execute commands copied from an old guide. Confirm the current one-click install or Docker procedure,

<!-- Page 7 -->

installation directory, supported Python version, ports and persistent-data location. Choose one installation method: native/one-click OR Docker, not both pointed at the same data.

6.3 Open the dashboard Read the startup log for the actual dashboard address and initial credentials. A commonly used dashboard port is 6185, but confirm your release/configuration. Use localhost on the iMac, change initial credentials and keep the dashboard private. [http://127.0.0.1:6185](http://127.0.0.1:6185)
6.4 Create Telegram bot
- Open the verified @BotFather account in Telegram and send /newbot.
- Choose a display name and unique username ending in bot.
- Store the token in a password manager or protected environment secret; never paste it into GitHub or public chats.
- In AstrBot, add a Telegram platform/bot instance, enter the token, save, enable it and inspect logs.
- Telegram BotFather
- Telegram Bot API [Links]
- [https://github.com/AstrBotDevs/AstrBot](https://github.com/AstrBotDevs/AstrBot) • [https://docs.astrbot.app/en/](https://docs.astrbot.app/en/)
- [https://docs.astrbot.app/en/deploy/](https://docs.astrbot.app/en/deploy/) • [https://t.me/BotFather](https://t.me/BotFather)
- [https://core.telegram.org/bots/api](https://core.telegram.org/bots/api)
[1] Combined Open-Source Telegram AI Blueprint | Page 4

--- [Page 5 / 8] [HAS_LINKS:5] ---

Use a separate test token locally and production token on the VPS. Do not run two long- polling instances with the same token.

1. Free-first AI configuration Install Ollama using its current official Linux installation instructions:
- Ollama download
- Ollama documentation ollama pull qwen2.5:1.5b ollama run qwen2.5:1.5b This is a small-model starting point, not a guarantee of good speed or quality. Check

<!-- Page 8 -->

RAM use. If it is too slow, use a hosted free-tier provider where available, or run inference on a separate machine. Hosted free tiers have quotas and can change. Configure AstrBot's provider according to its current Ollama/provider documentation. A common OpenAI-compatible local endpoint is: [http://127.0.0.1:11434/v1](http://127.0.0.1:11434/v1) If AstrBot is in Docker and Ollama is on the host, container localhost is not host localhost. Configure a reachable host address using Docker networking. Do not expose Ollama's port publicly.

Free budget reality

- Local inference avoids a per-token API bill, but uses electricity, RAM, CPU and disk.
- Cloud VPS hosting normally costs money even if the AI model is free.
- Free hosted AI endpoints may throttle, require registration or change terms.
- Image/video generation and high-quality speech often need much more compute or paid services.
1. Integrating the other projects safely
PraisonAI Use only if AstrBot's own workflow/agent facilities are insufficient. Run it as a separate service with a narrow API contract. AstrBot sends a task; PraisonAI returns structured results. Keep credentials and tools scoped. Do not install both frameworks into one Python environment without explicit compatibility guidance.

- PraisonAI repository Manolo Bot Use as a feature comparison for personal-assistant memory, MCP, document intelligence and scheduled actions. Before borrowing code, inspect its license and dependencies, then decide whether the capability is better implemented through an AstrBot plugin or an isolated service.
- Manolo Bot repository Golem Treat as an experimental alternative for multi-agent tool orchestration. Validate its setup, active maintenance, security model and Telegram compatibility before putting it in the production path.
- Golem repository
### OpenClaw and TeleClaw

[Links]

<!-- Page 9 -->

fi

- [https://ollama.com/download](https://ollama.com/download) • [https://docs.ollama.com/](https://docs.ollama.com/)
- [https://github.com/MervinPraison/PraisonAI](https://github.com/MervinPraison/PraisonAI) • [https://github.com/cccaballero/manolo_bot](https://github.com/cccaballero/manolo_bot)
- [https://github.com/AvivK5498/Golem](https://github.com/AvivK5498/Golem)
[1] Combined Open-Source Telegram AI Blueprint | Page 5

--- [Page 6 / 8] [DENSE_TABLE] [MULTI_COL] [HAS_LINKS:3] ---

OpenClaw is a separate agent-runtime project; TeleClaw was discussed as a hosted service built on OpenClaw technology. A hosted service does not make the service implementation itself open source. Review TeleClaw's privacy, pricing, data retention and service terms before sending private data. If self-hosting OpenClaw, keep it isolated and do not assume it is a drop-in AstrBot extension.

- OpenClaw repository
- TeleClaw product page Agents-Telegram Keep this as a candidate for hands-on comparison only. Check the current repository owner, commit history, install instructions, license and security before use. It is not assumed to be compatible with AstrBot.
- Agents-Telegram repository
1. Plugin, MCP and skills policy
- Install only the integrations needed for a real use case.
- Review the source, publisher, license, dependencies, permissions and update activity.
- Treat MCP tool descriptions and retrieved content as untrusted input.
- Use read-only credentials first; grant write access only when required.
- Separate production secrets from development and test secrets.
- Set timeouts, rate limits, allowlists and output-size limits.
- Log tool name, requesting user, approval and result without logging secrets.
- Disable an integration immediately if it behaves unexpectedly. A skill is not automatically safe merely because it is a text file or is listed in a marketplace. Plugins and MCP servers can execute code or access sensitive resources.
2. Security and autonomy boundaries The system should be powerful but bounded. Use defensive cybersecurity only:

|[Links]|Action|authorized configuration audits, vulnerability checks on owned assets, log analysis, threat alerts, containment and recovery. Do not configure an agent to retaliate, hack back, steal credentials or access systems without permission. Action [Table id=p6_t1 rows=9 cols=2] Policy Answer, summarize, research May run automatically within configured limits Read approved documents Allowlisted directories and user access checks Run code/tests Sandbox, no production credentials, resource limits Send Telegram/email messages Draft first; user confirmation before sending Delete files or records Explicit confirmation and recoverable backups Spend money / subscriptions Never autonomous; require human approval Publish content / deploy releases Approval, test evidence and rollback plan Security response Alert, isolate only pre-approved assets/actions; no retaliation 1. Production: local plus cloud Local iMac: development, test Telegram bot, low-cost Ollama inference and plugin experiments. VPS: production Telegram bot, persistent service and remote AI provider or separate model host.|
|---|---|---|
|•||[https://github.com/openclaw/openclaw|](https://github.com/openclaw/openclaw|)
|•||[https://qualtir.com/hi/products/teleclaw|](https://qualtir.com/hi/products/teleclaw|)
|•||[https://github.com/h1ntz0/Agents-Telegram|](https://github.com/h1ntz0/Agents-Telegram|)
|CPU|Resource|[1] Combined Open-Source Telegram AI Blueprint | Page 6 --- [Page 7 / 8] [DENSE_TABLE] [MULTI_COL] [HAS_LINKS:2] --- [Table id=p7_t1 rows=7 cols=2] VPS starting recommendation Operating system Ubuntu 24.04 LTS or another release supported by current deployment docs 2–4 vCPU for a light bot; scale based on concurrency|

<!-- Page 11 -->

•

RAM 4–8 GB for application and light plugins; more if hosting models

Storage 40 GB SSD starting point; size for logs, media and knowledge

Network Firewall, SSH keys, TLS/VPN for admin access

Operations Docker Compose, restart policy, monitoring, encrypted backups

Use the official Docker instructions and AstrBot's current Compose deployment guide:

- Docker Engine installation
- AstrBot Docker deployment Use a separate production Telegram token. Keep the dashboard behind a VPN or authenticated HTTPS reverse proxy. Do not expose the admin panel or Ollama endpoint to the open internet.
1. Data, memory and backups
- Identify the actual persistent data directory/volume for the chosen installation method.
- Back up configuration, plugin data, knowledge files and required database volumes.
- Encrypt backups and store a copy outside the VPS.
- Do not put Telegram tokens, API keys or passwords in the archive unless encrypted.
- Test restoration in a separate instance before relying on the backup.
- Set retention periods for chat history and uploaded files; provide a way to remove data. Migration sequence: stop the local test service; create a backup; deploy a compatible AstrBot version on the VPS; restore persistent data; set production secrets and token; start the service; verify logs and test Telegram. Do not run both copies against one token.
2. Testing and acceptance criteria
- ■ Local AstrBot starts and survives a restart.
- ■ Dashboard is private and initial credentials changed.
- ■ Test Telegram bot responds to /start and normal messages.
- ■ Only intended users can access admin and sensitive commands.
- ■ Local or hosted free model responds acceptably within resource limits.
- ■ Each plugin/MCP server is tested individually and permissions reviewed.
- ■ Research answers distinguish sourced facts from uncertainty.
- ■ Knowledge retrieval respects user-approved data scope.
- ■ Agents delegate and return structured results without duplicate side effects.
- ■ Outbound messages, deletions, purchases and deployments require approval.

<!-- Page 12 -->

- ■ Code execution is isolated and resource-limited.
- ■ Logs do not expose tokens or private documents.
- ■ Backups are encrypted and a restore test succeeds.
- ■ Production VPS remains online when the iMac is powered off.
- ■ Updates have a rollback plan and are tested before production rollout.
[Links]

- [https://docs.docker.com/engine/install/ubuntu/](https://docs.docker.com/engine/install/ubuntu/) • [https://docs.astrbot.app/en/deploy/astrbot/docker.html](https://docs.astrbot.app/en/deploy/astrbot/docker.html)
[1] Combined Open-Source Telegram AI Blueprint | Page 7

--- [Page 8 / 8] [DENSE_TABLE] [TINY_TEXT] [MULTI_COL] [HAS_LINKS:11] ---

1. Staged rollout Stage
### [Table id=p8_t1 rows=8 cols=3]

|Stage|Deliverable|Gate|
|---|---|---|
|1. Base|AstrBot installed locally|Dashboard and service restart verified|
|2. Telegram|Private test bot connected|Messages reliably arrive and reply|
|3. AI|Ollama small model connected|Quality and resource use acceptable|
|4.|Selected plugins, MCP and knowledge|Each feature tested and reviewed|
|Extensions|||
|5. Agents|Coordinator plus 2–3 specialist workflows|Approvals, logs and limits work|
|6. VPS 7.|Separate production instance|Private admin access and persistent data verified|

Backups, monitoring, update routine Restore and incident drill completed Operations

1. Project selection and license diligence Before combining or redistributing code, inspect the exact LICENSE file for every repository and every dependency. Different projects may use different licenses and obligations. AGPL, MIT and other licenses are not interchangeable. Do not assume a project is permissively licensed based on a short search result or a badge. For every candidate, record: repository URL, owner, license, last release, last commit, supported Python/runtime versions,

<!-- Page 13 -->

security policy, open issues, installation instructions, required credentials, data storage, and whether Telegram support is native or provided by an adapter. Recommended decision: keep AstrBot as the primary deployable platform unless a hands-on test shows a material blocker. Do not merge source trees simply to claim that all bots are combined.

2. Official project links
- AstrBot: [https://github.com/AstrBotDevs/AstrBot](https://github.com/AstrBotDevs/AstrBot)
- AstrBot documentation: [https://docs.astrbot.app/en/](https://docs.astrbot.app/en/)
- PraisonAI: [https://github.com/MervinPraison/PraisonAI](https://github.com/MervinPraison/PraisonAI)
- Manolo Bot: [https://github.com/cccaballero/manolo_bot](https://github.com/cccaballero/manolo_bot)
- Golem: [https://github.com/AvivK5498/Golem](https://github.com/AvivK5498/Golem)
- OpenClaw: [https://github.com/openclaw/openclaw](https://github.com/openclaw/openclaw)
- TeleClaw: [https://qualtir.com/hi/products/teleclaw](https://qualtir.com/hi/products/teleclaw)
- Agents-Telegram: [https://github.com/h1ntz0/Agents-Telegram](https://github.com/h1ntz0/Agents-Telegram)
- Ollama: [https://ollama.com/](https://ollama.com/)
- Docker: [https://docs.docker.com/](https://docs.docker.com/)
- Telegram Bot API: [https://core.telegram.org/bots/api](https://core.telegram.org/bots/api) Final note: This document is a combined research and implementation blueprint. It does not claim that these projects have been merged, audited or deployed together. Confirm live project status, licensing, features and commands from the official sources before production use.
[Links]

- [https://github.com/AstrBotDevs/AstrBot](https://github.com/AstrBotDevs/AstrBot) • [https://docs.astrbot.app/en/](https://docs.astrbot.app/en/)
- [https://github.com/MervinPraison/PraisonAI](https://github.com/MervinPraison/PraisonAI) • [https://github.com/cccaballero/manolo_bot](https://github.com/cccaballero/manolo_bot)
- [https://github.com/AvivK5498/Golem](https://github.com/AvivK5498/Golem) • [https://github.com/openclaw/openclaw](https://github.com/openclaw/openclaw)
- [https://qualtir.com/hi/products/teleclaw](https://qualtir.com/hi/products/teleclaw) • [https://github.com/h1ntz0/Agents-Telegram](https://github.com/h1ntz0/Agents-Telegram)
- [https://ollama.com/](https://ollama.com/) • [https://docs.docker.com/](https://docs.docker.com/)
- [https://core.telegram.org/bots/api](https://core.telegram.org/bots/api)
[1] Combined Open-Source Telegram AI Blueprint | Page 8

<!-- Page 14 -->

2. pasted_content.txt
### Plain Text

Telegram ──▶ aiogram dispatcher ──▶ LLM (OpenAI-compatible, tool calling) │ │ │ ▼ │ tool registry │ ┌──────┼───────┬──────────┬────────┐ │ ▼ ▼ ▼ ▼ ▼ │ web_ read_ write_ remind media_ │ search page file er gen │ │ │ │ │ │ │ └──────┴───────┴────────┴────────┘ │ │ ▼ ▼ SQLite (memory, skill loader conversations, (SKILLS/*.md → system prompt messages, skills) + slash commands) │ ▼ APScheduler → daily briefings, remindersops-agent/ ├── bot.py # entrypoint, dispatcher, handlers ├── config.py # env loading ├── llm.py # LLM client + tool-calling loop ├── memory.py # SQLite schema + CRUD ├── skills.py # skill loader + slash commands ├── scheduler.py # APScheduler jobs ├── tools/ │ ├── __init__.py # registry │ ├── web.py # web_search, read_page │ ├── files.py # read_file, write_file, list_files │ ├── reminders.py # set_reminder, list_reminders │ └── media.py # generate_image, generate_video, voice ├── skills_md/ │ ├── ops_copilot.md │ ├── research_desk.md │ └── morning_briefing.md ├── data/ │ └── agent.db # created at runtime ├── requirements.txt ├── .env.example ├── Dockerfile └── README.mdaiogram==3.15.0 openai==1.60.0 tavily-python==0.5.0

<!-- Page 15 -->

trafilatura==2.0.0 aiosqlite==0.20.0 apscheduler==3.10.4 python-dotenv==1.0.1 httpx==0.28.1 pydantic==2.10.4 pypdf==5.1.0 Pillow==11.0.0TELEGRAM_BOT_TOKEN=123456:ABC-your-token-from-BotFather TELEGRAM_ALLOWED_USER_IDS=11111111 # comma-separated; locks the bot to yo LLM_PROVIDER=minimax LLM_BASE_URL=[https://api.minimax.io/v1](https://api.minimax.io/v1) LLM_API_KEY=sk-cp-xxxxxxxx LLM_MODEL=MiniMax-M3.1-Flash TAVILY_API_KEY=tvly-xxxxxxxx DATA_DIR=./data TIMEZONE=Africa/Nairobi MINIMAX_IMAGE_MODEL=MiniMax-Image-01import os from pathlib import Path from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data")) DATA_DIR.mkdir(parents=True, exist_ok=True) SKILLS_DIR = ROOT / "skills_md"

TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"] ALLOWED = {int(x) for x in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split(","

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "[https://api.minimax.io/v1"](https://api.minimax.io/v1")) LLM_API_KEY = os.environ["LLM_API_KEY"] LLM_MODEL = os.getenv("LLM_MODEL", "MiniMax-M3.1-Flash")

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "") TIMEZONE = os.getenv("TIMEZONE", "Africa/Nairobi") MAX_TOOL_ROUNDS = 6

3. pasted_content_2.txt
### Plain Text

#!/usr/bin/env python3 """Bundle the whole agent project into one PDF. Free, local, no API keys.""" import os, re, datetime from pathlib import Path

<!-- Page 16 -->

from reportlab.lib.pagesizes import A4 from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle from reportlab.lib.units import mm from reportlab.lib import colors from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Preformat PageBreak, Table, TableStyle)

ROOT = Path(__file__).parent OUT = ROOT / "Ops-Agent-Spec.pdf" ORDER = ["README.md", "requirements.txt", ".env.example", "config.py", "llm.py" "memory.py", "skills.py", "scheduler.py", "bot.py", "tools/__init__.py", "tools/web.py", "tools/files.py", "tools/reminders.py", "tools/media.py", "skills_md/ops_copilot.md", "skills_md/research_desk.md", "skills_md/morning_briefing.md"]

ss = getSampleStyleSheet() H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=20, spaceAfter=10, textColor=colors.HexColor("#1a1a2e")) H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=14, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#0f3460")) BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontSize=9.5, leading=13) CODE = ParagraphStyle("CODE", parent=ss["Code"], fontName="Courier", fontSize=7 leading=9.6, backColor=colors.HexColor("#f4f4f8"), borderPadding=6)

def md(text): """Very small markdown -> reportlab inline markup.""" t = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t) t = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t) return t

def flow(text): """Render a markdown file into flowables.""" out, buf, mode = [], [], "text" for line in text.splitlines(): s = line.strip() if s.startswith("```"): if mode == "text": out.append(Preformatted("\n".join(buf), CODE)); buf = [] else: out.append(Preformatted("\n".join(buf), CODE)); buf = [] mode = "toggle"; continue if mode == "toggle": mode = "code" if mode == "toggle" and buf == [] else "code" continue if mode == "code":

<!-- Page 17 -->

buf.append(line); continue if s.startswith("#"): out.append(Paragraph(md(s.lstrip("#")), H1 if s.startswith("# ") els elif s.startswith("|"): out.append(Paragraph(md(s), BODY)) elif s.startswith("- "): out.append(Paragraph("• " + md(s[2:]), BODY)) elif not s: out.append(Spacer(1, 3)) else: out.append(Paragraph(md(s), BODY)) if buf: out.append(Preformatted("\n".join(buf), CODE)) return out

def header_footer(canvas, doc): canvas.saveState() canvas.setFont("Helvetica", 7.5) canvas.setFillColor(colors.HexColor("#888888")) canvas.drawString(18 * mm, 12 * mm, "Ops Agent — Full Technical Specificatio canvas.drawRightString(192 * mm, 12 * mm, f"p. {doc.page}") canvas.restoreState()

def build(): doc = SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=16 * mm, rightMargin=16 * mm, title="Ops Agent — Specificatio story = [] story.append(Paragraph("Ops Agent", H1)) story.append(Paragraph(md("A self-hosted Telegram AI agent with tool calling "persistent memory, markdown skills, web research "scheduled briefings and media generation. " "Runs entirely on free tiers."), BODY)) story.append(Spacer(1, 8)) meta = Table([["Generated", datetime.date.today().isoformat()], ["Runtime", "Python 3.12 · aiogram 3 · OpenAI-compatible LLM" ["LLM", "MiniMax-M3.1-Flash (swap to Gemini 2.5 Flash)"], ["Cost", "USD 0.00"], ["Files", str(len(ORDER))]], colWidths=[35 * mm, 140 * mm]) meta.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("# ("FONTSIZE", (0, 0), (-1, -1), 9), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor( ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])) story.append(meta) story.append(PageBreak())

story.append(Paragraph("Table of contents", H2)) for i, f in enumerate(ORDER, 1):

<!-- Page 18 -->

story.append(Paragraph(md(f"{i}. `{f}`"), BODY)) story.append(PageBreak())

for i, rel in enumerate(ORDER, 1): p = ROOT / rel story.append(Paragraph(md(f"{i}. {rel}"), H2)) if p.exists(): story += flow(p.read_text(encoding="utf-8", errors="replace")) else: story.append(Paragraph(md("*File not present in this folder — create "from the chat message.*"), BODY)) if i < len(ORDER): story.append(PageBreak())

doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer) print(f"OK -> {OUT}")

if __name__ == "__main__": build()

4. pasted_content_3.txt
### Plain Text

import json, time, aiosqlite from .config import DATA_DIR

### DB = DATA_DIR / "agent.db"

SCHEMA = """ CREATE TABLE IF NOT EXISTS messages ( id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, tool_calls TEXT, tool_call_id TEXT, created_at REAL NOT NULL ); CREATE TABLE IF NOT EXISTS facts ( id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, created_at REAL NOT NULL );

<!-- Page 19 -->

CREATE TABLE IF NOT EXISTS reminders ( id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, text TEXT NOT NULL, fire_at REAL NOT NULL, cron TEXT, done INTEGER DEFAULT 0 ); CREATE INDEX IF NOT EXISTS idx_msg ON messages(chat_id, id); """

async def connect(): db = await aiosqlite.connect(DB) db.row_factory = aiosqlite.Row await db.executescript(SCHEMA) await db.commit() return db

async def add_message(chat_id, role, content, tool_calls=None, tool_call_id=None db = await connect() await db.execute( "INSERT INTO messages (chat_id, role, content, tool_calls, tool_call_id " VALUES (?,?,?,?,?,?)", (chat_id, role, content, json.dumps(tool_calls) if tool_calls else None, tool_call_id, time.time()), ) await db.commit(); await db.close()

async def history(chat_id, limit=40): db = await connect() rows = await db.execute( "SELECT role, content, tool_calls, tool_call_id FROM messages" " WHERE chat_id=? ORDER BY id DESC LIMIT ?", (chat_id, limit)) out = list(reversed(await rows.fetchall())) await db.close() return [dict(r) for r in out]

async def add_fact(chat_id, key, value): db = await connect() await db.execute( "INSERT INTO facts (chat_id,key,value,created_at) VALUES (?,?,?,?)", (chat_id, key, value, time.time())) await db.commit(); await db.close()

async def facts(chat_id): db = await connect() rows = await db.execute("SELECT key,value FROM facts WHERE chat_id=?", (cha

<!-- Page 20 -->

out = await rows.fetchall(); await db.close() return [f"{r['key']}: {r['value']}" for r in out]

async def clear_facts(chat_id): db = await connect() await db.execute("DELETE FROM facts WHERE chat_id=?", (chat_id,)) await db.commit(); await db.close()from. import web, files, reminders, medi

### REGISTRY = {}

def tool(name, description, schema): def deco(fn): REGISTRY[name] = {"fn": fn, "description": description, "schema": schema return fn return deco

for mod in (web, files, reminders, media): for name, spec in getattr(mod, "TOOLS", {}).items(): REGISTRY[name] = spec

def openai_tools(): return [{ "type": "function", "function": { "name": name, "description": spec["description"], "parameters": spec["schema"], } } for name, spec in REGISTRY.items()]

async def run(name, args): spec = REGISTRY.get(name) if not spec: return {"error": f"unknown tool {name}"} try: return await spec["fn"](**args) except TypeError as e: return {"error": f"bad arguments for {name}: {e}"} except Exception as e: return {"error": f"{type(e).__name__}: {e}"}import httpx, trafilatura from. import tool

### TOOLS = {}

@tool("web_search", "Search the web for current facts. Returns titles, URLs and short snippets {"type": "object", "properties": {

<!-- Page 21 -->

"query": {"type": "string"}, "max_results": {"type": "integer", "default": 6}}, "required": ["query"]}) async def web_search(query: str, max_results: int = 6): from ..config import TAVILY_API_KEY if not TAVILY_API_KEY: return {"error": "TAVILY_API_KEY missing"} async with httpx.AsyncClient(timeout=30) as c: r = await c.post("https://api.tavily.com/search", json={ "api_key": TAVILY_API_KEY, "query": query, "max_results": max_results, "search_depth": "advanced", "include_answer": True, }) d = r.json() return { "answer": d.get("answer"), "results": [{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:500]} for x in d.get("results", [])], }

@tool("read_page", "Fetch a URL and extract its readable text. Use after web_search when you {"type": "object", "properties": {"url": {"type": "string"}, "max_chars": {"type": "integer", "default": 12000}}, "required": ["url"]}) async def read_page(url: str, max_chars: int = 12000): async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 ops-agent"} r = await c.get(url)

r.raise_for_status() html = r.text
text = trafilatura.extract(html, include_comments=False, include_tables=True return {"url": url, "chars": len(text), "text": text[:max_chars]}from pathli from ..config import DATA_DIR from. import tool

@tool("write_file", "Save a document/file into the agent workspace. Returns the path.", {"type": "object", "properties": { "filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]})

<!-- Page 22 -->

async def write_file(filename: str, content: str): safe = Path(filename).name p = DATA_DIR / "files" / safe

p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(content, encoding="utf-8") return {"path": str(p), "bytes": len(content.encode())}
@tool("read_file", "Read a text, markdown, or PDF file from the workspace or from an uploaded {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}) async def read_file(path: str): p = Path(path) if not p.exists(): p = DATA_DIR / "files" / Path(path).name if not p.exists(): return {"error": f"file not found: {path}"} if p.suffix.lower() == ".pdf": from pypdf import PdfReader reader = PdfReader(str(p)) pages = [pg.extract_text() or "" for pg in reader.pages] return {"pages": len(pages), "text": "\n\n".join(f"[p.{i+1}]\n{t}" for i, t in enumerate(page return {"text": p.read_text(encoding="utf-8", errors="replace")[:20000]}

@tool("list_files", "List files saved in the agent workspace.", {"type": "object", "properties": {}}) async def list_files(): d = DATA_DIR / "files" if not d.exists(): return {"files": []} return {"files": [{"name": f.name, "bytes": f.stat().st_size} for f in sorted(d.iterdir())]}import time, aiosqlite from ..config import DATA_DIR from .. import memory from. import tool

@tool("set_reminder", "Schedule a one-time or recurring reminder for the user.", {"type": "object", "properties": { "text": {"type": "string"}, "fire_at": {"type": "string", "description": "ISO local datetime, e.g "cron": {"type": "string", "description": "5-field cron, optional fo

<!-- Page 23 -->

"required": ["text", "fire_at"]}) async def set_reminder(text: str, fire_at: str, cron: str = None): from datetime import datetime ts = datetime.fromisoformat(fire_at).timestamp() db = await aiosqlite.connect(DATA_DIR / "agent.db") await db.execute( "INSERT INTO reminders (chat_id,text,fire_at,cron,done) VALUES (?,?,?,? (0, text, ts, cron)) await db.commit(); await db.close() return {"scheduled": text, "fire_at": fire_at, "recurring": bool(cron)}impo from ..config import DATA_DIR from. import tool

@tool("generate_image", "Generate an image from a text prompt and save it in the workspace.", {"type": "object", "properties": {"prompt": {"type": "string"}, "size": {"type": "string", "default": "1024x1024"}}, "required": ["prompt"]}) async def generate_image(prompt: str, size: str = "1024x1024"): # Keyless free path: Pollinations out = DATA_DIR / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.jpg" url = ("https://image.pollinations.ai/prompt/" f"{httpx.URL(prompt).path.replace('/', ' ')}?width={size.split('x')[0 f"&height={size.split('x')[1]}&nologo=true") async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c: r = await c.get(url); r.raise_for_status()

f.write_bytes(r.content)
return {"path": str(f), "prompt": prompt}

@tool("generate_voice", "Turn text into a spoken voice message file (MP3) and return its path.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}) async def generate_voice(text: str): from .media_tts import tts_to_file return await tts_to_file(text)import json from openai import AsyncOpenAI from .config import (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, MAX_TOOL_ROUNDS) from. import memory from .tools import openai_tools, run as run_tool

### client = AsyncOpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)

BASE_SYSTEM = """You are a personal AI agent in Telegram.

<!-- Page 24 -->

You act, you don't advise: use your tools to get real data, then deliver a finis Tools: web_search, read_page, write_file, read_file, list_files, set_reminder, g Rules: never state a number you did not fetch with a tool; cite the source and i when a skill file is provided, follow it exactly; keep replies under 200 words u """

async def chat(chat_id: int, user_text: str, skill_prompt: str = "") -> str: sys = BASE_SYSTEM + (("\n\n" + skill_prompt) if skill_prompt else "") msgs = [{"role": "system", "content": sys}] msgs += [m for m in await memory.history(chat_id)] msgs.append({"role": "user", "content": user_text})

### await memory.add_message(chat_id, "user", user_text)

for _ in range(MAX_TOOL_ROUNDS): r = await client.chat.completions.create( model=LLM_MODEL, messages=msgs, tools=openai_tools(), tool_choice="auto", temperature=0.4) msg = r.choices[0].message

if not msg.tool_calls: text = msg.content or "" await memory.add_message(chat_id, "assistant", text) return text

msgs.append({"role": "assistant", "content": msg.content or "", "tool_calls": [t.model_dump() for t in msg.tool_calls]}) await memory.add_message( chat_id, "assistant", msg.content or "", tool_calls=[t.model_dump() for t in msg.tool_calls])

for tc in msg.tool_calls: args = json.loads(tc.function.arguments or "{}") out = await run_tool(tc.function.name, args) payload = json.dumps(out, ensure_ascii=False) msgs.append({"role": "tool", "tool_call_id": tc.id, "content": paylo await memory.add_message(chat_id, "tool", payload, tool_call_id=tc.i

return "Stopped after the tool-round limit. Narrow the request and I'll fini from pathlib import Path from ..config import SKILLS_DIR

### FRONT = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)

def _parse(path: Path): raw = path.read_text(encoding="utf-8") m = FRONT.match(raw) meta, body = {}, raw

<!-- Page 25 -->

if m: meta_txt, body = m.group(1), raw[m.end():] for line in meta_txt.splitlines(): if ":" in line: k, v = line.split(":", 1) meta[k.strip()] = v.strip() return meta, body.strip()

def all_skills(): out = {} for p in sorted(SKILLS_DIR.glob("*.md")): meta, body = _parse(p) out[p.stem] = { "name": meta.get("name", p.stem), "description": meta.get("description", ""), "trigger": meta.get("trigger", ""), "cron": meta.get("cron", ""), "body": body, } return out

def get(slug): s = all_skills().get(slug) return s["body"] if s else ""

def catalogue(): return "\n".join( f"- /{k} — {v['description']}" for k, v in all_skills().items())

def as_system_prompt(slug): s = all_skills().get(slug) if not s: return "" return (f"ACTIVE SKILL: {s['name']}\n" f"Trigger: {s['trigger']}\n\n{s['body']}")--- name: Ops Copilot description: Runs business-side work — content, outreach, docs, plans, tracking trigger: when the user needs content, outreach, docs, a plan, or a tracking sys ---

Deliver the finished artifact, never a description of what you would do.

1. Restate the goal in one line. If input is missing but not blocking, assume an
2. Produce a usable output: outreach → actual message text; content → draft with plans → table with owner, deadline, next action; docs → structured markdown.
3. Add a "Next 3 actions" list to anything longer than a screen.
4. When metrics or market facts are involved, call web_search first and cite sou

<!-- Page 26 -->

Formats:

- Outreach: subject line + 3 body variants under 90 words each, low-friction as
- Content calendar: 7-day table — platform, hook, format, CTA.
- Meeting prep: context bullets, 5 questions, 3 decisions to aim for.
- SOP: numbered steps, each with trigger, owner, done-condition. Tone: direct, concrete, zero fluff. Ship the short version first, offer the expa name: Research Desk description: Deep research on any topic — multi-source digging, cross-checked, w trigger: when the user asks to research, compare, dig into, or find out about a --- Produce a structured brief, not a chat answer.
1. Define the question in one line: the angle and the decision it supports.
2. Run at least three distinct searches (facts, numbers, criticism, recent deve
3. Read the strongest pages with read_page.
4. Cross-check every important number against a second source; flag single-sourc Output:
- One-sentence answer up top.
- Key findings: 4-8 bullets, each with source in parentheses.
- Numbers table: metric, value, source, date.
- Open questions / unknowns.
- Recommended next move, one line. Never invent a figure, date or quote. Write "unverified" next to anything you co State the research cutoff date at the top.--- name: Morning Briefing description: Daily briefing — tracked news, market moves, three actions for the trigger: every morning at 07:00 local time, or on request cron: 0 7 * * * ---
### Under 400 words.

1. Greeting with the date and a one-line framing.
2. News: 3-5 items from the last 24h on AI agents, content/marketing tools, cryp One line each with the source name. If nothing fresh, write "nothing notable
3. Markets: level and 24h change for crypto and tracked indices, one clause on w Use live tools, never memory. Label every figure with its date.
4. 3 actions today: each with the first step written as an immediate instruction
5. One closing line of motivation.from apscheduler.schedulers.asyncio import Asy from apscheduler.triggers.cron import CronTrigger from apscheduler.triggers.date import DateTrigger from .config import TIMEZONE from. import skills

<!-- Page 27 -->

### scheduler = AsyncIOScheduler(timezone=TIMEZONE)

def register_skill_crons(bot): for slug, s in skills.all_skills().items(): if not s.get("cron"): continue parts = s["cron"].split() scheduler.add_job( run_skill, CronTrigger(minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=pa args=[bot, slug], id=f"skill:{slug}", replace_existing=True)

async def run_skill(bot, slug): for chat_id in ALLOWED_CHATS: from .llm import chat text = await chat(chat_id, "Generate today's briefing now.", skill_prompt=skills.as_system_prompt(slug)) await bot.send_message(chat_id, text)from apscheduler.schedulers.asyncio from apscheduler.triggers.cron import CronTrigger from apscheduler.triggers.date import DateTrigger from .config import TIMEZONE from. import skills

### scheduler = AsyncIOScheduler(timezone=TIMEZONE)

def register_skill_crons(bot): for slug, s in skills.all_skills().items(): if not s.get("cron"): continue parts = s["cron"].split() scheduler.add_job( run_skill, CronTrigger(minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=pa args=[bot, slug], id=f"skill:{slug}", replace_existing=True)

async def run_skill(bot, slug): for chat_id in ALLOWED_CHATS: from .llm import chat text = await chat(chat_id, "Generate today's briefing now.", skill_prompt=skills.as_system_prompt(slug)) await bot.send_message(chat_id, text)import asyncio, logging from aiogram import Bot, Dispatcher, F from aiogram.types import Message, BotCommand from aiogram.filters import Command from .config import TELEGRAM_TOKEN, ALLOWED from. import memory, skills, llm from .scheduler import scheduler, register_skill_crons

<!-- Page 28 -->

logging.basicConfig(level=logging.INFO) dp = Dispatcher() bot = Bot(token=TELEGRAM_TOKEN)

@dp.message(Command("start")) async def start(m: Message): await m.answer( "Your agent is live. Skills:\n" + skills.catalogue() + "\n\nSend any task in plain words — I use tools and return finished wor

@dp.message(Command("skills")) async def list_skills(m: Message): await m.answer(skills.catalogue())

@dp.message(Command("remember")) async def remember(m: Message): arg = m.text.split(" ", 1)[1] if " " in m.text else "" if "=" in arg: k, v = arg.split("=", 1) await memory.add_fact(m.chat.id, k.strip(), v.strip()) await m.answer(f"Remembered: {k.strip()}") else: await m.answer("Format: /remember key = value")

@dp.message(Command("forget")) async def forget(m: Message): await memory.clear_facts(m.chat.id) await m.answer("Cleared stored facts.")

@dp.message(Command("skills_reload")) async def reload_skills(m: Message): await m.answer(f"Reloaded {len(skills.all_skills())} skills.")

@dp.message(F.text) async def on_text(m: Message): if ALLOWED and m.from_user.id not in ALLOWED: return facts = await memory.facts(m.chat.id) prompt = "" for f in facts: prompt += f"\n- {f}" skill_prompt = ""

<!-- Page 29 -->

if prompt: skill_prompt = "Known facts about the user:\n" + prompt out = await llm.chat(m.chat.id, m.text, skill_prompt=skill_prompt) await m.answer(out[:4000])

async def main(): await bot.set_my_commands([ BotCommand(command="start", description="Start"), BotCommand(command="skills", description="List skills"), BotCommand(command="remember", description="Store a fact"), BotCommand(command="forget", description="Clear facts"),]) register_skill_crons(bot) scheduler.start() await dp.start_polling(bot)

if __name__ == "__main__": asyncio.run(main())FROM python:3.12-slim WORKDIR /app RUN apt-get update && apt-get install -y --no-install-recommends \ build-essential && rm -rf /var/lib/apt/lists/* COPY requirements.txt. RUN pip install --no-cache-dir -r requirements.txt COPY.. CMD ["python", "-m", "bot"]# local python -m venv .venv && source .venv/bin/activate pip install -r requirements.txt cp .env.example .env # fill in tokens python -m bot

# free deploy: Render → New → Web Service → this repo → env vars from .env

5. pasted_content_4.txt
### Plain Text

#!/usr/bin/env python3 """Bundle the whole agent project into one PDF. Free, local, no API keys.""" import os, re, datetime from pathlib import Path from reportlab.lib.pagesizes import A4 from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle from reportlab.lib.units import mm from reportlab.lib import colors from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Preformat

<!-- Page 30 -->

### PageBreak, Table, TableStyle)

ROOT = Path(__file__).parent OUT = ROOT / "Ops-Agent-Spec.pdf" ORDER = ["README.md", "requirements.txt", ".env.example", "config.py", "llm.py" "memory.py", "skills.py", "scheduler.py", "bot.py", "tools/__init__.py", "tools/web.py", "tools/files.py", "tools/reminders.py", "tools/media.py", "skills_md/ops_copilot.md", "skills_md/research_desk.md", "skills_md/morning_briefing.md"]

ss = getSampleStyleSheet() H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=20, spaceAfter=10, textColor=colors.HexColor("#1a1a2e")) H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=14, spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#0f3460")) BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontSize=9.5, leading=13) CODE = ParagraphStyle("CODE", parent=ss["Code"], fontName="Courier", fontSize=7 leading=9.6, backColor=colors.HexColor("#f4f4f8"), borderPadding=6)

def md(text): """Very small markdown -> reportlab inline markup.""" t = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t) t = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t) return t

def flow(text): """Render a markdown file into flowables.""" out, buf, mode = [], [], "text" for line in text.splitlines(): s = line.strip() if s.startswith("```"): if mode == "text": out.append(Preformatted("\n".join(buf), CODE)); buf = [] else: out.append(Preformatted("\n".join(buf), CODE)); buf = [] mode = "toggle"; continue if mode == "toggle": mode = "code" if mode == "toggle" and buf == [] else "code" continue if mode == "code": buf.append(line); continue if s.startswith("#"): out.append(Paragraph(md(s.lstrip("#")), H1 if s.startswith("# ") els elif s.startswith("|"): out.append(Paragraph(md(s), BODY))

<!-- Page 31 -->

elif s.startswith("- "): out.append(Paragraph("• " + md(s[2:]), BODY)) elif not s: out.append(Spacer(1, 3)) else: out.append(Paragraph(md(s), BODY)) if buf: out.append(Preformatted("\n".join(buf), CODE)) return out

def header_footer(canvas, doc): canvas.saveState() canvas.setFont("Helvetica", 7.5) canvas.setFillColor(colors.HexColor("#888888")) canvas.drawString(18 * mm, 12 * mm, "Ops Agent — Full Technical Specificatio canvas.drawRightString(192 * mm, 12 * mm, f"p. {doc.page}") canvas.restoreState()

def build(): doc = SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=16 * mm, rightMargin=16 * mm, title="Ops Agent — Specificatio story = [] story.append(Paragraph("Ops Agent", H1)) story.append(Paragraph(md("A self-hosted Telegram AI agent with tool calling "persistent memory, markdown skills, web research "scheduled briefings and media generation. " "Runs entirely on free tiers."), BODY)) story.append(Spacer(1, 8)) meta = Table([["Generated", datetime.date.today().isoformat()], ["Runtime", "Python 3.12 · aiogram 3 · OpenAI-compatible LLM" ["LLM", "MiniMax-M3.1-Flash (swap to Gemini 2.5 Flash)"], ["Cost", "USD 0.00"], ["Files", str(len(ORDER))]], colWidths=[35 * mm, 140 * mm]) meta.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("# ("FONTSIZE", (0, 0), (-1, -1), 9), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor( ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])) story.append(meta) story.append(PageBreak())

story.append(Paragraph("Table of contents", H2)) for i, f in enumerate(ORDER, 1): story.append(Paragraph(md(f"{i}. `{f}`"), BODY)) story.append(PageBreak())

for i, rel in enumerate(ORDER, 1): p = ROOT / rel

<!-- Page 32 -->

story.append(Paragraph(md(f"{i}. {rel}"), H2)) if p.exists(): story += flow(p.read_text(encoding="utf-8", errors="replace")) else: story.append(Paragraph(md("*File not present in this folder — create "from the chat message.*"), BODY)) if i < len(ORDER): story.append(PageBreak())

doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer) print(f"OK -> {OUT}")

if __name__ == "__main__": build()

6. pasted_content_5.txt
### Plain Text

#!/usr/bin/env python3 """ Ops Agent — self-hosted Telegram AI agent. Tools: web_search, read_page, write_file, read_file, list_files, set_reminder, generate_image, generate_voice. Skills: markdown files in skills_md/ with YAML-ish frontmatter. Memory: SQLite (messages, facts, reminders). Runs on free tiers: MiniMax-M3.1-Flash + Tavily + local trafilatura. """ import asyncio, json, os, re, sqlite3, time, uuid, pathlib, datetime

from aiogram import Bot, Dispatcher, F from aiogram.types import Message, BotCommand from aiogram.filters import Command from openai import AsyncOpenAI from apscheduler.schedulers.asyncio import AsyncIOScheduler from apscheduler.triggers.cron import CronTrigger from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------- config ROOT = pathlib.Path(__file__).parent DATA = pathlib.Path(os.getenv("DATA_DIR", ROOT / "data")); DATA.mkdir(parents=T SKILLS = ROOT / "skills_md" DB = DATA / "agent.db"

<!-- Page 33 -->

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"] ALLOWED = {int(x) for x in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split("," LLM_BASE = os.getenv("LLM_BASE_URL", "https://api.minimax.io/v1") LLM_KEY = os.environ["LLM_API_KEY"] LLM_MODEL = os.getenv("LLM_MODEL", "MiniMax-M3.1-Flash") TAVILY = os.getenv("TAVILY_API_KEY", "") TZ = os.getenv("TIMEZONE", "Africa/Nairobi") MAX_ROUNDS = 6

client = AsyncOpenAI(base_url=LLM_BASE, api_key=LLM_KEY) bot = Bot(token=TOKEN) dp = Dispatcher() sched = AsyncIOScheduler(timezone=TZ)

# ---------------------------------------------------------------- memory def db(): c = sqlite3.connect(DB)

c.row_factory = sqlite3.Row
c.executescript(""" CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, role TEXT, content TEXT, tool_calls TEXT, tool_call_id TEXT, created_at REAL); CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, key TEXT, value TEXT, created_at REAL); CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, text TEXT, fire_at REAL, cron TEXT, done INTEGER DEFAULT """)
c.commit() return c
def add_msg(chat_id, role, content, tool_calls=None, tool_call_id=None): c = db()

c.execute("INSERT INTO messages(chat_id,role,content,tool_calls,tool_call_id
" VALUES(?,?,?,?,?,?)", (chat_id, role, content, json.dumps(tool_calls) if tool_calls else None, tool_call_id, tim

c.commit(); c.close()
def history(chat_id, limit=40): c = db() rows = c.execute("SELECT role,content,tool_calls,tool_call_id FROM messages "WHERE chat_id=? ORDER BY id DESC LIMIT ?", (chat_id, limi

c.close() return [dict(r) for r in reversed(rows)]
def add_fact(chat_id, k, v): c = db(); c.execute("INSERT INTO facts(chat_id,key,value,created_at) VALUES (chat_id, k, v, time.time())); c.commit(); c.close()

<!-- Page 34 -->

def facts(chat_id): c = db(); rows = c.execute("SELECT key,value FROM facts WHERE chat_id=?", (c

c.close(); return [f"{r['key']}: {r['value']}" for r in rows]
def clear_facts(chat_id): c = db(); c.execute("DELETE FROM facts WHERE chat_id=?", (chat_id,)); c.comm

# ---------------------------------------------------------------- skills def _parse(path): raw = path.read_text(encoding="utf-8") m = re.match(r"^---\s*\n(.*?)\n---\s*\n", raw, re.S) meta, body = {}, raw if m: head, body = m.group(1), raw[m.end():] for line in head.splitlines(): if ":" in line: k, v = line.split(":", 1); meta[k.strip()] = v.strip() return meta, body.strip()

def all_skills(): out = {} for p in sorted(SKILLS.glob("*.md")): meta, body = _parse(p) out[p.stem] = {"name": meta.get("name", p.stem), "description": meta.get("description", ""), "trigger": meta.get("trigger", ""), "cron": meta.get("cron", ""), "body": body} return out

def skill_prompt(slug): s = all_skills().get(slug) if not s: return "" return f"ACTIVE SKILL: {s['name']}\nTrigger: {s['trigger']}\n\n{s['body']}"

def catalogue(): return "\n".join(f"- /{k} — {v['description']}" for k, v in all_skills().ite

# ---------------------------------------------------------------- tools TOOLS = {}

def tool(name, desc, schema): def deco(fn): TOOLS[name] = {"fn": fn, "desc": desc, "schema": schema} return fn return deco

@tool("web_search", "Search the web for current facts. Returns titles, URLs, sni

<!-- Page 35 -->

{"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer", "default": 6}}, "required": ["query"]} async def web_search(query: str, max_results: int = 6): if not TAVILY: return {"error": "TAVILY_API_KEY missing"} import httpx async with httpx.AsyncClient(timeout=30) as c: r = await c.post("https://api.tavily.com/search", json={ "api_key": TAVILY, "query": query, "max_results": max_results, "search_depth": "advanced", "include_answer": True}) d = r.json() return {"answer": d.get("answer"), "results": [{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:500] for x in d.get("results", [])]}

@tool("read_page", "Fetch a URL and extract readable text. Use after web_search {"type": "object", "properties": {"url": {"type": "string"}, "max_chars": {"type": "integer", "default": 12000}}, "required": ["url"]} async def read_page(url: str, max_chars: int = 12000): import httpx, trafilatura async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 ops-agent"} r = await c.get(url); r.raise_for_status(); html = r.text text = trafilatura.extract(html, include_comments=False, include_tables=True return {"url": url, "chars": len(text), "text": text[:max_chars]}

@tool("write_file", "Save a text/markdown file to the workspace. Returns path." {"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]}) async def write_file(filename: str, content: str): safe = pathlib.Path(filename).name p = DATA / "files" / safe; p.parent.mkdir(parents=True, exist_ok=True)

p.write_text(content, encoding="utf-8") return {"path": str(p), "bytes": len(content.encode())}
@tool("read_file", "Read a text/markdown/PDF file from the workspace.", {"type": "object", "properties": {"path": {"type": "string"}}, "required" async def read_file(path: str): p = pathlib.Path(path) if not p.exists(): p = DATA / "files" / pathlib.Path(path).name if not p.exists(): return {"error": f"file not found: {path}"} if p.suffix.lower() == ".pdf": from pypdf import PdfReader pages = [pg.extract_text() or "" for pg in PdfReader(str(p)).pages] return {"pages": len(pages), "text": "\n\n".join(f"[p.{i+1}]\n{t}" for i, t in enumerate(page return {"text": p.read_text(encoding="utf-8", errors="replace")[:20000]}

<!-- Page 36 -->

@tool("list_files", "List files saved in the workspace.", {"type": "object", "properties": {}}) async def list_files(): d = DATA / "files" if not d.exists(): return {"files": []} return {"files": [{"name": f.name, "bytes": f.stat().st_size} for f in sorted(d.iterdir())]}

@tool("set_reminder", "Schedule a one-time or recurring reminder.", {"type": "object", "properties": {"text": {"type": "string"}, "fire_at": {"type": "string", "description": "ISO local datetime, e.g. 20 "cron": {"type": "string", "description": "optional 5-field cron for recu "required": ["text", "fire_at"]}) async def set_reminder(text: str, fire_at: str, cron: str = None): ts = datetime.datetime.fromisoformat(fire_at).timestamp() c = db(); c.execute("INSERT INTO reminders(chat_id,text,fire_at,cron,done) V (0, text, ts, cron)); c.commit(); c.close() return {"scheduled": text, "fire_at": fire_at, "recurring": bool(cron)}

@tool("generate_image", "Generate an image from a prompt; saves it in the worksp {"type": "object", "properties": {"prompt": {"type": "string"}, "size": {"type": "string", "default": "1024x1024"}}, "required": ["promp async def generate_image(prompt: str, size: str = "1024x1024"): import httpx out = DATA / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.jpg" w, h = (size.split("x") + ["1024", "1024"])[:2] url = ("https://image.pollinations.ai/prompt/" + urllib_quote(prompt) + f"?width={w}&height={h}&nologo=true") async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c: r = await c.get(url); r.raise_for_status(); f.write_bytes(r.content) return {"path": str(f), "prompt": prompt}

def urllib_quote(s): from urllib.parse import quote return quote(s, safe="")

@tool("generate_voice", "Turn text into a spoken MP3 file; returns path.", {"type": "object", "properties": {"text": {"type": "string"}}, "required" async def generate_voice(text: str): import httpx out = DATA / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.mp3" url = LLM_BASE.rstrip("/") + "/audio/speech" async with httpx.AsyncClient(timeout=120) as c: r = await c.post(url, headers={"Authorization": f"Bearer {LLM_KEY}"}, json={"model": "speech-02-hd", "text": text, "stream":

<!-- Page 37 -->

"voice_setting": {"voice_id": "English_Trusty_Ana "speed": 1.0, "vol": 1.0, "pitc

r.raise_for_status(); f.write_bytes(r.content)
return {"path": str(f), "chars": len(text)}

def openai_tools(): return [{"type": "function", "function": {"name": n, "description": s["desc"], "parameters": s[ for n, s in TOOLS.items()]

async def run_tool(name, args): s = TOOLS.get(name) if not s: return {"error": f"unknown tool {name}"} try: return await s["fn"](**args) except TypeError as e: return {"error": f"bad arguments for {name}: {e}"} except Exception as e: return {"error": f"{type(e).__name__}: {e}"}

# ---------------------------------------------------------------- llm loop SYSTEM = """You are a personal AI agent in Telegram. You act, you don't advise: use tools to get real data, then deliver a finished Tools: web_search, read_page, write_file, read_file, list_files, set_reminder, generate_image, generate_voice. Rules: never state a number you did not fetch with a tool; cite source and date follow the active skill exactly; keep replies under 200 words unless depth is re """

async def chat(chat_id: int, text: str, extra: str = "") -> str: msgs = [{"role": "system", "content": SYSTEM + (("\n\n" + extra) if extra e msgs += history(chat_id) msgs.append({"role": "user", "content": text}) add_msg(chat_id, "user", text) for _ in range(MAX_ROUNDS): r = await client.chat.completions.create( model=LLM_MODEL, messages=msgs, tools=openai_tools(), tool_choice="auto", temperature=0.4) m = r.choices[0].message if not m.tool_calls: out = m.content or "" add_msg(chat_id, "assistant", out) return out tc = [t.model_dump() for t in m.tool_calls] msgs.append({"role": "assistant", "content": m.content or "", "tool_cal add_msg(chat_id, "assistant", m.content or "", tool_calls=tc) for t in m.tool_calls: args = json.loads(t.function.arguments or "{}")

<!-- Page 38 -->

res = await run_tool(t.function.name, args) payload = json.dumps(res, ensure_ascii=False) msgs.append({"role": "tool", "tool_call_id": t.id, "content": payloa add_msg(chat_id, "tool", payload, tool_call_id=t.id) return "Tool-round limit reached. Narrow the request and I'll finish it."

# ---------------------------------------------------------------- handlers @dp.message(Command("start")) async def h_start(m: Message): await m.answer("Agent is live.\n" + catalogue() + "\n\nSend any task in plain words — I use tools and return f

@dp.message(Command("skills")) async def h_skills(m: Message): await m.answer(catalogue())

@dp.message(Command("remember")) async def h_remember(m: Message): arg = m.text.split(" ", 1)[1] if " " in m.text else "" if "=" in arg: k, v = arg.split("=", 1) add_fact(m.chat.id, k.strip(), v.strip()) await m.answer(f"Remembered: {k.strip()}") else: await m.answer("Format: /remember key = value")

@dp.message(Command("forget")) async def h_forget(m: Message): clear_facts(m.chat.id) await m.answer("Cleared stored facts.")

@dp.message(Command("run")) async def h_run(m: Message): arg = (m.text.split(" ", 1)[1] if " " in m.text else "").strip() slug = arg.split()[0] if arg else "" if slug not in all_skills(): await m.answer("Unknown skill. Use /skills") return rest = arg[len(slug):].strip() or "Run this skill now on the current contex out = await chat(m.chat.id, rest, skill_prompt(slug)) await m.answer(out[:4000])

@dp.message(F.text) async def h_text(m: Message): if ALLOWED and m.from_user.id not in ALLOWED: return fs = facts(m.chat.id) extra = ("Known facts about the user:\n" + "\n".join("- " + f for f in fs))

<!-- Page 39 -->

out = await chat(m.chat.id, m.text, extra) await m.answer(out[:4000])

# ---------------------------------------------------------------- scheduler async def run_skill(slug: str): for chat_id in (ALLOWED or {0}): try: out = await chat(chat_id, "Generate today's briefing now.", skill_prompt(slug)) await bot.send_message(chat_id, out) except Exception as e: print("scheduler error:", e)

def register_crons(): for slug, s in all_skills().items(): if not s.get("cron"): continue p = s["cron"].split() if len(p) != 5: continue sched.add_job(run_skill, CronTrigger(minute=p[0], hour=p[1], day=p[2], month=p[3], day_of_week=p[4]), args=[slug], id=f"skill:{slug}", replace_existing=True)

async def main(): await bot.set_my_commands([ BotCommand(command="start", description="Start"), BotCommand(command="skills", description="List skills"), BotCommand(command="run", description="Run a skill"), BotCommand(command="remember", description="Store a fact"), BotCommand(command="forget", description="Clear facts"),]) register_crons() sched.start() await dp.start_polling(bot)

if __name__ == "__main__": asyncio.run(main())

7. pasted_content_6.txt
### Plain Text

#!/usr/bin/env python3 """Bundle the whole agent project into one PDF. Free, local. pip install report import re, datetime, pathlib from reportlab.lib.pagesizes import A4 from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

<!-- Page 40 -->

from reportlab.lib.units import mm from reportlab.lib import colors from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Preformat PageBreak, Table, TableStyle)

ROOT = pathlib.Path(__file__).parent OUT = ROOT / "Ops-Agent-Spec.pdf" ORDER = ["README.md", "requirements.txt", ".env.example", "agent.py", "make_pdf "skills_md/ops_copilot.md", "skills_md/research_desk.md", "skills_md/morning_briefing.md"]

ss = getSampleStyleSheet() H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=19, spaceAfter=8, textColor=colors.HexColor("#1a1a2e")) H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor("#0f3460")) BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontSize=9.5, leading=13) CODE = ParagraphStyle("CODE", parent=ss["Code"], fontName="Courier", fontSize=7 leading=9.4, backColor=colors.HexColor("#f4f4f8"), borderPadding=6)

def md(t): t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t) t = re.sub(r"`(.+?)`", r"<font face='Courier'>\1</font>", t) return t

def flow(text): out, buf, code = [], [], False for line in text.splitlines(): if line.strip().startswith("```"): if buf: out.append(Preformatted("\n".join(buf), CODE)) buf = []; code = not code; continue if code: buf.append(line); continue s = line.strip() if s.startswith("# "): out.append(Paragraph(md(s[2:]), H1)) elif s.startswith("##"): out.append(Paragraph(md(s.lstrip("#")), H2)) elif s.startswith("|"): out.append(Paragraph(md(s), BODY)) elif s.startswith("- "): out.append(Paragraph("• " + md(s[2:]), BODY)) elif not s: out.append(Spacer(1, 3)) else: out.append(Paragraph(md(s), BODY)) if buf: out.append(Preformatted("\n".join(buf), CODE)) return out

def hf(canvas, doc): canvas.saveState(); canvas.setFont("Helvetica", 7.5) canvas.setFillColor(colors.HexColor("#888888"))

<!-- Page 41 -->

canvas.drawString(18 * mm, 12 * mm, "Ops Agent — Full Technical Specificatio canvas.drawRightString(192 * mm, 12 * mm, f"p. {doc.page}") canvas.restoreState()

def build(): doc = SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=16 * mm, rightMargi title="Ops Agent — Specification") st = [Paragraph("Ops Agent", H1), Paragraph(md("Self-hosted Telegram AI agent: tool calling, persistent "markdown skills, web research, scheduled briefings, med "generation. Free tiers only — USD 0.00."), BODY), Spacer(1, 8)] meta = Table([["Generated", datetime.date.today().isoformat()], ["Runtime", "Python 3.12 · aiogram 3 · OpenAI-compatible LLM" ["LLM", "MiniMax-M3.1-Flash (swap: Gemini 2.5 Flash)"], ["Search", "Tavily (1,000 free credits/mo)"], ["Cost", "USD 0.00"]], colWidths=[32 * mm, 143 * mm]) meta.setStyle(TableStyle([("GRID", (0,0), (-1,-1), .4, colors.HexColor("#ccc ("FONTSIZE", (0,0), (-1,-1), 9), ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#f ("VALIGN", (0,0), (-1,-1), "MIDDLE")])) st += [meta, PageBreak(), Paragraph("Contents", H2)] for i, f in enumerate(ORDER, 1): st.append(Paragraph(md(f"{i}. `{f}`"), BODY)) st.append(PageBreak()) for i, rel in enumerate(ORDER, 1): st.append(Paragraph(md(f"{i}. {rel}"), H2)) p = ROOT / rel st += flow(p.read_text(encoding="utf-8", errors="replace")) if p.exists else [Paragraph(md("*not present in folder*"), BODY)] if i < len(ORDER): st.append(PageBreak()) doc.build(st, onFirstPage=hf, onLaterPages=hf) print(f"OK -> {OUT}")

if __name__ == "__main__": build()

8. pasted_content_7.txt
### Plain Text

#!/usr/bin/env python3 """ One-shot builder: writes the complete Ops Agent project, then renders Ops-Agent-Spec.pdf (all files, formatted) into the same folder.

<!-- Page 42 -->

Usage: python setup.py Needs: pip install reportlab """ import os, pathlib, subprocess, sys, textwrap

ROOT = pathlib.Path(__file__).parent ROOT.mkdir(parents=True, exist_ok=True)

### FILES = {}

FILES["requirements.txt"] = """\ aiogram==3.15.0 openai==1.60.0 trafilatura==2.0.0 apscheduler==3.10.4 python-dotenv==1.0.1 httpx==0.28.1 pypdf==5.1.0 reportlab==4.2.5 """

FILES[".env.example"] = """\ TELEGRAM_BOT_TOKEN=123456:ABC-your-BotFather-token TELEGRAM_ALLOWED_USER_IDS=11111111 LLM_BASE_URL=https://api.minimax.io/v1 LLM_API_KEY=sk-cp-xxxxxxxx LLM_MODEL=MiniMax-M3.1-Flash TAVILY_API_KEY=tvly-xxxxxxxx DATA_DIR=./data TIMEZONE=Africa/Nairobi """

FILES["README.md"] = """\ # Ops Agent

Self-hosted Telegram AI agent: tool calling, persistent memory, markdown skills web research, scheduled briefings, media generation. Free tiers only.

## Run

1. python -m venv .venv && source .venv/bin/activate
2. pip install -r requirements.txt
3. cp .env.example .env # fill in tokens
4. python agent.py ## Build the PDF python build_pdf.py -> Ops-Agent-Spec.pdf
### ## Tokens (all free tiers)

<!-- Page 43 -->

BotFather -> TELEGRAM_BOT_TOKEN @userinfobot -> TELEGRAM_ALLOWED_USER_IDS platform.minimax.io -> LLM_API_KEY tavily.com -> TAVILY_API_KEY

## Swap the LLM Any OpenAI-compatible endpoint: set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL. Gemini 2.5 Flash: https://generativelanguage.googleapis.com/v1beta/openai """

FILES["skills_md/ops_copilot.md"] = """\ --- name: Ops Copilot description: Runs business-side work — content, outreach, docs, plans, tracking trigger: when the user needs content, outreach, docs, a plan, or a tracking sys ---

Deliver the finished artifact, never a description of what you would do.

1. Restate the goal in one line. If input is missing but not blocking, assume an
2. Produce a usable output: outreach -> actual message text; content -> draft wi CTA and posting time; plans -> table with owner, deadline, next action; docs
3. Add a "Next 3 actions" list to anything longer than a screen.
4. When metrics or market facts are involved, call web_search first and cite sou Formats:
- Outreach: subject line + 3 body variants under 90 words each, low-friction as
- Content calendar: 7-day table — platform, hook, format, CTA.
- Meeting prep: context bullets, 5 questions, 3 decisions to aim for.
- SOP: numbered steps, each with trigger, owner, done-condition. Tone: direct, concrete, zero fluff. Ship the short version first, offer the expa """ FILES["skills_md/research_desk.md"] = """\ --- name: Research Desk description: Deep research on any topic — multi-source digging, cross-checked, w trigger: when the user asks to research, compare, dig into, or find out about a --- Produce a structured brief, not a chat answer.
1. Define the question in one line: the angle and the decision it supports.
2. Run at least three distinct searches (facts, numbers, criticism, recent deve
3. Read the strongest pages with read_page.
4. Cross-check every important number against a second source; flag single-sourc

<!-- Page 44 -->

Output:

- One-sentence answer up top.
- Key findings: 4-8 bullets, each with the source in parentheses.
- Numbers table: metric, value, source, date.
- Open questions / unknowns.
- Recommended next move, one line. Never invent a figure, date or quote. Write "unverified" next to anything you co State the research cutoff date at the top. """ FILES["skills_md/morning_briefing.md"] = """\ --- name: Morning Briefing description: Daily briefing — tracked news, market moves, three actions for the trigger: every morning at 07:00 local time, or on request cron: 0 7 * * * ---
### Under 400 words.

1. Greeting with the date and a one-line framing.
2. News: 3-5 items from the last 24h on AI agents, content/marketing tools, cryp One line each with the source name. If nothing fresh, write "nothing notable
3. Markets: level and 24h change for crypto and tracked indices, one clause on w Use live tools, never memory. Label every figure with its date.
4. 3 actions today: each with the first step written as an immediate instruction
5. One closing line of motivation. """ FILES["agent.py"] = '''\ #!/usr/bin/env python3 """Ops Agent — self-hosted Telegram AI agent (tools, memory, skills, schedule). import asyncio, json, os, re, sqlite3, time, uuid, pathlib, datetime from urllib.parse import quote from aiogram import Bot, Dispatcher, F from aiogram.types import Message, BotCommand from aiogram.filters import Command from openai import AsyncOpenAI from apscheduler.schedulers.asyncio import AsyncIOScheduler from apscheduler.triggers.cron import CronTrigger from dotenv import load_dotenv load_dotenv() ROOT = pathlib.Path(__file__).parent DATA = pathlib.Path(os.getenv("DATA_DIR", ROOT / "data")); DATA.mkdir(parents=T

<!-- Page 45 -->

SKILLS = ROOT / "skills_md" DB = DATA / "agent.db"

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"] ALLOWED = {int(x) for x in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split("," LLM_BASE = os.getenv("LLM_BASE_URL", "https://api.minimax.io/v1") LLM_KEY = os.environ["LLM_API_KEY"] LLM_MODEL = os.getenv("LLM_MODEL", "MiniMax-M3.1-Flash") TAVILY = os.getenv("TAVILY_API_KEY", "") TZ = os.getenv("TIMEZONE", "Africa/Nairobi") MAX_ROUNDS = 6

client = AsyncOpenAI(base_url=LLM_BASE, api_key=LLM_KEY) bot = Bot(token=TOKEN) dp = Dispatcher() sched = AsyncIOScheduler(timezone=TZ)

# ---------------- memory ---------------- def db(): c = sqlite3.connect(DB); c.row_factory = sqlite3.Row

c.executescript(""" CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, role TEXT, content TEXT, tool_calls TEXT, tool_call_id TEXT, created_at REAL); CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, key TEXT, value TEXT, created_at REAL); CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, text TEXT, fire_at REAL, cron TEXT, done INTEGER DEFAULT """); c.commit(); return c
def add_msg(chat_id, role, content, tool_calls=None, tool_call_id=None): c = db(); c.execute("INSERT INTO messages(chat_id,role,content,tool_calls,to " VALUES(?,?,?,?,?,?)", (chat_id, role, content, json.dumps(tool_calls) if tool_calls else None, tool_call_id, time.time()

c.commit(); c.close()
def history(chat_id, limit=40): c = db(); rows = c.execute("SELECT role,content,tool_calls,tool_call_id FROM "WHERE chat_id=? ORDER BY id DESC LIMIT ?", (chat_id, limit)).fetchall()

c.close(); return [dict(r) for r in reversed(rows)]
def add_fact(chat_id, k, v): c = db(); c.execute("INSERT INTO facts(chat_id,key,value,created_at) VALUES (chat_id, k, v, time.time())); c.commit(); c.close()

def facts(chat_id): c = db(); rows = c.execute("SELECT key,value FROM facts WHERE chat_id=?", (c

c.close(); return [f"{r['key']}: {r['value']}" for r in rows]

<!-- Page 46 -->

def clear_facts(chat_id): c = db(); c.execute("DELETE FROM facts WHERE chat_id=?", (chat_id,)); c.comm

# ---------------- skills ---------------- def _parse(path): raw = path.read_text(encoding="utf-8") m = re.match(r"^---\\s*\\n(.*?)\\n---\\s*\\n", raw, re.S) meta, body = {}, raw if m: head, body = m.group(1), raw[m.end():] for line in head.splitlines(): if ":" in line: k, v = line.split(":", 1); meta[k.strip()] = v.strip() return meta, body.strip()

def all_skills(): out = {} for p in sorted(SKILLS.glob("*.md")): meta, body = _parse(p) out[p.stem] = {"name": meta.get("name", p.stem), "description": meta.get("description", ""), "trigger": meta.get("trigger", ""), "cron": meta.get("cron", ""), "body": body} return out

def skill_prompt(slug): s = all_skills().get(slug) if not s: return "" return f"ACTIVE SKILL: {s['name']}\\nTrigger: {s['trigger']}\\n\\n{s['body'

def catalogue(): return "\\n".join(f"- /{k} — {v['description']}" for k, v in all_skills().i

# ---------------- tools ---------------- TOOLS = {} def tool(name, desc, schema): def deco(fn): TOOLS[name] = {"fn": fn, "desc": desc, "schema": schema}; return fn return deco

@tool("web_search", "Search the web for current facts. Returns titles, URLs, sni {"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer", "default": 6}}, "required": ["query"]} async def web_search(query: str, max_results: int = 6): if not TAVILY: return {"error": "TAVILY_API_KEY missing"} import httpx async with httpx.AsyncClient(timeout=30) as c:

<!-- Page 47 -->

r = await c.post("https://api.tavily.com/search", json={"api_key": TAVI "query": query, "max_results": max_results, "search_depth": "advanced "include_answer": True}) d = r.json() return {"answer": d.get("answer"), "results": [{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:500]} for x in d.g

@tool("read_page", "Fetch a URL and extract readable text. Use after web_search {"type": "object", "properties": {"url": {"type": "string"}, "max_chars": {"type": "integer", "default": 12000}}, "required": ["url"]} async def read_page(url: str, max_chars: int = 12000): import httpx, trafilatura async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 ops-agent"}) as c: r = await c.get(url); r.raise_for_status(); html = r.text text = trafilatura.extract(html, include_comments=False, include_tables=True return {"url": url, "chars": len(text), "text": text[:max_chars]}

@tool("write_file", "Save a text/markdown file to the workspace. Returns path." {"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}}, "required": ["filename", "content"]}) async def write_file(filename: str, content: str): safe = pathlib.Path(filename).name p = DATA / "files" / safe; p.parent.mkdir(parents=True, exist_ok=True)

p.write_text(content, encoding="utf-8") return {"path": str(p), "bytes": len(content.encode())}
@tool("read_file", "Read a text/markdown/PDF file from the workspace.", {"type": "object", "properties": {"path": {"type": "string"}}, "required" async def read_file(path: str): p = pathlib.Path(path) if not p.exists(): p = DATA / "files" / pathlib.Path(path).name if not p.exists(): return {"error": f"file not found: {path}"} if p.suffix.lower() == ".pdf": from pypdf import PdfReader pages = [pg.extract_text() or "" for pg in PdfReader(str(p)).pages] return {"pages": len(pages), "text": "\\n\\n".join( f"[p.{i+1}]\\n{t}" for i, t in enumerate(pages))[:20000]} return {"text": p.read_text(encoding="utf-8", errors="replace")[:20000]}

@tool("list_files", "List files saved in the workspace.", {"type": "object", "properties": {}}) async def list_files(): d = DATA / "files" if not d.exists(): return {"files": []} return {"files": [{"name": f.name, "bytes": f.stat().st_size} for f in sorte

<!-- Page 48 -->

@tool("set_reminder", "Schedule a one-time or recurring reminder.", {"type": "object", "properties": {"text": {"type": "string"}, "fire_at": {"type": "string", "description": "ISO local datetime, e.g. 20 "cron": {"type": "string", "description": "optional 5-field cron for recu "required": ["text", "fire_at"]}) async def set_reminder(text: str, fire_at: str, cron: str = None): ts = datetime.datetime.fromisoformat(fire_at).timestamp() c = db(); c.execute("INSERT INTO reminders(chat_id,text,fire_at,cron,done) V (0, text, ts, cron)); c.commit(); c.close() return {"scheduled": text, "fire_at": fire_at, "recurring": bool(cron)}

@tool("generate_image", "Generate an image from a prompt; saves it in the worksp {"type": "object", "properties": {"prompt": {"type": "string"}, "size": {"type": "string", "default": "1024x1024"}}, "required": ["promp async def generate_image(prompt: str, size: str = "1024x1024"): import httpx out = DATA / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.jpg" w, h = (size.split("x") + ["1024", "1024"])[:2] url = ("https://image.pollinations.ai/prompt/" + quote(prompt, safe="") + f"?width={w}&height={h}&nologo=true") async with httpx.AsyncClient(timeout=120, follow_redirects=True) as c: r = await c.get(url); r.raise_for_status(); f.write_bytes(r.content) return {"path": str(f), "prompt": prompt}

@tool("generate_voice", "Turn text into a spoken MP3 file; returns path.", {"type": "object", "properties": {"text": {"type": "string"}}, "required" async def generate_voice(text: str): import httpx out = DATA / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.mp3" url = LLM_BASE.rstrip("/") + "/audio/speech" async with httpx.AsyncClient(timeout=120) as c: r = await c.post(url, headers={"Authorization": f"Bearer {LLM_KEY}"}, json={"model": "speech-02-hd", "text": text, "stream": False, "voice_setting": {"voice_id": "English_Trusty_Ana", "speed": 1.0, "vol": 1.0, "pitch": 0}})

r.raise_for_status(); f.write_bytes(r.content)
return {"path": str(f), "chars": len(text)}

def openai_tools(): return [{"type": "function", "function": {"name": n, "description": s["desc "parameters": s["schema"]}} for n, s in TOOLS.items()]

async def run_tool(name, args): s = TOOLS.get(name) if not s: return {"error": f"unknown tool {name}"} try:

<!-- Page 49 -->

return await s["fn"](**args) except TypeError as e: return {"error": f"bad arguments for {name}: {e}"} except Exception as e: return {"error": f"{type(e).__name__}: {e}"}

# ---------------- llm loop ---------------- SYSTEM = """You are a personal AI agent in Telegram. You act, you don't advise: use tools to get real data, then deliver a finished Tools: web_search, read_page, write_file, read_file, list_files, set_reminder, generate_image, generate_voice. Rules: never state a number you did not fetch with a tool; cite source and date follow the active skill exactly; keep replies under 200 words unless depth is re """

async def chat(chat_id: int, text: str, extra: str = "") -> str: msgs = [{"role": "system", "content": SYSTEM + (("\\n\\n" + extra) if extra msgs += history(chat_id) msgs.append({"role": "user", "content": text}) add_msg(chat_id, "user", text) for _ in range(MAX_ROUNDS): r = await client.chat.completions.create(model=LLM_MODEL, messages=msgs tools=openai_tools(), tool_choice="auto", temperature=0.4) m = r.choices[0].message if not m.tool_calls: out = m.content or ""; add_msg(chat_id, "assistant", out); return ou tc = [t.model_dump() for t in m.tool_calls] msgs.append({"role": "assistant", "content": m.content or "", "tool_cal add_msg(chat_id, "assistant", m.content or "", tool_calls=tc) for t in m.tool_calls: args = json.loads(t.function.arguments or "{}") res = await run_tool(t.function.name, args) payload = json.dumps(res, ensure_ascii=False) msgs.append({"role": "tool", "tool_call_id": t.id, "content": payloa add_msg(chat_id, "tool", payload, tool_call_id=t.id) return "Tool-round limit reached. Narrow the request and I'll finish it."

# ---------------- handlers ---------------- @dp.message(Command("start")) async def h_start(m: Message): await m.answer("Agent is live.\\n" + catalogue() + "\\n\\nSend any task in plain words — I use tools and return finished wor

@dp.message(Command("skills")) async def h_skills(m: Message): await m.answer(catalogue())

@dp.message(Command("remember"))

<!-- Page 50 -->

async def h_remember(m: Message): arg = m.text.split(" ", 1)[1] if " " in m.text else "" if "=" in arg: k, v = arg.split("=", 1); add_fact(m.chat.id, k.strip(), v.strip()) await m.answer(f"Remembered: {k.strip()}") else: await m.answer("Format: /remember key = value")

@dp.message(Command("forget")) async def h_forget(m: Message): clear_facts(m.chat.id); await m.answer("Cleared stored facts.")

@dp.message(Command("run")) async def h_run(m: Message): arg = (m.text.split(" ", 1)[1] if " " in m.text else "").strip() slug = arg.split()[0] if arg else "" if slug not in all_skills(): await m.answer("Unknown skill. Use /skills"); return rest = arg[len(slug):].strip() or "Run this skill now on the current contex out = await chat(m.chat.id, rest, skill_prompt(slug)) await m.answer(out[:4000])

@dp.message(F.text) async def h_text(m: Message): if ALLOWED and m.from_user.id not in ALLOWED: return fs = facts(m.chat.id) extra = ("Known facts about the user:\\n" + "\\n".join("- " + f for f in fs out = await chat(m.chat.id, m.text, extra) await m.answer(out[:4000])

# ---------------- scheduler ---------------- async def run_skill(slug: str): for chat_id in (ALLOWED or {0}): try: out = await chat(chat_id, "Generate today's briefing now.", skill_p await bot.send_message(chat_id, out) except Exception as e: print("scheduler error:", e)

def register_crons(): for slug, s in all_skills().items(): if not s.get("cron"): continue p = s["cron"].split() if len(p) != 5: continue sched.add_job(run_skill, CronTrigger(minute=p[0], hour=p[1], day=p[2], month=p[3], day_of_week=p[4]), args=[slug], id=f"skill:{slug}", replace_existing=True)

<!-- Page 51 -->

async def main(): await bot.set_my_commands([ BotCommand(command="start", description="Start"), BotCommand(command="skills", description="List skills"), BotCommand(command="run", description="Run a skill"), BotCommand(command="remember", description="Store a fact"), BotCommand(command="forget", description="Clear facts"),]) register_crons(); sched.start() await dp.start_polling(bot)

if __name__ == "__main__": asyncio.run(main()) '''

FILES["build_pdf.py"] = '''\ #!/usr/bin/env python3 """Render the whole project into one PDF: Ops-Agent-Spec.pdf""" import re, datetime, pathlib from reportlab.lib.pagesizes import A4 from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle from reportlab.lib.units import mm from reportlab.lib import colors from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Preformat PageBreak, Table, TableStyle)

ROOT = pathlib.Path(__file__).parent OUT = ROOT / "Ops-Agent-Spec.pdf" ORDER = ["README.md", "requirements.txt", ".env.example", "agent.py", "build_pdf "skills_md/ops_copilot.md", "skills_md/research_desk.md", "skills_md/morning_briefing.md"]

ss = getSampleStyleSheet() H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=19, spaceAfter=8, textColor=colors.HexColor("#1a1a2e")) H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor("#0f3460")) BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontSize=9.5, leading=13) CODE = ParagraphStyle("CODE", parent=ss["Code"], fontName="Courier", fontSize=7 leading=9.4, backColor=colors.HexColor("#f4f4f8"), borderP

def md(t): t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") t = re.sub(r"\\*\\*(.+?)\\*\\*", r"<b>\\1</b>", t) t = re.sub(r"`(.+?)`", r"<font face='Courier'>\\1</font>", t) return t

def flow(text):

<!-- Page 52 -->

out, buf, code = [], [], False for line in text.splitlines(): if line.strip().startswith("```"): if buf: out.append(Preformatted("\\n".join(buf), CODE)) buf = []; code = not code; continue if code: buf.append(line); continue s = line.strip() if s.startswith("# "): out.append(Paragraph(md(s[2:]), H1)) elif s.startswith("##"): out.append(Paragraph(md(s.lstrip("#")), H2)) elif s.startswith("|"): out.append(Paragraph(md(s), BODY)) elif s.startswith("- "): out.append(Paragraph("• " + md(s[2:]), BODY)) elif not s: out.append(Spacer(1, 3)) else: out.append(Paragraph(md(s), BODY)) if buf: out.append(Preformatted("\\n".join(buf), CODE)) return out

def hf(canvas, doc): canvas.saveState(); canvas.setFont("Helvetica", 7.5) canvas.setFillColor(colors.HexColor("#888888")) canvas.drawString(18 * mm, 12 * mm, "Ops Agent — Full Technical Specificatio canvas.drawRightString(192 * mm, 12 * mm, f"p. {doc.page}") canvas.restoreState()

def build(): doc = SimpleDocTemplate(str(OUT), pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm, leftMargin=16 * mm, rightMargin=16 * mm, title="Ops Agent — Specification") st = [Paragraph("Ops Agent", H1), Paragraph(md("Self-hosted Telegram AI agent: tool calling, persistent "markdown skills, web research, scheduled briefings, media generatio "Free tiers only — USD 0.00."), BODY), Spacer(1, 8)] meta = Table([["Generated", datetime.date.today().isoformat()], ["Runtime", "Python 3.12 · aiogram 3 · OpenAI-compatible LLM" ["LLM", "MiniMax-M3.1-Flash (swap: Gemini 2.5 Flash)"], ["Search", "Tavily (free credits/mo)"], ["Cost", "USD 0.00"]], colWidths=[32 * mm, 143 * mm]) meta.setStyle(TableStyle([("GRID", (0,0), (-1,-1), .4, colors.HexColor("#ccc ("FONTSIZE", (0,0), (-1,-1), 9), ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#f4f4f8")), ("VALIGN", (0,0), (-1,-1), "MIDDLE")])) st += [meta, PageBreak(), Paragraph("Contents", H2)] for i, f in enumerate(ORDER, 1): st.append(Paragraph(md(f"{i}. `{f}`"), BODY)) st.append(PageBreak()) for i, rel in enumerate(ORDER, 1): st.append(Paragraph(md(f"{i}. {rel}"), H2)) p = ROOT / rel

<!-- Page 53 -->

st += flow(p.read_text(encoding="utf-8", errors="replace")) if p.exists else [Paragraph(md("*not present in folder*"), BODY)] if i < len(ORDER): st.append(PageBreak()) doc.build(st, onFirstPage=hf, onLaterPages=hf) print(f"OK -> {OUT}")

if __name__ == "__main__": build() '''

def write_all(): for rel, content in FILES.items(): p = ROOT / rel

p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(content, encoding="utf-8") print("wrote", rel)
def main(): write_all() try: subprocess.run([sys.executable, str(ROOT / "build_pdf.py")], check=True except Exception as e: print("\nPDF step failed:", e) print("Install the dependency and run it again: pip install reportlab &

if __name__ == "__main__": main()

9. pasted_content_8.txt
### Plain Text

pip install reportlab python make_pdf.py # -> Ops-Agent-Spec.pdf in the project folderpandoc *.md -o spec.pdf --highligh

Self-hosted Telegram AI agent. Tool calling, persistent memory, markdown skills web research, scheduled briefings, media generation. Free tiers only.

## Quick start

1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. `cp .env.example .env` — fill tokens
4. `python -m bot`
### ## Tokens needed (all free tiers)

<!-- Page 54 -->

- BotFather -> TELEGRAM_BOT_TOKEN
- @userinfobot -> TELEGRAM_ALLOWED_USER_IDS
- platform.minimax.io -> LLM_API_KEY
- tavily.com -> TAVILY_API_KEY ## Build the PDF `pip install reportlab && python make_pdf.py` ## Swapping the LLM OpenAI-compatible only. Set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL. Gemini 2.5 Flash: base `https://generativelanguage.googleapis.com/v1beta/openai from pathlib import Path from ..config import DATA_DIR, LLM_API_KEY, LLM_BASE_URL import httpx async def tts_to_file(text: str) -> dict: """MiniMax TTS -> local mp3. Free with an M Plan key.""" out = DATA_DIR / "media"; out.mkdir(parents=True, exist_ok=True) f = out / f"{uuid.uuid4().hex}.mp3" url = LLM_BASE_URL.rstrip("/") + "/audio/speech" async with httpx.AsyncClient(timeout=120) as c:
r = await c.post(url, headers={"Authorization": f"Bearer {LLM_API_KEY}"} json={"model": "speech-02-hd", "text": text, "stream": False, "voice_setting": { "voice_id": "English_Trusty_Ana", "speed": 1.0, "vol": 1.0, "pitch": 0}})

r.raise_for_status()
f.write_bytes(r.content)
return {"path": str(f), "chars": len(text)}aiogram==3.15.0 openai==1.60.0 tavily-python==0.5.0 trafilatura==2.0.0 apscheduler==3.10.4 python-dotenv==1.0.1 httpx==0.28.1 pypdf==5.1.0 reportlab==4.2.5TELEGRAM_BOT_TOKEN=123456:ABC-your-BotFather-token TELEGRAM_ALLOWED_USER_IDS=11111111 LLM_BASE_URL=https://api.minimax.io/v1 LLM_API_KEY=sk-cp-xxxxxxxx LLM_MODEL=MiniMax-M3.1-Flash TAVILY_API_KEY=tvly-xxxxxxxx DATA_DIR=./data TIMEZONE=Africa/Nairobi# Ops Agent Self-hosted Telegram AI agent: tool calling, memory, markdown skills, web resea scheduled briefings, media generation. Free tiers only.

### ## Run

<!-- Page 55 -->

1. python -m venv .venv && source .venv/bin/activate
2. pip install -r requirements.txt
3. cp .env.example .env # fill tokens
4. python agent.py ## Build the PDF pip install reportlab && python make_pdf.py -> Ops-Agent-Spec.pdf ## Tokens (free) BotFather -> TELEGRAM_BOT_TOKEN @userinfobot -> TELEGRAM_ALLOWED_USER_IDS platform.minimax.io -> LLM_API_KEY tavily.com -> TAVILY_API_KEY ## Swap the LLM Any OpenAI-compatible endpoint: set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL. Gemini 2.5 Flash: https://generativelanguage.googleapis.com/v1beta/openaimkdir o # save the files above pip install -r requirements.txt python make_pdf.py # -> Ops-Agent-Spec.pdf python agent.pmkdir ops-agent && cd ops-agent # paste setup.py here pip install reportlab python setup.pyy # -> your agent livesetup.py agent.py ← the running agent build_pdf.py requirements.txt .env.example README.md skills_md/ops_copilot.md skills_md/research_desk.md skills_md/morning_briefing.md Ops-Agent-Spec.pdf ← every file above, formatted, with a contents page
