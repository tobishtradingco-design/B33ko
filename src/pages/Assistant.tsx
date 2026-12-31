import { useEffect, useRef, useState } from 'react';
import { Send, Sparkles, Trash2 } from 'lucide-react';
import { api, errMsg } from '../lib/api';

type Msg = { role: 'user' | 'assistant'; content: string; meta?: string; error?: boolean };
const KEY = 'b33ko.agent.chat';
const SUGGESTIONS = [
  'Summarize what B33KO can do for me today',
  'Plan my week of tasks for the ops dashboard',
  'Draft a Telegram update for my team',
  'Which providers are configured and what are they for?',
];

export default function Assistant() {
  const [msgs, setMsgs] = useState<Msg[]>(() => {
    try { return JSON.parse(sessionStorage.getItem(KEY) || '[]'); } catch { return []; }
  });
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const [roles, setRoles] = useState<{ id: number; name: string }[]>([]);
  const [who, setWho] = useState('direct');

  useEffect(() => { api<{ roles: { id: number; name: string }[] }>('/api/agent').then((r) => setRoles(r.roles || [])).catch(() => setRoles([])); }, []);

  useEffect(() => { sessionStorage.setItem(KEY, JSON.stringify(msgs.slice(-40))); end.current?.scrollIntoView({ behavior: 'smooth' }); }, [msgs, busy]);

  const send = async (content: string) => {
    const c = content.trim();
    if (!c || busy) return;
    const next: Msg[] = [...msgs, { role: 'user', content: c }];
    setMsgs(next); setText(''); setBusy(true);
    try {
      const r = await api<{ text: string; provider: string; model: string; roles?: string[] }>('/api/agent', {
        method: 'POST', body: { mode: who === 'team' ? 'team' : 'direct', agent_id: /^\d+$/.test(who) ? Number(who) : undefined, messages: next.filter((m) => !m.error).map(({ role, content }) => ({ role, content })) },
      });
      setMsgs([...next, { role: 'assistant', content: r.text, meta: `${r.roles && r.roles.length ? r.roles.join(', ') + ' · ' : ''}${r.provider} · ${r.model}` }]);
    } catch (e) {
      setMsgs([...next, { role: 'assistant', content: errMsg(e), error: true }]);
    } finally { setBusy(false); }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] max-w-3xl flex-col">
      <header className="mb-4 flex items-center justify-between gap-3">
        <div>
          <h1 className="page-title flex items-center gap-2"><Sparkles size={22} aria-hidden className="text-[#E0A800]" /> Agent</h1>
          <p className="page-sub">Live AI, answered by Groq with Gemini and OpenRouter as backups. Same agent as @Be3ko_bot.</p>
        </div>
        <div className="flex items-center gap-2">
        <label htmlFor="agent-who" className="sr-only">Who answers</label>
        <select id="agent-who" value={who} onChange={(e) => setWho(e.target.value)} className="rounded-xl border border-black/15 bg-white px-3 py-2 text-sm font-semibold">
          <option value="direct">B33KO agent</option>
          <option value="team">Team (auto-picks roles)</option>
          {roles.map((r) => <option key={r.id} value={String(r.id)}>{r.name}</option>)}
        </select>
        {msgs.length > 0 && (
          <button type="button" onClick={() => setMsgs([])} className="flex items-center gap-1 rounded-xl border border-black/10 px-3 py-2 text-sm font-semibold hover:bg-black/5" aria-label="Clear conversation">
            <Trash2 size={16} aria-hidden /> Clear
          </button>
        )}
        </div>
      </header>

      <section className="flex-1 space-y-3 overflow-y-auto rounded-2xl border border-black/10 bg-white p-4" aria-live="polite">
        {msgs.length === 0 && (
          <div className="grid h-full place-content-center gap-3 text-center">
            <p className="text-lg font-bold">What should we get done?</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" onClick={() => send(s)} className="rounded-xl border border-black/10 bg-[#FAF6F0] px-3 py-2 text-left text-sm font-medium hover:border-[#FFC800] hover:bg-[#FFF5CC]">{s}</button>
              ))}
            </div>
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={m.role === 'user' ? 'flex justify-end' : 'flex justify-start'}>
            <div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${m.role === 'user' ? 'bg-[#141414] text-white' : m.error ? 'border border-red-200 bg-red-50 text-red-800' : 'bg-[#FFF5CC] text-[#141414]'}`}>
              {m.content}
              {m.meta && <div className="mt-1 text-[11px] font-semibold uppercase tracking-wide opacity-50">{m.meta}</div>}
            </div>
          </div>
        ))}
        {busy && <div className="flex justify-start"><div className="rounded-2xl bg-[#FFF5CC] px-4 py-3 text-sm"><span className="animate-pulse">B33KO is thinking…</span></div></div>}
        <div ref={end} />
      </section>

      <form className="mt-3 flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <label htmlFor="agent-input" className="sr-only">Message the agent</label>
        <textarea id="agent-input" rows={1} value={text} onChange={(e) => setText(e.target.value)} maxLength={4000}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(text); } }}
          placeholder="Ask B33KO anything…" className="min-h-[48px] flex-1 resize-none rounded-2xl border border-black/15 bg-white px-4 py-3 text-[15px] outline-none focus:border-[#FFC800] focus:ring-2 focus:ring-[#FFC800]/40" />
        <button type="submit" disabled={busy || !text.trim()} className="grid h-12 w-12 place-items-center rounded-2xl bg-[#FFC800] text-[#141414] transition hover:brightness-95 disabled:opacity-40" aria-label="Send">
          <Send size={18} aria-hidden />
        </button>
      </form>
    </div>
  );
}
