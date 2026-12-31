import crypto from 'node:crypto';
import { readFileSync } from 'node:fs';
import supabase from './db-client.js';
import { BUILD_ID, safeEqual, cors, ok, fail, rateLimitDurable, authContext, deny, hasRole, readBody, v, audit, activity } from './_lib.js';
import { enqueueTask } from './tasks.js';
import { chat, askRole, runTeam } from './_llm.js';
import { loadIndex, search as searchKnowledge } from './knowledge.js';

const DEEPLINKS = {
  godmode: "Hi! I'm b33ko, busy as a bee. Tell me a task.",
  github: 'Send me a repo URL and what to check (audit, summarize, index).',
  cron: "Tell me what to check and how often, e.g. 'every hour check my inbox'.",
  skydive: 'Send a topic or URL for a deep-dive.',
  files: 'Tell me the file you want (doc, sheet, deck) and what goes in it.',
  home: 'Hi! What should I do?',
};

// ---------------------------------------------------------------------------
// Telegram Mini App initData (WebApp.initData) verification.
// secret = HMAC_SHA256(key="WebAppData", msg=bot_token)
// hash   = hex HMAC_SHA256(key=secret, msg=data_check_string)
// data_check_string = sorted "key=value" pairs (hash removed) joined by "\n".
// Mirrors hark-open/agent/integrations/telegram_webapp.py. Default deny.
// ---------------------------------------------------------------------------
export const WEBAPP_MAX_AGE_SECONDS = 24 * 3600;

export function verifyInitData(initData, botToken, nowSeconds = Date.now() / 1000, maxAge = WEBAPP_MAX_AGE_SECONDS) {
  if (!botToken) return { ok: false, error: 'TELEGRAM_BOT_TOKEN not configured' };
  if (typeof initData !== 'string' || !initData || initData.length > 8192) return { ok: false, error: 'initData missing or too long' };
  const params = new URLSearchParams(initData);
  const fields = {};
  for (const [k, val] of params) {
    if (Object.prototype.hasOwnProperty.call(fields, k)) return { ok: false, error: 'duplicate initData keys' };
    fields[k] = val;
  }
  const given = fields.hash || '';
  delete fields.hash;
  if (!/^[0-9a-f]{64}$/.test(given)) return { ok: false, error: 'initData has no hash' };
  const check = Object.keys(fields).sort().map((k) => k + '=' + fields[k]).join('\n');
  const secret = crypto.createHmac('sha256', 'WebAppData').update(botToken).digest();
  const want = crypto.createHmac('sha256', secret).update(check).digest('hex');
  if (!crypto.timingSafeEqual(Buffer.from(want, 'hex'), Buffer.from(given, 'hex'))) return { ok: false, error: 'initData HMAC mismatch' };
  const auth = Number(fields.auth_date);
  if (!/^\d{1,12}$/.test(fields.auth_date || '')) return { ok: false, error: 'initData has no auth_date' };
  if (nowSeconds - auth > maxAge || auth - nowSeconds > 300) return { ok: false, error: 'initData is stale' };
  let user = null;
  if (fields.user) {
    try { user = JSON.parse(fields.user); } catch { return { ok: false, error: 'initData user is not JSON' }; }
  }
  return { ok: true, fields, user };
}

// Test helper: build a correctly signed initData string.
export function signInitData(fields, botToken) {
  const check = Object.keys(fields).sort().map((k) => k + '=' + fields[k]).join('\n');
  const secret = crypto.createHmac('sha256', 'WebAppData').update(botToken).digest();
  const hash = crypto.createHmac('sha256', secret).update(check).digest('hex');
  return new URLSearchParams({ ...fields, hash }).toString();
}

