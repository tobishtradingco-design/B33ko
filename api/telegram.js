import supabase from './db-client.js';
import { BUILD_ID, safeEqual, cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';

const DEEPLINKS = {
  godmode: "Hi! I'm b33ko, busy as a bee. Tell me a task.",
  github: 'Send me a repo URL and what to check (audit, summarize, index).',
  cron: "Tell me what to check and how often, e.g. 'every hour check my inbox'.",
  skydive: 'Send a topic or URL for a deep-dive.',
  files: 'Tell me the file you want (doc, sheet, deck) and what goes in it.',
  home: 'Hi! What should I do?',
};

function allowedIds() {
  return (process.env.TELEGRAM_ALLOWED_IDS || '').split(',').map((s) => s.trim()).filter(Boolean);
}

async function tg(method, params) {
  const token = process.env.TELEGRAM_BOT_TOKEN || '';
  if (!token) throw new Error('TELEGRAM_BOT_TOKEN not configured');
  const r = await fetch('https://api.telegram.org/bot' + token + '/' + method, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(params) });
  return r.json().catch(() => ({}));
}

// Pure command parser (also used by parse_test; no network).
export function parseCommand(text) {
  const t = (text || '').trim();
  if (!t.startsWith('/')) return { command: 'message', arg: t.slice(0, 2000) };
  const [cmd, ...rest] = t.slice(1).split(/\s+/);
  const arg = rest.join(' ').slice(0, 2000);
  const known = ['start', 'help', 'status', 'tasks', 'task', 'approvals', 'yes', 'no'];
  if (!known.includes(cmd)) return { command: 'unknown', arg: cmd };
  return { command: cmd, arg };
}

