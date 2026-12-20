import supabase from './db-client.js';
import { BUILD_ID, cors, ok, fail, rateLimitDurable, authContext, deny } from './_lib.js';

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
    return ok(res, { build: BUILD_ID, time: new Date().toISOString(), counts, integrations: integ.data || [], recentActivity: recent.data || [], diagnostics: diag.data || [] });
  } catch (err) { console.error('status error:', err); return fail(res, 500, 'status_failed', err.message); }
}