const SKILL_NAME_RE = /^[\w .:/()+&'-]{1,120}$/;

// Pure handler for message.web_app_data. deps.enqueue({title, description, payload,
// created_by, idempotency_key}) -> { task }; returns { ok, reply, ... }.
export async function handleWebAppData(msg, deps = {}) {
  const botToken = deps.botToken ?? process.env.TELEGRAM_BOT_TOKEN ?? '';
  const allowed = (deps.allowed ?? allowedIds()).map(String);
  if (!allowed.length) return { ok: false, reply: 'Not queued: TELEGRAM_ALLOWED_IDS is empty (default deny).' };
  let data;
  try { data = JSON.parse((msg.web_app_data && msg.web_app_data.data) || ''); } catch { return { ok: false, reply: 'Not queued: web_app_data is not JSON.' }; }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return { ok: false, reply: 'Not queued: web_app_data must be an object.' };
  const init = typeof data.initData === 'string' ? data.initData : '';
  delete data.initData;
  const ver = verifyInitData(init, botToken, deps.now ? deps.now() : Date.now() / 1000);
  if (!ver.ok) return { ok: false, reply: 'Not queued: ' + ver.error + '.' };
  const uid = ver.user && Number.isInteger(ver.user.id) ? String(ver.user.id) : '';
  if (!uid || !allowed.includes(uid)) return { ok: false, reply: 'Not queued: user not on the owner allow-list.' };
  const sender = msg.from && msg.from.id != null ? String(msg.from.id) : '';
  if (sender !== uid) return { ok: false, reply: 'Not queued: initData user does not match the sender.' };
  const skill = typeof data.skill === 'string' ? data.skill.trim() : '';
  if (!SKILL_NAME_RE.test(skill)) return { ok: false, reply: 'Not queued: skill name missing or invalid.' };
  const prompt = typeof data.prompt === 'string' ? data.prompt.slice(0, 4000) : '';
  const idem = 'tgwa-' + crypto.createHash('sha256').update([uid, ver.fields.auth_date, ver.fields.query_id || '', skill, prompt].join('|')).digest('hex').slice(0, 32);
  const enqueue = deps.enqueue || ((args) => enqueueTask(supabase, args));
  const out = await enqueue({ title: ('Run skill: ' + skill).slice(0, 200), description: prompt || null, payload: { source: 'telegram_webapp', skill, user_id: uid }, created_by: 'telegram:' + uid, idempotency_key: idem });
  const id = out && out.task ? out.task.id : '?';
  return { ok: true, task_id: id, duplicate: !!(out && out.duplicate), reply: (out && out.duplicate ? 'Already queued' : 'Queued') + " skill '" + skill + "' as task #" + id + '.' };
}

// /start skill_<id> deep links answer with the skill's catalog description.
let SKILLS = null;
export function loadSkills() {
  if (!SKILLS) {
    try {
      const raw = JSON.parse(readFileSync(new URL('../../skills/catalog.json', import.meta.url), 'utf8'));
      SKILLS = Array.isArray(raw) ? raw : (raw.skills || []);
    } catch { SKILLS = []; }
  }
  return SKILLS;
}

export function skillDeepLink(payload, skills = loadSkills()) {
  const m = /^skill_([A-Za-z0-9_-]{1,58})$/.exec(payload || '');
  if (!m) return null;
  const s = skills.find((x) => x && x.id === m[1]);
  if (!s) return 'Unknown skill "' + m[1] + '". Send /help for commands.';
  const desc = String(s.description || '').slice(0, 1500);
  const status = s.status ? ' [' + String(s.status).slice(0, 40) + ']' : '';
  return (String(s.name || s.id).slice(0, 120) + status + '\n' + desc + '\n\nTell me what you want done and I will file it as a task.').slice(0, 4000);
}

function allowedIds() {
  return (process.env.TELEGRAM_ALLOWED_IDS || '').split(',').map((s) => s.trim()).filter(Boolean);
}

async function tg(method, params) {
  const token = process.env.TELEGRAM_BOT_TOKEN || '';
  if (!token) throw new Error('TELEGRAM_BOT_TOKEN not configured');
  const r = await fetch('https://api.telegram.org/bot' + token + '/' + method, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(params) });
  return r.json().catch(() => ({}));
}

