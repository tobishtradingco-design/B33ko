<!-- Page 1 -->

# COMBINED AI AGENT OS

Master Skills, Tools, Integrations and Agent Capability Inventory

Consolidated reference covering Mira, Lapa2AI and Fabrika, plus a proposed unified capability blueprint.

**Purpose** One practical inventory to guide the design of a Telegram-first, multi-agent assistant and software factory. It separates publicly described product capabilities from recommended capabilities that would need to be built or integrated.

Prepared: 21 December 2026

Combined AI Agent OS | Master Skills & Tools Inventory Page 1

<!-- Page 2 -->

## 1. How to read this inventory

**Publicly listed** means the capability or skill appears in a public product catalogue or vendor documentation. **Vendor-described** means the vendor describes the capability, but this document does not independently verify its internal implementation. **Proposed** means a recommended capability for the combined system, not a claim that one of the products already ships it. Important product identity distinction: the Fabrika references considered here are the berkaycubuk/fabrika repository and Fabrika AI documentation. There are other unrelated projects named Fabrika; do not merge their features or identities.

## 2. Mira: public skill catalogue

The public Mira skills catalogue reported 67 skills. The following names are grouped by their catalogue categories.

### Productivity (24)

- Daily Briefing
- Daily Motivation
- Email Triage
- Habit Tracker
- Voice Notes to Notion
- Meeting Reminders
- Content Performance Report
- Doc to Presentation
- Daily Unread Email Digest
- Notion to Landing Page
- Daily Spam Cleanup
- Mira Secretary
- Task Manager
- Language Tutor
- TinyVerse DNA Calculator
- Fitness Coach
- Muse
- Notion Secretary
- Chef
- Phone Report Batch
- Meeting Prep
- Morning Brief
- Countdown Timer
- Print Test Log **Entertainment (5)**
- Daily Tarot
- Joke of the Day
- Daily Affirmation
- Clown Jester

<!-- Page 3 -->

- Lucky Number 360 **Content & Media (6)**
- Content Calendar Creator
- Daily Breakfast Recipe
- YouTube Summary
- URL fi TL;DR
- Motion Director
- Engineering Quiz Maker **Marketing (2)**
- Daily Trend Watching
- Content Auto-Posting **Analytics (1)**
- Metrics Monitoring **Education (5)**
- Daily English Lessons
- Homework Helper
- Comprehensive Research & Validation Protocol
- Evolve 5 – Unit 11.1 Test
- nnnnn nnnnnn nnnnnnnnn **Finance (8)**
- Daily Token Report
- TON Trade Copilot
- TON Yield Finder
- Crypto Translator
- SDK Trader FAQ
- TON Governance Finder
- Tonyx Reviewer
- Watch-list Scan **Development (6)**
- GitHub PR Alerts
- Code Review
- Quantum AI Agent
- PR Digest
- Wallet Balance
- Multichain Balance **Sales (2)**
- Cold Outreach on LinkedIn
- CRM Task Deadline Reminder

<!-- Page 4 -->

### Communication (3)

- Email Outreach Automation
- Kazakh Social Coach
- Kira Mira Caller **AI Tools (4)**
- Token Analyzer
- WhatsApp Security Lab
- Router Helper
- Video Read **Health (1)**
- Daily Prayer **Mira catalogue notes**
- Mira describes skills as reusable instruction/workflow packages that can be invoked by commands or schedules.
- The catalogue includes productivity, communication, finance, development, content, education and entertainment examples.
- The names above are catalogue entries, not a guarantee that every skill is free, universally enabled or available in every deployment.
## 3. Mira: tools and integrations

Mira promotes a broad integration ecosystem (advertised as 1,000+ integrations). The following are examples of services and tool families described in its public materials; this is not a complete integration manifest.

### Messaging and communication

- Telegram
- Gmail and email workflows
- Slack
- WhatsApp-related workflows
- Voice and calling workflows **Productivity and knowledge**
- Google Calendar
- Google Drive
- Google Sheets
- Notion
- Airtable **Development and project work**
- GitHub
- Jira
- Linear
- Vercel
- MCP servers

