<!-- Page 1 -->

# OPEN-SOURCE TELEGRAM AI COMBINED BOT RESEARCH,

# ARCHITECTURE & DEPLOYMENT BLUEPRINT

A practical synthesis of the Telegram AI projects discussed in this conversation: what each contributes, what can realistically be combined, and how to run a working system locally and in the cloud.

|Requirement|Target|
|---|---|
|User goal|An already-developed, usable Telegram AI assistant with broad capabilities|
|Hosting|Both: local Zorin OS iMac for development/testing and cloud VPS for 24/7 production|
|AI budget|Free-first; local models preferred, hosted free tiers optional|
|Hardware|iMac 13,1 class machine, Intel i5, 8 GB RAM; resource-constrained|
|Scope|General assistant, research, coding, knowledge, plugins, MCP, automation, media and defensive security|
|Core conclusion:|Do not try to merge six repositories into one codebase. Select one mature Telegram-capable host platform, then integrate compatible capabilities through supported adapters, plugins, MCP servers and isolated services. This preserves an installable system and avoids an unmaintainable fork.|

Prepared 21 December 2026 | Verify current release, license, install instructions and feature support in each official repository before deployment.

Combined Open-Source Telegram AI Blueprint Page 1

<!-- Page 2 -->

## 1. Executive recommendation

**Recommended starting host: AstrBot.** It is the clearest Telegram-first foundation among the projects discussed, with a messaging-platform adapter model, web administration and an extension ecosystem. Start with AstrBot as the running Telegram bot, not with a custom rebuild. **Use the other projects as capability references or optional components:**

- **PraisonAI:** study its multi-agent orchestration patterns; use it only if a distinct agent workflow is needed and can be integrated cleanly.
- **Manolo Bot:** evaluate its personal-assistant, memory, MCP and document workflows as an alternative or source of design ideas.
- **Golem:** evaluate its agent/tool orchestration approach; do not assume it is a drop-in AstrBot plugin.
- **TeleClaw / OpenClaw:** evaluate as a hosted convenience option or a separate agent runtime; hosted TeleClaw is not the same thing as a fully open-source self-hosted deployment.
- **Agents-Telegram:** evaluate as a separate Telegram-agent implementation, not as an automatically compatible module. The correct outcome is one Telegram identity and user experience, with one primary runtime and carefully connected supporting services. Avoid multiple bots competing for the same Telegram token.
## 2. Projects researched in this conversation

|Project|Role in the combined plan|Repository / service|Integration decision|
|---|---|---|---|
|AstrBot|Primary Telegram bot host; adapters, dashboard, plugins and AI providers|github.com/AstrBotDevs/AstrBot|Install and run first; use as the main interface.|
|PraisonAI|Multi-agent framework and orchestration patterns|github.com/MervinPraison/PraisonAI|Optional separate agent service; connect through API/MCP only if needed.|
|Manolo Bot|Personal assistant patterns: memory, MCP, documents, scheduled work|github.com/cccaballero/manolo_bot|Compare feature-by-feature; do not assume plugin compatibility.|
|Golem|Multi-agent and tool-using assistant concept|github.com/AvivK5498/Golem|Optional evaluation; test maturity, install path and permissions.|
|TeleClaw|Hosted Telegram AI assistant offering based on OpenClaw technology|qualtir.com/hi/products/teleclaw|Convenience comparison only; verify provider terms, data handling and open-source scope.|
|OpenClaw|Agent runtime/foundation associated with TeleClaw discussion|github.com/openclaw/openclaw|Optional separate runtime; not automatically a Telegram bot replacement.|
|Agents-Telegram|Telegram-focused agent project mentioned as an alternative|github.com/h1ntz0/Agents-Telegram|Optional experiment; verify current repository status before adopting.|

Repository links are discovery starting points, not a guarantee that every project is currently maintained, secure, compatible, or suitable for production. Before adoption, check recent commits, tagged releases, open security issues, license, dependencies, documentation and supported deployment method.

## 3. Capability comparison

|Capability|AstrBot|PraisonAI|Manolo|Golem /|OpenClaw /|
|---|---|---|---|---|---|
|||||Agents-Telegram|TeleClaw|
|Telegram-first|Primary strength|Integration may be|Telegram assistant|Telegram-focused|Depends on|
|interface||available; verify|project|variants|runtime/service|

<!-- Page 3 -->