const HELP_TEXT = [
  'General: /status, /capabilities, /tools, /integrations',
  'Tasks: /task <title>, /tasks, /status <id>, /report <id>, /cancel <id>, /priority <id> <critical|high|normal|low>',
  'Approvals: /approvals, /approve <id>, /reject <id> (/yes, /no act on the oldest)',
  'Research and knowledge: /research <topic>, /knowledge <query>',
  'Projects and dev: /project <name>, /build <objective>, /test, /audit, /sources <id>',
  'Knowledge: /learn <information>',
  'Automation: /automations, /schedule every <N> <min|h|d> <instruction>, /monitor <url>, /tick, /history',
  'Team: /roles, /ask <role> <question>, /team <objective>',
  'Or just type a message to talk to the B33KO agent.',
  '', 'Bot: @Be3ko_bot',
].join('\n');

async function taskReport(id, send) {
  const r = await supabase.from('tasks').select('id,title,status,priority,result,created_at,updated_at').eq('id', Number(id)).maybeSingle();
  if (!r.data) { await send('Task #' + id + ' not found.'); return { handled: true }; }
  const t = r.data;
  const res = t.result ? JSON.stringify(t.result).slice(0, 800) : 'none yet';
  await send('Task #' + t.id + ': ' + t.title + '\nStatus: ' + t.status + '\nPriority: ' + String(t.priority || 'normal').toUpperCase() + '\nCreated: ' + String(t.created_at).slice(0, 16) + '\nUpdated: ' + String(t.updated_at).slice(0, 16) + '\nResult: ' + res);
  return { handled: true };
}

// Pure command parser (also used by parse_test; no network).
export function parseCommand(text) {
  const t = (text || '').trim();
  if (!t.startsWith('/')) return { command: 'message', arg: t.slice(0, 2000) };
  const [cmd, ...rest] = t.slice(1).split(/\s+/);
  const arg = rest.join(' ').slice(0, 2000);
  const known = ['start', 'help', 'status', 'tasks', 'task', 'approvals', 'yes', 'no', 'approve', 'reject', 'cancel', 'priority', 'report',
    'capabilities', 'tools', 'integrations', 'research', 'knowledge', 'automations', 'history',
    'sources', 'project', 'build', 'test', 'audit', 'learn', 'schedule', 'monitor', 'tick', 'team', 'ask', 'roles'];
  if (!known.includes(cmd)) return { command: 'unknown', arg: cmd };
  return { command: cmd, arg };
}

