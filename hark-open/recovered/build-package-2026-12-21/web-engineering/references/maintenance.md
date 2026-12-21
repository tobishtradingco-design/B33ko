# Maintenance
## Routine cadence
- **Weekly**: review error trends, dependency alerts, and backup status.
- **Monthly**: patch runtimes and dependencies, review access, and check certificate expiry.
- **Quarterly**: restore-test backups, review disaster recovery, and prune unused services.
- **Annually**: review architecture, retention policies, and end-of-life dates.
## Upgrades
- Read release notes and breaking-change guides.
- Upgrade one major dependency at a time.
- Keep the test suite green between steps.
- Run the application locally and in staging before production.
- Have a rollback plan and a maintenance window for risky changes.
## Technical debt
- Record debt with impact, owner, and trigger for paying it down.
- Prefer boy-scout fixes in touched code over broad refactors.
- Track flaky tests and slow builds as reliability issues.
- Remove dead code, unused dependencies, and stale feature flags.
## Observability hygiene
- Keep dashboards aligned with the critical user journeys.
- Remove noisy alerts that do not require action.
- Review log volume and retention cost.
- Ensure runbooks are current and linked from alerts.
## Documentation
Maintain:
- A short architecture overview.
- Local development setup.
- Environment variable reference.
- Deployment and rollback steps.
- On-call runbooks.
- Data retention and privacy notes.
