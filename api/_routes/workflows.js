import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'workflows.read', 'workflows');
  try {
    if (req.method === 'GET') {
      const { id } = req.query;
      if (id) {
        const { data, error } = await supabase.from('workflows').select('*').eq('id', id).maybeSingle();
        if (error) throw error;
        if (!data) return fail(res, 404, 'not_found', 'Workflow not found.');
        return ok(res, data);
      }
      const { data, error } = await supabase.from('workflows').select('*').order('id');
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'workflows.write', 'workflows');
    const body = readBody(req);
    if (req.method === 'POST') {
      if (body.action === 'run') {
        const id = v.int(body.id, 1, 1e9);
        if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
        const wr = await supabase.from('workflows').select('*').eq('id', id).maybeSingle();
        if (!wr.data) return fail(res, 404, 'not_found', 'Workflow not found.');
        if (!wr.data.enabled) return fail(res, 409, 'conflict', 'Workflow is disabled.');
        const steps = Array.isArray(wr.data.steps) ? wr.data.steps : [];
        if (!steps.length) return fail(res, 409, 'conflict', 'Workflow has no steps.');
        const created = [];
        for (const s of steps.slice(0, 20)) {
          const title = String((s && s.title) || 'step').slice(0, 200);
          const ins = await supabase.from('tasks').insert({ title, description: String((s && s.description) || ('Step of workflow #' + id)).slice(0, 5000), priority: 'normal', agent_id: (s && s.agent_id) || null, workflow_id: id, payload: { step: s || {}, job_kind: (s && s.job_kind) || 'note' }, status: 'queued', created_by: ctx.email }).select().single();
          if (!ins.error && ins.data) {
            created.push(ins.data.id);
            const kind = ['note', 'web_fetch', 'llm', 'telegram_notify'].includes(s && s.job_kind) ? s.job_kind : 'note';
            await supabase.from('queue_jobs').insert({ task_id: ins.data.id, kind, label: ('workflow #' + id + ': ' + title).slice(0, 200), status: 'pending', payload: { ...((s && s.payload) || {}), task_id: ins.data.id, workflow_id: id } });
          }
        }
        await audit(ctx.email, 'workflows.run', 'workflows:' + id, true, { tasks: created });
        await activity(ctx.email, 'workflow.run', 'workflow', id, { tasks: created });
        return ok(res, { ok: true, task_ids: created }, 201);
      }
      const name = v.str(body.name, 200);
      if (!name) return fail(res, 400, 'validation', 'name is required.');
      const steps = Array.isArray(body.steps) ? body.steps.slice(0, 20) : [];
      const { data, error } = await supabase.from('workflows').insert({ name, description: v.optStr(body.description, 2000), steps, enabled: body.enabled !== false }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'workflows.create', 'workflows:' + data.id, true, { name });
      await activity(ctx.email, 'workflow.created', 'workflow', data.id, { name });
      return ok(res, data, 201);
    }
    if (req.method === 'PUT') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const patch = { updated_at: new Date().toISOString() };
      if (body.name !== undefined) { const s = v.str(body.name, 200); if (!s) return fail(res, 400, 'validation', 'invalid name.'); patch.name = s; }
      if (body.description !== undefined) patch.description = v.optStr(body.description, 2000);
      if (body.steps !== undefined) { if (!Array.isArray(body.steps)) return fail(res, 400, 'validation', 'steps must be an array.'); patch.steps = body.steps.slice(0, 20); }
      if (body.enabled !== undefined) patch.enabled = !!body.enabled;
      const { data, error } = await supabase.from('workflows').update(patch).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'workflows.update', 'workflows:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'workflows.delete', 'workflows');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('workflows').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'workflows.delete', 'workflows:' + id, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('workflows error:', err); return fail(res, 500, 'workflows_failed', err.message); }
}
