# Security review checklist
## Scope
- [ ] Assets, actors, entry points, and trust boundaries are identified.
- [ ] Sensitive data flows and retention are mapped.
## Authentication
- [ ] Password hashing uses a modern adaptive algorithm.
- [ ] MFA is available for sensitive accounts.
- [ ] Login, reset, and verification endpoints are rate-limited.
- [ ] Sessions rotate after login and privilege changes.
- [ ] Cookies use Secure, HttpOnly, and appropriate SameSite.
## Authorization
- [ ] Every protected action checks permission server-side.
- [ ] Object ownership and tenant boundaries are tested.
- [ ] Admin routes have stronger controls.
## Input and output
- [ ] Queries are parameterized.
- [ ] Rich text is sanitized with an allow-list.
- [ ] Output is encoded for its context.
- [ ] Redirects and outbound fetches are allow-listed.
## Data and configuration
- [ ] Secrets are stored outside source control.
- [ ] Debug mode and verbose errors are off in production.
- [ ] Security headers and CORS are configured.
- [ ] Backups are encrypted and restore-tested.
## Dependencies and operations
- [ ] Lockfiles are committed.
- [ ] Dependency, container, and secret scans run in CI.
- [ ] Security-relevant events are logged and alerted.
- [ ] Incident and disclosure contacts are documented.
