import { BUILD_ID, APP_NAME, cors, ok, rateLimitBackend } from './_lib.js';
import supabase from './db-client.js';

// Env names the API needs to serve data. Each entry is satisfied when any one
// of its names is set. Only names are ever reported, never values.
export const REQUIRED_ENV = [
  ['SUPABASE_URL', 'VITE_SUPABASE_URL'],
  ['SUPABASE_SERVICE_ROLE_KEY'],
];
// Needed for specific features; reported so operators can see what is off.
export const OPTIONAL_ENV = [
  'ADMIN_API_KEY',
  'ALLOWED_ORIGINS',
  'TELEGRAM_BOT_TOKEN',
  'TELEGRAM_WEBHOOK_SECRET',
  'TELEGRAM_ALLOWED_IDS',
  'UPSTASH_REDIS_REST_URL',
  'UPSTASH_REDIS_REST_TOKEN',
];

const isSet = (name) => typeof process.env[name] === 'string' && process.env[name].trim() !== '';

export function envReport() {
  const missing_required = REQUIRED_ENV.filter((alts) => !alts.some(isSet)).map((alts) => alts.join(' or '));
  const missing_optional = OPTIONAL_ENV.filter((n) => !isSet(n));
  return { missing_required, missing_optional };
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (req.method !== 'GET') return res.status(405).json({ error: 'method_not_allowed', message: 'Method not allowed' });
  res.setHeader('Cache-Control', 'no-store');

  const production = process.env.NODE_ENV === 'production' || process.env.VERCEL_ENV === 'production';
  const { missing_required, missing_optional } = envReport();
  const base = {
    service: 'b33ko-ops',
    app: APP_NAME,
    build: BUILD_ID,
    missing_env: missing_required,
    missing_optional_env: missing_optional,
    rate_limit_backend: rateLimitBackend(),
    time: new Date().toISOString(),
  };

  if (missing_required.length) {
    const body = {
      ...base,
      status: production ? 'unavailable' : 'degraded',
      error: production ? 'service_unavailable' : undefined,
      message: 'Required environment variables are not set: ' + missing_required.join(', '),
      db: 'not_configured',
      db_latency_ms: 0,
    };
    return res.status(production ? 503 : 200).json(body);
  }

  let db = 'unknown';
  const t0 = Date.now();
  try {
    const { error } = await supabase.from('app_settings').select('id', { head: true, count: 'exact' });
    db = error ? 'error' : 'ok';
  } catch {
    db = 'error';
  }
  const db_latency_ms = Date.now() - t0;

  if (db !== 'ok' && production) {
    return res.status(503).json({ ...base, status: 'unavailable', error: 'service_unavailable', message: 'Database not reachable', db, db_latency_ms });
  }
  return ok(res, { ...base, status: db === 'ok' ? 'ok' : 'degraded', db, db_latency_ms });
}
