// G29: provider chain, safety limits and queue limits.
// Read from /api/status when the backend sends them; otherwise callers show the
// SAMPLE_* values below, always labelled Sample. Parsing is tolerant of a few shapes
// so the UI keeps working while the status endpoint evolves.

export interface ProviderLink { name: string; mode?: string; active?: boolean; configured?: boolean }
export interface Limit { label: string; value: string }
export interface OpsSection<T> { items: T; live: boolean }

type Dict = Record<string, unknown>;
const isObj = (v: unknown): v is Dict => !!v && typeof v === 'object' && !Array.isArray(v);

function pick(src: unknown, ...paths: string[]): unknown {
  if (!isObj(src)) return undefined;
  for (const p of paths) {
    let cur: unknown = src;
    for (const k of p.split('.')) cur = isObj(cur) ? cur[k] : undefined;
    if (cur !== undefined && cur !== null) return cur;
  }
  return undefined;
}

const humanize = (k: string) => k.replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/^./, (c) => c.toUpperCase());

function fmtValue(key: string, v: unknown): string {
  if (typeof v === 'boolean') return v ? 'on' : 'off';
  if (typeof v === 'number') {
    const k = key.toLowerCase();
    if (k.endsWith('_ms') || k.endsWith('ms')) return `${v / 1000}s`;
    if (k.endsWith('_seconds') || k.endsWith('_sec') || k.endsWith('_s')) return `${v}s`;
    if (k.endsWith('_bytes')) return v >= 1048576 ? `${Math.round(v / 1048576)} MiB` : `${Math.round(v / 1024)} KiB`;
    if (k.endsWith('_mb') || k.endsWith('_mib')) return `${v} MiB`;
    return String(v);
  }
  if (typeof v === 'string') return v;
  return JSON.stringify(v);
}

export function parseLimits(raw: unknown): Limit[] | null {
  if (Array.isArray(raw)) {
    const out = raw.flatMap((r) => (isObj(r) && (r.label || r.name || r.key) && r.value !== undefined
      ? [{ label: String(r.label ?? r.name ?? r.key), value: fmtValue(String(r.key ?? r.name ?? ''), r.value) }] : []));
    return out.length ? out : null;
  }
  if (isObj(raw)) {
    const out = Object.entries(raw).filter(([, v]) => v !== null && v !== undefined && typeof v !== 'object').map(([k, v]) => ({ label: humanize(k.replace(/_(ms|seconds|sec|s|bytes|mb|mib)$/i, '')), value: fmtValue(k, v) }));
    return out.length ? out : null;
  }
  return null;
}

export function parseProviders(raw: unknown): ProviderLink[] | null {
  // accepts ['ollama', ...], [{provider|name, mode, active, credential_configured}], or {fallback_order, providers, active_provider}
  if (isObj(raw)) {
    const order = Array.isArray(raw.fallback_order) ? raw.fallback_order.map(String) : null;
    const list = Array.isArray(raw.providers) ? parseProviders(raw.providers) : null;
    const active = typeof raw.active_provider === 'string' ? raw.active_provider : undefined;
    const base: ProviderLink[] | null = list ?? order?.map((name): ProviderLink => ({ name })) ?? null;
    if (!base) return null;
    const sorted = order ? [...base].sort((a, b) => order.indexOf(a.name) - order.indexOf(b.name)) : base;
    return sorted.map((p) => ({ ...p, active: p.active ?? (active ? p.name === active : undefined) }));
  }
  if (!Array.isArray(raw) || raw.length === 0) return null;
  const out = raw.flatMap((r): ProviderLink[] => {
    if (typeof r === 'string') return [{ name: r }];
    if (isObj(r) && (r.provider || r.name)) {
      return [{
        name: String(r.provider ?? r.name),
        mode: typeof r.mode === 'string' ? r.mode : undefined,
        active: typeof r.active === 'boolean' ? r.active : undefined,
        configured: typeof r.credential_configured === 'boolean' ? r.credential_configured : typeof r.configured === 'boolean' ? r.configured : undefined,
      }];
    }
    return [];
  });
  return out.length ? out : null;
}

// Sample values: the defaults written in the worker/queue source at the time of this build.
// They are examples, never live readings, and the UI must label them Sample.
export const SAMPLE_PROVIDERS: ProviderLink[] = [{ name: 'ollama' }, { name: 'openrouter' }, { name: 'groq' }, { name: 'gemini' }];
export const SAMPLE_SAFETY: Limit[] = [
  { label: 'Approval window', value: '120s' },
  { label: 'Sandbox time', value: '10s' },
  { label: 'Sandbox memory', value: '256 MiB' },
  { label: 'Web fetch', value: 'public http(s) only, 12s, 200 KiB' },
];
export const SAMPLE_QUEUE: Limit[] = [
  { label: 'Jobs per tick', value: '5' },
  { label: 'Lease', value: '300s' },
  { label: 'Max attempts', value: '3 (1-10)' },
  { label: 'Retry backoff', value: 'attempts x 60s' },
  { label: 'LLM call timeout', value: '45s' },
];

export interface OpsStatus {
  providers: OpsSection<ProviderLink[]>;
  safety: OpsSection<Limit[]>;
  queue: OpsSection<Limit[]>;
}

export function readOps(status: unknown, providersApi?: unknown): OpsStatus {
  const p = parseProviders(pick(status, 'provider_chain', 'providerChain', 'providers', 'router.providers', 'router')) ?? parseProviders(providersApi);
  const s = parseLimits(pick(status, 'safety_limits', 'safetyLimits', 'safety', 'limits.safety'));
  const q = parseLimits(pick(status, 'queue_limits', 'queueLimits', 'queue.limits', 'limits.queue'));
  return {
    providers: p ? { items: p, live: true } : { items: SAMPLE_PROVIDERS, live: false },
    safety: s ? { items: s, live: true } : { items: SAMPLE_SAFETY, live: false },
    queue: q ? { items: q, live: true } : { items: SAMPLE_QUEUE, live: false },
  };
}
