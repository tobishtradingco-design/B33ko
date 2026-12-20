import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { createHandler, resetLimiterForTests, verifyRequest, signRequest, canonicalString,
  splitAscii, isAllowed, updateIds, type Env } from "../src/worker.js";
import { FixedWindowLimiter, allow } from "../src/ratelimit.js";
import { timingSafeEqual } from "../src/hmac.js";

const NOW = 1_800_000_000_000;
type Call = { url: string; init: RequestInit };

function setup(over: Partial<Env> = {}, status = 200) {
  const calls: Call[] = [];
  const fakeFetch = (async (url: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(url), init: init || {} });
    return new Response(JSON.stringify({ ok: true }), { status, headers: { "Content-Type": "application/json" } });
  }) as typeof fetch;
  const env: Env = { ENABLED: "1", BACKEND_URL: "https://backend.example", HARK_API_TOKEN: "tok",
    GATEWAY_HMAC_SECRET: "hmac-secret", TELEGRAM_WEBHOOK_SECRET: "tg-secret", ALLOW_IDS: "42",
    ALLOWED_ORIGINS: "https://app.example", RATE_LIMIT_PER_MINUTE: "3", ...over };
  const h = createHandler({ fetch: fakeFetch, now: () => NOW });
  return { h, env, calls };
}

function tg(body: unknown, secret = "tg-secret") {
  return new Request("https://gw.example/tg/webhook", { method: "POST",
    headers: { "Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": secret },
    body: JSON.stringify(body) });
}
const upd = (id = 42) => ({ update_id: 1, message: { chat: { id }, from: { id }, text: "hi" } });

beforeEach(() => resetLimiterForTests());

test("health works even when disabled and leaks no secret values", async () => {
  const { h, env } = setup({ ENABLED: "0" });
  const r = await h(new Request("https://gw.example/health"), env);
  assert.equal(r.status, 200);
  const text = await r.text();
  const j = JSON.parse(text);
  assert.equal(j.enabled, false);
  assert.equal(j.configured.hmac, true);
  for (const s of ["tok", "hmac-secret", "tg-secret"]) assert.ok(!text.includes(`"${s}"`));
});

test("disabled flag blocks webhook", async () => {
  const { h, env, calls } = setup({ ENABLED: "0" });
  assert.equal((await h(tg(upd()), env)).status, 503);
  assert.equal(calls.length, 0);
});

test("webhook rejects missing or wrong secret token", async () => {
  const { h, env, calls } = setup();
  assert.equal((await h(tg(upd(), "nope"), env)).status, 401);
  assert.equal((await h(tg(upd(), ""), env)).status, 401);
  const { h: h2, env: env2 } = setup({ TELEGRAM_WEBHOOK_SECRET: "" });
  assert.equal((await h2(tg(upd(), ""), env2)).status, 401);
  assert.equal(calls.length, 0);
});

test("webhook forwards allow-listed update with valid HMAC signature", async () => {
  const { h, env, calls } = setup();
  const body = upd();
  const r = await h(tg(body), env);
  assert.equal(r.status, 200);
  assert.equal(calls.length, 1);
  const c = calls[0];
  assert.equal(c.url, "https://backend.example/api/telegram/update");
  const headers = new Headers(c.init.headers as Record<string, string>);
  assert.equal(headers.get("Authorization"), "Bearer tok");
  const sent = c.init.body as Uint8Array<ArrayBuffer>;
  assert.deepEqual(JSON.parse(new TextDecoder().decode(sent)), body);
  assert.ok(await verifyRequest("hmac-secret", headers, "POST", "/api/telegram/update", sent, NOW / 1000));
  assert.ok(!(await verifyRequest("other", headers, "POST", "/api/telegram/update", sent, NOW / 1000)));
  assert.ok(!(await verifyRequest("hmac-secret", headers, "POST", "/api/telegram/update",
    new TextEncoder().encode("{}") as Uint8Array<ArrayBuffer>, NOW / 1000)));
  assert.ok(!(await verifyRequest("hmac-secret", headers, "POST", "/api/telegram/update", sent,
    NOW / 1000 + 301)));
});

