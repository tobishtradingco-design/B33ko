// The single-function router must expose every handler under its old /api/<name> URL.
import { describe, it } from 'node:test';
import assert from 'node:assert';
import { readdirSync } from 'node:fs';
import handler, { ROUTES, routeName } from '../api/index.js';

function mockRes() {
  const r = { code: 200, body: null };
  r.status = c => { r.code = c; return r; };
  r.json = b => { r.body = b; return r; };
  return r;
}

describe('api router', () => {
  it('covers every route file', () => {
    const files = readdirSync(new URL('../api/_routes/', import.meta.url))
      .filter(f => f.endsWith('.js') && !f.startsWith('_') && !['db-client.js', 'db-wake.js'].includes(f))
      .map(f => f.replace(/\.js$/, ''));
    assert.deepStrictEqual(Object.keys(ROUTES).sort(), files.sort());
  });
  it('only one deployable function in api/', () => {
    const fns = readdirSync(new URL('../api/', import.meta.url)).filter(f => f.endsWith('.js') && !f.startsWith('_'));
    assert.deepStrictEqual(fns, ['index.js']);
  });
  it('resolves the route from the rewrite query or the path', () => {
    assert.strictEqual(routeName({ query: { __route: 'health' }, url: '/api?__route=health' }), 'health');
    assert.strictEqual(routeName({ query: { __route: ['telegram', 'update'] } }), 'telegram');
    assert.strictEqual(routeName({ query: {}, url: '/api/agent-memory?id=3' }), 'agent-memory');
  });
  it('unknown routes 404 without touching handlers', async () => {
    const res = mockRes();
    await handler({ query: { __route: 'constructor' }, url: '/api/constructor' }, res);
    assert.strictEqual(res.code, 404);
  });
});
