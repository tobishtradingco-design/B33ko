// HMAC-SHA256 request signing shared by the gateway and the Hark backend.
//
// Canonical string (one line each, joined with "\n"):
//   v1
//   <unix seconds>
//   <METHOD upper-case>
//   <path + query, as sent to the backend>
//   <hex sha256 of the raw body bytes>
// Headers sent: X-Hark-Timestamp, X-Hark-Signature: v1=<hex hmac>.
// The Python verifier is hark-open/deploy/gateway_hmac.py and uses the same string.

const enc = new TextEncoder();

export const SIG_VERSION = "v1";
export const MAX_SKEW_SECONDS = 300;

export function toHex(buf: ArrayBuffer): string {
  const b = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < b.length; i++) s += b[i].toString(16).padStart(2, "0");
  return s;
}

export async function sha256Hex(data: string | Uint8Array<ArrayBuffer>): Promise<string> {
  const bytes = typeof data === "string" ? enc.encode(data) : data;
  return toHex(await crypto.subtle.digest("SHA-256", bytes));
}

export async function canonicalString(ts: number, method: string, pathAndQuery: string,
    body: string | Uint8Array<ArrayBuffer>): Promise<string> {
  return [SIG_VERSION, String(ts), method.toUpperCase(), pathAndQuery, await sha256Hex(body)].join("\n");
}

export async function hmacHex(secret: string, message: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return toHex(await crypto.subtle.sign("HMAC", key, enc.encode(message)));
}

export async function signRequest(secret: string, method: string, pathAndQuery: string,
    body: string | Uint8Array<ArrayBuffer>, nowSeconds: number): Promise<Record<string, string>> {
  const ts = Math.floor(nowSeconds);
  const sig = await hmacHex(secret, await canonicalString(ts, method, pathAndQuery, body));
  return { "X-Hark-Timestamp": String(ts), "X-Hark-Signature": `${SIG_VERSION}=${sig}` };
}

/** Constant-time string comparison (length leak only). */
export function timingSafeEqual(a: string, b: string): boolean {
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  let diff = ab.length ^ bb.length;
  const n = Math.max(ab.length, bb.length);
  for (let i = 0; i < n; i++) diff |= (ab[i] ?? 0) ^ (bb[i] ?? 0);
  return diff === 0;
}

export async function verifyRequest(secret: string, headers: Headers, method: string,
    pathAndQuery: string, body: string | Uint8Array<ArrayBuffer>, nowSeconds: number): Promise<boolean> {
  const tsRaw = headers.get("X-Hark-Timestamp") || "";
  const sigRaw = headers.get("X-Hark-Signature") || "";
  if (!/^\d{1,12}$/.test(tsRaw) || !sigRaw.startsWith(SIG_VERSION + "=")) return false;
  const ts = Number(tsRaw);
  if (Math.abs(nowSeconds - ts) > MAX_SKEW_SECONDS) return false;
  const want = await hmacHex(secret, await canonicalString(ts, method, pathAndQuery, body));
  return timingSafeEqual(sigRaw.slice(SIG_VERSION.length + 1), want);
}
