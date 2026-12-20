import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const STATUSES = ['pending', 'approved', 'denied', 'expired'];

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'approvals.read', 'approvals');
  try {
    if (req.method === 'GET') {
      const { status, limit } = req.query;
      let query = supabase.from('approvals').select('*').order('created_at', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
      if (status && STATUSES.includes(status)) query = query.eq('status', status);
      const { data, error } = await query;
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'approvals.write', 'approvals');
    const body = readBody(req);
    if (req.method === 'POST') {
      const action = body.action || 'request';
      if (action === 'request') {
        const title = v.str(body.title, 200);
        if (!title) return fail(res, 400, 'validation', 'title is required.');
        const action_type = v.str(body.action_type || 'generic', 80) || 'generic';
        const payload = body.payload == null ? {} : v.obj(body.payload);
        if (payload === undefined) return fail(res, 400, 'validation', 'payload must be an object.');
        const { data, error } = await supabase.from('approvals').insert({ title, action_type, payload, requested_by: ctx.email, status: 'pending' }).select().single();
        if (error) throw error;
        await audit(ctx.email, 'approvals.request', 'approvals:' + data.id, true, { title });
        await activity(ctx.email, 'approval.requested', 'approval', data.id, { title });
        return ok(res, data, 201);
      }
      if (action === 'decide') {
        const id = v.int(body.id, 1, 1e9);
        const decision = v.enum(body.decision, ['approved', 'denied']);
        if (id === undefined || !decision) return fail(res, 400, 'validation', 'id and decision (approved|denied) are required.');
        const ar = await supabase.from('approvals').select('*').eq('id', id).maybeSingle();
        if (!ar.data) return fail(res, 404, 'not_found', 'Approval not found.');
        if (ar.data.status !== 'pending') return fail(res, 409, 'conflict', 'Approval is already ' + ar.data.status + '.');
        if (ar.data.requested_by === ctx.email && !hasRole(ctx, 'admin')) {
          await audit(ctx.email, 'approvals.decide', 'approvals:' + id, false, { reason: 'self_approval_denied' });
          return fail(res, 403, 'forbidden', 'Default deny: requesters cannot approve their own requests (admin override only).');
        }
        const { data, error } = await supabase.from('approvals').update({ status: decision, decided_by: ctx.email, decided_at: new Date().toISOString() }).eq('id', id).select().single();
        if (error) throw error;
        await audit(ctx.email, 'approvals.decide', 'approvals:' + id, true, { decision });
        await activity(ctx.email, 'approval.' + decision, 'approval', id, { decided_by: ctx.email });
        const taskId = ar.data.payload && ar.data.payload.task_id;
        if (decision === 'denied' && taskId) {
          await supabase.from('tasks').update({ status: 'failed', result: { approval_id: id, error: 'approval denied by ' + ctx.email }, updated_at: new Date().toISOString() }).eq('id', taskId).eq('status', 'needs_approval');
        }
        return ok(res, data);
      }
      return fail(res, 400, 'validation', 'Unknown action.');
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('approvals error:', err); return fail(res, 500, 'approvals_failed', err.message); }
}
