import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, ModePill, Field, inputCls, btnPrimary, btnSecondary, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import { PlainTextToggle, usePlainText } from '../lib/plainText';

interface Agent { id: number; name: string; kind: string; provider: string; model: string | null; status: string; config: unknown; heartbeat_at: string | null; memory_count: number; task_count: number }
interface Fact { id: number; fact: string; created_at: string }

export default function AgentDetail() {
  const { id } = useParams();
  const [agent, setAgent] = useState<Agent | null>(null);
  const [facts, setFacts] = useState<Fact[]>([]);
  const [q, setQ] = useState('');
  const [fact, setFact] = useState('');
  const [error, setError] = useState('');
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';
  const { t } = usePlainText();

  const load = async (query = '') => {
    try {
      setError('');
      setAgent(await api<Agent>(`/api/agents?id=${id}`));
      setFacts(await api<Fact[]>(`/api/agent-memory?agent_id=${id}${query ? `&q=${encodeURIComponent(query)}` : ''}`));
    } catch (e) { setError(errMsg(e)); }
  };
  useEffect(() => { load(); }, [id]);

  const remember = async (e: React.FormEvent) => {
    e.preventDefault();
    try { await api('/api/agent-memory', { method: 'POST', body: { agent_id: Number(id), fact } }); setFact(''); notify('ok', 'Memory saved.'); load(q); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const forget = async (fid: number) => {
    try { await api('/api/agent-memory', { method: 'DELETE', body: { id: fid } }); notify('ok', 'Memory removed.'); load(q); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const beat = async () => {
    try { await api('/api/agents', { method: 'PUT', body: { id: Number(id), heartbeat: true } }); notify('ok', 'Heartbeat recorded.'); load(q); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (error) return <ErrorBox message={error} onRetry={() => load(q)} />;
  if (!agent) return <Spinner label="Loading agent" />;
  return (
    <div>
      <Link to="/agents" className="text-sm font-bold underline">← Agents</Link>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="page-title">{t(agent.name)}</h1>
        <ModePill mode={agent.status} />
        {canWrite && <button onClick={beat} className={btnSecondary}>Record heartbeat</button>}
        <PlainTextToggle className="ml-auto" />
      </div>
      <p className="page-sub">{agent.kind} · {agent.provider}{agent.model ? ` / ${agent.model}` : ''} · {agent.memory_count} memories · {agent.task_count} tasks · heartbeat {agent.heartbeat_at ? new Date(agent.heartbeat_at).toLocaleString() : 'never'}</p>
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <section className="card" aria-label="Memory">
          <h2 className="text-lg font-extrabold">Memory</h2>
          <form onSubmit={(e) => { e.preventDefault(); load(q); }} className="mt-3 flex gap-2">
            <input aria-label="Search memory" className={inputCls} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search facts…" />
            <button className={btnSecondary} type="submit">Search</button>
          </form>
          <ul className="mt-3 flex flex-col gap-2">
            {facts.map((f) => (
              <li key={f.id} className="flex items-start justify-between gap-2 rounded-xl bg-[#FAF6F0] px-3 py-2 text-sm">
                <span>{t(f.fact)}<br /><span className="text-xs text-[#6b655e]">{new Date(f.created_at).toLocaleString()}</span></span>
                {canWrite && <button className="text-xs font-bold text-red-700 underline" onClick={() => forget(f.id)}>Forget</button>}
              </li>
            ))}
            {facts.length === 0 && <li className="text-sm text-[#6b655e]">No memories found.</li>}
          </ul>
        </section>
        <section className="card" aria-label="Remember">
          <h2 className="text-lg font-extrabold">Remember something</h2>
          {canWrite ? (
            <form onSubmit={remember} className="mt-3 flex flex-col gap-3">
              <Field label="Fact" htmlFor="fact"><textarea id="fact" className={inputCls} rows={4} value={fact} onChange={(e) => setFact(e.target.value)} required maxLength={2000} placeholder="Durable, useful, non-sensitive fact…" /></Field>
              <div><button className={btnPrimary} type="submit">Save to memory</button></div>
            </form>
          ) : <p className="mt-3 text-sm text-[#6b655e]">Viewers cannot write memory.</p>}
          <h3 className="mt-5 font-extrabold">Config</h3>
          <pre className="mt-2 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{t(JSON.stringify(agent.config, null, 2))}</pre>
        </section>
      </div>
      <Toasts toasts={toasts} />
    </div>
  );
}