async function handleUpdate(msg) {
  const chatId = msg && msg.chat ? String(msg.chat.id) : '';
  const fromId = msg && msg.from ? String(msg.from.id) : '';
  const allowed = allowedIds();
  if (!chatId || (!allowed.includes(chatId) && !allowed.includes(fromId))) return { handled: false, reason: 'not_allowlisted' };
  const text = (msg.text || '').trim();
  if (!text) { await tg('sendMessage', { chat_id: chatId, text: 'I only understand text commands. Try /help.' }); return { handled: true }; }
  const { command, arg } = parseCommand(text);
  const send = (s) => tg('sendMessage', { chat_id: chatId, text: s.slice(0, 4000) });
  if (command === 'start') {
    const payload = (arg || 'godmode').split(' ')[0] || 'godmode';
    await send(DEEPLINKS[payload] || DEEPLINKS.godmode);
    return { handled: true };
  }
  if (command === 'help') {
    await send('/status - system counts\n/tasks - open tasks\n/task <title> - submit a task\n/approvals - pending approvals\n/yes - approve latest (requester: someone else)\n/no - deny latest\n\nBot: @b33ko_bot');
    return { handled: true };
  }
  if (command === 'status') {
    const tc = await supabase.from('tasks').select('id', { count: 'exact', head: true }).in('status', ['draft', 'queued', 'running', 'needs_approval']);
    const jc = await supabase.from('queue_jobs').select('id', { count: 'exact', head: true }).eq('status', 'pending');
    const ac = await supabase.from('approvals').select('id', { count: 'exact', head: true }).eq('status', 'pending');
    await send('b33ko ' + BUILD_ID + '\nopen tasks: ' + (tc.count ?? '?') + '\npending jobs: ' + (jc.count ?? '?') + '\npending approvals: ' + (ac.count ?? '?'));
    await activity('telegram:' + chatId, 'telegram.status', 'telegram', chatId, {});
    return { handled: true };
  }
  if (command === 'tasks') {
    const r = await supabase.from('tasks').select('id,title,status').in('status', ['draft', 'queued', 'running', 'needs_approval']).order('id', { ascending: false }).limit(10);
    const lines = (r.data || []).map((t) => '#' + t.id + ' [' + t.status + '] ' + t.title);
    await send(lines.length ? lines.join('\n') : 'No open tasks.');
    return { handled: true };
  }
  if (command === 'task') {
    if (!arg) { await send('Usage: /task <title>'); return { handled: true }; }
    const ins = await supabase.from('tasks').insert({ title: arg.slice(0, 200), status: 'draft', created_by: 'telegram:' + chatId }).select().single();
    if (ins.error) { await send('Failed to create task.'); return { handled: true }; }
    await activity('telegram:' + chatId, 'task.created', 'task', ins.data.id, { title: arg.slice(0, 140) });
    await send('Task #' + ins.data.id + ' created as draft. Queue it from the dashboard.');
    return { handled: true };
  }
  if (command === 'approvals') {
    const r = await supabase.from('approvals').select('id,title,requested_by,created_at').eq('status', 'pending').order('id').limit(10);
    const lines = (r.data || []).map((a) => '#' + a.id + ' ' + a.title + ' (by ' + a.requested_by + ')');
    await send(lines.length ? 'Pending:\n' + lines.join('\n') + '\n\n/yes approves the oldest, /no denies it.' : 'No pending approvals.');
    return { handled: true };
  }
  if (command === 'yes' || command === 'no') {
    const r = await supabase.from('approvals').select('*').eq('status', 'pending').order('id').limit(1).maybeSingle();
    if (!r.data) { await send('No pending approvals.'); return { handled: true }; }
    const { data, error } = await supabase.from('approvals').update({ status: command === 'yes' ? 'approved' : 'denied', decided_by: 'telegram:' + chatId, decided_at: new Date().toISOString() }).eq('id', r.data.id).select().single();
    if (error) { await send('Failed to record decision.'); return { handled: true }; }
    await audit('telegram:' + chatId, 'approvals.decide', 'approvals:' + r.data.id, true, { decision: data.status });
    await activity('telegram:' + chatId, 'approval.' + data.status, 'approval', r.data.id, {});
    const taskId = r.data.payload && r.data.payload.task_id;
    if (data.status === 'denied' && taskId) {
      await supabase.from('tasks').update({ status: 'failed', result: { approval_id: r.data.id, error: 'denied via telegram' }, updated_at: new Date().toISOString() }).eq('id', taskId).eq('status', 'needs_approval');
    }
    await send('Approval #' + r.data.id + ' ' + data.status + '.');
    return { handled: true };
  }
  if (command === 'message') {
    await send('Noted. Use /task <title> to file this as a task, or /help for commands.');
    return { handled: true };
  }
  await send('Unknown command. Try /help.');
  return { handled: true };
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!(await rateLimitDurable(req, res))) return;
  // Telegram webhook: secret in query (?secret=...), compared server-side.
  if (req.query && req.query.webhook === '1') {
    if (req.method !== 'POST') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
    const expected = process.env.TELEGRAM_WEBHOOK_SECRET || '';
    const given = req.query.secret || req.headers?.['x-telegram-bot-api-secret-token'];
    if (!expected || !safeEqual(String(given || ''), expected)) {
      await audit('telegram', 'telegram.webhook', 'telegram', false, { reason: 'bad_secret' });
      return fail(res, 401, 'unauthenticated', 'Invalid webhook secret.');
    }
    if (!process.env.TELEGRAM_BOT_TOKEN) return fail(res, 503, 'unavailable', 'Bot token not configured.');
    const body = readBody(req);
    try {
      if (body.message) {
        const out = await handleUpdate(body.message);
        return ok(res, { ok: true, ...out });
      }
      return ok(res, { ok: true, handled: false });
    } catch (e) { console.error('webhook error:', e); return fail(res, 500, 'webhook_failed', 'Handler error.'); }
  }
  const ctx = await authContext(req);
  if (ctx.error || !ctx.role) return deny(res, ctx, 'telegram.read', 'telegram');
  try {
    if (req.method === 'GET') {
      const tokenSet = !!(process.env.TELEGRAM_BOT_TOKEN || '');
      const allowed = allowedIds();
      let bot = null;
      if (tokenSet && req.query.live === '1') {
        if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'telegram.live', 'telegram');
        const j = await tg('getMe', {});
        if (j.ok) bot = { username: j.result.username, id: j.result.id };
      }
      return ok(res, { bot_username: '@b33ko_bot', token_configured: tokenSet, allowlist_count: allowed.length, mode: tokenSet && allowed.length ? 'ready' : 'unavailable', live: bot, deeplinks: Object.keys(DEEPLINKS) });
    }
    const body = readBody(req);
    if (req.method === 'POST' && body.action === 'parse_test') {
      const text = v.str(body.text || '', 2000) || '';
      return ok(res, { mocked: true, input: text, parsed: parseCommand(text), note: 'Local parser only; no message was sent. MOCKED by design.' });
    }
    if (req.method === 'POST' && body.action === 'send') {
      if (!hasRole(ctx, 'admin', 'operator')) return deny(res, ctx, 'telegram.send', 'telegram');
      const chat_id = v.str(body.chat_id, 64);
      const text = v.str(body.text, 4000);
      if (!chat_id || !text) return fail(res, 400, 'validation', 'chat_id and text are required.');
      if (!(process.env.TELEGRAM_BOT_TOKEN || '')) return fail(res, 503, 'unavailable', 'TELEGRAM_BOT_TOKEN not configured. Message not sent.');
      if (!allowedIds().includes(chat_id)) {
        await audit(ctx.email, 'telegram.send', 'telegram', false, { reason: 'not_allowlisted' });
        return fail(res, 403, 'forbidden', 'Default deny: chat_id not in TELEGRAM_ALLOWED_IDS.');
      }
      const j = await tg('sendMessage', { chat_id, text });
      if (!j.ok) return fail(res, 502, 'telegram_error', 'Telegram API rejected the send: ' + JSON.stringify(j).slice(0, 300));
      await audit(ctx.email, 'telegram.send', 'telegram', true, { chat_id });
      await activity(ctx.email, 'telegram.sent', 'telegram', chat_id, { message_id: j.result && j.result.message_id });
      return ok(res, { ok: true, message_id: j.result && j.result.message_id });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('telegram error:', err); return fail(res, 500, 'telegram_failed', err.message); }
}
