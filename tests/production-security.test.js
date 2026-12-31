// Security tests for the api/ handlers.
//
// Default: runs fully offline against the handler functions in-process, with
// mock req/res objects, so it tests the commit under test (not the live site).
// Live smoke checks run only when LIVE_URL is set, e.g.
//   LIVE_URL=https://b33ko-ops.vercel.app npm test
import { describe, it, before, after } from 'node:test';
import assert from 'node:assert';
import crypto from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';

// ---- deterministic, credential-free environment (set before imports) -------
const ENV_KEYS = ['SUPABASE_URL', 'VITE_SUPABASE_URL', 'SUPABASE_SERVICE_ROLE_KEY', 'VITE_SUPABASE_ANON_KEY',
  'ADMIN_API_KEY', 'ALLOWED_ORIGINS', 'UPSTASH_REDIS_REST_URL', 'UPSTASH_REDIS_REST_TOKEN', 'TELEGRAM_WEBHOOK_SECRET',
  'TELEGRAM_BOT_TOKEN', 'NODE_ENV', 'VERCEL_ENV', 'RATE_LIMIT_PER_MINUTE'];
const savedEnv = Object.fromEntries(ENV_KEYS.map((k) => [k, process.env[k]]));
for (const k of ENV_KEYS) delete process.env[k];

// Random per-run values: no secret ever lives in this file.
const SERVICE_KEY = 'svc-' + crypto.randomBytes(24).toString('hex');
const ADMIN_KEY = 'adm-' + crypto.randomBytes(24).toString('hex');
const WEBHOOK_SECRET = 'whk-' + crypto.randomBytes(16).toString('hex');
process.env.SUPABASE_SERVICE_ROLE_KEY = SERVICE_KEY; // set, but no URL -> DB stays unconfigured
process.env.TELEGRAM_WEBHOOK_SECRET = WEBHOOK_SECRET;

const lib = await import('../api/_routes/_lib.js');
const users = (await import('../api/_routes/users.js')).default;
const catalog = (await import('../api/_routes/catalog.js')).default;
const telegram = (await import('../api/_routes/telegram.js')).default;
const healthMod = await import('../api/_routes/health.js');
const health = healthMod.default;
const statusMod = await import('../api/_routes/status.js');
const status = statusMod.default;
const telegramMod = await import('../api/_routes/telegram.js');

let ipCounter = 0;
function mockReq({ method = 'GET', headers = {}, query = {}, body } = {}) {
  ipCounter += 1;
  return { method, headers: { 'x-forwarded-for': `10.0.${Math.floor(ipCounter / 250)}.${ipCounter % 250}`, ...headers }, query, body };
}
function mockRes() {
  const r = { code: 200, body: undefined, headers: {}, ended: false };
  r.status = (c) => { r.code = c; return r; };
  r.json = (b) => { r.body = b; r.ended = true; return r; };
  r.send = (b) => { r.body = b; r.ended = true; return r; };
  r.end = () => { r.ended = true; return r; };
  r.setHeader = (k, v) => { r.headers[k.toLowerCase()] = v; };
  r.getHeader = (k) => r.headers[k.toLowerCase()];
  return r;
}
async function call(handler, opts) {
  const req = mockReq(opts);
  const res = mockRes();
  await handler(req, res);
  return res;
}

describe('api modules', () => {
  it('every api handler module imports without error', async () => {
    const files = readdirSync(new URL('../api/_routes/', import.meta.url)).filter((f) => f.endsWith('.js'));
    for (const f of files) await import(`../api/_routes/${f}`);
    await import('../api/index.js');
    assert.ok(files.length >= 20);
  });
  it('no handler compares X-API-Key with SUPABASE_SERVICE_ROLE_KEY', () => {
    const files = readdirSync(new URL('../api/_routes/', import.meta.url)).filter((f) => f.endsWith('.js'));
    for (const f of files) {
      const src = readFileSync(new URL(`../api/_routes/${f}`, import.meta.url), 'utf8');
      assert.ok(!/===\s*process\.env\.SUPABASE_SERVICE_ROLE_KEY/.test(src), `${f} still compares against the service role key`);
    }
  });
});

