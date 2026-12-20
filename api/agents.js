import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const STATUSES = ['active', 'paused', 'disabled'];

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'agents.read', 'agents');
  try {
    if (req.method === 'GET') {
      const { id } = req.query;
      if (id) {
        const { data, error } = await supabase.from('agents').select('*').eq('id', id).maybeSingle();
        if (error) throw error;
        if (!data) return fail(res, 404, 'not_found', 'Agent not found.');
        const mc = await supabase.from('agent_memory').select('id', { count: 'exact', head: true }).eq('agent_id', id);
        const tc = await supabase.from('tasks').select('id', { count: 'exact', head: true }).eq('agent_id', id);
        return ok(res, { ...data, memory_count: mc.count ?? 0, task_count: tc.count ?? 0 });
      }
      const { data, error } = await supabase.from('agents').select('*').order('id');
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'agents.write', 'agents');
    const body = readBody(req);
    if (req.method === 'POST') {
      const name = v.str(body.name, 120);
      const kind = v.str(body.kind || 'operator', 60) || 'operator';
      const provider = v.str(body.provider || 'unassigned', 60) || 'unassigned';
      const model = v.str(body.model || '', 120) || null;
      const status = v.enum(body.status || 'active', STATUSES) || 'active';
      const config = body.config == null ? {} : v.obj(body.config);
      if (!name) return fail(res, 400, 'validation', 'name is required (1-120 chars).');
      if (config === undefined) return fail(res, 400, 'validation', 'config must be an object.');
      const { data, error } = await supabase.from('agents').insert({ name, kind, provider, model, status, config }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'agents.create', 'agents:' + data.id, true, { name });
      await activity(ctx.email, 'agent.created', 'agent', data.id, { name });
      return ok(res, data, 201);
    }
    if (req.method === 'PUT') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const patch = {};
      if (body.name !== undefined) { const s = v.str(body.name, 120); if (!s) return fail(res, 400, 'validation', 'name must be 1-120 chars.'); patch.name = s; }
      if (body.status !== undefined) { const s = v.enum(body.status, STATUSES); if (!s) return fail(res, 400, 'validation', 'invalid status.'); patch.status = s; }
      if (body.kind !== undefined) patch.kind = v.str(body.kind, 60) || 'operator';
      if (body.provider !== undefined) patch.provider = v.str(body.provider, 60) || 'unassigned';
      if (body.model !== undefined) patch.model = v.optStr(body.model, 120);
      if (body.config !== undefined) { const c = v.obj(body.config); if (c === undefined) return fail(res, 400, 'validation', 'config must be an object.'); patch.config = c; }
      if (body.heartbeat === true) patch.heartbeat_at = new Date().toISOString();
      patch.updated_at = new Date().toISOString();
      const { data, error } = await supabase.from('agents').update(patch).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'agents.update', 'agents:' + id, true, { fields: Object.keys(patch) });
      await activity(ctx.email, 'agent.updated', 'agent', id, { fields: Object.keys(patch) });
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'agents.delete', 'agents');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const tc = await supabase.from('tasks').select('id', { count: 'exact', head: true }).eq('agent_id', id).in('status', ['queued', 'running', 'needs_approval']);
      if ((tc.count ?? 0) > 0) return fail(res, 409, 'conflict', 'Agent has open tasks; reassign or close them first.');
      await supabase.from('agent_memory').delete().eq('agent_id', id);
      const { error } = await supabase.from('agents').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'agents.delete', 'agents:' + id, true, {});
      await activity(ctx.email, 'agent.deleted', 'agent', id, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('agents error:', err); return fail(res, 500, 'agents_failed', err.message); }
}
