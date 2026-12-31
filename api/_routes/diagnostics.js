import supabase from './db-client.js';
import dns from 'dns';
import { BUILD_ID, cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit } from './_lib.js';

const TABLES = ['agents', 'agent_memory', 'tasks', 'queue_jobs', 'schedules', 'catalog_items', 'workflows', 'activity_logs', 'integrations', 'approvals', 'diagnostics', 'app_users', 'app_settings', 'audit_logs', 'backups'];

function dnsOk(host) {
  return new Promise((resolve) => {
    dns.lookup(host, (err, addr) => resolve(err ? null : addr));
  });
}

async function httpsProbe(url, timeoutMs) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  const t0 = Date.now();
  try {
    const r = await fetch(url, { method: 'GET', signal: ctrl.signal });
    return { reachable: true, http_status: r.status, latency_ms: Date.now() - t0 };
  } catch (e) {
    return { reachable: false, error: String(e.message || e).slice(0, 200), latency_ms: Date.now() - t0 };
  } finally { clearTimeout(t); }
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'diagnostics.read', 'diagnostics');
  try {
    if (req.method === 'GET') {
      const { limit } = req.query;
      const { data, error } = await supabase.from('diagnostics').select('*').order('checked_at', { ascending: false }).limit(Math.min(Number(limit) || 100, 500));
      if (error) throw error;
      return ok(res, data);
    }
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'diagnostics.run', 'diagnostics');
    const body = readBody(req);
    if (req.method === 'POST' && (body.action || 'run') === 'run') {
      const which = v.str(body.check || 'all', 60) || 'all';
      const results = [];
      const t0 = Date.now();
      async function save(check_name, status, details) {
        const row = { check_name, status, details, checked_at: new Date().toISOString() };
        await supabase.from('diagnostics').insert(row);
        results.push(row);
      }
      if (which === 'all' || which === 'database') {
        try {
          const q0 = Date.now();
          const r = await supabase.from('agents').select('id', { head: true, count: 'exact' });
          if (r.error) throw new Error(r.error.message);
          await save('database', 'pass', { latency_ms: Date.now() - q0, note: 'supabase reachable' });
        } catch (e) { await save('database', 'fail', { error: String(e.message || e).slice(0, 300) }); }
      }
      if (which === 'all' || which === 'tables') {
        const missing = [];
        for (const t of TABLES) {
          const r = await supabase.from(t).select('id', { head: true, count: 'exact' });
          if (r.error) missing.push(t);
        }
        await save('tables', missing.length ? 'fail' : 'pass', missing.length ? { missing } : { tables: TABLES.length, note: 'all 15 tables readable' });
      }
      if (which === 'all' || which === 'env') {
        const names = ['ADMIN_API_KEY', 'ALLOWED_ORIGINS', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN', 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_ALLOWED_IDS', 'OPENROUTER_API_KEY', 'GROQ_API_KEY', 'GEMINI_API_KEY', 'OLLAMA_BASE_URL', 'CLOUDFLARE_API_TOKEN', 'CLOUDFLARE_ZONE_ID'];
        const presence = {};
        for (const n of names) presence[n] = !!(process.env[n] || '');
        await save('env_presence', 'pass', { presence, note: 'presence only; values never exposed' });
      }
      if (which === 'all' || which === 'network') {
        const targets = [
          { name: 'openrouter', host: 'openrouter.ai', url: 'https://openrouter.ai/api/v1/models' },
          { name: 'groq', host: 'api.groq.com', url: 'https://api.groq.com/openai/v1/models' },
          { name: 'gemini', host: 'generativelanguage.googleapis.com', url: 'https://generativelanguage.googleapis.com/' },
          { name: 'telegram', host: 'api.telegram.org', url: 'https://api.telegram.org/' },
          { name: 'cloudflare', host: 'api.cloudflare.com', url: 'https://api.cloudflare.com/client/v4/ips' },
        ];
        const out = {};
        for (const tg of targets) {
          const ip = await dnsOk(tg.host);
          if (!ip) { out[tg.name] = { dns: false }; continue; }
          const p = await httpsProbe(tg.url, 8000);
          out[tg.name] = { dns: true, ...p };
        }
        await save('network_reachability', 'pass', { note: 'reachability only; not authentication', targets: out });
      }
      if (which === 'all' || which === 'queue') {
        const p = await supabase.from('queue_jobs').select('id', { count: 'exact', head: true }).eq('status', 'pending');
        const d = await supabase.from('queue_jobs').select('id', { count: 'exact', head: true }).eq('status', 'dead');
        const r = await supabase.from('queue_jobs').select('id', { count: 'exact', head: true }).eq('status', 'running');
        const ap = await supabase.from('approvals').select('id', { count: 'exact', head: true }).eq('status', 'pending');
        await save('queue_depth', 'pass', { pending: p.count ?? -1, running: r.count ?? -1, dead: d.count ?? -1, approvals_pending: ap.count ?? -1 });
      }
      if (which === 'all' || which === 'build') {
        await save('build', 'pass', { build: BUILD_ID, node: process.version, time: new Date().toISOString() });
      }
      await audit(ctx.email, 'diagnostics.run', 'diagnostics', true, { check: which, ms: Date.now() - t0 });
      return ok(res, { ok: true, results });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('diagnostics error:', err); return fail(res, 500, 'diagnostics_failed', err.message); }
}