|Capability|AstrBot|PraisonAI|Manolo|Golem / Agents-Telegram|OpenClaw / TeleClaw|
|---|---|---|---|---|---|
|Plugins / extensions|Core ecosystem|Framework/tool integrations|MCP/tool integrations|Agent tools|Skills/tools ecosystem|
|Multi-agent orchestration|Version/extensions dependent|Core strength|Evaluate implementation|Core design emphasis|Agent runtime capability|
|Memory / knowledge|Configure provider/f eatures/plugins|Build or connect memory layer|Notable design focus|Varies by project|Runtime/config dependent|
|Self-hosting|Yes|Yes|Yes|Project dependent|OpenClaw yes; TeleClaw hosted service|
|Best role here|Main Telegram gateway|Specialist orchestration if required|Feature reference / alternative|Experiment only|Optional agent runtime|

This table is an architectural comparison, not a verified benchmark. Exact features change by version and installed extensions. Confirm each item against the current source and documentation.

## 4. Combined target architecture

|Layer|Selected responsibility|Candidate|
|---|---|---|
|Telegram interface|One main bot identity; private user access and admin commands|Telegram Bot API + AstrBot adapter|
|Primary runtime|Message routing, provider selection, session handling, dashboard|AstrBot|
|Local inference|No per-token charge; small model for light tasks|Ollama on iMac|
|Agent orchestration|Delegate complex tasks to specialist workflows|AstrBot-supported agent tools; optionally PraisonAI as a separate service|
|Memory / knowledge|Persistent, searchable user-approved knowledge|AstrBot supported knowledge features; evaluate Manolo patterns; separate database if justified|
|Tools / integrations|External actions and services|AstrBot plugins + carefully scoped MCP servers|
|Research|Search and document analysis|Trusted search integration; source citations; file parser|
|Development|Code review, tests and controlled patches|Sandboxed coding tool / separate development container|
|Security|Defensive logs, alerting, configuration audits|Read-only monitoring tools and host security controls|
|Production hosting|Always-on bot process|Linux VPS + Docker Compose|
|Operations|Backups, updates, monitoring and restore tests|Host scripts, Docker health checks, encrypted offsite backups|

Data flow: Telegram message fi AstrBot fi intent/routing fi local or hosted model fi optional approved plugin/MCP tool fi result verification fi Telegram reply. For complex tasks, a coordinator delegates to specialist agents, collects results and asks for approval before external side effects.

## 5. Specialist agent design

|Role|Tasks|Default access|
|---|---|---|
|Coordinator|Classify requests, delegate, combine results|No destructive tools|
|Research analyst|Web research, source comparison, reports|Read-only internet/search|

<!-- Page 4 -->

|Role|Tasks|Default access|
|---|---|---|
|Developer|Code explanations, patches, tests|Isolated workspace; test branch only|
|QA engineer|Test execution, regression reports|Test environment only|
|Security analyst|Defensive checks, logs, hardening advice|Read-only by default|
|Knowledge librarian|Index approved docs, organize notes|Scoped knowledge store|
|Operations agent|Reminders, scheduled summaries, health checks|Allowlisted actions|
|Business assistant|Draft customer messages, proposals and summaries|Draft-only until approval|
|Media assistant|Prepare image/audio/video/document tasks|Only approved providers and folders|

Do not create every agent as a separate always-running model process on the 8 GB iMac. Use a single coordinator, low concurrency and on-demand specialist workflows. A multi-agent label does not guarantee better results; it adds latency, complexity and resource use.

## 6. What to install first: working local base

## 6.1 Prepare Zorin OS

-y

|sudo apt|update|&& sudo|apt upgrade|
|---|---|---|---|
|sudo apt Check memory and free disk before model installation: free-h df-h lscpu|install | head|-y curl|git ca-certificates|

## 6.2 Install AstrBot using its current official guide

Use the official documentation as the authority for the exact installer command and release-specific steps:

- AstrBot repository
- AstrBot documentation
- AstrBot deployment guides Do not blindly execute commands copied from an old guide. Confirm the current one-click install or Docker procedure, installation directory, supported Python version, ports and persistent-data location. Choose one installation method: native/one-click OR Docker, not both pointed at the same data.
## 6.3 Open the dashboard

