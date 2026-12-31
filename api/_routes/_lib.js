import crypto from 'node:crypto';
export const BUILD_ID = 'b33ko-ops-20261219-01';
export const APP_NAME = 'B33KO Operations Platform';
export const ALLOWED_IDS = process.env.TELEGRAM_ALLOWED_IDS ? process.env.TELEGRAM_ALLOWED_IDS.split(',') : [];

// ---------------------------------------------------------------------------
// Constant-time comparison. Both sides are hashed first so neither the length
// nor the content of the expected secret leaks through timing.
// ---------------------------------------------------------------------------
export function safeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || !a || !b) return false;
  const ha = crypto.createHash('sha256').update(a).digest();
  const hb = crypto.createHash('sha256').update(b).digest();
  return crypto.timingSafeEqual(ha, hb);
}

// Admin automation key. Separate from SUPABASE_SERVICE_ROLE_KEY, which is a
// server-only database credential and must never be accepted from a client.
// Fails closed: when ADMIN_API_KEY is unset, no request is treated as admin.
export function isAdminKey(req) {
  const expected = process.env.ADMIN_API_KEY || '';
  if (!expected) return false;
  const given = req?.headers?.['x-api-key'];
  return safeEqual(Array.isArray(given) ? given[0] : given, expected);
}

// ---------------------------------------------------------------------------
// Rate limiting.
//
// rateLimit(req, res)        synchronous, in-memory, per serverless instance.
//                            Resets on cold start and is not shared between
//                            instances, so it is a soft limit only.
// rateLimitDurable(req, res) async. Uses Upstash Redis REST when
//                            UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN
//                            are set, giving one shared fixed-window counter
//                            across all instances. Falls back to the in-memory
//                            limiter when they are unset or Upstash errors
//                            (fail open to the soft limit, never to no limit).
// ---------------------------------------------------------------------------
export const RATE_LIMIT_PER_MINUTE = Number(process.env.RATE_LIMIT_PER_MINUTE) > 0 ? Number(process.env.RATE_LIMIT_PER_MINUTE) : 100;
const rateStore = new Map();

export function clientKey(req) {
  const xff = req?.headers?.['x-forwarded-for'];
  const first = (Array.isArray(xff) ? xff[0] : xff || '').split(',')[0].trim();
  return first || req?.headers?.['x-real-ip'] || req?.socket?.remoteAddress || 'anon';
}

function tooMany(res) {
  res.setHeader('Retry-After', String(60 - (Math.floor(Date.now() / 1000) % 60)));
  res.status(429).json({ error: 'rate_limited', message: 'Too many requests' });
  return false;
}

function memoryCount(key, windowStart) {
  // Prune old windows so the map cannot grow without bound on a warm instance.
  if (rateStore.size > 5000) {
    for (const k of rateStore.keys()) if (!k.endsWith(`:${windowStart}`)) rateStore.delete(k);
  }
  const storeKey = `${key}:${windowStart}`;
  const count = (rateStore.get(storeKey) || 0) + 1;
  rateStore.set(storeKey, count);
  return count;
}

export function rateLimit(req, res) {
  const windowStart = Math.floor(Date.now() / 60000);
  if (memoryCount(clientKey(req), windowStart) > RATE_LIMIT_PER_MINUTE) return tooMany(res);
  return true;
}

export function rateLimitBackend() {
  return process.env.UPSTASH_REDIS_REST_URL && process.env.UPSTASH_REDIS_REST_TOKEN ? 'upstash' : 'memory';
}

