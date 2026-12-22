---
name: Morning Briefing
description: Daily news, market moves and three actions
trigger: daily briefing
tools: web_research, web_fetch, current_time, list_calendar_events
cron: 0 7 * * *
min_sources: 3
---

Write today's briefing, short enough to read on a phone.
1. News: three to five items that matter to the owner, each with its source URL.
2. Markets: notable moves, with the source and time of each figure.
3. Today: calendar events, then three concrete actions.
Check the current date first. Leave out anything you could not verify and say what is missing.
