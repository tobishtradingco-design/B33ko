import { describe, it } from 'node:test';
import assert from 'node:assert';
import { chat } from '../api/_routes/_llm.js';
const res = (status, body) => ({ ok: status < 300, status, json: async () => body });
describe('llm chat failover', () => {
  it('no keys -> honest failure', async () => {
    const r = await chat([{ role: 'user', content: 'hi' }], { env: {} });
    assert.strictEqual(r.ok, false);
  });
  it('falls back from groq to gemini', async () => {
    const calls = [];
    const fetchImpl = async (url) => { calls.push(url); return url.includes('groq') ? res(500, {}) : res(200, { model: 'g', choices: [{ message: { content: 'hello' } }] }); };
    const r = await chat([{ role: 'user', content: 'hi' }], { env: { GROQ_API_KEY: 'x', GEMINI_API_KEY: 'y' }, fetchImpl });
    assert.strictEqual(r.ok, true); assert.strictEqual(r.provider, 'gemini'); assert.strictEqual(calls.length, 2);
  });
});
