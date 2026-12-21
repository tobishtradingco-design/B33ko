# Backend
## API design
- Use consistent resource naming, status codes, and error shapes.
- Validate request bodies, query parameters, headers, and path parameters.
- Return stable machine-readable error codes plus a safe human message.
- Paginate collections and cap page size.
- Support filtering and sorting through allow-lists.
- Document authentication, authorization, rate limits, and idempotency.
## Data access
- Use parameterized queries or an ORM that binds parameters safely.
- Avoid N+1 queries; inspect query plans for hot paths.
- Add indexes for observed query patterns, not speculative ones.
- Keep transactions short and free of network calls where possible.
- Use optimistic locking or conditional updates for concurrent writes.
- Back up before destructive migrations and test restore procedures.
## Authentication
- Use a maintained identity library or provider rather than custom cryptography.
- Store passwords with a modern adaptive hash such as Argon2id or bcrypt with appropriate cost.
- Rotate session identifiers after login and privilege changes.
- Set cookies with Secure, HttpOnly, and an appropriate SameSite value.
- Expire idle and absolute sessions.
- Protect state-changing requests against CSRF when using cookie authentication.
## Authorization
- Enforce authorization server-side at the object and action level.
- Deny by default.
- Check ownership and tenant boundaries on every lookup.
- Centralize policy logic so it can be tested.
- Log authorization failures without leaking sensitive details.
## Background work
- Make jobs idempotent.
- Record job state and attempts.
- Use dead-letter queues and alerting for repeated failures.
- Separate scheduling from execution.
- Provide a manual replay path with audit logging.
## Integrations
- Set connect and read timeouts.
- Verify webhook signatures.
- Replay or reconcile missed webhooks.
- Store external identifiers and sync state.
- Treat third-party outages as expected failures.
