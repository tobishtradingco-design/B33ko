# Requirement Traceability Matrix

| Req / Gap | Source Module(s) | Test(s) | Safety / Approval Gate | Verification Status |
|---|---|---|---|---|
| G2 / P1.b Projects | `agent/projects.py`, `agent/core.py`, `agent/web.py`, `agent/telegram_bot.py`, `main.py` | `tests/test_extensions_p1_p3.py`, `tests/test_web.py` | Name regex & SQLite persistence; bearer token on API | Local / Mock Tested |
| G3, G14, G16 / P1.c Runner & Queue Tools | `agent/scheduler.py`, `agent/jobs.py`, `agent/tools/ext_tools.py`, `agent/web.py` | `tests/test_extensions_p1_p3.py` | Unattended runs deny irreversible tools (`approve=False`) | Local / Mock Tested |
| G15 / P1.d Long Input Chunking | `agent/long_input.py` | `tests/test_extensions_p1_p3.py` | 2000-char chunks, recursive summary, explicit cut disclosure | Local Tested |
| G18 / P1.e Provider Fallback | `agent/llm_chain.py`, `agent/web.py` | `tests/test_extensions_p1_p3.py` | Ordered provider chain from env, reports answering provider | Local / Mock Tested |
| G14 / P1.f GitHub & Skydive Tools | `agent/tools/ext_tools.py` | `tests/test_extensions_p1_p3.py` | SSRF guard (`netsafe.check_url`), read-only GitHub, explicit Skydive config check | Mock / Unit Tested |
| G21 / P1.a Real MCP Client | `agent/plugins.py` | `tests/test_plugins_urls.py` | `initialize`, `MCP-Protocol-Version`, `Mcp-Session-Id`, `notifications/initialized`; server cannot waive approval | Mock Tested |
| G4, G23, G25, G27-G33 / P2 App & Telegram | `b33ko-site/app.html`, `agent/telegram_bot.py`, `README.md` | `tests/test_extensions_p1_p3.py`, `tests/test_plugins_urls.py` | Allow-list required, inline Approve/Deny, workspace media confinement, `Sample` labels | Local / Mock Tested |
| G6-G11, G19, G22, G34-G35 / P3 Integrations | `agent/vector_memory.py`, `agent/channels_p3.py`, `agent/google_oauth.py`, `agent/storage_p3.py`, `Dockerfile`, `docker-compose.yml`, `cloudflare-worker-gateway/src/worker.ts` | `tests/test_extensions_p1_p3.py` | Default-off feature flags, approval on payments/messages, localhost bind | Mock / Local / Syntax Only |