<!-- Page 5 -->

### Business and sales

- HubSpot
- Salesforce
- LinkedIn
- Stripe **Finance and crypto**
- Binance
- Bybit
- TON wallet-related workflows **Content and creative**
- Instagram
- YouTube
- Figma
- Social publishing integrations **Mira-described core capabilities**
- Text and voice interaction
- Image and document understanding
- Web research and summarisation
- Image, video and music generation workflows
- Reminders and recurring tasks
- Group-chat assistance and management
- Memory retrieval and skill execution
- Scheduled content publishing
## 4. Lapa2AI: vendor-described capabilities

Lapa2AI does not present a public, downloadable skill catalogue comparable to Mira's. Its public material describes configurable conversational, voice and enterprise-agent solutions. Treat this section as vendor-described functionality rather than a verified list of built-in modules.

### Agent/workflow types

- AI receptionist
- Voice agent
- Customer-support and conversational agent
- Sales agent
- Appointment and scheduling agent
- CRM-connected agent
- Workflow automation agent
- Knowledge-base / retrieval-augmented agent
- Enterprise assistant **AI model and routing layer**

<!-- Page 6 -->

- GPT-4o, Claude and Gemini Pro model options described in vendor material
- Model selection and task-based routing
- Prompt design and model fallback strategies
- Potential for fine-tuned or specialised models **Voice and real-time communication**
- Speech-to-text (STT)
- Text-to-speech (TTS)
- Real-time audio streaming
- Voice customisation and voice-cloning claims
- Interruption, silence and turn-taking handling **Workflow and orchestration**
- Event triggers
- Workflow execution
- Parallel task execution
- Retry and error-recovery patterns
- Multi-agent orchestration **Enterprise connectivity and governance**
- Salesforce and HubSpot integrations
- ServiceTitan integration
- REST and GraphQL APIs
- Webhooks and custom adapters
- Vector databases and RAG
- Knowledge graphs and long-term memory
- Audit logs, role-based access control and encryption
## 5. Fabrika: software-factory inventory

The Fabrika portion is presented as a functional reconstruction of the software-factory approach described in the earlier research, not as an exhaustive, line-by-line audit of every current repository module. Confirm exact commands, adapters and implementation details against the selected repository version before treating them as available.

### Workflow pattern described

- Inspect an existing repository and understand its structure
- Plan work and break requirements into implementation tasks
- Use isolated Git worktrees for parallel or separated changes
- Implement code through coding-agent adapters
- Run build, test and lint gates
- Review changes and surface failures
- Require approval or apply configured merge/automation policy **Tools and technical building blocks**
- Git and GitHub

<!-- Page 7 -->

- Git worktrees and branch management
- Shell / terminal execution
- Filesystem and project-file operations
- Coding-agent adapters
- Build systems and package managers
- TypeScript compiler and linters where relevant
- Unit and integration test runners
- Browser automation and API testing
- Database clients and migration tooling
- CI/CD and deployment adapters
- Logs, status and audit trails **Suggested internal agent roles**
- Chief Architect
- Product / Requirements Planner
- Specification Agent
- Frontend Developer
- Backend Developer
- UI/UX Designer
- Database and Integration Engineer
- QA and Test Automation Engineer
- Code Reviewer
- Application Security Engineer
- DevOps / Deployment Engineer
- Documentation Agent
- Release Manager
## 6. Unified skill blueprint (proposed)

The following is the recommended skill inventory for a combined agent OS. These are proposed build modules, not a claim that Mira, Lapa2AI or Fabrika already provides every item.

### Core intelligence and orchestration

- Intent detection and task classification
- Autonomous planning and task decomposition
- Tool selection and execution planning
- Model routing and multi-model fallback
- Context-window and token management
- Self-evaluation and answer verification
- Reflection and controlled improvement
- Failure handling, retries and recovery
- Agent delegation, collaboration and supervision **Memory and knowledge**