describe('auth (S2)', () => {
  after(() => { process.env.ADMIN_API_KEY = ''; delete process.env.ADMIN_API_KEY; });

  it('GET /api/users without auth returns 401', async () => {
    const res = await call(users);
    assert.strictEqual(res.code, 401);
  });
  it('service role key is NOT accepted as X-API-Key on /api/users', async () => {
    const res = await call(users, { query: { me: '1' }, headers: { 'x-api-key': SERVICE_KEY } });
    assert.strictEqual(res.code, 401);
  });
  it('invalid Bearer token fails closed (no DB) with 401', async () => {
    const res = await call(users, { headers: { authorization: 'Bearer not-a-jwt' } });
    assert.strictEqual(res.code, 401);
    const ctx = await lib.authContext(mockReq({ headers: { authorization: 'Bearer not-a-jwt' } }));
    assert.strictEqual(ctx.ok, false);
    assert.strictEqual(ctx.role, null);
  });
  it('/api/status denies service role key', async () => {
    const res = await call(status, { headers: { 'x-api-key': SERVICE_KEY } });
    assert.strictEqual(res.code, 401);
  });
  it('GET /api/catalog is public and returns 200', async () => {
    const res = await call(catalog);
    assert.strictEqual(res.code, 200);
    assert.ok(Array.isArray(res.body) && res.body.length > 0);
  });
  it('POST /api/catalog with no key returns 401', async () => {
    const res = await call(catalog, { method: 'POST', body: { name: 'x', category: 'y' } });
    assert.strictEqual(res.code, 401);
  });
  it('POST /api/catalog with the service role key returns 401', async () => {
    const res = await call(catalog, { method: 'POST', headers: { 'x-api-key': SERVICE_KEY }, body: { name: 'x', category: 'y' } });
    assert.strictEqual(res.code, 401);
  });
  it('POST /api/catalog fails closed when ADMIN_API_KEY is unset (even with empty key)', async () => {
    delete process.env.ADMIN_API_KEY;
    for (const k of ['', undefined, ADMIN_KEY]) {
      const headers = k === undefined ? {} : { 'x-api-key': k };
      const res = await call(catalog, { method: 'POST', headers, body: { name: 'x', category: 'y' } });
      assert.strictEqual(res.code, 401);
    }
  });
  it('POST /api/catalog accepts ADMIN_API_KEY and rejects near-misses', async () => {
    process.env.ADMIN_API_KEY = ADMIN_KEY;
    const good = await call(catalog, { method: 'POST', headers: { 'x-api-key': ADMIN_KEY }, body: { name: 'x', category: 'y' } });
    assert.strictEqual(good.code, 201);
    for (const bad of [ADMIN_KEY.slice(0, -1), ADMIN_KEY + 'a', ADMIN_KEY.toUpperCase(), SERVICE_KEY]) {
      const res = await call(catalog, { method: 'POST', headers: { 'x-api-key': bad }, body: { name: 'x', category: 'y' } });
      assert.strictEqual(res.code, 401);
    }
  });
  it('safeEqual is strict', () => {
    assert.strictEqual(lib.safeEqual('abc', 'abc'), true);
    assert.strictEqual(lib.safeEqual('abc', 'abd'), false);
    assert.strictEqual(lib.safeEqual('abc', 'abcd'), false);
    assert.strictEqual(lib.safeEqual('', ''), false);
    assert.strictEqual(lib.safeEqual(undefined, 'a'), false);
  });
});

describe('telegram', () => {
  it('forged Telegram payload without auth returns 401', async () => {
    const res = await call(telegram, { method: 'POST', body: { message: { from: { id: 12345 }, initData: 'forged' } } });
    assert.strictEqual(res.code, 401);
  });
  it('webhook with wrong secret returns 401', async () => {
    const res = await call(telegram, { method: 'POST', query: { webhook: '1', secret: 'wrong-secret' }, body: { message: { from: { id: '6149515803' } } } });
    assert.strictEqual(res.code, 401);
  });
  it('webhook with wrong header secret returns 401', async () => {
    const res = await call(telegram, { method: 'POST', query: { webhook: '1' }, headers: { 'x-telegram-bot-api-secret-token': 'nope' }, body: {} });
    assert.strictEqual(res.code, 401);
  });
  it('webhook with correct secret passes auth (503: bot token not configured)', async () => {
    const res = await call(telegram, { method: 'POST', query: { webhook: '1', secret: WEBHOOK_SECRET }, body: {} });
    assert.strictEqual(res.code, 503);
  });
});

