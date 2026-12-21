# Testing
## Test pyramid, adapted
- Many fast unit tests for pure logic and edge cases.
- Integration tests for database access, API contracts, and critical integrations.
- A small number of end-to-end tests for revenue-critical and authentication-critical journeys.
- Contract tests where services or clients evolve independently.
## What to test
- Business rules and boundary values.
- Authorization and tenant isolation.
- Validation and error handling.
- Idempotency and retry behavior.
- Migrations and rollback paths.
- Accessibility of interactive components.
- Security regressions for fixed vulnerabilities.
## Good test properties
- Deterministic and independent of execution order.
- Fast enough to run on every change.
- Clear failure messages.
- One behavior per test where practical.
- Factories or fixtures that create only the data needed.
## Regression workflow
1. Reproduce the bug with a failing test.
2. Confirm the test fails for the expected reason.
3. Implement the smallest fix.
4. Confirm the test passes and the suite remains green.
5. Add a note if the bug could recur in another code path.
## Quality gates
Run the project's own commands in this order where available:
1. Format check
2. Lint
3. Type check
4. Unit and integration tests
5. Build
6. End-to-end smoke tests
7. Dependency and secret scan
If a command cannot run, report why and what remains unverified.
