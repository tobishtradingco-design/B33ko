// POST /api/agent { messages: [{role:'user'|'assistant', content}] } -> live LLM reply.
// Operators and admins only. Uses server-side provider keys; nothing is fabricated on failure.
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, activity } from './_lib.js';
import { chat, askRole, runTeam } from './_llm.js';
import supabase from './db-client.js';

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'agent.chat', 'agent');
  if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'agent.chat', 'agent');
  if (req.method === 'GET') {
    const rows = await supabase.from('agents').select('id,name').eq('kind', 'role').order('id');
    return ok(res, { roles: rows.data || [] });
  }
  if (req.method !== 'POST') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  const body = readBody(req);
  const msgs = Array.isArray(body.messages) ? body.messages.slice(-12) : [];
  const clean = msgs.filter((m) => m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string')
    .map((m) => ({ role: m.role, content: m.content.slice(0, 4000) }));
  if (!clean.length || clean[clean.length - 1].role !== 'user') return fail(res, 400, 'validation', 'Send at least one user message.');
  const mode = String(body.mode || 'direct');
  let r;
  if (mode === 'team' || /^\d+$/.test(String(body.agent_id || ''))) {
    const q = clean[clean.length - 1].content;
    const rows = await supabase.from('agents').select('id,name,config').eq('kind', 'role').order('id');
    const roles = rows.data || [];
    if (mode === 'team') r = await runTeam(q, roles);
    else {
      const role = roles.find((x) => String(x.id) === String(body.agent_id));
      if (!role) return fail(res, 404, 'not_found', 'Agent role not found.');
      r = await askRole(role, q); if (r.ok) r.roles = [role.name];
    }
  } else r = await chat(clean);
  if (!r.ok) return fail(res, 503, 'unavailable', 'No AI provider answered (' + (r.detail || r.error) + ').');
  await activity(ctx.email || 'dashboard', 'agent.reply', 'agent', 'dashboard', { provider: r.provider, model: r.model });
  return ok(res, { text: r.text, provider: r.provider, model: r.model, roles: r.roles || [] });
}