async function upstashCount(key, windowStart) {
  const base = process.env.UPSTASH_REDIS_REST_URL.replace(/\/+$/, '');
  const redisKey = `b33ko:rl:${key}:${windowStart}`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 1500);
  try {
    const r = await fetch(`${base}/pipeline`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${process.env.UPSTASH_REDIS_REST_TOKEN}`, 'Content-Type': 'application/json' },
      body: JSON.stringify([['INCR', redisKey], ['EXPIRE', redisKey, '120']]),
      signal: ctrl.signal,
    });
    if (!r.ok) throw new Error(`upstash ${r.status}`);
    const out = await r.json();
    const n = Number(out?.[0]?.result);
    if (!Number.isFinite(n)) throw new Error('upstash bad response');
    return n;
  } finally {
    clearTimeout(timer);
  }
}

export async function rateLimitDurable(req, res) {
  const windowStart = Math.floor(Date.now() / 60000);
  const key = clientKey(req);
  let count;
  if (rateLimitBackend() === 'upstash') {
    try {
      count = await upstashCount(key, windowStart);
    } catch (e) {
      console.error('[rateLimit] durable backend failed, using in-memory fallback:', e.message);
    }
  }
  if (count === undefined) count = memoryCount(key, windowStart);
  if (count > RATE_LIMIT_PER_MINUTE) return tooMany(res);
  return true;
}

// ---------------------------------------------------------------------------
// CORS: only origins on the allowlist are reflected. ALLOWED_ORIGINS is a
// comma-separated list; default is the production dashboard origin.
// ---------------------------------------------------------------------------
export const DEFAULT_ALLOWED_ORIGINS = ['https://b33ko-ops.vercel.app'];
export function allowedOrigins() {
  const raw = process.env.ALLOWED_ORIGINS;
  if (!raw || !raw.trim()) return DEFAULT_ALLOWED_ORIGINS;
  return raw.split(',').map((s) => s.trim().replace(/\/+$/, '')).filter(Boolean);
}

export function cors(req, res) {
  const origin = req?.headers?.origin;
  res.setHeader('Vary', 'Origin');
  if (origin && allowedOrigins().includes(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-API-Key, X-Telegram-Bot-Api-Secret-Token');
    res.setHeader('Access-Control-Max-Age', '600');
  }
  // Disallowed or missing Origin: no Access-Control-Allow-Origin header, so
  // browsers block cross-origin reads. Same-origin and server-to-server calls
  // are unaffected.
}

export function ok(res, data, status = 200) {
  return res.status(status).json(data);
}

export function fail(res, status, code, message, extra = {}) {
  return res.status(status).json({ error: code, message, ...extra });
}

export function deny(res, ctx, action, resource) {
  return res.status(401).json({ error: 'unauthenticated', message: `Authentication required for ${action} on ${resource}` });
}

export const hasRole = (ctx, ...roles) => ctx.role && roles.includes(ctx.role);

// Auth context shared by endpoints:
//  1. X-API-Key equal to ADMIN_API_KEY (constant-time) -> role admin.
//  2. Authorization: Bearer <Supabase JWT> -> verified with Supabase, role read
//     from app_users (default viewer), same as api/users.js.
//  Anything else fails closed.
export async function authContext(req) {
  if (isAdminKey(req)) return { ok: true, role: 'admin', email: 'admin-api-key@b33ko.dev', via: 'admin_key' };

  const authHeader = req?.headers?.authorization;
  if (typeof authHeader === 'string' && authHeader.startsWith('Bearer ') && authHeader.length > 7) {
    try {
      const { default: supabase } = await import('./db-client.js');
      const { data, error } = await supabase.auth.getUser(authHeader.slice(7));
      const user = data?.user;
      if (error || !user) return { ok: false, role: null, error: 'Invalid or expired token' };
      const { data: appUser } = await supabase.from('app_users').select('role,active').eq('auth_id', user.id).maybeSingle();
      if (appUser && appUser.active === false) return { ok: false, role: null, error: 'Account disabled' };
      return { ok: true, role: appUser?.role || 'viewer', email: user.email, userId: user.id, via: 'jwt' };
    } catch (e) {
      return { ok: false, role: null, error: 'Token verification failed' };
    }
  }

  return { ok: false, role: null, error: 'Unauthorized' };
}

// Rejects objects that carry secret-looking keys (used by settings/integrations).
const SECRET_KEY_RE = /(secret|token|password|passwd|api[_-]?key|private[_-]?key|service[_-]?role|credential)/i;
export function containsSecretKey(value, depth = 0) {
  if (!value || typeof value !== 'object' || depth > 8) return null;
  for (const [k, val] of Object.entries(value)) {
    if (SECRET_KEY_RE.test(k)) return k;
    const inner = containsSecretKey(val, depth + 1);
    if (inner) return inner;
  }
  return null;
}

export function readBody(req) {
  const b = req.body;
  if (!b) return {};
  if (typeof b === 'string') {
    try { return JSON.parse(b); } catch { return {}; }
  }
  return b;
}

// Validator
export const v = {
  str: (val, max = 1000) => (typeof val === 'string' ? val.slice(0, max) : null),
  optStr: (val, max = 1000) => (val != null ? v.str(val, max) : null),
  int: (val, min = -Infinity, max = Infinity) => {
    const n = Number(val);
    return Number.isInteger(n) && n >= min && n <= max ? n : undefined;
  },
  enum: (val, allowed) => allowed.includes(val) ? val : undefined,
  obj: (val) => (val && typeof val === 'object' && !Array.isArray(val) ? val : undefined),
};

// Audit log (console)
export async function audit(email, action, resource, success, details = {}) {
  if (email === 'user/b33ko') return; // Skip internal calls
  console.log(JSON.stringify({ time: new Date().toISOString(), email, action, resource, success, details }));
}

export async function activity(email, action, details = {}) {
  console.log(JSON.stringify({ time: new Date().toISOString(), email, action, details }));
}

// Telegram webhook secret validation
export function validateWebhook(req, res) {
  if (!process.env.TELEGRAM_WEBHOOK_SECRET) return true;
  const headerToken = req.headers['x-telegram-bot-api-secret-token'];
  return safeEqual(headerToken, process.env.TELEGRAM_WEBHOOK_SECRET);
}

// Telegram allowed user validation
export function validateTelegramUser(userId) {
  if (!ALLOWED_IDS.length) return true;
  return ALLOWED_IDS.includes(String(userId));
}