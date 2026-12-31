// Every Supabase table the API reads or writes must be created by migrations/001_init.sql.
// Guards against the "missing app_settings table" class of deploy failure.
import { describe, it } from 'node:test';
import assert from 'node:assert';
import { readFileSync, readdirSync } from 'node:fs';

const sql = readFileSync(new URL('../migrations/001_init.sql', import.meta.url), 'utf8');
const created = new Set([...sql.matchAll(/CREATE TABLE IF NOT EXISTS\s+([a-z_]+)/gi)].map(m => m[1].toLowerCase()));

const apiDir = new URL('../api/_routes/', import.meta.url);
const used = new Map();
for (const f of readdirSync(apiDir).filter(f => f.endsWith('.js'))) {
  const src = readFileSync(new URL(f, apiDir), 'utf8');
  for (const m of src.matchAll(/\.from\(\s*'([a-z_]+)'\s*\)/g)) {
    if (!used.has(m[1])) used.set(m[1], new Set());
    used.get(m[1]).add(f);
  }
}

describe('schema coverage', () => {
  it('api uses at least the core tables', () => {
    for (const t of ['app_settings', 'tasks', 'queue_jobs']) assert.ok(used.has(t), t);
  });
  it('every table used by api/ exists in migrations/001_init.sql', () => {
    const missing = [...used.keys()].filter(t => !created.has(t))
      .map(t => `${t} (${[...used.get(t)].join(', ')})`);
    assert.deepStrictEqual(missing, []);
  });
});
