// B33KO Cloudflare Worker gateway (G19).
//
// Routes
//   GET  /health          liveness + which settings are present (never their values)
//   POST /tg/webhook      Telegram webhook: secret-token check, allow-list, rate limit,
//                         then forwarded to the Hark backend as an HMAC-signed request
//   *    /api/<allowed>   dashboard API proxy: client bearer check, rate limit, CORS,
//                         forwarded to the backend with bearer + HMAC signature
//
// Flag-gated: everything except /health answers 503 unless ENABLED=1.
// Secrets come only from `wrangler secret put` (see wrangler.toml and README.md).
import { signRequest, timingSafeEqual } from "./hmac.js";
import { FixedWindowLimiter, allow, type RateLimitBinding } from "./ratelimit.js";

export { sanitizeAscii, splitAscii, LongReadBuffer } from "./text.js";
export { signRequest, verifyRequest, canonicalString, timingSafeEqual } from "./hmac.js";

export interface Env {
  ENABLED?: string;
  BACKEND_URL?: string;
  HARK_BACKEND?: string; // legacy alias of BACKEND_URL
  BACKEND_WEBHOOK_PATH?: string;
  BACKEND_TIMEOUT_MS?: string;
  ALLOW_INSECURE_BACKEND?: string;
  HARK_API_TOKEN?: string; // secret
  GATEWAY_HMAC_SECRET?: string; // secret
  TELEGRAM_WEBHOOK_SECRET?: string; // secret
  ALLOW_IDS?: string; // comma-separated chat/user ids, or "*"
  ALLOWED_ORIGINS?: string; // comma-separated
  RATE_LIMIT_PER_MINUTE?: string;
  RATE_LIMITER?: RateLimitBinding;
}

export interface Deps {
  fetch: typeof fetch;
  now: () => number; // ms
}

export const API_ALLOW = new Set(["/api/status", "/api/chat", "/api/approvals", "/api/approve",
  "/api/projects", "/api/jobs", "/api/catalog", "/api/settings"]);
export const WEBHOOK_PATH = "/tg/webhook";
export const MAX_BODY = 1024 * 1024;
const DEFAULT_BACKEND_WEBHOOK_PATH = "/api/telegram/update";

type TgUser = { id?: number };
type TgChat = { id?: number };
type TgMsg = { chat?: TgChat; from?: TgUser };
export interface TgUpdate {
  update_id?: number;
  message?: TgMsg;
  edited_message?: TgMsg;
  channel_post?: TgMsg;
  callback_query?: { from?: TgUser; message?: TgMsg };
}

export function updateIds(u: TgUpdate): { chat: string; from: string } {
  const m = u.message || u.edited_message || u.channel_post || u.callback_query?.message;
  const from = u.callback_query?.from?.id ?? m?.from?.id;
  return { chat: m?.chat?.id != null ? String(m.chat.id) : "", from: from != null ? String(from) : "" };
}

export function allowedIds(env: Env): Set<string> {
  return new Set((env.ALLOW_IDS || "").split(",").map((s) => s.trim()).filter(Boolean));
}

export function isAllowed(env: Env, chat: string, from: string): boolean {
  const ids = allowedIds(env);
  if (ids.has("*")) return true;
  return (chat !== "" && ids.has(chat)) || (from !== "" && ids.has(from));
}

function backendBase(env: Env): string | null {
  const raw = (env.BACKEND_URL || env.HARK_BACKEND || "").replace(/\/+$/, "");
  if (!raw) return null;
  if (raw.startsWith("https://")) return raw;
  if (env.ALLOW_INSECURE_BACKEND === "1" && raw.startsWith("http://")) return raw;
  return null;
}

function json(obj: unknown, status = 200, extra: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff", ...extra },
  });
}

