import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, ModePill, Field, inputCls, btnPrimary, btnSecondary, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface TgStatus { bot_username: string; token_configured: boolean; allowlist_count: number; mode: string; live: { username: string; id: number } | null; deeplinks: string[] }

export default function Telegram() {
  const [st, setSt] = useState<TgStatus | null>(null);
  const [error, setError] = useState('');
  const [parseIn, setParseIn] = useState('/status');
  const [parseOut, setParseOut] = useState<unknown>(null);
  const [chatId, setChatId] = useState('');
  const [text, setText] = useState('');
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async (live = false) => {
    try { setError(''); setSt(await api<TgStatus>(`/api/telegram${live ? '?live=1' : ''}`)); }
    catch (e) { setError(errMsg(e)); }
  };
  useEffect(() => { load(); }, []);

  const parse = async (e: React.FormEvent) => {
    e.preventDefault();
    try { setParseOut(await api('/api/telegram', { method: 'POST', body: { action: 'parse_test', text: parseIn } })); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    try { const r = await api<{ message_id: number }>('/api/telegram', { method: 'POST', body: { action: 'send', chat_id: chatId, text } }); notify('ok', `Sent (message ${r.message_id}).`); setText(''); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (error && !st) return <ErrorBox message={error} onRetry={() => load()} />;
  if (!st) return <Spinner label="Loading telegram status" />;
  return (
    <div>
      <h1 className="page-title">Telegram</h1>
      <p className="page-sub">Bot {st.bot_username} · allow-list enforced · default deny outside the allow-list.</p>
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <section className="card" aria-label="Connection">
          <div className="flex items-center justify-between"><h2 className="text-lg font-extrabold">Connection</h2><ModePill mode={st.mode} /></div>
          <ul className="mt-3 text-sm">
            <li>Token configured: <strong>{st.token_configured ? 'Yes' : 'No'}</strong></li>
            <li>Allow-list entries: <strong>{st.allowlist_count}</strong></li>
            <li>Live identity: <strong>{st.live ? `@${st.live.username} (${st.live.id})` : 'not checked'}</strong></li>
            <li>Deeplinks: <span className="font-mono text-xs">{st.deeplinks.join(', ')}</span></li>
          </ul>
          {!st.token_configured && <p className="mt-3 rounded-xl bg-stone-100 p-3 text-sm" role="note">Telegram is <strong>unavailable</strong>: TELEGRAM_BOT_TOKEN is not set on the server. Webhook and sends are blocked until an operator configures it. See Docs → Installation.</p>}
          {canWrite && <div className="mt-3 flex gap-2"><button className={btnSecondary} onClick={() => load(true)}>Check live (getMe)</button></div>}
        </section>
        <section className="card" aria-label="Command parser test (mocked)">
          <div className="flex items-center justify-between"><h2 className="text-lg font-extrabold">Command parser</h2><ModePill mode="mocked" /></div>
          <p className="text-sm text-[#57534e]">Local parse only — nothing is sent. Supported: /start /help /status /tasks /task /approvals /yes /no.</p>
          <form onSubmit={parse} className="mt-3 flex gap-2">
            <input aria-label="Command to parse" className={inputCls} value={parseIn} onChange={(e) => setParseIn(e.target.value)} />
            <button className={btnSecondary} type="submit">Parse</button>
          </form>
          {parseOut !== null && <pre className="mt-2 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(parseOut, null, 2)}</pre>}
        </section>
      </div>
      <section className="card mt-4" aria-label="Send message">
        <h2 className="text-lg font-extrabold">Send a message</h2>
        <p className="text-sm text-[#57534e]">Operator+. Only allow-listed chat ids. Fails honestly when unconfigured.</p>
        {canWrite ? (
          <form onSubmit={send} className="mt-3 grid gap-3 md:grid-cols-[200px_1fr_auto]">
            <Field label="Chat ID" htmlFor="tgc"><input id="tgc" className={inputCls} value={chatId} onChange={(e) => setChatId(e.target.value)} required /></Field>
            <Field label="Text" htmlFor="tgt"><input id="tgt" className={inputCls} value={text} onChange={(e) => setText(e.target.value)} required maxLength={4000} /></Field>
            <div className="flex items-end"><button className={btnPrimary} type="submit">Send</button></div>
          </form>
        ) : <p className="mt-2 text-sm text-[#6b655e]">Viewers cannot send.</p>}
      </section>
      <Toasts toasts={toasts} />
    </div>
  );
}
