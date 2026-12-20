import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'schedules.read', 'schedules');
  try {
    if (req.method === 'GET') {
      const { data, error } = await supabase.from('schedules').select('*').order('id');
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'schedules.write', 'schedules');
    const body = readBody(req);
    if (req.method === 'POST') {
      const name = v.str(body.name, 200);
      const interval_minutes = v.int(body.interval_minutes, 1, 43200);
      if (!name) return fail(res, 400, 'validation', 'name is required.');
      if (interval_minutes === undefined) return fail(res, 400, 'validation', 'interval_minutes must be 1-43200.');
      const tpl = body.task_template == null ? {} : v.obj(body.task_template);
      if (tpl === undefined) return fail(res, 400, 'validation', 'task_template must be an object.');
      const enabled = body.enabled !== false;
      const next_run_at = new Date(Date.now() + interval_minutes * 60000).toISOString();
      const { data, error } = await supabase.from('schedules').insert({ name, interval_minutes, task_template: tpl, enabled, next_run_at }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'schedules.create', 'schedules:' + data.id, true, { name });
      await activity(ctx.email, 'schedule.created', 'schedule', data.id, { name });
      return ok(res, data, 201);
    }
    if (req.method === 'PUT') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const patch = {};
      if (body.name !== undefined) { const s = v.str(body.name, 200); if (!s) return fail(res, 400, 'validation', 'invalid name.'); patch.name = s; }
      if (body.interval_minutes !== undefined) { const n = v.int(body.interval_minutes, 1, 43200); if (n === undefined) return fail(res, 400, 'validation', 'invalid interval_minutes.'); patch.interval_minutes = n; patch.next_run_at = new Date(Date.now() + n * 60000).toISOString(); }
      if (body.task_template !== undefined) { const t = v.obj(body.task_template); if (t === undefined) return fail(res, 400, 'validation', 'task_template must be an object.'); patch.task_template = t; }
      if (body.enabled !== undefined) patch.enabled = !!body.enabled;
      const { data, error } = await supabase.from('schedules').update(patch).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'schedules.update', 'schedules:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'schedules.delete', 'schedules');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('schedules').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'schedules.delete', 'schedules:' + id, true, {});
      await activity(ctx.email, 'schedule.deleted', 'schedule', id, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('schedules error:', err); return fail(res, 500, 'schedules_failed', err.message); }
}
