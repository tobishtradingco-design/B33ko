import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'audit.read', 'audit_logs');
  if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'audit.read', 'audit_logs');
  if (req.method !== 'GET') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  try {
    const { allowed, action, limit } = req.query;
    let query = supabase.from('audit_logs').select('*').order('created_at', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
    if (allowed === 'true') query = query.eq('allowed', true);
    if (allowed === 'false') query = query.eq('allowed', false);
    if (action) query = query.eq('action', String(action).slice(0, 120));
    const { data, error } = await query;
    if (error) throw error;
    return ok(res, data);
  } catch (err) { console.error('audit error:', err); return fail(res, 500, 'audit_failed', err.message); }
}
