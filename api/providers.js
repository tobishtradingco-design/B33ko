import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit } from './_lib.js';

const PROVIDERS = ['ollama', 'openrouter', 'groq', 'gemini'];
const ENV_FOR = { ollama: 'OLLAMA_BASE_URL', openrouter: 'OPENROUTER_API_KEY', groq: 'GROQ_API_KEY', gemini: 'GEMINI_API_KEY' };

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'providers.read', 'providers');
  try {
    if (req.method === 'GET') {
      const integ = await supabase.from('integrations').select('*').in('provider', PROVIDERS);
      const byProvider = {};
      for (const r of integ.data || []) byProvider[r.provider] = r;
      const activeRow = await supabase.from('app_settings').select('value').eq('key', 'active_provider').maybeSingle();
      const active = activeRow.data && typeof activeRow.data.value === 'string' ? activeRow.data.value : 'ollama';
      const order = ['ollama', 'openrouter', 'groq', 'gemini'];
      const providers = order.map((p) => ({
        provider: p,
        credential_env: ENV_FOR[p],
        credential_configured: !!(process.env[ENV_FOR[p]] || ''),
        mode: (byProvider[p] && byProvider[p].mode) || 'unavailable',
        last_check_at: (byProvider[p] && byProvider[p].last_check_at) || null,
        last_result: (byProvider[p] && byProvider[p].last_result) || null,
        active: active === p,
      }));
      return ok(res, { active_provider: active, fallback_order: order, providers });
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'providers.write', 'providers');
    const body = readBody(req);
    if (req.method === 'POST' && body.action === 'set_active') {
      const p = v.enum(body.provider, PROVIDERS);
      if (!p) return fail(res, 400, 'validation', 'valid provider is required.');
      const ex = await supabase.from('app_settings').select('id').eq('key', 'active_provider').maybeSingle();
      if (ex.data) await supabase.from('app_settings').update({ value: JSON.stringify(p), updated_at: new Date().toISOString() }).eq('key', 'active_provider');
      else await supabase.from('app_settings').insert({ key: 'active_provider', value: JSON.stringify(p) });
      await audit(ctx.email, 'providers.set_active', 'providers', true, { provider: p });
      return ok(res, { ok: true, active_provider: p });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('providers error:', err); return fail(res, 500, 'providers_failed', err.message); }
}