test("non allow-listed update is acknowledged but not forwarded", async () => {
  const { h, env, calls } = setup();
  const r = await h(tg(upd(7)), env);
  assert.equal(r.status, 200);
  assert.equal((await r.json() as { ignored: string }).ignored, "not_allowed");
  assert.equal(calls.length, 0);
});

test("webhook rate limit per sender", async () => {
  const { h, env, calls } = setup();
  for (let i = 0; i < 3; i++) await h(tg(upd()), env);
  const r = await h(tg(upd()), env);
  assert.equal((await r.json() as { ignored: string }).ignored, "rate_limited");
  assert.equal(calls.length, 3);
});

test("backend 5xx maps to 502 so Telegram retries; invalid JSON is 400", async () => {
  const { h, env } = setup({}, 500);
  assert.equal((await h(tg(upd()), env)).status, 502);
  const bad = new Request("https://gw.example/tg/webhook", { method: "POST",
    headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" }, body: "{not json" });
  assert.equal((await h(bad, env)).status, 400);
});

test("misconfigured backend (http) refuses to forward", async () => {
  const { h, env, calls } = setup({ BACKEND_URL: "http://backend.example" });
  assert.equal((await h(tg(upd()), env)).status, 503);
  const { h: h2, env: e2 } = setup({ GATEWAY_HMAC_SECRET: "" });
  assert.equal((await h2(tg(upd()), e2)).status, 503);
  assert.equal(calls.length, 0);
});

test("api proxy: bearer, allow-list, CORS, rate limit, signed forward", async () => {
  const { h, env, calls } = setup();
  const req = (path: string, auth = "Bearer tok") => new Request("https://gw.example" + path,
    { headers: { Authorization: auth, Origin: "https://app.example", "CF-Connecting-IP": "1.2.3.4" } });
  assert.equal((await h(req("/api/status", "Bearer bad"), env)).status, 401);
  assert.equal((await h(req("/api/secret-admin"), env)).status, 404);
  const r = await h(req("/api/status?x=1"), env);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Access-Control-Allow-Origin"), "https://app.example");
  const headers = new Headers(calls[0].init.headers as Record<string, string>);
  assert.ok(await verifyRequest("hmac-secret", headers, "GET", "/api/status?x=1", new Uint8Array(), NOW / 1000));
  await h(req("/api/status"), env);
  await h(req("/api/status"), env);
  const limited = await h(req("/api/status"), env);
  assert.equal(limited.status, 429);
  assert.equal(limited.headers.get("Retry-After"), "60");
  const evil = new Request("https://gw.example/api/status", { headers: { Authorization: "Bearer tok", Origin: "https://evil.example" } });
  assert.equal((await h(evil, env)).headers.get("Access-Control-Allow-Origin"), null);
});

test("rate limit binding preferred, local fallback on binding error", async () => {
  const local = new FixedWindowLimiter(1, 60_000);
  assert.equal(await allow({ limit: async () => ({ success: false }) }, local, "k", 0), false);
  assert.equal(await allow({ limit: async () => { throw new Error("x"); } }, local, "k", 0), true);
  assert.equal(await allow(undefined, local, "k", 0), false);
  assert.equal(local.check("k", 60_000), true); // new window
});

test("helpers", async () => {
  assert.equal(timingSafeEqual("abc", "abc"), true);
  assert.equal(timingSafeEqual("abc", "abd"), false);
  assert.equal(timingSafeEqual("abc", "abcd"), false);
  assert.deepEqual(splitAscii("a*b\u00e9", 2), ["ab", "?"]);
  assert.equal(isAllowed({ ALLOW_IDS: "*" }, "1", ""), true);
  assert.equal(isAllowed({ ALLOW_IDS: "" }, "1", "1"), false);
  assert.deepEqual(updateIds({ callback_query: { from: { id: 5 }, message: { chat: { id: 9 } } } }),
    { chat: "9", from: "5" });
  const s = await canonicalString(10, "post", "/p", "");
  assert.equal(s, "v1\n10\nPOST\n/p\ne3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  const hd = await signRequest("k", "GET", "/p", "", 10);
  assert.match(hd["X-Hark-Signature"], /^v1=[0-9a-f]{64}$/);
});
