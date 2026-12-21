# Deployment and operations
## Environments
- Keep development, staging, and production separate.
- Use infrastructure as code for reproducible environments.
- Keep configuration in environment variables or a secret manager.
- Never use production data in lower environments without masking.
## CI pipeline
A practical baseline:
1. Install dependencies from the lockfile.
2. Run format, lint, and type checks.
3. Run unit and integration tests.
4. Build the production artifact.
5. Scan dependencies, containers, and secrets.
6. Deploy to staging and run smoke tests.
7. Promote the same artifact to production.
## Release strategy
- Prefer small, frequent releases.
- Use backward-compatible migrations.
- Support rolling deploys or blue-green deployment.
- Provide a documented rollback path.
- Separate deploy from release with feature flags when risk is high.
## Production readiness
- Health and readiness endpoints.
- Structured logs with request IDs.
- Metrics for latency, errors, saturation, and business-critical flows.
- Error tracking with source maps and release identifiers.
- Alerts with clear ownership and runbooks.
- Backups with tested restores.
- Documented recovery time and recovery point objectives.
## Incident response
1. Declare severity and incident owner.
2. Stabilize first: roll back, disable the feature, or scale capacity.
3. Communicate status and impact on a predictable cadence.
4. Preserve evidence and a timeline.
5. Fix the root cause with a regression test.
6. Write a blameless postmortem with owned action items (`assets/templates/incident.md`).
