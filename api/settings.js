import supabase from './db-client.js';
import { cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, containsSecretKey, audit } from './_lib.js';

const SECRET_NAME_RE = /(secret|token|password|passwd|api[_-]?key|private[_-]?key|webhook[_-]?secret)/i;

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'settings.read', 'app_settings');
  try {
    if (req.method === 'GET') {
      const { data, error } = await supabase.from('app_settings').select('*').order('key');
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'settings.write', 'app_settings');
    const body = readBody(req);
    if (req.method === 'POST' || req.method === 'PUT') {
      const key = v.str(body.key, 120);
      if (!key || !/^[a-z0-9_.-]{1,120}$/i.test(key)) return fail(res, 400, 'validation', 'key must match [a-z0-9_.-].');
      if (SECRET_NAME_RE.test(key)) return fail(res, 400, 'validation', 'Refused: settings must never store secrets. Use server environment variables.');
      if (body.value === undefined) return fail(res, 400, 'validation', 'value is required.');
      let value = body.value;
      try { JSON.stringify(value); } catch { return fail(res, 400, 'validation', 'value must be JSON-serializable.'); }
      if (value && typeof value === 'object') {
        const bad = containsSecretKey(value);
        if (bad) return fail(res, 400, 'validation', 'Refused: value contains secret-like key: ' + bad + '.');
      }
      const ex = await supabase.from('app_settings').select('id').eq('key', key).maybeSingle();
      if (ex.data) {
        const { data, error } = await supabase.from('app_settings').update({ value, updated_at: new Date().toISOString() }).eq('key', key).select().single();
        if (error) throw error;
        await audit(ctx.email, 'settings.update', 'app_settings:' + key, true, {});
        return ok(res, data);
      }
      const { data, error } = await supabase.from('app_settings').insert({ key, value }).select().single();
      if (error) throw error;
      await audit(ctx.email, 'settings.create', 'app_settings:' + key, true, {});
      return ok(res, data, 201);
    }
    if (req.method === 'DELETE') {
      if (['active_provider'].includes(body.key)) return fail(res, 409, 'conflict', 'This setting is required and cannot be deleted.');
      const key = v.str(body.key, 120);
      if (!key) return fail(res, 400, 'validation', 'key is required.');
      const { error } = await supabase.from('app_settings').delete().eq('key', key);
      if (error) throw error;
      await audit(ctx.email, 'settings.delete', 'app_settings:' + key, true, {});
      return ok(res, { ok: true });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('settings error:', err); return fail(res, 500, 'settings_failed', err.message); }
}
