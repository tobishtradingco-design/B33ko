import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import { PlainTextToggle, usePlainText } from '../lib/plainText';

interface Agent { id: number; name: string; kind: string; provider: string; model: string | null; status: string; heartbeat_at: string | null; created_at: string }

export default function Agents() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [form, setForm] = useState({ name: '', kind: 'operator', provider: 'ollama', model: 'llama3.1' });
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';
  const { t } = usePlainText();

  const load = async () => {
    try { setError(''); setAgents(await api<Agent[]>('/api/agents')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api('/api/agents', { method: 'POST', body: form });
      notify('ok', 'Agent created.'); setShow(false);
      setForm({ name: '', kind: 'operator', provider: 'ollama', model: 'llama3.1' });
      load();
    } catch (err) { notify('err', errMsg(err)); }
  };

  const setStatus = async (id: number, status: string) => {
    try { await api('/api/agents', { method: 'PUT', body: { id, status } }); notify('ok', `Agent ${status}.`); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  const remove = async (id: number) => {
    if (!confirm('Delete this agent? Memory is removed; open tasks block deletion.')) return;
    try { await api('/api/agents', { method: 'DELETE', body: { id } }); notify('ok', 'Agent deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading agents" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex items-end justify-between gap-3">
        <div><h1 className="page-title">Agents</h1><p className="page-sub">Real backend-connected agent records with persistent memory.</p></div>
        <div className="flex items-center gap-2"><PlainTextToggle />{canWrite && <button onClick={() => setShow(true)} className={btnPrimary}>New agent</button>}</div>
      </div>
      {agents.length === 0 ? <div className="mt-5"><Empty title="No agents yet" hint="Create one to get started." /></div> : (
        <div className="mt-5 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>Name</th><th>Kind</th><th>Provider / model</th><th>Status</th><th>Heartbeat</th><th>Actions</th></tr></thead>
            <tbody>
              {agents.map((a) => (
                <tr key={a.id}>
                  <td><Link to={`/agents/${a.id}`} className="font-bold underline">{t(a.name)}</Link></td>
                  <td>{a.kind}</td>
                  <td className="text-sm">{a.provider}{a.model ? ` / ${a.model}` : ''}</td>
                  <td><ModePill mode={a.status} /></td>
                  <td className="text-sm text-[#6b655e]">{a.heartbeat_at ? new Date(a.heartbeat_at).toLocaleString() : 'never'}</td>
                  <td><div className="flex flex-wrap gap-1.5">
                    {canWrite && a.status !== 'active' && <button className={btnSecondary} onClick={() => setStatus(a.id, 'active')}>Activate</button>}
                    {canWrite && a.status === 'active' && <button className={btnSecondary} onClick={() => setStatus(a.id, 'paused')}>Pause</button>}
                    {role === 'admin' && <button className={btnDanger} onClick={() => remove(a.id)}>Delete</button>}
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {show && (
        <Modal title="New agent" onClose={() => setShow(false)}>
          <form onSubmit={create} className="flex flex-col gap-4">
            <Field label="Name" htmlFor="an"><input id="an" className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required maxLength={120} /></Field>
            <Field label="Kind" htmlFor="ak"><input id="ak" className={inputCls} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })} maxLength={60} /></Field>
            <Field label="Provider" htmlFor="ap"><input id="ap" className={inputCls} value={form.provider} onChange={(e) => setForm({ ...form, provider: e.target.value })} maxLength={60} /></Field>
            <Field label="Model" htmlFor="am"><input id="am" className={inputCls} value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} maxLength={120} /></Field>
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Create</button></div>
          </form>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
