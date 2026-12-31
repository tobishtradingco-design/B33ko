import { describe, it } from 'node:test';
import assert from 'node:assert';
import handler, { loadIndex, search } from '../api/_routes/knowledge.js';

function mockRes() {
  const r = { code: 200, body: null, headers: {} };
  r.status = c => { r.code = c; return r; };
  r.json = b => { r.body = b; return r; };
  r.send = b => { r.body = b; return r; };
  r.end = () => r;
  r.setHeader = (k, v) => { r.headers[k] = v; };
  return r;
}

describe('knowledge index', () => {
  const idx = loadIndex();
  it('has directives, agents and repos', () => {
    assert.ok(idx.directives.length >= 7);
    assert.ok(idx.agents.length >= 60);
    assert.ok(idx.repos.length >= 50);
  });
  it('every item carries a ladder status', () => {
    for (const i of [...idx.agents, ...idx.repos, ...idx.directives]) assert.ok(idx.status_ladder.includes(i.status), i.id);
  });
  it('contains no secrets', () => {
    const s = JSON.stringify(idx);
    assert.ok(!/eyJ[A-Za-z0-9_-]{20,}\.|\d{8,10}:AA[A-Za-z0-9_-]{30,}|sk-[A-Za-z0-9]{20,}|ghp_/.test(s));
  });
  it('search filters agents by division', () => {
    const r = search(idx, { type: 'agents', category: 'Cybersecurity And Defence' });
    assert.ok(r.length >= 10 && r.every(a => a.division === 'Cybersecurity And Defence'));
  });
  it('handler GET returns counts, POST returns 405', async () => {
    const a = mockRes(); await handler({ method: 'GET', headers: {}, query: {} }, a);
    assert.strictEqual(a.code, 200);
    const b = mockRes(); await handler({ method: 'POST', headers: {}, query: {} }, b);
    assert.strictEqual(b.code, 405);
  });
});
