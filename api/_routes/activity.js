import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'activity.read', 'activity_logs');
  if (req.method !== 'GET') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  try {
    const { action, entity_type, limit } = req.query;
    let query = supabase.from('activity_logs').select('*').order('created_at', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
    if (action) query = query.eq('action', String(action).slice(0, 120));
    if (entity_type) query = query.eq('entity_type', String(entity_type).slice(0, 60));
    const { data, error } = await query;
    if (error) throw error;
    return ok(res, data);
  } catch (err) { console.error('activity error:', err); return fail(res, 500, 'activity_failed', err.message); }
}