export async function handleUpdate(msg, deps = {}) {
  const chatId = msg && msg.chat ? String(msg.chat.id) : '';
  const fromId = msg && msg.from ? String(msg.from.id) : '';
  const allowed = deps.allowed ?? allowedIds();
  if (!chatId || (!allowed.includes(chatId) && !allowed.includes(fromId))) return { handled: false, reason: 'not_allowlisted' };
  const send = deps.send || ((s) => tg('sendMessage', { chat_id: chatId, text: s.slice(0, 4000) }));
  if (msg.web_app_data) {
    const r = await handleWebAppData(msg, { ...deps, allowed });
    await send(r.reply);
    if (r.ok && !deps.enqueue) await activity('telegram:' + fromId, 'task.created', 'task', r.task_id, { source: 'telegram_webapp' });
    return { handled: true, web_app_data: r.ok ? 'queued' : 'refused', task_id: r.task_id };
  }
  const text = (msg.text || '').trim();
  if (!text) { await send('I only understand text commands. Try /help.'); return { handled: true }; }
  const { command, arg } = parseCommand(text);
  if (command === 'start') {
    const payload = (arg || 'godmode').split(' ')[0] || 'godmode';
    const skillReply = skillDeepLink(payload, deps.skills);
    await send(skillReply || DEEPLINKS[payload] || DEEPLINKS.godmode);
    return { handled: true, deeplink: skillReply ? 'skill' : payload };
  }
  if (command === 'help') {
    await send(HELP_TEXT);
    return { handled: true };
  }
  if (command === 'status' && /^\d+$/.test(arg)) return taskReport(arg, send);
  if (command === 'report') { if (!/^\d+$/.test(arg)) { await send('Usage: /report <task_id>'); return { handled: true }; } return taskReport(arg, send); }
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
  if (command === 'approve' || command === 'reject') {
    if (!/^\d+$/.test(arg)) { await send('Usage: /' + command + ' <approval_id>'); return { handled: true }; }
  }
  if (command === 'yes' || command === 'no' || command === 'approve' || command === 'reject') {
    const yes = command === 'yes' || command === 'approve';
    let q = supabase.from('approvals').select('*').eq('status', 'pending');
    if (/^\d+$/.test(arg)) q = q.eq('id', Number(arg));
    const r = await q.order('id').limit(1).maybeSingle();
    if (!r.data) { await send('No pending approvals.'); return { handled: true }; }
    const { data, error } = await supabase.from('approvals').update({ status: yes ? 'approved' : 'denied', decided_by: 'telegram:' + chatId, decided_at: new Date().toISOString() }).eq('id', r.data.id).select().single();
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
  if (command === 'cancel') {
    if (!/^\d+$/.test(arg)) { await send('Usage: /cancel <task_id>'); return { handled: true }; }
    const t = await supabase.from('tasks').select('id,status').eq('id', Number(arg)).maybeSingle();
    if (!t.data) { await send('Task #' + arg + ' not found.'); return { handled: true }; }
    if (['done', 'cancelled'].includes(t.data.status)) { await send('Task #' + arg + ' is already ' + t.data.status + '.'); return { handled: true }; }
    const u = await supabase.from('tasks').update({ status: 'cancelled', updated_at: new Date().toISOString() }).eq('id', t.data.id).select().single();
    if (u.error) { await send('Failed to cancel.'); return { handled: true }; }
    await activity('telegram:' + chatId, 'task.cancelled', 'task', t.data.id, {});
    await send('Task #' + arg + ' cancelled (was ' + t.data.status + ').');
    return { handled: true };
  }
  if (command === 'priority') {
    const m = arg.match(/^(\d+)\s+(critical|urgent|high|normal|low)$/i);
    if (!m) { await send('Usage: /priority <task_id> <critical|high|normal|low>'); return { handled: true }; }
    const u = await supabase.from('tasks').update({ priority: ({ critical: 'urgent' })[m[2].toLowerCase()] || m[2].toLowerCase(), updated_at: new Date().toISOString() }).eq('id', Number(m[1])).select('id,priority').maybeSingle();
    if (u.error || !u.data) { await send('Task #' + m[1] + ' not found.'); return { handled: true }; }
    await activity('telegram:' + chatId, 'task.priority', 'task', u.data.id, { priority: u.data.priority });
    await send('Task #' + u.data.id + ' priority is now ' + u.data.priority.toUpperCase() + '.');
    return { handled: true };
  }
  if (command === 'capabilities' || command === 'tools') {
    const env = process.env;
    const prov = [['Groq', env.GROQ_API_KEY], ['Gemini', env.GEMINI_API_KEY], ['OpenRouter', env.OPENROUTER_API_KEY], ['Cloudflare AI', env.CLOUDFLARE_API_TOKEN], ['Ollama', env.OLLAMA_BASE_URL]];
    const db = await supabase.from('app_settings').select('id', { count: 'exact', head: true });
    const lines = ['Capabilities (checked now):', 'Database: ' + (db.error ? 'unavailable' : 'available'),
      'AI providers: ' + prov.map(([n, k]) => n + (k ? ' configured' : ' not configured')).join(', '),
      'Telegram: available (you are using it)', 'Web search: not available in the bot yet',
      'Hugging Face MCP: configured for the Python agent, not in this bot',
      'Commands: /help'];
    await send(lines.join('\n'));
    return { handled: true };
  }
  if (command === 'integrations') {
    const r = await supabase.from('integrations').select('name,mode,last_check_at').order('id').limit(20);
    const lines = (r.data || []).map((i) => i.name + ': ' + i.mode + (i.last_check_at ? '' : ' (not checked yet)'));
    await send(lines.length ? lines.join('\n') : 'No integrations recorded.');
    return { handled: true };
  }
  if (command === 'automations') {
    const r = await supabase.from('schedules').select('id,name,interval_minutes,enabled,last_run_at').order('id').limit(20);
    const lines = (r.data || []).map((x) => '#' + x.id + ' ' + x.name + ' every ' + x.interval_minutes + ' min, ' + (x.enabled ? 'on' : 'off') + ', last run: ' + (x.last_run_at || 'never'));
    await send(lines.length ? lines.join('\n') : 'No automations.');
    return { handled: true };
  }
  if (command === 'history') {
    const r = await supabase.from('activity_logs').select('actor,action,entity_type,entity_id,created_at').order('id', { ascending: false }).limit(10);
    const lines = (r.data || []).map((a) => String(a.created_at).slice(0, 16).replace('T', ' ') + ' ' + a.action + ' ' + (a.entity_type || '') + (a.entity_id ? ' ' + a.entity_id : ''));
    await send(lines.length ? lines.join('\n') : 'No history yet.');
    return { handled: true };
  }
  if (command === 'knowledge') {
    if (!arg) { await send('Usage: /knowledge <query>'); return { handled: true }; }
    let hits = [];
    try { const idx = loadIndex(); for (const type of ['directives', 'agents', 'repos', 'sources']) hits = hits.concat(searchKnowledge(idx, { type, q: arg, limit: 3 }).map((h) => type + ': ' + (h.name || h.title || h.id || '').toString().slice(0, 80))); } catch { await send('Knowledge index unavailable.'); return { handled: true }; }
    await send(hits.length ? hits.slice(0, 8).join('\n') : 'Nothing in the knowledge base matches "' + arg.slice(0, 60) + '".');
    return { handled: true };
  }
  if (command === 'research') {
    if (!arg) { await send('Usage: /research <topic>'); return { handled: true }; }
    const llm = deps.chat || chat;
    const r = await llm([{ role: 'user', content: 'Research brief on: ' + arg + '\nGive: key points, what is uncertain or may be outdated, and what to verify. Do not invent sources or links.' }], { maxTokens: 900 });
    if (!r.ok) { await send('The AI is unavailable right now (' + r.error + ').'); return { handled: true }; }
    await send('AI research brief (model knowledge, not live web, verify before acting):\n\n' + r.text);
    await activity('telegram:' + chatId, 'agent.research', 'telegram', String(chatId), { provider: r.provider });
    return { handled: true };
  }
  if (command === 'sources') {
    if (!/^\d+$/.test(arg)) { await send('Usage: /sources <task_id>'); return { handled: true }; }
    const t = await supabase.from('tasks').select('id,result,payload').eq('id', Number(arg)).maybeSingle();
    if (!t.data) { await send('Task #' + arg + ' not found.'); return { handled: true }; }
    const src = [].concat((t.data.result && t.data.result.sources) || [], t.data.payload && t.data.payload.url ? [t.data.payload.url] : [], t.data.result && t.data.result.url ? [t.data.result.url] : []);
    await send(src.length ? 'Sources for #' + arg + ':\n' + [...new Set(src)].slice(0, 10).join('\n') : 'No sources recorded for task #' + arg + '. AI briefs from /research use model knowledge only.');
    return { handled: true };
  }
  if (command === 'project') {
    const name = arg.trim().slice(0, 60);
    if (!name) {
      const cur = await supabase.from('app_settings').select('value').eq('key', 'telegram.current_project').maybeSingle();
      const all = await supabase.from('app_settings').select('key').like('key', 'project.%').limit(20);
      await send('Current project: ' + (cur.data ? cur.data.value : 'none') + '\nProjects: ' + ((all.data || []).map((x) => x.key.slice(8)).join(', ') || 'none') + '\nUsage: /project <name>');
      return { handled: true };
    }
    const slug = name.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-|-$/g, '') || 'project';
    const ex = await supabase.from('app_settings').select('id').eq('key', 'project.' + slug).maybeSingle();
    if (!ex.data) await supabase.from('app_settings').insert({ key: 'project.' + slug, value: { name, created_by: 'telegram:' + chatId, created_at: new Date().toISOString() } });
    const cur = await supabase.from('app_settings').select('id').eq('key', 'telegram.current_project').maybeSingle();
    if (cur.data) await supabase.from('app_settings').update({ value: slug, updated_at: new Date().toISOString() }).eq('id', cur.data.id);
    else await supabase.from('app_settings').insert({ key: 'telegram.current_project', value: slug });
    await activity('telegram:' + chatId, ex.data ? 'project.selected' : 'project.created', 'project', slug, {});
    await send((ex.data ? 'Selected' : 'Created and selected') + ' project "' + slug + '".');
    return { handled: true };
  }
  if (command === 'build') {
    if (!arg) { await send('Usage: /build <objective>'); return { handled: true }; }
    const cur = await supabase.from('app_settings').select('value').eq('key', 'telegram.current_project').maybeSingle();
    const project = cur.data ? cur.data.value : null;
    const prompt = 'Engineering workflow plan for B33KO' + (project ? ' project ' + project : '') + '. Objective: ' + arg + '\nFollow: understand existing system, risks, incremental steps, tests, security checks, verification, rollback. Numbered, concise.';
    try {
      const r = await (deps.enqueue || enqueueTask)(supabase, { title: ('Build: ' + arg).slice(0, 200), description: arg, payload: { prompt, project, workflow: 'build' }, created_by: 'telegram:' + chatId, kind: 'llm' });
      await activity('telegram:' + chatId, 'build.queued', 'task', r.task.id, { project });
      await send('Build workflow queued as task #' + r.task.id + '. The worker writes the plan into the task; check with /report ' + r.task.id + '. Code changes still go through review and approval.');
    } catch { await send('Failed to queue the build.'); }
    return { handled: true };
  }
  if (command === 'test') {
    try {
      const r = await fetch('https://api.github.com/repos/tobishtradingco-design/B33ko/actions/runs?per_page=3', { headers: { accept: 'application/vnd.github+json', 'user-agent': 'b33ko' } });
      const j = await r.json();
      const runs = (j.workflow_runs || []).map((x) => x.name + ' on ' + x.head_branch + ': ' + (x.conclusion || x.status) + ' (' + String(x.created_at).slice(0, 16) + ')');
      await send(runs.length ? 'Latest CI test runs (GitHub Actions):\n' + runs.join('\n') + '\nTests cannot run inside the bot; CI runs them on each push.' : 'No CI runs found.');
    } catch { await send('Could not reach GitHub Actions.'); }
    return { handled: true };
  }
  if (command === 'audit') {
    const q = (t, f) => f(supabase.from(t).select('id', { count: 'exact', head: true }));
    const [db, failed, blocked, appr, jobs] = await Promise.all([
      q('app_settings', (x) => x), q('tasks', (x) => x.eq('status', 'failed')), q('tasks', (x) => x.eq('status', 'needs_approval')),
      q('approvals', (x) => x.eq('status', 'pending')), q('queue_jobs', (x) => x.eq('status', 'pending'))]);
    const env = process.env; const miss = ['GROQ_API_KEY', 'GEMINI_API_KEY', 'OPENROUTER_API_KEY', 'SUPABASE_SERVICE_ROLE_KEY', 'ADMIN_API_KEY', 'TELEGRAM_WEBHOOK_SECRET', 'CRON_SECRET'].filter((k) => !env[k]);
    await send(['Audit (checked now):', 'Database: ' + (db.error ? 'FAIL' : 'ok'), 'Failed tasks: ' + (failed.count ?? '?'), 'Awaiting approval: ' + (blocked.count ?? '?'),
      'Pending approvals: ' + (appr.count ?? '?'), 'Pending jobs: ' + (jobs.count ?? '?'), 'Missing env: ' + (miss.join(', ') || 'none'), 'Rate limit store: ' + (env.UPSTASH_REDIS_REST_URL ? 'Upstash' : 'memory (resets per instance)')].join('\n'));
    return { handled: true };
  }
  if (command === 'learn') {
    if (!arg) { await send('Usage: /learn <information>'); return { handled: true }; }
    const ins = await supabase.from('approvals').insert({ title: ('Knowledge: ' + arg).slice(0, 200), action_type: 'knowledge.capture', payload: { text: arg.slice(0, 2000), source: 'telegram:' + chatId, date: new Date().toISOString() }, requested_by: 'telegram:' + chatId, status: 'pending' }).select().single();
    if (ins.error) { await send('Failed to record the proposal.'); return { handled: true }; }
    await send('Proposed as knowledge item, approval #' + ins.data.id + '. It is stored once approved (/approve ' + ins.data.id + ').');
    return { handled: true };
  }
  if (command === 'schedule' || command === 'monitor') {
    let m, interval, name, tpl;
    if (command === 'monitor') {
      m = arg.match(/^(https?:\/\/\S+)(?:\s+every\s+(\d+)\s*(m|min|h|hour|hours|d|day|days))?$/i);
      if (!m) { await send('Usage: /monitor <url> [every 30 min|2 h|1 d]'); return { handled: true }; }
      interval = m[2] ? Number(m[2]) * ({ m: 1, min: 1, h: 60, hour: 60, hours: 60, d: 1440, day: 1440, days: 1440 })[m[3].toLowerCase()] : 60;
      name = ('Monitor ' + m[1]).slice(0, 120); tpl = { title: name, job_kind: 'web_fetch', payload: { url: m[1] } };
    } else {
      m = arg.match(/^every\s+(\d+)\s*(m|min|h|hour|hours|d|day|days)\s+(.+)$/i);
      if (!m) { await send('Usage: /schedule every <N> <min|h|d> <instruction>'); return { handled: true }; }
      interval = Number(m[1]) * ({ m: 1, min: 1, h: 60, hour: 60, hours: 60, d: 1440, day: 1440, days: 1440 })[m[2].toLowerCase()];
      name = m[3].slice(0, 120); tpl = { title: name, job_kind: 'llm', payload: { prompt: m[3].slice(0, 2000) } };
    }
    interval = Math.max(5, Math.min(43200, interval));
    const ins = await supabase.from('schedules').insert({ name, interval_minutes: interval, task_template: tpl, enabled: true, next_run_at: new Date(Date.now() + interval * 60000).toISOString() }).select().single();
    if (ins.error) { await send('Failed to create the schedule.'); return { handled: true }; }
    await activity('telegram:' + chatId, 'schedule.created', 'schedule', ins.data.id, { interval });
    await send('Schedule #' + ins.data.id + ' created: every ' + interval + ' min. It runs when the worker ticks (daily automatic, or /tick now).');
    return { handled: true };
  }
  if (command === 'tick') {
    const base = 'https://' + String(process.env.VERCEL_PROJECT_PRODUCTION_URL || process.env.VERCEL_URL || '');
    if (!process.env.CRON_SECRET || base === 'https://') { await send('Worker tick unavailable (CRON_SECRET not set).'); return { handled: true }; }
    try {
      const r = await fetch(base + '/api/worker', { headers: { authorization: 'Bearer ' + process.env.CRON_SECRET } });
      const j = await r.json().catch(() => ({}));
      await send(r.ok ? 'Worker tick: schedules ' + (j.schedules_run ?? 0) + ', jobs done ' + (j.jobs_done ?? 0) + ', failed ' + (j.jobs_failed ?? 0) + ', held ' + (j.jobs_held ?? 0) + '.' : 'Worker tick failed (' + r.status + ').');
    } catch { await send('Worker tick failed.'); }
    return { handled: true };
  }
  if (command === 'roles' || command === 'team' || command === 'ask') {
    const rows = await supabase.from('agents').select('id,name,config').eq('kind', 'role').order('id');
    const roles = rows.data || [];
    if (command === 'roles') { await send(roles.length ? roles.map((r) => r.name).join('\n') + '\n\n/ask <role> <question>, /team <objective>' : 'No roles found.'); return { handled: true }; }
    if (command === 'team') {
      if (!arg) { await send('Usage: /team <objective>'); return { handled: true }; }
      const r = await runTeam(arg, roles);
      if (!r.ok && !r.text) { await send('The team is unavailable right now (' + r.error + ').'); return { handled: true }; }
      await send('Team: ' + (r.roles || []).join(', ') + '\n\n' + r.text);
      await activity('telegram:' + chatId, 'agent.team', 'telegram', String(chatId), { roles: r.roles });
      return { handled: true };
    }
    const lower = arg.toLowerCase();
    const role = roles.slice().sort((a, b) => b.name.length - a.name.length).find((x) => lower.startsWith(x.name.toLowerCase()));
    if (!role) { await send('Usage: /ask <role name> <question>. See /roles.'); return { handled: true }; }
    const q = arg.slice(role.name.length).trim();
    if (!q) { await send('Add a question after the role name.'); return { handled: true }; }
    const r = await askRole(role, q);
    await send(r.ok ? role.name + ':\n' + r.text : 'Unavailable right now (' + r.error + ').');
    return { handled: true };
  }
  if (command === 'message') {
    // Plain text: answer with the live LLM agent (allowlisted chats only reach this point).
    const llm = deps.chat || chat;
    const r = await llm([{ role: 'user', content: arg }]);
    if (!r.ok) { await send('The AI is unavailable right now (' + r.error + '). Commands still work: /help'); return { handled: true, llm: false }; }
    await send(r.text);
    await activity('telegram:' + fromId, 'agent.reply', 'telegram', String(chatId), { provider: r.provider, model: r.model });
    return { handled: true, llm: true, provider: r.provider };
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
      return ok(res, { bot_username: '@Be3ko_bot', token_configured: tokenSet, allowlist_count: allowed.length, mode: tokenSet && allowed.length ? 'ready' : 'unavailable', live: bot, deeplinks: Object.keys(DEEPLINKS) });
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
    // Admin only: read or point the bot's webhook at THIS deployment. The bot token and the
    // webhook secret stay server-side; the caller never sees either.
    if (req.method === 'POST' && (body.action === 'webhook_info' || body.action === 'set_webhook')) {
      if (!hasRole(ctx, 'admin')) return deny(res, ctx, 'telegram.webhook.admin', 'telegram');
      if (!(process.env.TELEGRAM_BOT_TOKEN || '')) return fail(res, 503, 'unavailable', 'TELEGRAM_BOT_TOKEN not configured.');
      if (body.action === 'webhook_info') {
        const j = await tg('getWebhookInfo', {});
        if (!j.ok) return fail(res, 502, 'telegram_error', 'Telegram rejected getWebhookInfo: ' + String(j.description || '').slice(0, 200));
        const r = j.result || {};
        let host = '';
        try { host = r.url ? new URL(r.url).host : ''; } catch { host = 'unparseable'; }
        return ok(res, { webhook_host: host, pending_update_count: r.pending_update_count || 0, last_error_message: r.last_error_message || null });
      }
      const secret = process.env.TELEGRAM_WEBHOOK_SECRET || '';
      if (!secret) return fail(res, 503, 'unavailable', 'TELEGRAM_WEBHOOK_SECRET not configured.');
      const host = String(req.headers['x-forwarded-host'] || req.headers.host || '');
      if (!/^[a-z0-9.-]+\.vercel\.app$/i.test(host) && !(process.env.TELEGRAM_WEBHOOK_HOST || '')) {
        return fail(res, 400, 'validation', 'Refusing to set a webhook for host ' + host.slice(0, 80) + '; set TELEGRAM_WEBHOOK_HOST.');
      }
      const target = 'https://' + (process.env.TELEGRAM_WEBHOOK_HOST || host) + '/api/telegram?webhook=1';
      const j = await tg('setWebhook', { url: target, secret_token: secret, allowed_updates: ['message'] });
      await audit(ctx.email, 'telegram.set_webhook', 'telegram', !!j.ok, { host: new URL(target).host });
      if (!j.ok) return fail(res, 502, 'telegram_error', 'Telegram rejected setWebhook: ' + String(j.description || '').slice(0, 200));
      return ok(res, { ok: true, webhook_host: new URL(target).host });
    }
    return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  } catch (err) { console.error('telegram error:', err); return fail(res, 500, 'telegram_failed', err.message); }
}