<!-- Page 8 -->

- Short-term conversational memory
- Long-term user and project memory
- Episodic, semantic and procedural memory
- Knowledge-base ingestion and indexing
- Retrieval-augmented generation (RAG)
- Memory consolidation and deduplication
- Memory correction, expiry and user-controlled deletion
- Source citations and provenance tracking **Software engineering**
- Repository inspection and codebase mapping
- Requirements extraction and acceptance criteria
- Architecture design and technical specifications
- Task and dependency decomposition
- Frontend and backend implementation
- API, database and authentication development
- MCP server and tool integration development
- Code review and refactoring
- Unit, integration, end-to-end and regression testing
- Performance and accessibility testing
- Documentation and release notes
- Git branching, worktrees, merges and conflict resolution **Security and reliability**
- Identity, authentication and authorisation
- Role-based and least-privilege access
- Secret and credential management
- Prompt-injection and tool-input defence
- Dependency and vulnerability scanning
- Static analysis and secure code review
- Sandboxed execution and network restrictions
- Audit logging and anomaly alerts
- Backup, restore and disaster recovery
- Incident triage and response
- Human approval for sensitive actions **Communication and collaboration**
- Telegram bot operations
- WhatsApp and email workflows
- Slack and team messaging
- Voice input, transcription and calling
- Meeting preparation and summaries

<!-- Page 9 -->

- Calendar scheduling and reminders
- Group moderation and notification routing
- Multilingual conversation support **Media and content production**
- Image generation, editing and analysis
- Video generation and editing
- Motion graphics and presentation creation
- Speech synthesis and voice workflows
- Audio transcription and cleanup
- Subtitles, captions and translation
- Content repurposing and publishing
- Brand-kit and template enforcement **Business operations**
- CRM and lead management
- Sales and outreach workflows
- Customer support and ticket triage
- Marketing campaigns and content calendars
- Invoicing and financial reporting
- Inventory and order workflows
- Scheduling and appointment management
- Business analytics and dashboards
- Document and proposal generation **Autonomous operations**
- Scheduled and recurring jobs
- Event triggers and webhooks
- Background task queues
- Long-running task supervision
- Agent health checks and monitoring
- Goal and milestone tracking
- Approval queues and escalation
- Daily/weekly operational reports
- Cost, usage and quota controls
## 7. Unified tool registry (proposed)

||Every tool should have a stable identifier, a typed input/output schema, permission scopes, execution timeout, audit record, error contract and owner. Do not give every agent unrestricted access to every tool.|
|---|---|
|Tool family|Representative tools / actions|
|Messaging|Telegram Bot API, WhatsApp provider, email provider, Slack API, voice/calling provider|
|Web and research|Search, browser navigation, URL fetch, page extraction, source/citation capture|

