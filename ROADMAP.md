B33KO DEVELOPMENT ROADMAP

P0 Security: rotate leaked Supabase and Telegram credentials; ADMIN_API_KEY replaces service key on catalog writes; CORS allowlist; optional history purge with approval.
P1 Data: resume Supabase project, apply migrations, set Vercel env vars, /api/health 200.
P2 Orchestrator: api/worker.js consumes tasks queue on a Vercel cron; Chief Intelligence routes tasks to registered agents from knowledge/index.json.
P3 Agents: promote agents DOCUMENTED to IMPLEMENTED in divisions order Executive, Software, Security (defensive only), Research, Business; each with input and output schema, permissions, tests.
P4 Model gateway: one provider router (Groq, Gemini, OpenAI) with fallbacks and cost logs.
P5 Knowledge search: pgvector embeddings over knowledge/ and repo docs; verify top repos and move them DISCOVERED to UNDERSTOOD.
P6 Dashboard: wire Approvals, Scheduler, Job queue, Memory cards to live APIs; add mascot 941959.png when supplied.
