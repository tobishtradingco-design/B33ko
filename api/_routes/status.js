import supabase from './db-client.js';
import { BUILD_ID, cors, ok, fail, rateLimitDurable, authContext, deny, RATE_LIMIT_PER_MINUTE, rateLimitBackend, allowedOrigins } from './_lib.js';
import { MAX_JOBS_PER_TICK, LEASE_SECONDS } from './worker.js';

// Same order api/worker.js tries for 'llm' jobs. Names and booleans only, never values.
export const PROVIDER_CHAIN = [
  { provider: 'openrouter', credential_env: 'OPENROUTER_API_KEY' },
  { provider: 'groq', credential_env: 'GROQ_API_KEY' },
  { provider: 'gemini', credential_env: 'GEMINI_API_KEY' },
];

// Non-secret runtime limits for the Queue view (G29). "configured" means the env var
// is set; nothing here contacts a provider, so nothing is labelled live.
export function runtimeLimits(env = process.env) {
  const has = (k) => !!(env[k] || '');
  const allowIds = (env.TELEGRAM_ALLOWED_IDS || '').split(',').map((x) => x.trim()).filter(Boolean);
  return {
    provider_chain: PROVIDER_CHAIN.map((p) => ({ ...p, status: has(p.credential_env) ? 'configured' : 'not configured' })),
    safety_limits: {
      approval_default: 'deny',
      admin_api_key: has('ADMIN_API_KEY') ? 'configured' : 'not configured',
      telegram_webhook_secret: has('TELEGRAM_WEBHOOK_SECRET') ? 'configured' : 'not configured',
      telegram_allowlist_count: allowIds.length,
      cors_allowed_origins_count: allowedOrigins().length,
      rate_limit_per_minute: RATE_LIMIT_PER_MINUTE,
      rate_limit_backend: rateLimitBackend(),
      web_fetch_ssrf_guard: true,
    },
    queue_limits: {
      max_jobs_per_tick: MAX_JOBS_PER_TICK,
      lease_seconds: LEASE_SECONDS,
      max_attempts_default: 3,
      max_attempts_cap: 10,
      list_limit_cap: 500,
      llm_prompt_max_chars: 8000,
    },
  };
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  if (req.method !== 'GET') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'status.read', 'status');
  async function count(table, filters) {
    let q = supabase.from(table).select('id', { count: 'exact', head: true });
    for (const k of Object.keys(filters || {})) q = q.eq(k, filters[k]);
    const r = await q;
    return r.error ? -1 : (r.count ?? 0);
  }
  try {
    const ot = await supabase.from('tasks').select('id', { count: 'exact', head: true }).in('status', ['draft', 'queued', 'running', 'needs_approval']);
    const counts = {
      agents: await count('agents'),
      agentsActive: await count('agents', { status: 'active' }),
      tasks: await count('tasks'),
      tasksOpen: ot.count ?? 0,
      jobsPending: await count('queue_jobs', { status: 'pending' }),
      jobsRunning: await count('queue_jobs', { status: 'running' }),
      jobsDead: await count('queue_jobs', { status: 'dead' }),
      schedules: await count('schedules'),
      schedulesOn: await count('schedules', { enabled: true }),
      approvalsPending: await count('approvals', { status: 'pending' }),
      catalog: await count('catalog_items'),
      catalogLive: await count('catalog_items', { status: 'In v1.0' }),
      workflows: await count('workflows'),
      integrations: await count('integrations'),
      users: await count('app_users'),
    };
    const integ = await supabase.from('integrations').select('name,provider,mode,last_check_at,last_result').order('name');
    const recent = await supabase.from('activity_logs').select('*').order('created_at', { ascending: false }).limit(8);
    const diag = await supabase.from('diagnostics').select('check_name,status,checked_at').order('checked_at', { ascending: false }).limit(20);
    return ok(res, { build: BUILD_ID, time: new Date().toISOString(), ...runtimeLimits(), counts, integrations: integ.data || [], recentActivity: recent.data || [], diagnostics: diag.data || [] });
  } catch (err) { console.error('status error:', err); return fail(res, 500, 'status_failed', err.message); }
}