describe('CORS (S3)', () => {
  after(() => { delete process.env.ALLOWED_ORIGINS; });
  it('reflects the default production origin and sets Vary: Origin', async () => {
    const res = await call(catalog, { headers: { origin: 'https://b33ko-ops.vercel.app' } });
    assert.strictEqual(res.headers['access-control-allow-origin'], 'https://b33ko-ops.vercel.app');
    assert.match(String(res.headers.vary), /Origin/);
  });
  it('does not reflect an unknown origin and never sends *', async () => {
    const res = await call(catalog, { headers: { origin: 'https://evil.example' } });
    assert.strictEqual(res.headers['access-control-allow-origin'], undefined);
    assert.match(String(res.headers.vary), /Origin/);
    const none = await call(catalog);
    assert.notStrictEqual(none.headers['access-control-allow-origin'], '*');
  });
  it('preflight from an unknown origin gets no allow headers', async () => {
    const res = await call(catalog, { method: 'OPTIONS', headers: { origin: 'https://evil.example' } });
    assert.strictEqual(res.code, 204);
    assert.strictEqual(res.headers['access-control-allow-origin'], undefined);
  });
  it('honours ALLOWED_ORIGINS', async () => {
    process.env.ALLOWED_ORIGINS = 'http://localhost:5173, https://staging.example/';
    const a = await call(catalog, { headers: { origin: 'http://localhost:5173' } });
    assert.strictEqual(a.headers['access-control-allow-origin'], 'http://localhost:5173');
    const b = await call(catalog, { headers: { origin: 'https://staging.example' } });
    assert.strictEqual(b.headers['access-control-allow-origin'], 'https://staging.example');
    const c = await call(catalog, { headers: { origin: 'https://b33ko-ops.vercel.app' } });
    assert.strictEqual(c.headers['access-control-allow-origin'], undefined);
  });
});

describe('health', () => {
  after(() => { delete process.env.NODE_ENV; });
  it('production without DB env returns 503 listing missing names only', async () => {
    process.env.NODE_ENV = 'production';
    const res = await call(health);
    assert.strictEqual(res.code, 503);
    assert.strictEqual(res.body.error, 'service_unavailable');
    assert.deepStrictEqual(res.body.missing_env, ['SUPABASE_URL or VITE_SUPABASE_URL']);
    assert.ok(Array.isArray(res.body.missing_optional_env));
    const text = JSON.stringify(res.body);
    for (const secret of [SERVICE_KEY, WEBHOOK_SECRET, ADMIN_KEY]) assert.ok(!text.includes(secret), 'health leaked a value');
  });
  it('reports SUPABASE_SERVICE_ROLE_KEY as missing when unset', () => {
    const saved = process.env.SUPABASE_SERVICE_ROLE_KEY;
    delete process.env.SUPABASE_SERVICE_ROLE_KEY;
    try {
      assert.ok(healthMod.envReport().missing_required.includes('SUPABASE_SERVICE_ROLE_KEY'));
    } finally { process.env.SUPABASE_SERVICE_ROLE_KEY = saved; }
  });
  it('non-production without DB returns 200 degraded with missing names', async () => {
    delete process.env.NODE_ENV;
    const res = await call(health);
    assert.strictEqual(res.code, 200);
    assert.strictEqual(res.body.status, 'degraded');
    assert.ok(res.body.missing_env.length >= 1);
  });
});

