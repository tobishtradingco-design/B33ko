export interface GatewayEnv {
  HARK_GATEWAY_TOKEN?: string;
}

export function authorizeBearer(authHeader: string | null, expectedToken?: string): boolean {
  if (!expectedToken || !authHeader) return false;
  const prefix = "Bearer ";
  if (!authHeader.startsWith(prefix)) return false;
  const provided = authHeader.slice(prefix.length);
  return provided.length > 0 && provided === expectedToken;
}

export default {
  async fetch(request: Request, env: GatewayEnv): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/health") {
      return new Response(JSON.stringify({ ok: true, mode: "cloudflare-worker-scaffold", live: false }), {
        status: 200,
        headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
      });
    }
    if (!authorizeBearer(request.headers.get("Authorization"), env.HARK_GATEWAY_TOKEN)) {
      return new Response(JSON.stringify({ error: "unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
      });
    }
    return new Response(JSON.stringify({ ok: true, path: url.pathname, live: false }), {
      status: 200,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  },
};
