# Architecture
## Choose the simplest architecture that meets the load and team constraints
Start with a modular monolith unless there is a concrete reason to split services. A monolith is easier to deploy, trace, 
transact across, and refactor. Introduce a service boundary only when it solves an observed problem such as independent 
scaling, isolation, ownership, or release cadence.
Document decisions with `assets/templates/adr.md`. Record the context, decision, alternatives, and consequences.
## Questions to settle early
- Who are the users and what are the critical journeys?
- What are the expected traffic, data volume, and growth assumptions?
- What availability and recovery targets are required?
- Which data is sensitive, regulated, or subject to retention rules?
- What is the deployment target and operational budget?
- Which parts must be consistent immediately, and which can be eventually consistent?
- What is the team's existing expertise and on-call capacity?
## Default web architecture
A practical default for many products:
- Static or server-rendered pages behind a CDN.
- A stateless application tier that can scale horizontally.
- A managed relational database with backups and point-in-time recovery.
- Object storage for user uploads, never the application filesystem.
- A queue for slow or failure-prone background work.
- Centralized logs, metrics, and error tracking.
- Infrastructure as code for reproducible environments.
## Data design
- Model invariants in the database with constraints, not only in application code.
- Use transactions for multi-step writes that must succeed or fail together.
- Give every table a stable primary key and explicit timestamp fields.
- Plan migrations to be backward compatible during rolling deploys.
- Avoid storing derived data unless there is a measured need.
- Define retention and deletion behavior for personal data.
## Boundaries and contracts
- Version public APIs and document their compatibility policy.
- Validate requests and responses at service boundaries.
- Use idempotency keys for retried create operations.
- Prefer explicit DTOs over exposing database models directly.
- Keep domain logic independent of framework and transport details where practical.
## Failure design
- Set timeouts on every network call.
- Use bounded retries with exponential backoff and jitter only for safe, transient failures.
- Add circuit breakers for unhealthy dependencies when traffic warrants it.
- Degrade gracefully: cache, queue, or show a useful fallback.
- Design background jobs to be idempotent and safe to replay.
