// Rate limiting. Two backends:
//  1. A Cloudflare Rate Limiting binding (env.RATE_LIMITER, configured in wrangler.toml)
//     when present: shared across isolates in the colo.
//  2. Otherwise an in-memory fixed window per isolate. Best effort only: each Worker
//     isolate counts separately, so the real ceiling is limit x isolates.

export interface RateLimitBinding {
  limit(opts: { key: string }): Promise<{ success: boolean }>;
}

export class FixedWindowLimiter {
  private hits = new Map<string, { start: number; count: number }>();
  constructor(private limit: number, private windowMs: number, private maxKeys = 10000) {}

  check(key: string, nowMs: number): boolean {
    if (this.limit <= 0) return true; // 0 disables
    let w = this.hits.get(key);
    if (!w || nowMs - w.start >= this.windowMs) {
      if (this.hits.size >= this.maxKeys) this.evict(nowMs);
      w = { start: nowMs, count: 0 };
      this.hits.set(key, w);
    }
    w.count += 1;
    return w.count <= this.limit;
  }

  private evict(nowMs: number): void {
    for (const [k, w] of this.hits) {
      if (nowMs - w.start >= this.windowMs) this.hits.delete(k);
    }
    if (this.hits.size >= this.maxKeys) this.hits.clear();
  }
}

export async function allow(binding: RateLimitBinding | undefined, local: FixedWindowLimiter,
    key: string, nowMs: number): Promise<boolean> {
  if (binding && typeof binding.limit === "function") {
    try {
      return (await binding.limit({ key })).success;
    } catch {
      // Binding failure falls back to the local window rather than failing open.
    }
  }
  return local.check(key, nowMs);
}
