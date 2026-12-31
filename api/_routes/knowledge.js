import { readFileSync } from 'node:fs';
import { cors, ok, fail, rateLimit } from './_lib.js';

// B33KO knowledge index: directives, agent registry, discovered repos.
// Read-only, public metadata only (no secrets, no personal data). Built by scripts/build-knowledge.py.
let INDEX = null;
export function loadIndex() {
  if (!INDEX) INDEX = JSON.parse(readFileSync(new URL('../../knowledge/index.json', import.meta.url), 'utf8'));
  return INDEX;
}

export function search(index, { type, q, category, status, limit }) {
  const kinds = { agents: 'agents', repos: 'repos', directives: 'directives', sources: 'sources' };
  const key = kinds[type] || 'repos';
  let items = index[key] || [];
  if (q) {
    const s = String(q).toLowerCase().slice(0, 100);
    items = items.filter(i => JSON.stringify(i).toLowerCase().includes(s));
  }
  if (category) items = items.filter(i => (i.category || i.division) === category);
  if (status) items = items.filter(i => i.status === String(status).toUpperCase());
  return items.slice(0, Math.min(Number(limit) || 200, 500));
}

export default async function handler(req, res) {
  cors(req, res);
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (!rateLimit(req, res)) return;
  if (req.method !== 'GET') return fail(res, 405, 'method_not_allowed', 'Method not allowed');
  let index;
  try { index = loadIndex(); } catch { return fail(res, 503, 'knowledge_unavailable', 'Knowledge index not built'); }
  const { type } = req.query || {};
  if (!type) return ok(res, { version: index.version, generated: index.generated, counts: index.counts, status_ladder: index.status_ladder });
  return ok(res, search(index, req.query));
}
