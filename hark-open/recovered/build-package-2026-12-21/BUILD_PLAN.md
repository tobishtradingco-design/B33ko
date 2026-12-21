# Build Plan: B33KO / Hark Open Exhaustive Extension Suite

## 1. Source Boundary & Inventory Reconciliation
- **Source boundary note**: The attached inputs in this session are three PDFs (`b33ko-hark-exhaustive-build-prompt.pdf`, `b33ko-hark-exhaustive-reference.pdf`, and `b33ko-skills-and-tools.pdf`). The archive `b33ko-hark-suite.zip` referenced by the build prompt and reference PDFs was not present in the session's uploaded files directory, so we reconstruct and extend the suite strictly from the verbatim source code, manifests, specifications, checklists, and tests preserved in the reference PDFs, while explicitly recording what was absent or unverified.
- **Reconciled counts**:
  - **Built-in runtime tools**: 24 baseline tools across 7 groups (`assistant`, `comms`, `web`, `coding`, `docs`, `design`, `workflows`), extended with additional explicit tools (`github_read`, `skydive_inspect`, `cron_add`, `queue_add`, plus flag-gated `stripe_order` when enabled) tracked cleanly with baseline 24-tool parity tests and extended tool registry tests.
  - **Plugin templates**: 20 connector templates in `plugins/examples.json` (10 MCP servers, 10 HTTP endpoints).
  - **Catalog reconciliation**: 103 skills in 17 categories in `catalog/catalog.json` (`In v1.0`: 6, `Record only`: 11, `Blueprint`: 86), compared against the external 131-skill / 21-category expectation (kept honest; unverified extra catalog entries are not fabricated).
  - **Skills PDF reconciliation**: 48 skills listed on disk in the opening summary of the skills PDF vs. 47 in a later line, comprising 18 reproduced in full, 30 indexed, and 8 session-only skills without `SKILL.md` files; in the active build environment, only skills present on disk or in tool/skill declarations are treated as available, and unavailable `SKILL.md` files are marked unavailable rather than invented.

## 2. Ordered Implementation (P1 -> P2 -> P3)
- **P1 (Correctness & Execution)**:
  - **P1.a (Real MCP Client, G21)**: Handshake sequence (`initialize`, protocol version header, `Mcp-Session-Id` tracking, `notifications/initialized`), followed by `tools/list` and `tools/call`; rejects calls made prior to completed initialization in mock verification tests.
  - **P1.b (Persistent Projects, G2)**: Named resumable threads persisted in SQLite (`projects` and `project_messages`), loaded across restarts, accessible via CLI, Telegram (`/project <name>`), and Dashboard API (`/api/projects`).
  - **P1.c (Job Runner, `cron_add`, `queue_add`, G3 / G14 / G16)**: Background worker executing scheduled/queued jobs with SQLite run history and results; default-deny for irreversible tools unless an interactive approval channel exists; `queue_add` returns `"queued"` and delivers completion results; API reports `executes_jobs: true` when the runner is active.
  - **P1.d (Long Input Chunking & Recursive Summarization, G15)**: Chunking pasted text and workspace text files into 2000-character segments with recursive summarization and explicit disclosure of any truncation/cuts.
  - **P1.e (Provider Fallback Chain, G18)**: Ordered provider chain read from environment variables, falling through on error or timeout and reporting which provider answered.
  - **P1.f (`github_read` & `skydive_inspect`, G14)**: Read-only, SSRF-guarded public GitHub reader (`github_read`) and `skydive_inspect` wired to the Skydive plugin adapter when configured or returning an explicit error when unconfigured.
- **P2 (App & Gateway, G4 / G23 / G25 / G27-G33)**:
  - **P2.g (`app.html`)**: Sample labels on unbuilt bento cards, skill sheet with prompt preview, Copy, and `Telegram.WebApp.sendData`, plain-text toggle wired to backend, provider-chain and safety panels driven by status, and deep-launch controls.
  - **P2.h (Telegram Gateway)**: Inline Approve/Deny buttons (`callback_query`), document/voice/photo handling (saving to workspace and forwarding text/transcripts when available or stating clearly when unsupported), and group + forum `message_thread_id` awareness.
  - **P2.i (`README.md` & `.env.example`)**: Exact BotFather setup steps, `/start` deep-link payload behavior, environment flags, and honest status labels.
- **P3 (Flag-Gated Integrations & Infrastructure, G6-G11, G19, G22, G34-G35)**:
  - **P3.j**: Flag-gated Stripe payment/ordering tool requiring explicit approval showing amount and payee.
  - **P3.k**: Flag-gated Slack and SMS channel adapters reusing allow-list and approval gates.
  - **P3.l**: Flag-gated two-way Google Calendar & Gmail OAuth module/helpers.
  - **P3.m**: Flag-gated optional image generation helper for design subagent with graceful fallback.
  - **P3.n**: Vector memory with local/deterministic embeddings and SQLite keyword fallback.
  - **P3.o**: Localhost-bound `Dockerfile` and `docker-compose.yml` for Ollama + optional MCP servers.
  - **P3.p**: Flag-gated static website publish helper and large-payload object-store (R2/S3/EFS) adapter.
  - **P3.q**: Optional Cloudflare Worker TypeScript gateway port under `cloudflare-worker-gateway/`.

## 3. Security Invariants & Verification Plan
- Default-deny approvals; no approvals in nested/unattended runs; remote servers cannot waive approval.
- Workspace path confinement, SSRF guard with redirect re-checking, command allow-list without shell, API bearer token auth on `/api/*`, localhost default bind, and untrusted-content framing.
- Run comprehensive `unittest` suite in one recorded execution and verify all artifacts cleanly.
