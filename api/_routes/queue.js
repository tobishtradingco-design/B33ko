import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const STATUSES = ['pending', 'running', 'awaiting_approval', 'done', 'failed', 'dead'];
const KINDS = ['note', 'web_fetch', 'llm', 'telegram_notify'];

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'queue.read', 'queue_jobs');
  try {
    if (req.method === 'GET') {
      const { status, kind, limit } = req.query;
      let query = supabase.from('queue_jobs').select('*').order('id', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
      if (status && STATUSES.includes(status)) query = query.eq('status', status);
      if (kind) query = query.eq('kind', String(kind).slice(0, 60));
      const { data, error } = await query;
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'queue.write', 'queue_jobs');
    const body = readBody(req);
    const action = body.action || 'create';
    if (req.method === 'POST' && action === 'create') {
      const label = v.str(body.label, 200);
      const kind = v.str(body.kind || 'note', 60) || 'note';
      if (!label) return fail(res, 400, 'validation', 'label is required.');
      if (!KINDS.includes(kind)) return fail(res, 400, 'validation', 'unknown job kind.');
      const payload = body.payload == null ? {} : v.obj(body.payload);
      if (payload === undefined) return fail(res, 400, 'validation', 'payload must be an object.');
      if (kind === 'web_fetch' && !v.urlHttp(payload.url || '')) return fail(res, 400, 'validation', 'web_fetch jobs need payload.url (http/https, no credentials).');
      if (kind === 'llm' && !v.str(payload.prompt || '', 8000)) return fail(res, 400, 'validation', 'llm jobs need payload.prompt.');
      if (kind === 'telegram_notify' && (!v.str(payload.chat_id || '', 64) || !v.str(payload.text || '', 4000))) return fail(res, 400, 'validation', 'telegram_notify jobs need payload.chat_id and payload.text.');
      const max_attempts = body.max_attempts == null ? 3 : v.int(body.max_attempts, 1, 10);
      if (max_attempts === undefined) return fail(res, 400, 'validation', 'max_attempts must be 1-10.');
      const task_id = body.task_id == null ? null : v.int(body.task_id, 1, 1e9);
      let run_after = new Date().toISOString();
      if (body.delay_seconds != null) {
        const d = v.int(body.delay_seconds, 0, 86400 * 7);
        if (d === undefined) return fail(res, 400, 'validation', 'invalid delay_seconds.');
        run_after = new Date(Date.now() + d * 1000).toISOString();
      }
      const { data, error } = await supabase.from('queue_jobs').insert({ task_id, kind, label, status: 'pending', payload, max_attempts, run_after }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'queue.create', 'queue_jobs:' + data.id, true, { kind, label });
      await activity(ctx.email, 'job.queued', 'job', data.id, { kind, label });
      return ok(res, data, 201);
    }
    if (req.method === 'POST' && action === 'requeue') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const jr = await supabase.from('queue_jobs').select('*').eq('id', id).maybeSingle();
      if (!jr.data) return fail(res, 404, 'not_found', 'Job not found.');
      if (!['failed', 'dead', 'done'].includes(jr.data.status)) return fail(res, 409, 'conflict', 'Only finished/failed/dead jobs can be requeued.');
      const { data, error } = await supabase.from('queue_jobs').update({ status: 'pending', attempts: 0, last_error: null, lease_until: null, run_after: new Date().toISOString(), updated_at: new Date().toISOString() }).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'queue.requeue', 'queue_jobs:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'POST' && action === 'cancel') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { data, error } = await supabase.from('queue_jobs').update({ status: 'dead', last_error: 'cancelled by ' + ctx.email, updated_at: new Date().toISOString() }).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'queue.cancel', 'queue_jobs:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'queue.delete', 'queue_jobs');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('queue_jobs').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'queue.delete', 'queue_jobs:' + id, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('queue error:', err); return fail(res, 500, 'queue_failed', err.message); }
}
