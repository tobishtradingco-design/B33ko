# Pre-launch checklist
## Functionality
- [ ] Critical user journeys work on desktop and mobile.
- [ ] Forms validate, submit, and preserve input on error.
- [ ] Loading, empty, error, and success states are handled.
- [ ] Authentication, logout, password reset, and session expiry work.
- [ ] Authorization is enforced server-side for every protected action.
## Quality
- [ ] Lint, type check, tests, and production build pass.
- [ ] No console errors on critical pages.
- [ ] Broken-link and 404 checks pass.
- [ ] Browser and device matrix for critical journeys is covered.
## Security
- [ ] HTTPS and security headers are configured.
- [ ] Secrets are not in source or client bundles.
- [ ] Dependency and secret scans are clean or accepted.
- [ ] Rate limits protect login, registration, reset, and public write endpoints.
- [ ] File uploads are validated and stored safely.
- [ ] Error pages do not expose stack traces.
## Performance
- [ ] LCP, INP, and CLS meet targets on representative pages.
- [ ] Images are compressed, sized, and lazily loaded below the fold.
- [ ] Static assets are cached with hashed filenames.
- [ ] Third-party scripts are justified and monitored.
## Accessibility and SEO
- [ ] Keyboard navigation and focus states work.
- [ ] Contrast and zoom requirements pass.
- [ ] Titles, descriptions, canonicals, and sitemap are set.
- [ ] Robots and noindex rules are correct for the environment.
## Operations
- [ ] Environment variables are documented and set.
- [ ] Database migrations are tested and reversible.
- [ ] Backups and restore procedure are verified.
- [ ] Monitoring, alerts, and error tracking are live.
- [ ] Rollback steps are documented and tested.