describe('rate limiting (S4)', () => {
  const realFetch = globalThis.fetch;
  after(() => {
    globalThis.fetch = realFetch;
    delete process.env.UPSTASH_REDIS_REST_URL;
    delete process.env.UPSTASH_REDIS_REST_TOKEN;
  });
  const fixedIp = (ip) => ({ method: 'GET', headers: { 'x-forwarded-for': ip }, query: {} });

  it('in-memory limiter returns 429 after the per-minute limit', async () => {
    const limit = lib.RATE_LIMIT_PER_MINUTE;
    let last;
    for (let i = 0; i <= limit; i += 1) { last = mockRes(); await catalog(fixedIp('192.0.2.1'), last); }
    assert.strictEqual(last.code, 429);
    assert.ok(last.headers['retry-after']);
    const other = mockRes(); await catalog(fixedIp('192.0.2.2'), other);
    assert.strictEqual(other.code, 200);
  });
  it('uses Upstash REST when configured', async () => {
    process.env.UPSTASH_REDIS_REST_URL = 'https://upstash.test';
    process.env.UPSTASH_REDIS_REST_TOKEN = 'test-token';
    assert.strictEqual(lib.rateLimitBackend(), 'upstash');
    const calls = [];
    let n = 0;
    globalThis.fetch = async (url, opts) => {
      calls.push({ url: String(url), opts });
      n += 1;
      return { ok: true, json: async () => [{ result: n === 1 ? 1 : lib.RATE_LIMIT_PER_MINUTE + 1 }, { result: 1 }] };
    };
    const r1 = mockRes(); assert.strictEqual(await lib.rateLimitDurable(fixedIp('198.51.100.7'), r1), true);
    const r2 = mockRes(); assert.strictEqual(await lib.rateLimitDurable(fixedIp('198.51.100.7'), r2), false);
    assert.strictEqual(r2.code, 429);
    assert.strictEqual(calls[0].url, 'https://upstash.test/pipeline');
    assert.match(calls[0].opts.headers.Authorization, /^Bearer /);
    const cmds = JSON.parse(calls[0].opts.body);
    assert.strictEqual(cmds[0][0], 'INCR');
    assert.strictEqual(cmds[1][0], 'EXPIRE');
  });
  it('falls back to in-memory when Upstash errors', async () => {
    globalThis.fetch = async () => { throw new Error('network down'); };
    const origErr = console.error; console.error = () => {};
    try {
      const r = mockRes();
      assert.strictEqual(await lib.rateLimitDurable(fixedIp('203.0.113.9'), r), true);
    } finally { console.error = origErr; }
  });
});

describe('vercel.json (S5)', () => {
  const cfg = JSON.parse(readFileSync(new URL('../vercel.json', import.meta.url), 'utf8'));
  it('has no legacy routes with broken mid-string anchors', () => {
    assert.ok(!cfg.routes, 'routes and rewrites cannot be mixed; legacy routes removed');
    for (const r of cfg.rewrites || []) assert.ok(!r.source.includes('^'), `bad anchor in ${r.source}`);
  });
  it('SPA fallback excludes /api and static asset folders', () => {
    const spa = cfg.rewrites.find((r) => r.destination === '/index.html');
    assert.ok(spa);
    const re = new RegExp('^' + spa.source + '$');
    for (const p of ['/', '/docs', '/agents/3', '/settings']) assert.ok(re.test(p), `${p} should fall back to SPA`);
    for (const p of ['/api/health', '/api/catalog', '/api', '/assets/index.js']) assert.ok(!re.test(p), `${p} must not hit SPA`);
  });
  it('contains no secret-looking values', () => {
    const text = JSON.stringify(cfg);
    assert.ok(!/eyJ[a-zA-Z0-9_-]{10,}/.test(text), 'JWT-like value in vercel.json');
    assert.ok(!/\d{8,10}:[A-Za-z0-9_-]{30,}/.test(text), 'bot-token-like value in vercel.json');
  });
});


