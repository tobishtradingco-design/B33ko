import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, containsSecretKey, audit, activity } from './_lib.js';

const MODES = ['live', 'mock', 'unavailable'];

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'integrations.read', 'integrations');
  try {
    if (req.method === 'GET') {
      const { data, error } = await supabase.from('integrations').select('*').order('name');
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'integrations.write', 'integrations');
    const body = readBody(req);
    if (req.method === 'POST' && body.action === 'probe') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const ir = await supabase.from('integrations').select('*').eq('id', id).maybeSingle();
      if (!ir.data) return fail(res, 404, 'not_found', 'Integration not found.');
      const integ = ir.data;
      const t0 = Date.now();
      let mode = 'unavailable';
      let note = '';
      if (integ.provider === 'telegram') {
        const token = process.env.TELEGRAM_BOT_TOKEN || '';
        const allowed = (process.env.TELEGRAM_ALLOWED_IDS || '').trim();
        if (!token || !allowed) { note = 'missing server credential: TELEGRAM_BOT_TOKEN and/or TELEGRAM_ALLOWED_IDS not set'; }
        else {
          try {
            const r = await fetch('https://api.telegram.org/bot' + token + '/getMe');
            const j = await r.json().catch(() => ({}));
            if (j.ok) { mode = 'live'; note = 'getMe ok: @' + ((j.result && j.result.username) || '?'); }
            else note = 'telegram rejected token (getMe failed)';
          } catch (e) { note = 'network error: ' + String(e.message || e).slice(0, 200); }
        }
      } else if (integ.provider === 'ollama') {
        const base = (process.env.OLLAMA_BASE_URL || '').replace(/\/$/, '');
        if (!base) note = 'OLLAMA_BASE_URL not set (local model endpoint unconfigured)';
        else {
          try {
            const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), 10000);
            try {
              const r = await fetch(base + '/api/tags', { signal: ctrl.signal });
              if (r.ok) { mode = 'live'; note = 'ollama /api/tags reachable'; }
              else note = 'ollama http ' + r.status;
            } finally { clearTimeout(t); }
          } catch (e) { note = 'unreachable: ' + String(e.message || e).slice(0, 200); }
        }
      } else if (['openrouter', 'groq', 'gemini'].includes(integ.provider)) {
        const envKey = integ.provider === 'openrouter' ? 'OPENROUTER_API_KEY' : integ.provider === 'groq' ? 'GROQ_API_KEY' : 'GEMINI_API_KEY';
        if (!process.env[envKey]) note = 'missing server credential: ' + envKey + ' not set';
        else {
          const r = await probeProviderModelList(integ.provider);
          mode = r.live ? 'live' : 'unavailable';
          note = r.note;
        }
      } else if (integ.provider === 'cloudflare') {
        const zone = process.env.CLOUDFLARE_ZONE_ID || '';
        const cftoken = process.env.CLOUDFLARE_API_TOKEN || '';
        if (!zone || !cftoken) note = 'missing server credentials: CLOUDFLARE_ZONE_ID / CLOUDFLARE_API_TOKEN not set';
        else {
          try {
            const r = await fetch('https://api.cloudflare.com/client/v4/zones/' + encodeURIComponent(zone), { headers: { authorization: 'Bearer ' + cftoken } });
            if (r.ok) { mode = 'live'; note = 'cloudflare zone readable'; }
            else note = 'cloudflare http ' + r.status;
          } catch (e) { note = 'network error: ' + String(e.message || e).slice(0, 200); }
        }
      } else {
        note = 'no probe implemented for provider ' + integ.provider + '; marked by operator only';
        mode = integ.mode;
      }
      const latency = Date.now() - t0;
      const last_result = (mode === 'live' ? 'LIVE' : 'UNAVAILABLE') + ' ' + new Date().toISOString() + ' (' + latency + 'ms): ' + note;
      await supabase.from('integrations').update({ mode, last_check_at: new Date().toISOString(), last_result: last_result.slice(0, 1000), updated_at: new Date().toISOString() }).eq('id', id);
      await audit(ctx.email, 'integrations.probe', 'integrations:' + id, true, { mode, latency_ms: latency });
      await activity(ctx.email, 'integration.probed', 'integration', id, { mode });
      const upd = await supabase.from('integrations').select('*').eq('id', id).single();
      return ok(res, upd.data);
    }
    if (req.method === 'POST') {
      const name = v.str(body.name, 160);
      const provider = v.str(body.provider || '', 80);
      if (!name || !provider) return fail(res, 400, 'validation', 'name and provider are required.');
      const kind = v.str(body.kind || 'provider', 60) || 'provider';
      const mode = v.enum(body.mode || 'unavailable', MODES) || 'unavailable';
      const config = body.config == null ? {} : v.obj(body.config);
      if (config === undefined) return fail(res, 400, 'validation', 'config must be an object.');
      const bad = containsSecretKey(config);
      if (bad) return fail(res, 400, 'validation', 'config must not contain secrets (rejected key: ' + bad + '). Credentials live in server env only.');
      const { data, error } = await supabase.from('integrations').insert({ name, kind, provider, mode, config }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'integrations.create', 'integrations:' + data.id, true, { name });
      return ok(res, data, 201);
    }
    if (req.method === 'PUT') {
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const patch = { updated_at: new Date().toISOString() };
      if (body.name !== undefined) { const s = v.str(body.name, 160); if (!s) return fail(res, 400, 'validation', 'invalid name.'); patch.name = s; }
      if (body.mode !== undefined) {
        if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'integrations.set_mode', 'integrations');
        const m = v.enum(body.mode, MODES);
        if (!m) return fail(res, 400, 'validation', 'invalid mode.');
        if (m === 'live') return fail(res, 409, 'conflict', 'mode=live can only be set by a passing probe, never manually.');
        patch.mode = m;
      }
      if (body.config !== undefined) {
        const c = v.obj(body.config);
        if (c === undefined) return fail(res, 400, 'validation', 'config must be an object.');
        const bad = containsSecretKey(c);
        if (bad) return fail(res, 400, 'validation', 'config must not contain secrets (rejected key: ' + bad + ').');
        patch.config = c;
      }
      const { data, error } = await supabase.from('integrations').update(patch).eq('id', id).select().single();
      if (error) throw error;
      await audit(ctx.email, 'integrations.update', 'integrations:' + id, true, {});
      return ok(res, data);
    }
    if (req.method === 'DELETE') {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'integrations.delete', 'integrations');
      const id = v.int(body.id, 1, 1e9);
      if (id === undefined) return fail(res, 400, 'validation', 'id is required.');
      const { error } = await supabase.from('integrations').delete().eq('id', id);
      if (error) throw error;
      await audit(ctx.email, 'integrations.delete', 'integrations:' + id, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('integrations error:', err); return fail(res, 500, 'integrations_failed', err.message); }
}

async function probeProviderModelList(provider) {
  try {
    if (provider === 'openrouter') {
      const r = await fetch('https://openrouter.ai/api/v1/models', { headers: { authorization: 'Bearer ' + process.env.OPENROUTER_API_KEY } });
      return r.ok ? { live: true, note: 'openrouter /models ok' } : { live: false, note: 'openrouter http ' + r.status };
    }
    if (provider === 'groq') {
      const r = await fetch('https://api.groq.com/openai/v1/models', { headers: { authorization: 'Bearer ' + process.env.GROQ_API_KEY } });
      return r.ok ? { live: true, note: 'groq /models ok' } : { live: false, note: 'groq http ' + r.status };
    }
    const r = await fetch('https://generativelanguage.googleapis.com/v1beta/models?key=' + encodeURIComponent(process.env.GEMINI_API_KEY));
    return r.ok ? { live: true, note: 'gemini /models ok' } : { live: false, note: 'gemini http ' + r.status };
  } catch (e) { return { live: false, note: 'network error: ' + String(e.message || e).slice(0, 200) }; }
}
