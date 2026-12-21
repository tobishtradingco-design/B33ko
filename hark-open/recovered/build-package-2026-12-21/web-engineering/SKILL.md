---
name: web-engineering
description: Build, review, secure, deploy, and maintain production websites and web applications. Use for frontend and 
backend implementation, architecture decisions, code review, security hardening, performance, accessibility, SEO, testing, 
CI/CD, and incident response.
---
# Web Engineering
Use this skill for any task involving building, changing, reviewing, securing, deploying, or maintaining a website or web 
application.
## Start by identifying the mode
Classify the request before acting:
- **Build**: implement a feature, page, API, integration, or project scaffold.
- **Review**: inspect code, architecture, dependencies, or configuration for defects and risk.
- **Debug**: reproduce, isolate, fix, and verify a reported problem.
- **Secure**: threat-model, audit, harden, or remediate a vulnerability.
- **Operate**: set up CI/CD, observability, backups, or deployment.
- **Maintain**: upgrade, refactor, migrate, document, or reduce technical debt.
State the mode and the assumptions that materially affect the solution.
## Core workflow
1. **Inspect before changing.** Read the relevant code, configuration, tests, and documentation. Identify the framework, 
runtime, package manager, deployment target, and existing conventions.
2. **Define the smallest correct change.** Prefer a focused fix over a rewrite. Preserve public behavior unless the request 
explicitly changes it.
3. **Write a short plan for non-trivial work.** Include affected files, data changes, security impact, and verification 
steps.
4. **Implement with production defaults.** Validate input at trust boundaries, escape output by context, use parameterized 
queries, handle errors, and keep secrets out of source.
5. **Verify.** Run the existing test, lint, type-check, and build commands. Add or update tests for changed behavior. Report 
any command that could not be run.
6. **Document operational impact.** Note migrations, environment variables, rollout steps, rollback steps, and monitoring 
changes.
## Load the relevant reference
Read only the references needed for the task:
- Architecture and technology choices: `references/architecture.md`
- Frontend, UI, and browser behavior: `references/frontend.md`
- Backend, APIs, data, and integrations: `references/backend.md`
- Security and privacy: `references/security.md`
- Testing and quality: `references/testing.md`
- Performance and Core Web Vitals: `references/performance.md`
- Accessibility: `references/accessibility.md`
- SEO and discoverability: `references/seo.md`
- Deployment, CI/CD, and operations: `references/deployment.md`
- Ongoing maintenance and upgrades: `references/maintenance.md`
Use the checklists and templates in `assets/` for launches, security reviews, architecture decisions, and incidents. Run 
`scripts/check_project.py <dir>` for a quick read-only signal check.
## Non-negotiable engineering rules
- Never hard-code credentials, tokens, or private keys. Use environment variables or a secret manager.
- Never concatenate untrusted input into SQL, shell commands, HTML, or URLs. Use the platform's safe APIs.
- Enforce authorization on the server for every protected action. Hiding a UI control is not access control.
- Validate and normalize input on the server, even when the client also validates it.
- Use HTTPS everywhere and set security headers deliberately.
- Treat dependencies, build scripts, and CI credentials as part of the attack surface.
- Do not log secrets, session tokens, passwords, full payment data, or unnecessary personal data.
- Make destructive operations explicit, reversible where possible, and confirmed.
- Do not claim a change is tested, deployed, or secure without evidence.
## Output expectations
For implementation work, provide:
- A concise summary of what changed and why.
- The exact files created or modified.
- Verification commands and their results.
- Remaining risks, follow-ups, or manual steps.
For reviews, group findings by severity and include file or line references, impact, and a concrete fix. Distinguish 
confirmed issues from speculative concerns.
For debugging, explain the root cause, the fix, and the regression test that prevents recurrence.
