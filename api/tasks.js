import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const STATUSES = ['draft', 'queued', 'running', 'needs_approval', 'done', 'failed', 'cancelled'];
const PRIORITIES = ['low', 'normal', 'high', 'urgent'];
const TRANSITIONS = { draft: ['queued', 'cancelled'], queued: ['running', 'cancelled', 'draft'], running: ['needs_approval', 'done', 'failed', 'cancelled'], needs_approval: ['done', 'failed', 'cancelled', 'running'], failed: ['queued', 'cancelled'], cancelled: ['draft'], done: [] };
const JOB_KINDS = ['note', 'web_fetch', 'llm', 'telegram_notify'];

// Shared enqueue helper (used by api/telegram.js for Mini App web_app_data).
// Creates a task already in 'queued' plus its pending queue job, the same rows the
// draft -> queued transition writes. idempotency_key (optional) makes a retried
// delivery return the existing task instead of queueing it twice.
export async function enqueueTask(db, { title, description = null, payload = {}, created_by, kind = 'note', idempotency_key = '' }) {
  const t = String(title || '').slice(0, 200);
  if (!t) throw new Error('title is required');
  const jobKind = JOB_KINDS.includes(kind) ? kind : 'note';
  const p = { ...(payload || {}), job_kind: jobKind };
  if (idempotency_key) {
    p.idempotency_key = String(idempotency_key).slice(0, 120);
    const ex = await db.from('tasks').select('id,status').eq('payload->>idempotency_key', p.idempotency_key).limit(1).maybeSingle();
    if (ex.data) return { task: ex.data, duplicate: true };
  }
  const ins = await db.from('tasks').insert({ title: t, description, priority: 'normal', payload: p, status: 'queued', created_by }).select().single();
  if (ins.error) throw ins.error;
  const job = await db.from('queue_jobs').insert({ task_id: ins.data.id, kind: jobKind, label: ('task #' + ins.data.id + ': ' + t).slice(0, 200), status: 'pending', payload: { ...p, task_id: ins.data.id } }).select().single();
  if (job.error) throw job.error;
  return { task: ins.data, job: job.data, duplicate: false };
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'tasks.read', 'tasks');
  try {
    if (req.method === 'GET') {
      const { id, status, agent_id, limit } = req.query;
      if (id) {
        const { data, error } = await supabase.from('tasks').select('*').eq('id', id).maybeSingle();
        if (error) throw error;
        if (!data) return fail(res, 404, 'not_found', 'Task not found.');
        const jobs = await supabase.from('queue_jobs').select('*').eq('task_id', id).order('id');
        return ok(res, { ...data, jobs: jobs.data || [] });
      }
      let query = supabase.from('tasks').select('*').order('updated_at', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
      if (status && STATUSES.includes(status)) query = query.eq('status', status);
      if (agent_id) query = query.eq('agent_id', agent_id);
      const { data, error } = await query;
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'tasks.write', 'tasks');
    const body = readBody(req);
    if (req.method === 'POST') {
      const action = body.action || 'create';
      if (action === 'create') {
        const title = v.str(body.title, 200);
        if (!title) return fail(res, 400, 'validation', 'title is required (1-200 chars).');
        const description = v.optStr(body.description, 5000);
        if (description === undefined) return fail(res, 400, 'validation', 'description must be a string.');
        const priority = v.enum(body.priority || 'normal', PRIORITIES) || 'normal';
        const agent_id = body.agent_id == null ? null : v.int(body.agent_id, 1, 1e9);
        if (body.agent_id != null && agent_id === undefined) return fail(res, 400, 'validation', 'invalid agent_id.');
        const workflow_id = body.workflow_id == null ? null : v.int(body.workflow_id, 1, 1e9);
        if (body.workflow_id != null && workflow_id === undefined) return fail(res, 400, 'validation', 'invalid workflow_id.');
        const payload = body.payload == null ? {} : v.obj(body.payload);
        if (payload === undefined) return fail(res, 400, 'validation', 'payload must be an object.');
        if (agent_id) {
          const a = await supabase.from('agents').select('id').eq('id', agent_id).maybeSingle();
          if (!a.data) return fail(res, 404, 'not_found', 'Agent not found.');
        }
        const { data, error } = await supabase.from('tasks').insert({ title, description, priority, agent_id, workflow_id, payload, status: 'draft', created_by: ctx.email }).select().single();
        if (error) throw error;
        await audit(ctx.email, 'tasks.create', 'tasks:' + data.id, true, { title });
        await activity(ctx.email, 'task.created', 'task', data.id, { title });
        return ok(res, data, 201);
      }
      if (action === 'transition') {
        const id = v.int(body.id, 1, 1e9);
        const to = v.enum(body.to, STATUSES);
        if (id === undefined || !to) return fail(res, 400, 'validation', 'id and valid to-status are required.');
        const tr = await supabase.from('tasks').select('*').eq('id', id).maybeSingle();
        const task = tr.data;
        if (!task) return fail(res, 404, 'not_found', 'Task not found.');
        if (!(TRANSITIONS[task.status] || []).includes(to)) return fail(res, 409, 'invalid_transition', 'Cannot move task from ' + task.status + ' to ' + to + '.');
        if (task.status === 'needs_approval' && to === 'done') {
          if (!task.approval_id) return fail(res, 409, 'approval_required', 'No approval is attached to this task.');
          const ap = await supabase.from('approvals').select('status').eq('id', task.approval_id).maybeSingle();
          if (!ap.data || ap.data.status !== 'approved') return fail(res, 409, 'approval_required', 'Attached approval is not approved. Default deny.');
        }
        const patch = { status: to, updated_at: new Date().toISOString() };
        if (body.result !== undefined) { const r = v.obj(body.result); if (r === undefined) return fail(res, 400, 'validation', 'result must be an object.'); patch.result = r; }
        const { data, error } = await supabase.from('tasks').update(patch).eq('id', id).select().single();
        if (error) throw error;
        if (to === 'queued') {
          const kind = JOB_KINDS.includes(task.payload && task.payload.job_kind) ? task.payload.job_kind : 'note';
          const ex = await supabase.from('queue_jobs').select('id').eq('task_id', id).in('status', ['pending', 'running', 'awaiting_approval']);
          if (!ex.data || ex.data.length === 0) {
            await supabase.from('queue_jobs').insert({ task_id: id, kind, label: ('task #' + id + ': ' + task.title).slice(0, 200), status: 'pending', payload: { ...(task.payload || {}), task_id: id } });
          }
        }
        await audit(ctx.email, 'tasks.transition', 'tasks:' + id, true, { from: task.status, to });
        await activity(ctx.email, 'task.transition', 'task', id, { from: task.status, to });
        return ok(res, data);
      }
      if (action === 'request_approval') {
        const id = v.int(body.id, 1, 1e9);
        if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
        const tr = await supabase.from('tasks').select('*').eq('id', id).maybeSingle();
        const task = tr.data;
        if (!task) return fail(res, 404, 'not_found', 'Task not found.');
        if (!['running', 'queued', 'draft'].includes(task.status)) return fail(res, 409, 'invalid_transition', 'Only draft/queued/running tasks can request approval.');
        const action_type = v.str(body.action_type || 'task_completion', 80) || 'task_completion';
        const { data: ap, error: apErr } = await supabase.from('approvals').insert({ title: ('Approve: ' + task.title).slice(0, 200), action_type, payload: { task_id: id, note: v.optStr(body.note, 1000) || '' }, requested_by: ctx.email, status: 'pending' }).select().single();
        if (apErr) throw apErr;
        await supabase.from('tasks').update({ status: 'needs_approval', approval_id: ap.id, updated_at: new Date().toISOString() }).eq('id', id);
        await audit(ctx.email, 'tasks.request_approval', 'tasks:' + id, true, { approval_id: ap.id });
        await activity(ctx.email, 'task.approval_requested', 'task', id, { approval_id: ap.id });
        const upd = await supabase.from('tasks').select('*').eq('id', id).single();
        return ok(res, { task: upd.data, approval: ap }, 201);
      }
      return fail(res, 400, 'validation', 'Unknown action.');
    }
    if (req.method === 'PUT') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const patch = { updated_at: new Date().toISOString() };
      if (body.title !== undefined) { const s = v.str(body.title, 200); if (!s) return fail(res, 400, 'validation', 'title must be 1-200 chars.'); patch.title = s; }
      if (body.description !== undefined) patch.description = v.optStr(body.description, 5000);
      if (body.priority !== undefined) { const p = v.enum(body.priority, PRIORITIES); if (!p) return fail(res, 400, 'validation', 'invalid priority.'); patch.priority = p; }
      if (body.agent_id !== undefined) patch.agent_id = body.agent_id == null ? null : v.int(body.agent_id, 1, 1e9);
      if (body.payload !== undefined) { const p = v.obj(body.payload); if (p === undefined) return fail(res, 400, 'validation', 'payload must be an object.'); patch.payload = p; }
      const { data, error } = await supabase.from('tasks').update(patch).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'tasks.update', 'tasks:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'tasks.delete', 'tasks');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      await supabase.from('queue_jobs').delete().eq('task_id', id);
      const { error } = await supabase.from('tasks').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'tasks.delete', 'tasks:' + id, true, {});
      await activity(ctx.email, 'task.deleted', 'task', id, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('tasks error:', err); return fail(res, 500, 'tasks_failed', err.message); }
}
