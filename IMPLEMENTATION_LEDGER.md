B33KO IMPLEMENTATION LEDGER

2026-12-19 session (branch feat/knowledge-audit)
Done:
- fix(ci): deploy.yml valid YAML, guarded Vercel deploy, mobile cache path.
- feat(knowledge): knowledge/ with 7 directives, source log, index.json (71 agents, 80 repos), KNOWLEDGE_INDEX.md, scripts/build-knowledge.py.
- feat(api): GET /api/knowledge read-only index and search.
- test(knowledge): tests/knowledge.test.mjs, 5 offline tests, wired into npm test.
- docs: AUDIT_2026-12-19, AGENT_DIRECTORY, SKILL_REGISTRY, ROADMAP, KNOWN_LIMITATIONS, CHANGELOG.
- chore(repo): untrack zips, sqlite, pyc, telegram media; gitignore them.
- feat(ui): home dashboard rebuilt to approved theme (docs/design/approved-theme-945358.png).
Blocked:
- Credential rotation (owner action). Push requires GitHub access for the owner account.
Next task: rotate keys, then S2 admin key fix and CORS allowlist.

2026-12-21/22 session (branch feat/knowledge-audit): commits 579ad2a..a93a803 plus docs. Pushed to tobishtradingco-design/B33ko master only after verification (see CHANGELOG). Owner repo komusbanekayla-afk/b33ko: push pending (connector has read access only).