function corsHeaders(env: Env, origin: string | null): Record<string, string> {
  const allowed = (env.ALLOWED_ORIGINS || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (!origin || !allowed.includes(origin)) return {};
  return { "Access-Control-Allow-Origin": origin, "Vary": "Origin",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS" };
}

async function readBody(req: Request): Promise<Uint8Array<ArrayBuffer> | null> {
  const len = Number(req.headers.get("Content-Length") || "0");
  if (Number.isFinite(len) && len > MAX_BODY) return null;
  const buf = new Uint8Array(await req.arrayBuffer());
  return buf.byteLength > MAX_BODY ? null : buf;
}

async function forward(env: Env, deps: Deps, method: string, pathAndQuery: string,
    body: Uint8Array<ArrayBuffer>): Promise<Response> {
  const base = backendBase(env);
  const timeout = Number(env.BACKEND_TIMEOUT_MS || "10000");
  const sig = await signRequest(env.GATEWAY_HMAC_SECRET as string, method, pathAndQuery, body,
    deps.now() / 1000);
  const headers: Record<string, string> = { "Content-Type": "application/json",
    "X-Hark-Gateway": "cf-worker", ...sig };
  if (env.HARK_API_TOKEN) headers["Authorization"] = "Bearer " + env.HARK_API_TOKEN;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeout);
  try {
    const init: RequestInit = { method, headers, signal: ctrl.signal };
    if (method !== "GET" && method !== "HEAD") init.body = body;
    return await deps.fetch(base + pathAndQuery, init);
  } finally {
    clearTimeout(timer);
  }
}

function misconfigured(env: Env): string | null {
  if (!backendBase(env)) return "BACKEND_URL missing or not https";
  if (!env.GATEWAY_HMAC_SECRET) return "GATEWAY_HMAC_SECRET missing";
  return null;
}

let localLimiter: FixedWindowLimiter | null = null;
let localLimit = -1;
export function resetLimiterForTests(): void {
  localLimiter = null;
  localLimit = -1;
}
function limiter(env: Env): FixedWindowLimiter {
  const n = Number(env.RATE_LIMIT_PER_MINUTE ?? "30");
  const limit = Number.isFinite(n) ? n : 30;
  if (!localLimiter || localLimit !== limit) {
    localLimiter = new FixedWindowLimiter(limit, 60_000);
    localLimit = limit;
  }
  return localLimiter;
}

export function health(env: Env): Response {
  return json({ ok: true, service: "b33ko-gateway", enabled: env.ENABLED === "1",
    configured: { backend: !!backendBase(env), hmac: !!env.GATEWAY_HMAC_SECRET,
      telegram_secret: !!env.TELEGRAM_WEBHOOK_SECRET, api_token: !!env.HARK_API_TOKEN,
      allow_ids: allowedIds(env).size > 0, rate_limit_binding: !!env.RATE_LIMITER } });
}

async function telegramWebhook(req: Request, env: Env, deps: Deps): Promise<Response> {
  if (req.method !== "POST") return json({ error: "method not allowed" }, 405, { Allow: "POST" });
  const want = env.TELEGRAM_WEBHOOK_SECRET || "";
  const got = req.headers.get("X-Telegram-Bot-Api-Secret-Token") || "";
  if (!want || !timingSafeEqual(got, want)) return json({ error: "forbidden" }, 401);
  const bad = misconfigured(env);
  if (bad) return json({ error: "gateway misconfigured" }, 503);
  const body = await readBody(req);
  if (!body) return json({ error: "body too large" }, 413);
  let update: TgUpdate;
  try {
    update = JSON.parse(new TextDecoder().decode(body)) as TgUpdate;
  } catch {
    return json({ error: "invalid JSON" }, 400);
  }
  if (!update || typeof update !== "object") return json({ error: "invalid update" }, 400);
  const { chat, from } = updateIds(update);
  // Telegram retries non-2xx answers, so ignored updates are acknowledged with 200.
  if (!isAllowed(env, chat, from)) return json({ ok: true, ignored: "not_allowed" });
  if (!(await allow(env.RATE_LIMITER, limiter(env), "tg:" + (from || chat), deps.now()))) {
    return json({ ok: true, ignored: "rate_limited" });
  }
  let r: Response;
  try {
    r = await forward(env, deps, "POST", env.BACKEND_WEBHOOK_PATH || DEFAULT_BACKEND_WEBHOOK_PATH, body);
  } catch {
    return json({ ok: false, error: "backend unreachable" }, 502); // Telegram will retry
  }
  if (r.status >= 500) return json({ ok: false, error: "backend error", status: r.status }, 502);
  return json({ ok: r.ok, forwarded: true, status: r.status });
}

async function apiProxy(req: Request, env: Env, deps: Deps, url: URL): Promise<Response> {
  const cors = corsHeaders(env, req.headers.get("Origin"));
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (!API_ALLOW.has(url.pathname)) return json({ error: "not found" }, 404, cors);
  const auth = req.headers.get("Authorization") || "";
  if (!env.HARK_API_TOKEN || !timingSafeEqual(auth, "Bearer " + env.HARK_API_TOKEN)) {
    return json({ error: "unauthorized" }, 401, cors);
  }
  const ip = req.headers.get("CF-Connecting-IP") || "unknown";
  if (!(await allow(env.RATE_LIMITER, limiter(env), "api:" + ip, deps.now()))) {
    return json({ error: "rate limited" }, 429, { ...cors, "Retry-After": "60" });
  }
  const bad = misconfigured(env);
  if (bad) return json({ error: "gateway misconfigured" }, 503, cors);
  const body = req.method === "GET" || req.method === "HEAD" ? new Uint8Array() : await readBody(req);
  if (!body) return json({ error: "body too large" }, 413, cors);
  let r: Response;
  try {
    r = await forward(env, deps, req.method, url.pathname + url.search, body);
  } catch {
    return json({ error: "backend unreachable" }, 502, cors);
  }
  return new Response(await r.text(), { status: r.status,
    headers: { "Content-Type": r.headers.get("Content-Type") || "application/json",
      "Cache-Control": "no-store", ...cors } });
}

export function createHandler(deps: Deps) {
  return async function handle(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (url.pathname === "/health") return health(env);
    if (env.ENABLED !== "1") return json({ error: "gateway disabled" }, 503);
    if (url.pathname === WEBHOOK_PATH) return telegramWebhook(req, env, deps);
    if (url.pathname.startsWith("/api/")) return apiProxy(req, env, deps, url);
    return json({ error: "not found" }, 404);
  };
}

const handler = createHandler({ fetch: (i, init) => fetch(i, init), now: () => Date.now() });

export default {
  fetch(req: Request, env: Env): Promise<Response> {
    return handler(req, env);
  },
};