describe('telegram web_app_data (G28)', () => {
  const BOT = '1234:' + crypto.randomBytes(16).toString('hex');
  const OWNER = 6100000001;
  const now = () => 1_800_000_000;
  const initFor = (id, token = BOT, auth = now()) => telegramMod.signInitData({ auth_date: String(auth), query_id: 'q1', user: JSON.stringify({ id }) }, token);
  const wad = (id, data, from = id) => ({ chat: { id: from }, from: { id: from }, web_app_data: { data: JSON.stringify(data), button_text: 'Send' } });
  function deps() {
    const sent = []; const queued = [];
    return { sent, queued, botToken: BOT, allowed: [String(OWNER)], now, send: async (s) => { sent.push(s); }, enqueue: async (a) => { queued.push(a); return { task: { id: 77 } }; } };
  }

  it('verifyInitData accepts a correct signature and rejects tampering, wrong token, staleness', () => {
    assert.strictEqual(telegramMod.verifyInitData(initFor(OWNER), BOT, now()).ok, true);
    const tampered = initFor(OWNER).replace('q1', 'q2');
    assert.strictEqual(telegramMod.verifyInitData(tampered, BOT, now()).ok, false);
    assert.strictEqual(telegramMod.verifyInitData(initFor(OWNER, '999:other'), BOT, now()).ok, false);
    assert.strictEqual(telegramMod.verifyInitData(initFor(OWNER, BOT, now() - 2 * 86400), BOT, now()).ok, false);
    assert.strictEqual(telegramMod.verifyInitData(initFor(OWNER), '', now()).ok, false);
    assert.strictEqual(telegramMod.verifyInitData('user=1&auth_date=1', BOT, now()).ok, false);
  });
  it('owner with valid initData is queued once via the tasks helper', async () => {
    const d = deps();
    const out = await telegramMod.handleUpdate(wad(OWNER, { initData: initFor(OWNER), skill: 'Projects', prompt: 'plan Q1' }), d);
    assert.strictEqual(out.web_app_data, 'queued');
    assert.strictEqual(d.queued.length, 1);
    assert.match(d.queued[0].title, /Run skill: Projects/);
    assert.strictEqual(d.queued[0].payload.user_id, String(OWNER));
    assert.match(d.queued[0].idempotency_key, /^tgwa-[0-9a-f]{32}$/);
    assert.ok(!JSON.stringify(d.queued[0]).includes('hash='), 'initData must not be stored');
    assert.match(d.sent[0], /Queued skill 'Projects' as task #77/);
  });
  it('forged, foreign, mismatched-sender and empty-allowlist payloads are refused', async () => {
    const cases = [
      wad(OWNER, { initData: initFor(OWNER, '999:forged'), skill: 'x' }),
      wad(OWNER, { skill: 'x' }),
      wad(OWNER, { initData: initFor(42), skill: 'x' }),
      { ...wad(OWNER, { initData: initFor(OWNER), skill: 'x' }), from: { id: OWNER } , chat: { id: OWNER } , web_app_data: { data: 'not json' } },
      wad(OWNER, { initData: initFor(OWNER), skill: '<script>' }),
    ];
    for (const m of cases) {
      const d = deps();
      const out = await telegramMod.handleUpdate(m, d);
      assert.strictEqual(out.web_app_data, 'refused');
      assert.strictEqual(d.queued.length, 0);
      assert.match(d.sent[0], /^Not queued/);
    }
    // initData of the owner, but sent by another allow-listed account
    const d = deps(); d.allowed = [String(OWNER), '555'];
    const out = await telegramMod.handleUpdate(wad(OWNER, { initData: initFor(OWNER), skill: 'x' }, 555), d);
    assert.strictEqual(out.web_app_data, 'refused');
    assert.strictEqual(d.queued.length, 0);
    const empty = deps(); empty.allowed = [];
    const r = await telegramMod.handleWebAppData(wad(OWNER, { initData: initFor(OWNER), skill: 'x' }), empty);
    assert.strictEqual(r.ok, false);
    assert.strictEqual(empty.queued.length, 0);
  });
  it('non-allow-listed chat is not handled at all', async () => {
    const d = deps();
    const out = await telegramMod.handleUpdate(wad(42, { initData: initFor(42), skill: 'x' }), d);
    assert.strictEqual(out.handled, false);
    assert.strictEqual(d.sent.length, 0);
  });
});

describe('telegram /start skill_<id> deep links', () => {
  const skills = [{ id: 'topics_projects', name: 'Projects', status: 'implemented', description: 'Create and manage project contexts' }];
  it('replies with the catalog description', async () => {
    const sent = [];
    const out = await telegramMod.handleUpdate({ chat: { id: 1 }, from: { id: 1 }, text: '/start skill_topics_projects' }, { allowed: ['1'], skills, send: async (s) => sent.push(s) });
    assert.strictEqual(out.deeplink, 'skill');
    assert.match(sent[0], /^Projects \[implemented\]\nCreate and manage project contexts/);
  });
  it('unknown skill and bad payloads fall back safely', () => {
    assert.match(telegramMod.skillDeepLink('skill_nope', skills), /Unknown skill/);
    assert.strictEqual(telegramMod.skillDeepLink('skill_../../x', skills), null);
    assert.strictEqual(telegramMod.skillDeepLink('godmode', skills), null);
  });
  it('real skills/catalog.json loads and every id resolves', () => {
    const all = telegramMod.loadSkills();
    assert.ok(all.length > 0);
    const first = all.find((s) => /^[A-Za-z0-9_-]{1,58}$/.test(s.id));
    assert.ok(first);
    assert.ok(telegramMod.skillDeepLink('skill_' + first.id).includes(String(first.description || '').slice(0, 40)));
  });
});

describe('status limits (G29)', () => {
  it('reports provider chain, safety and queue limits without values', () => {
    const env = { OPENROUTER_API_KEY: 'sk-or-' + crypto.randomBytes(8).toString('hex'), TELEGRAM_ALLOWED_IDS: '1,2', ADMIN_API_KEY: ADMIN_KEY };
    const out = statusMod.runtimeLimits(env);
    assert.deepStrictEqual(out.provider_chain.map((p) => p.provider), ['openrouter', 'groq', 'gemini']);
    assert.strictEqual(out.provider_chain[0].status, 'configured');
    assert.strictEqual(out.provider_chain[1].status, 'not configured');
    assert.strictEqual(out.safety_limits.approval_default, 'deny');
    assert.strictEqual(out.safety_limits.telegram_allowlist_count, 2);
    assert.strictEqual(out.queue_limits.max_jobs_per_tick, 5);
    assert.strictEqual(out.queue_limits.lease_seconds, 300);
    const text = JSON.stringify(out);
    assert.ok(!text.includes(env.OPENROUTER_API_KEY) && !text.includes(ADMIN_KEY), 'leaked a value');
    assert.ok(!/live/i.test(text), 'nothing may be labelled live');
  });
  it('GET /api/status still requires auth', async () => {
    const res = await call(status);
    assert.strictEqual(res.code, 401);
  });
});

// ---- optional live checks ---------------------------------------------------
const LIVE_URL = process.env.LIVE_URL;
describe('live smoke (LIVE_URL)', { skip: LIVE_URL ? false : 'LIVE_URL not set' }, () => {
  before(() => {
    // Restore real env and fetch for network calls.
    for (const k of ENV_KEYS) { if (savedEnv[k] === undefined) delete process.env[k]; else process.env[k] = savedEnv[k]; }
  });
  async function live(path, method = 'GET', headers = {}, body = null) {
    const res = await fetch(new URL(path, LIVE_URL), { method, headers: { ...headers, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
    return { status: res.status, headers: res.headers, body: await res.json().catch(() => ({})) };
  }
  it('GET /api/users without auth returns 401', async () => { assert.strictEqual((await live('/api/users')).status, 401); });
  it('forged Telegram payload returns 401', async () => {
    assert.strictEqual((await live('/api/telegram', 'POST', {}, { message: { from: { id: 12345 }, initData: 'forged' } })).status, 401);
  });
  it('webhook wrong secret returns 401', async () => {
    assert.strictEqual((await live('/api/telegram?webhook=1&secret=wrong', 'POST', {}, { message: { from: { id: '1' } } })).status, 401);
  });
  it('GET /api/catalog returns 200', async () => { assert.strictEqual((await live('/api/catalog')).status, 200); });
  it('GET /api/health is 200 or 503 with names only', async () => {
    const r = await live('/api/health');
    assert.ok([200, 503].includes(r.status));
  });
  it('CORS does not reflect an unknown origin', async () => {
    const r = await live('/api/catalog', 'GET', { Origin: 'https://evil.example' });
    assert.notStrictEqual(r.headers.get('access-control-allow-origin'), 'https://evil.example');
  });
});
