import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'memory.read', 'agent_memory');
  try {
    if (req.method === 'GET') {
      const agent_id = v.int(req.query.agent_id, 1, 1e9);
      const q = (req.query.q || '').toString().slice(0, 200).replace(/[%_]/g, '');
      let query = supabase.from('agent_memory').select('*').order('created_at', { ascending: false }).limit(200);
      if (agent_id !== undefined) query = query.eq('agent_id', agent_id);
      if (q) query = query.ilike('fact', '%' + q + '%');
      const { data, error } = await query;
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'memory.write', 'agent_memory');
    const body = readBody(req);
    if (req.method === 'POST') {
      const agent_id = v.int(body.agent_id, 1, 1e9);
      const fact = v.str(body.fact, 2000);
      if (agent_id === undefined) return fail(res, 400, 'validation', 'agent_id is required.');
      if (!fact) return fail(res, 400, 'validation', 'fact is required (1-2000 chars).');
      const { data: agent } = await supabase.from('agents').select('id').eq('id', agent_id).maybeSingle();
      if (!agent) return fail(res, 404, 'not_found', 'Agent not found.');
      const { data, error } = await supabase.from('agent_memory').insert({ agent_id, fact }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'memory.create', 'agent_memory:' + data.id, true, { agent_id });
      await activity(ctx.email, 'memory.remembered', 'agent', agent_id, { fact: fact.slice(0, 140) });
      return ok(res, data, 201);
    }
    if (req.method === 'DELETE') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('agent_memory').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'memory.delete', 'agent_memory:' + id, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('memory error:', err); return fail(res, 500, 'memory_failed', err.message); }
}