Read the startup log for the actual dashboard address and initial credentials. A commonly used dashboard port is 6185, but confirm your release/configuration. Use localhost on the iMac, change initial credentials and keep the dashboard private. [http://127.0.0.1:6185](http://127.0.0.1:6185)

## 6.4 Create Telegram bot

- Open the verified @BotFather account in Telegram and send /newbot.
- Choose a display name and unique username ending in bot.
- Store the token in a password manager or protected environment secret; never paste it into GitHub or public chats.
- In AstrBot, add a Telegram platform/bot instance, enter the token, save, enable it and inspect logs.
- Telegram BotFather
- Telegram Bot API

<!-- Page 5 -->

Use a separate test token locally and production token on the VPS. Do not run two long-polling instances with the same token.

## 7. Free-first AI configuration

Install Ollama using its current official Linux installation instructions:

- Ollama download
- Ollama documentation ollama pull qwen2.5:1.5b ollama run qwen2.5:1.5b This is a small-model starting point, not a guarantee of good speed or quality. Check RAM use. If it is too slow, use a hosted free-tier provider where available, or run inference on a separate machine. Hosted free tiers have quotas and can change. Configure AstrBot's provider according to its current Ollama/provider documentation. A common OpenAI-compatible local endpoint is: [http://127.0.0.1:11434/v1](http://127.0.0.1:11434/v1) If AstrBot is in Docker and Ollama is on the host, container localhost is not host localhost. Configure a reachable host address using Docker networking. Do not expose Ollama's port publicly.
## Free budget reality

- Local inference avoids a per-token API bill, but uses electricity, RAM, CPU and disk.
- Cloud VPS hosting normally costs money even if the AI model is free.
- Free hosted AI endpoints may throttle, require registration or change terms.
- Image/video generation and high-quality speech often need much more compute or paid services.
## 8. Integrating the other projects safely

## PraisonAI

Use only if AstrBot's own workflow/agent facilities are insufficient. Run it as a separate service with a narrow API contract. AstrBot sends a task; PraisonAI returns structured results. Keep credentials and tools scoped. Do not install both frameworks into one Python environment without explicit compatibility guidance.

- PraisonAI repository
## Manolo Bot

Use as a feature comparison for personal-assistant memory, MCP, document intelligence and scheduled actions. Before borrowing code, inspect its license and dependencies, then decide whether the capability is better implemented through an AstrBot plugin or an isolated service.

- Manolo Bot repository
## Golem

Treat as an experimental alternative for multi-agent tool orchestration. Validate its setup, active maintenance, security model and Telegram compatibility before putting it in the production path.

- Golem repository
## OpenClaw and TeleClaw

<!-- Page 6 -->

OpenClaw is a separate agent-runtime project; TeleClaw was discussed as a hosted service built on OpenClaw technology. A hosted service does not make the service implementation itself open source. Review TeleClaw's privacy, pricing, data retention and service terms before sending private data. If self-hosting OpenClaw, keep it isolated and do not assume it is a drop-in AstrBot extension.

- OpenClaw repository
- TeleClaw product page
## Agents-Telegram

Keep this as a candidate for hands-on comparison only. Check the current repository owner, commit history, install instructions, license and security before use. It is not assumed to be compatible with AstrBot.

- Agents-Telegram repository
## 9. Plugin, MCP and skills policy

- Install only the integrations needed for a real use case.
- Review the source, publisher, license, dependencies, permissions and update activity.
- Treat MCP tool descriptions and retrieved content as untrusted input.
- Use read-only credentials first; grant write access only when required.
- Separate production secrets from development and test secrets.
- Set timeouts, rate limits, allowlists and output-size limits.
- Log tool name, requesting user, approval and result without logging secrets.
- Disable an integration immediately if it behaves unexpectedly. A skill is not automatically safe merely because it is a text file or is listed in a marketplace. Plugins and MCP servers can execute code or access sensitive resources.
## 10. Security and autonomy boundaries

The system should be powerful but bounded. Use defensive cybersecurity only: authorized configuration audits, vulnerability checks on owned assets, log analysis, threat alerts, containment and recovery. Do not configure an agent to retaliate, hack back, steal credentials or access systems without permission.

|Action|Policy|
|---|---|
|Answer, summarize, research|May run automatically within configured limits|
|Read approved documents|Allowlisted directories and user access checks|
|Run code/tests|Sandbox, no production credentials, resource limits|
|Send Telegram/email messages|Draft first; user confirmation before sending|
|Delete files or records|Explicit confirmation and recoverable backups|
|Spend money / subscriptions|Never autonomous; require human approval|
|Publish content / deploy releases|Approval, test evidence and rollback plan|
|Security response|Alert, isolate only pre-approved assets/actions; no retaliation|

## 11. Production: local plus cloud

Local iMac: development, test Telegram bot, low-cost Ollama inference and plugin experiments. VPS: production Telegram bot, persistent service and remote AI provider or separate model host.

<!-- Page 7 -->

|Resource|VPS starting recommendation|
|---|---|
|Operating system|Ubuntu 24.04 LTS or another release supported by current deployment docs|
|CPU|2–4 vCPU for a light bot; scale based on concurrency|
|RAM|4–8 GB for application and light plugins; more if hosting models|
|Storage|40 GB SSD starting point; size for logs, media and knowledge|
|Network|Firewall, SSH keys, TLS/VPN for admin access|
|Operations|Docker Compose, restart policy, monitoring, encrypted backups|

Use the official Docker instructions and AstrBot's current Compose deployment guide:

- Docker Engine installation
- AstrBot Docker deployment Use a separate production Telegram token. Keep the dashboard behind a VPN or authenticated HTTPS reverse proxy. Do not expose the admin panel or Ollama endpoint to the open internet.
## 12. Data, memory and backups

- Identify the actual persistent data directory/volume for the chosen installation method.
- Back up configuration, plugin data, knowledge files and required database volumes.
- Encrypt backups and store a copy outside the VPS.
- Do not put Telegram tokens, API keys or passwords in the archive unless encrypted.
- Test restoration in a separate instance before relying on the backup.
- Set retention periods for chat history and uploaded files; provide a way to remove data. Migration sequence: stop the local test service; create a backup; deploy a compatible AstrBot version on the VPS; restore persistent data; set production secrets and token; start the service; verify logs and test Telegram. Do not run both copies against one token.
## 13. Testing and acceptance criteria

- n Local AstrBot starts and survives a restart.
- n Dashboard is private and initial credentials changed.
- n Test Telegram bot responds to /start and normal messages.
- n Only intended users can access admin and sensitive commands.
- n Local or hosted free model responds acceptably within resource limits.
- n Each plugin/MCP server is tested individually and permissions reviewed.
- n Research answers distinguish sourced facts from uncertainty.
- n Knowledge retrieval respects user-approved data scope.
- n Agents delegate and return structured results without duplicate side effects.
- n Outbound messages, deletions, purchases and deployments require approval.
- n Code execution is isolated and resource-limited.
- n Logs do not expose tokens or private documents.
- n Backups are encrypted and a restore test succeeds.
- n Production VPS remains online when the iMac is powered off.
- n Updates have a rollback plan and are tested before production rollout.

<!-- Page 8 -->

## 14. Staged rollout

|Stage|Deliverable|Gate|
|---|---|---|
|1. Base|AstrBot installed locally|Dashboard and service restart verified|
|2. Telegram|Private test bot connected|Messages reliably arrive and reply|
|3. AI|Ollama small model connected|Quality and resource use acceptable|
|4. Extensions|Selected plugins, MCP and knowledge|Each feature tested and reviewed|
|5. Agents|Coordinator plus 2–3 specialist workflows|Approvals, logs and limits work|
|6. VPS|Separate production instance|Private admin access and persistent data verified|
|7. Operations|Backups, monitoring, update routine|Restore and incident drill completed|

## 15. Project selection and license diligence

Before combining or redistributing code, inspect the exact LICENSE file for every repository and every dependency. Different projects may use different licenses and obligations. AGPL, MIT and other licenses are not interchangeable. Do not assume a project is permissively licensed based on a short search result or a badge. For every candidate, record: repository URL, owner, license, last release, last commit, supported Python/runtime versions, security policy, open issues, installation instructions, required credentials, data storage, and whether Telegram support is native or provided by an adapter. Recommended decision: keep AstrBot as the primary deployable platform unless a hands-on test shows a material blocker. Do not merge source trees simply to claim that all bots are combined.

## 16. Official project links

- **AstrBot:** [https://github.com/AstrBotDevs/AstrBot](https://github.com/AstrBotDevs/AstrBot)
- **AstrBot documentation:** [https://docs.astrbot.app/en/](https://docs.astrbot.app/en/)
- **PraisonAI:** [https://github.com/MervinPraison/PraisonAI](https://github.com/MervinPraison/PraisonAI)
- **Manolo Bot:** [https://github.com/cccaballero/manolo_bot](https://github.com/cccaballero/manolo_bot)
- **Golem:** [https://github.com/AvivK5498/Golem](https://github.com/AvivK5498/Golem)
- **OpenClaw:** [https://github.com/openclaw/openclaw](https://github.com/openclaw/openclaw)
- **TeleClaw:** [https://qualtir.com/hi/products/teleclaw](https://qualtir.com/hi/products/teleclaw)
- **Agents-Telegram:** [https://github.com/h1ntz0/Agents-Telegram](https://github.com/h1ntz0/Agents-Telegram)
- **Ollama:** [https://ollama.com/](https://ollama.com/)
- **Docker:** [https://docs.docker.com/](https://docs.docker.com/)
- **Telegram Bot API:** [https://core.telegram.org/bots/api](https://core.telegram.org/bots/api) **Final note:** This document is a combined research and implementation blueprint. It does not claim that these projects have been merged, audited or deployed together. Confirm live project status, licensing, features and commands from the official sources before production use.
