import supabase from './db-client.js';
import dns from 'dns';
import { safeEqual, cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

// Worker tick: runs due schedules, claims due jobs, executes them honestly.
// No background daemon exists on serverless: invoke via Vercel Cron, the
// dashboard "Run tick" button, or POST /api/worker {action:'tick'} with auth.
// Every outcome recorded is the real outcome. Nothing is simulated.

export const MAX_JOBS_PER_TICK = 5;
export const LEASE_SECONDS = 300;

function isPrivateIp(ip) {
  if (!ip) return true;
  if (ip.includes(':')) {
    const l = ip.toLowerCase();
    return l === '::1' || l.startsWith('fe80') || l.startsWith('fc') || l.startsWith('fd') || l.startsWith('::ffff:');
  }
  const p = ip.split('.').map(Number);
  if (p.length !== 4 || p.some((n) => Number.isNaN(n))) return true;
  if (p[0] === 10) return true;
  if (p[0] === 172 && p[1] >= 16 && p[1] <= 31) return true;
  if (p[0] === 192 && p[1] === 168) return true;
  if (p[0] === 127) return true;
  if (p[0] === 169 && p[1] === 254) return true;
  if (p[0] === 0) return true;
  return false;
}

function lookup(host) {
  return new Promise((resolve, reject) => {
    dns.lookup(host, { all: true }, (err, addrs) => (err ? reject(err) : resolve(addrs)));
  });
}

async function guardedFetch(rawUrl) {
  let url = rawUrl;
  for (let hop = 0; hop <= 3; hop++) {
    const u = new URL(url);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') throw new Error('blocked: only http/https allowed');
    if (u.username || u.password) throw new Error('blocked: credentials in URL');
    const host = u.hostname.toLowerCase();
    if (host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.internal') || host.endsWith('.local')) throw new Error('blocked: non-public host');
    let addrs;
    try { addrs = await lookup(host); } catch { throw new Error('blocked: DNS resolution failed for ' + host); }
    if (!addrs.length || addrs.some((a) => isPrivateIp(a.address))) throw new Error('blocked: host resolves to non-public address');
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 12000);
    let resp;
    try {
      resp = await fetch(url, { redirect: 'manual', signal: ctrl.signal, headers: { 'user-agent': 'b33ko-ops-worker/1.0' } });
    } finally { clearTimeout(timer); }
    if (resp.status >= 300 && resp.status < 400 && resp.headers.get('location')) {
      url = new URL(resp.headers.get('location'), url).toString();
      continue;
    }
    const buf = Buffer.from(await resp.arrayBuffer());
    const truncated = buf.length > 200 * 1024;
    const text = buf.slice(0, 200 * 1024).toString('utf8');
    const titleMatch = text.match(/<title[^>]*>([^<]{1,300})<\/title>/i);
    const stripped = text.replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    return { url, http_status: resp.status, bytes: buf.length, truncated, title: titleMatch ? titleMatch[1].trim() : null, chars: stripped.length, excerpt: stripped.slice(0, 2000) };
  }
  throw new Error('blocked: too many redirects');
}

async function executeJob(job) {
  const payload = job.payload || {};
  if (job.kind === 'note') {
    return { ok: true, result: { recorded: true, note: (payload.note || job.label || '').slice(0, 2000), at: new Date().toISOString() } };
  }
  if (job.kind === 'web_fetch') {
    const url = v.urlHttp(payload.url || '');
    if (!url) return { ok: false, error: 'invalid payload.url' };
    try {
      const r = await guardedFetch(url);
      return { ok: true, result: { kind: 'web_fetch', ...r } };
    } catch (e) { return { ok: false, error: String(e.message || e).slice(0, 500) }; }
  }
  if (job.kind === 'llm') {
    const key = process.env.OPENROUTER_API_KEY || '';
    const groq = process.env.GROQ_API_KEY || '';
    const gemini = process.env.GEMINI_API_KEY || '';
    if (!key && !groq && !gemini) return { ok: false, error: 'unavailable: no live provider credential configured (OPENROUTER_API_KEY / GROQ_API_KEY / GEMINI_API_KEY). Job not executed; nothing was fabricated.' };
    const prompt = (payload.prompt || '').slice(0, 8000);
    if (!prompt) return { ok: false, error: 'invalid payload.prompt' };
    const model = (payload.model || 'auto').slice(0, 120);
    try {
      if (key) {
        const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), 45000);
        try {
          const r = await fetch('https://openrouter.ai/api/v1/chat/completions', { method: 'POST', signal: ctrl.signal, headers: { 'content-type': 'application/json', authorization: 'Bearer ' + key }, body: JSON.stringify({ model: payload.model || 'openrouter/auto', messages: [{ role: 'user', content: prompt }], max_tokens: 800 }) });
          const j = await r.json().catch(() => ({}));
          if (!r.ok) return { ok: false, error: 'openrouter http ' + r.status + ': ' + JSON.stringify(j).slice(0, 400) };
          const text = j.choices && j.choices[0] && j.choices[0].message ? j.choices[0].message.content : '';
          return { ok: true, result: { kind: 'llm', provider: 'openrouter', model: j.model || model, text: String(text || '').slice(0, 8000) } };
        } finally { clearTimeout(t); }
      }
      if (groq) {
        const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), 45000);
        try {
          const r = await fetch('https://api.groq.com/openai/v1/chat/completions', { method: 'POST', signal: ctrl.signal, headers: { 'content-type': 'application/json', authorization: 'Bearer ' + groq }, body: JSON.stringify({ model: payload.model || process.env.GROQ_MODEL || 'openai/gpt-oss-20b', messages: [{ role: 'user', content: prompt }], max_tokens: 800 }) });
          const j = await r.json().catch(() => ({}));
          if (!r.ok) return { ok: false, error: 'groq http ' + r.status + ': ' + JSON.stringify(j).slice(0, 400) };
          const text = j.choices && j.choices[0] && j.choices[0].message ? j.choices[0].message.content : '';
          return { ok: true, result: { kind: 'llm', provider: 'groq', model: j.model || model, text: String(text || '').slice(0, 8000) } };
        } finally { clearTimeout(t); }
      }
      const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), 45000);
      try {
        const gm = payload.model || 'gemini-2.0-flash';
        const r = await fetch('https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(gm) + ':generateContent?key=' + encodeURIComponent(gemini), { method: 'POST', signal: ctrl.signal, headers: { 'content-type': 'application/json' }, body: JSON.stringify({ contents: [{ parts: [{ text: prompt }] }], generationConfig: { maxOutputTokens: 800 } }) });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) return { ok: false, error: 'gemini http ' + r.status + ': ' + JSON.stringify(j).slice(0, 400) };
        const parts = j.candidates && j.candidates[0] && j.candidates[0].content ? j.candidates[0].content.parts : [];
        const text = (parts || []).map((p) => p.text || '').join('');
        return { ok: true, result: { kind: 'llm', provider: 'gemini', model: gm, text: text.slice(0, 8000) } };
      } finally { clearTimeout(t); }
    } catch (e) { return { ok: false, error: 'provider call failed: ' + String(e.message || e).slice(0, 400) }; }
  }
  if (job.kind === 'telegram_notify') {
    const token = process.env.TELEGRAM_BOT_TOKEN || '';
    if (!token) return { ok: false, error: 'unavailable: TELEGRAM_BOT_TOKEN not configured. Notification not sent.' };
    const allowed = (process.env.TELEGRAM_ALLOWED_IDS || '').split(',').map((s) => s.trim()).filter(Boolean);
    const chatId = String(payload.chat_id || '');
    if (!chatId || !allowed.includes(chatId)) return { ok: false, error: 'denied: chat_id is not in TELEGRAM_ALLOWED_IDS. Default deny.' };
    if (payload.approval_id) {
      const ap = await supabase.from('approvals').select('status').eq('id', payload.approval_id).maybeSingle();
      if (!ap.data || ap.data.status !== 'approved') {
        await supabase.from('queue_jobs').update({ status: 'awaiting_approval', updated_at: new Date().toISOString() }).eq('id', job.id);
        return { ok: false, held: true, error: 'held: approval #' + payload.approval_id + ' is not approved.' };
      }
    }
    try {
      const r = await fetch('https://api.telegram.org/bot' + token + '/sendMessage', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ chat_id: chatId, text: String(payload.text || '').slice(0, 4000) }) });
      const j = await r.json().catch(() => ({}));
      if (!j.ok) return { ok: false, error: 'telegram api error: ' + JSON.stringify(j).slice(0, 400) };
      return { ok: true, result: { kind: 'telegram_notify', message_id: j.result && j.result.message_id } };
    } catch (e) { return { ok: false, error: 'telegram send failed: ' + String(e.message || e).slice(0, 400) }; }
  }
  return { ok: false, error: 'unknown job kind: ' + job.kind };
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  // Vercel Cron calls GET with Authorization: Bearer <CRON_SECRET>. Fails closed when unset.
  const cronSecret = process.env.CRON_SECRET || '';
  const isCron = req.method === 'GET' && !!cronSecret && safeEqual(String(req.headers.authorization || ''), 'Bearer ' + cronSecret);
  let ctx = { email: 'cron', role: 'system' };
  if (!isCron) {
    ctx = await authContext(req);
    if (ctx.error || !ctx.role) return deny(res, ctx, 'worker.tick', 'queue_jobs');
    if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'worker.tick', 'queue_jobs');
    if (req.method !== 'POST') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  }
  const body = isCron ? { action: 'tick' } : readBody(req);
  if ((body.action || 'tick') !== 'tick') return fail(res, 400, 'validation', 'Unknown action.');
  const summary = { schedules_run: 0, jobs_claimed: 0, jobs_done: 0, jobs_failed: 0, jobs_held: 0, leases_released: 0, errors: [] };
  try {
    const now = new Date().toISOString();
    const rel = await supabase.from('queue_jobs').select('id').eq('status', 'running').lt('lease_until', now);
    for (const r of rel.data || []) {
      await supabase.from('queue_jobs').update({ status: 'pending', lease_until: null, updated_at: now }).eq('id', r.id).eq('status', 'running');
      summary.leases_released += 1;
    }
    const due = await supabase.from('schedules').select('*').eq('enabled', true).lte('next_run_at', now);
    for (const s of due.data || []) {
      try {
        const tpl = s.task_template || {};
        const title = (tpl.title || s.name).slice(0, 200);
        const ins = await supabase.from('tasks').insert({ title, description: (tpl.description || 'Created by schedule #' + s.id).slice(0, 5000), priority: ['low', 'normal', 'high', 'urgent'].includes(tpl.priority) ? tpl.priority : 'normal', agent_id: tpl.agent_id || null, payload: { ...(tpl.payload || {}), schedule_id: s.id }, status: 'queued', created_by: 'scheduler' }).select().single();
        if (!ins.error && ins.data) {
          const kind = ['note', 'web_fetch', 'llm', 'telegram_notify'].includes(tpl.job_kind) ? tpl.job_kind : 'note';
          await supabase.from('queue_jobs').insert({ task_id: ins.data.id, kind, label: ('schedule #' + s.id + ': ' + title).slice(0, 200), status: 'pending', payload: { ...((tpl.payload) || {}), task_id: ins.data.id, schedule_id: s.id } });
        }
        const next = new Date(Date.now() + Math.max(1, s.interval_minutes) * 60000).toISOString();
        await supabase.from('schedules').update({ last_run_at: now, next_run_at: next }).eq('id', s.id);
        summary.schedules_run += 1;
        await activity('scheduler', 'schedule.fired', 'schedule', s.id, { task_id: ins.data ? ins.data.id : null });
      } catch (e) { summary.errors.push('schedule #' + s.id + ': ' + String(e.message || e).slice(0, 200)); }
    }
    const cand = await supabase.from('queue_jobs').select('*').eq('status', 'pending').lte('run_after', now).order('id').limit(MAX_JOBS_PER_TICK);
    for (const job of cand.data || []) {
      const leaseUntil = new Date(Date.now() + LEASE_SECONDS * 1000).toISOString();
      const claim = await supabase.from('queue_jobs').update({ status: 'running', attempts: (job.attempts || 0) + 1, lease_until: leaseUntil, updated_at: now }).eq('id', job.id).eq('status', 'pending').select().maybeSingle();
      if (!claim.data) continue;
      summary.jobs_claimed += 1;
      const out = await executeJob(claim.data);
      if (out.ok) {
        await supabase.from('queue_jobs').update({ status: 'done', result: out.result, last_error: null, lease_until: null, updated_at: new Date().toISOString() }).eq('id', job.id);
        summary.jobs_done += 1;
        await activity('worker', 'job.done', 'job', job.id, { kind: job.kind });
        if (job.task_id) {
          const t = await supabase.from('tasks').select('status').eq('id', job.task_id).maybeSingle();
          if (t.data && ['queued', 'running'].includes(t.data.status)) {
            await supabase.from('tasks').update({ status: 'done', result: { job_id: job.id, ...(out.result || {}) }, updated_at: new Date().toISOString() }).eq('id', job.task_id);
          }
        }
      } else if (out.held) {
        summary.jobs_held += 1;
        await activity('worker', 'job.held', 'job', job.id, { reason: out.error });
      } else {
        const attempts = (claim.data.attempts || 0);
        const maxed = attempts >= (claim.data.max_attempts || 3);
        await supabase.from('queue_jobs').update({ status: maxed ? 'dead' : 'failed', last_error: out.error, lease_until: null, run_after: maxed ? claim.data.run_after : new Date(Date.now() + attempts * 60000).toISOString(), updated_at: new Date().toISOString() }).eq('id', job.id);
        summary.jobs_failed += 1;
        await activity('worker', maxed ? 'job.dead' : 'job.failed', 'job', job.id, { error: (out.error || '').slice(0, 300), attempts });
        if (maxed && job.task_id) {
          const t = await supabase.from('tasks').select('status').eq('id', job.task_id).maybeSingle();
          if (t.data && ['queued', 'running'].includes(t.data.status)) {
            await supabase.from('tasks').update({ status: 'failed', result: { job_id: job.id, error: out.error }, updated_at: new Date().toISOString() }).eq('id', job.task_id);
          }
        }
      }
    }
    await audit(ctx.email, 'worker.tick', 'queue_jobs', true, summary);
    return ok(res, { ok: true, ...summary });
  } catch (err) { console.error('worker error:', err); return fail(res, 500, 'worker_failed', err.message); }
}
