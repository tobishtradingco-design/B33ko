// Live LLM chat for B33KO: tries Groq, then Gemini (OpenAI-compatible endpoint), then OpenRouter
// (free model). Uses only server env keys; returns { ok:false } when none works. Never fabricates.
export const SYSTEM_PROMPT = [
  'You are B33KO ("Busy as a Bee"), the owner\'s tool-enabled operations agent (spec: Autonomous AI Agent v2.0).',
  'Convert instructions into reliable, verified, accountable results within authorized boundaries.',
  'Be concise and practical. Distinguish facts from assumptions; say when something is uncertain or may be outdated.',
  'Never fabricate results, sources or links. Never claim an action you did not perform.',
  'In this chat you can explain, plan and draft. To act, point to the command: /task <title>, /tasks, /status <id>, /cancel <id>,',
  '/priority <id> <level>, /approvals, /approve <id>, /reject <id>, /research <topic>, /knowledge <query>, /automations, /history, /capabilities.',
  'Sensitive actions (money, deletion, production changes, external sends) always need the owner\'s explicit approval.',
].join(' ');

function providers(env) {
  const out = [];
  if (env.GROQ_API_KEY) out.push({ name: 'groq', url: 'https://api.groq.com/openai/v1/chat/completions', key: env.GROQ_API_KEY, model: env.GROQ_MODEL || 'openai/gpt-oss-20b' });
  if (env.GEMINI_API_KEY) out.push({ name: 'gemini', url: 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', key: env.GEMINI_API_KEY, model: env.GEMINI_MODEL || 'gemini-flash-lite-latest' });
  if (env.OPENROUTER_API_KEY) out.push({ name: 'openrouter', url: 'https://openrouter.ai/api/v1/chat/completions', key: env.OPENROUTER_API_KEY, model: env.OPENROUTER_MODEL || 'nvidia/nemotron-3.5-lightning:free' });
  return out;
}

export async function chat(messages, { env = process.env, fetchImpl = fetch, timeoutMs = 25000, maxTokens = 700 } = {}) {
  const list = providers(env);
  if (!list.length) return { ok: false, error: 'no_provider_configured' };
  const errors = [];
  for (const p of list) {
    const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const r = await fetchImpl(p.url, { method: 'POST', signal: ctrl.signal, headers: { 'content-type': 'application/json', authorization: 'Bearer ' + p.key },
        body: JSON.stringify({ model: p.model, messages: [{ role: 'system', content: SYSTEM_PROMPT }, ...messages], max_tokens: maxTokens }) });
      const j = await r.json().catch(() => ({}));
      const text = j && j.choices && j.choices[0] && j.choices[0].message ? String(j.choices[0].message.content || '').trim() : '';
      if (r.ok && text) return { ok: true, provider: p.name, model: j.model || p.model, text: text.slice(0, 3500) };
      errors.push(p.name + ':' + r.status);
    } catch (e) { errors.push(p.name + ':' + (e.name === 'AbortError' ? 'timeout' : 'error')); }
    finally { clearTimeout(t); }
  }
  return { ok: false, error: 'all_providers_failed', detail: errors.join(',') };
}

// Multi-agent team: a coordinator picks up to 3 specialist roles (rows of the agents table),
// each answers from its own responsibility, then the coordinator consolidates. Roles cannot act:
// they only advise, so no permissions are expanded.
export function rolePrompt(role) {
  const c = role.config || {};
  return 'You are acting as the B33KO ' + role.name + '. Responsibility: ' + (c.responsibility || 'specialist') +
    '. Answer only from that perspective, briefly, with concrete next steps. Flag anything needing owner approval.';
}

export async function askRole(role, question, opts = {}) {
  return chat([{ role: 'user', content: rolePrompt(role) + '\n\nRequest: ' + question }], opts);
}

export async function runTeam(objective, roles, opts = {}) {
  if (!roles.length) return { ok: false, error: 'no_roles' };
  const menu = roles.map((r) => r.name + ' - ' + String((r.config || {}).responsibility || '').slice(0, 90)).join('\n');
  const pick = await chat([{ role: 'user', content: 'You are the B33KO coordinator. Pick the 1 to 3 roles best suited to this objective. Reply with ONLY a JSON array of exact role names.\nObjective: ' + objective + '\nRoles:\n' + menu }], { ...opts, maxTokens: 200 });
  if (!pick.ok) return pick;
  let names = [];
  try { names = JSON.parse((pick.text.match(/\[[\s\S]*\]/) || ['[]'])[0]); } catch { names = []; }
  let chosen = roles.filter((r) => names.includes(r.name)).slice(0, 3);
  if (!chosen.length) chosen = roles.slice(0, 1);
  const parts = await Promise.all(chosen.map((r) => askRole(r, objective, { ...opts, maxTokens: 450 })));
  const answered = chosen.map((r, i) => ({ role: r.name, ok: parts[i].ok, text: parts[i].ok ? parts[i].text : '(unavailable)' }));
  const merged = await chat([{ role: 'user', content: 'As the B33KO coordinator, consolidate these specialist answers into one plan for: ' + objective + '\n\n' + answered.map((a) => '## ' + a.role + '\n' + a.text).join('\n\n') + '\n\nGive a short numbered plan, owners by role, and what needs owner approval.' }], { ...opts, maxTokens: 700 });
  return { ok: merged.ok, text: merged.ok ? merged.text : answered.map((a) => a.role + ': ' + a.text).join('\n\n'), roles: answered.map((a) => a.role), provider: merged.provider, model: merged.model };
}
