# Security
Use this reference for threat modeling, secure implementation, and security review. It is guidance, not a substitute for a 
qualified security assessment.
## Threat model first
Identify:
- **Assets**: accounts, personal data, payments, admin functions, credentials, availability.
- **Actors**: anonymous users, authenticated users, tenants, administrators, insiders, automated bots.
- **Entry points**: pages, APIs, webhooks, uploads, imports, email, third-party scripts.
- **Trust boundaries**: browser to server, server to database, service to service, vendor to internal network.
For each credible threat, record the likelihood, impact, and mitigation.
## OWASP-aligned controls
### Access control
- Enforce authorization on every request.
- Prevent insecure direct object references by checking ownership.
- Deny by default and test role and tenant boundaries.
- Protect administrative routes with stronger authentication and network controls where possible.
### Injection
- Use parameterized queries and safe template engines.
- Avoid shelling out. If unavoidable, pass arguments as an array and never interpolate input.
- Sanitize rich text with a maintained allow-list sanitizer.
- Encode output for its context: HTML, attribute, URL, JavaScript, CSS, and SQL.
### Authentication and sessions
- Enforce strong password policy and breached-password checks where appropriate.
- Offer multi-factor authentication for sensitive accounts.
- Rate-limit login, registration, reset, and verification endpoints.
- Use generic responses for login and password reset to reduce account enumeration.
- Invalidate sessions on logout, password change, and privilege change.
### Sensitive data
- Encrypt in transit with TLS and at rest where required.
- Minimize collection and retention.
- Mask sensitive values in logs, analytics, and error reports.
- Never expose stack traces or internal identifiers to users.
- Use a secret manager and rotate credentials.
### Misconfiguration
- Disable directory listing and default accounts.
- Remove debug mode and verbose errors in production.
- Set security headers: HSTS, Content-Security-Policy, X-Content-Type-Options, Referrer-Policy, and frame protection.
- Restrict CORS to explicit trusted origins.
- Keep admin interfaces off the public internet where feasible.
### Vulnerable and outdated components
- Pin dependencies and use a lockfile.
- Run automated dependency and container scanning.
- Track end-of-life runtimes and frameworks.
- Review transitive dependencies and install scripts before adding packages.
### SSRF and outbound requests
- Allow-list outbound destinations where possible.
- Block private and link-local address ranges.
- Do not follow redirects blindly.
- Isolate fetchers from internal metadata services.
### File uploads
- Validate type by content, not only extension.
- Enforce size limits.
- Store outside the web root or in object storage.
- Generate new filenames.
- Serve with a safe content type and content disposition.
- Scan files when the threat model requires it.
### Logging and monitoring
- Log authentication, authorization, admin actions, and security-relevant configuration changes.
- Include request IDs and actor IDs, not secrets.
- Alert on spikes in failures, privilege changes, and unusual export volume.
- Protect logs from tampering and set retention.
## Security review output
Report findings as:
- **Severity**: critical, high, medium, low, or informational.
- **Location**: file, route, or configuration.
- **Evidence**: the vulnerable pattern.
- **Impact**: what an attacker could do.
- **Fix**: a specific remediation.
- **Verification**: how to confirm the fix.
Do not include exploit payloads unless the user needs a safe regression test and has authorization to test the system.