|Tool family|Representative tools / actions|
|---|---|
|Files and documents|Read, write, edit, search, parse, upload, download, PDF/DOCX/XLSX generation|
|Memory and knowledge|Save, retrieve, update, consolidate, expire, export and user-authorised delete|
|AI models|Chat completion, embeddings, vision, speech-to-text, text-to-speech, model routing|
|Media|Image generation/editing, video generation/rendering, audio processing, subtitles|
|Developer environment|Terminal, filesystem, Git, GitHub, code editor, build and test commands|
|Database|SQL query, schema inspection, migrations, backups, vector search and restore|
|Automation|Scheduler, cron, event bus, queues, webhooks, workflow runner|
|Business systems|CRM, calendar, payments, invoicing, inventory and analytics connectors|
|Security|Secret vault, scanner, policy engine, permission checks, sandbox, audit and alerting|
|Deployment|Build, test, deploy, health check, logs, metrics, rollback and release management|
|Agent control plane|Create agent, delegate task, message agent, inspect status, cancel, supervise and collect results|
|• Research agent: • Developer agent: • QA agent: • Security agent: • Operations agent: • Personal assistant agent: external actions. • Control plane: • Execution plane: • Skill registry: • Tool registry: • Memory service: • Knowledge source of truth: place where discoveries live. • Observability: • Deployment: 10. Build order 1. 2. 3. 4.|8. Recommended agent-to-tool permissions Use least privilege and explicit delegation boundaries. Examples: web search, browser, file read, citation capture; no deployment or payment permissions. repository read/write, branch/worktree, build and test; no production secrets by default. test runner, browser automation, logs and test database; no unrestricted production write access. scanners, audit logs, policy engine and alerting; destructive remediation requires approval. scheduler, monitoring and approved deployment actions; rollback access should be logged. messaging, calendar and memory tools within user-granted scopes; ask before consequential 9. Architecture recommendations identity, permissions, agent registry, task planner, approvals, scheduler and audit log. isolated workers for tools, coding tasks, browser actions and media jobs. versioned packages with metadata, dependencies, triggers, examples, permissions and tests. typed schemas, scopes, rate limits, secrets references, timeout and error handling. separate user, project and organisational namespaces with provenance and retention controls. version-controlled documentation and build decisions in GitHub; chat should not be the only per-task traces, tool-call logs, cost tracking, agent health, test evidence and incident records. staged environments, automated checks, migration safety, backups and rollback. Foundation: repository audit, architecture map, configuration, secrets, authentication and permission model. Core agent: Telegram interface, task planner, model adapter, tool registry and structured logs. Memory and skills: searchable knowledge, skill loader, schedules and durable task state. Software factory: GitHub integration, isolated worktrees, coding agents, tests, review and approval.|

<!-- Page 11 -->

**5.** Specialist agents: QA, security, frontend, backend, research, documentation and operations.
**6.** Integrations: MCP, email, calendar, files, CRM and other services, each behind scopes and rate limits.
**7.** Media and business workflows: add only after core orchestration, safety and monitoring are stable.
**8.** Hardening: adversarial tests, recovery drills, cost controls, deployment gates and documentation.
## 11. Verification and source notes

This inventory consolidates product catalogue and vendor-description claims with a proposed architecture. Public catalogues and vendor pages can change; verify current availability, pricing, API access and licensing before implementation.

- Mira public skills catalogue: [https://skills.mira.tg/](https://skills.mira.tg/) (67 listed skills at time of research).
- Mira documentation / guide: [https://wiki.mira.tg/guide](https://wiki.mira.tg/guide) and [https://wiki.mira.tg/](https://wiki.mira.tg/).
- Mira integrations: [https://mira.tg/integrations](https://mira.tg/integrations) and [https://mira.tg/integrations/telegram](https://mira.tg/integrations/telegram).
- Mira solutions and creator workflows: [https://mira.tg/solutions](https://mira.tg/solutions) and [https://mira.tg/solutions/ai-for-creators](https://mira.tg/solutions/ai-for-creators).
- Lapa2AI platform: [https://www.lapa2ai.com/platform](https://www.lapa2ai.com/platform) and [https://www.lapa2ai.com/](https://www.lapa2ai.com/).
- Fabrika repository reference: [https://github.com/berkaycubuk/fabrika](https://github.com/berkaycubuk/fabrika).
- Fabrika AI documentation and changelog: [https://fabrika-ai.com/docs/](https://fabrika-ai.com/docs/) and [https://fabrika-ai.com/changelog/](https://fabrika-ai.com/changelog/).
- Name collision warning: [https://github.com/staltz/fabrika](https://github.com/staltz/fabrika) is a separate project and must not be treated as the same Fabrika. **Scope limitation** The Mira catalogue is the most concrete named skill list in this document. Lapa2AI is represented by vendor-described capability families rather than a public skill catalogue. Fabrika is represented by a software-factory workflow and tool inventory that should be checked against the exact repository release before implementation. The unified skill and tool registries are recommendations for the combined system.
