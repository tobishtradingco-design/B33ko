import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface Task { id: number; title: string; description: string | null; agent_id: number | null; status: string; priority: string; payload: Record<string, unknown>; result: unknown; approval_id: number | null; created_by: string; updated_at: string }
interface Agent { id: number; name: string }

const NEXT: Record<string, string[]> = { draft: ['queued', 'cancelled'], queued: ['running', 'draft', 'cancelled'], running: ['done', 'failed', 'cancelled'], failed: ['queued', 'cancelled'], cancelled: ['draft'], needs_approval: ['running', 'failed', 'cancelled'], done: [] };

export default function Tasks() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [detail, setDetail] = useState<(Task & { jobs: { id: number; kind: string; status: string; last_error: string | null }[] }) | null>(null);
  const [form, setForm] = useState({ title: '', description: '', priority: 'normal', agent_id: '', job_kind: 'note', url: '', prompt: '' });
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async () => {
    try {
      setError('');
      setTasks(await api<Task[]>(`/api/tasks${status ? `?status=${status}` : ''}`));
      setAgents(await api<Agent[]>('/api/agents'));
    } catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, [status]);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, unknown> = { job_kind: form.job_kind };
    if (form.job_kind === 'web_fetch') payload.url = form.url;
    if (form.job_kind === 'llm') payload.prompt = form.prompt;
    try {
      await api('/api/tasks', { method: 'POST', body: { title: form.title, description: form.description, priority: form.priority, agent_id: form.agent_id ? Number(form.agent_id) : null, payload } });
      notify('ok', 'Task created as draft.'); setShow(false);
      setForm({ title: '', description: '', priority: 'normal', agent_id: '', job_kind: 'note', url: '', prompt: '' });
      load();
    } catch (e) { notify('err', errMsg(e)); }
  };

  const transition = async (id: number, to: string) => {
    try { await api('/api/tasks', { method: 'POST', body: { action: 'transition', id, to } }); notify('ok', `Task → ${to}.`); load(); setDetail(null); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const requestApproval = async (id: number) => {
    const note = prompt('Approval note (optional):') || '';
    try { await api('/api/tasks', { method: 'POST', body: { action: 'request_approval', id, note } }); notify('ok', 'Approval requested.'); load(); setDetail(null); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (id: number) => {
    if (!confirm('Delete this task and its jobs?')) return;
    try { await api('/api/tasks', { method: 'DELETE', body: { id } }); notify('ok', 'Task deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const open = async (id: number) => {
    try { setDetail(await api(`/api/tasks?id=${id}`)); } catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading tasks" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="page-title">Tasks</h1><p className="page-sub">Orchestrated lifecycle: draft → queued → running → done, with approval enforcement.</p></div>
        <div className="flex gap-2">
          <select aria-label="Filter by status" className={inputCls} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {['draft', 'queued', 'running', 'needs_approval', 'done', 'failed', 'cancelled'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          {canWrite && <button onClick={() => setShow(true)} className={btnPrimary}>New task</button>}
        </div>
      </div>
      {tasks.length === 0 ? <div className="mt-5"><Empty title="No tasks" hint="Create one, or run a workflow." /></div> : (
        <div className="mt-5 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>ID</th><th>Title</th><th>Status</th><th>Priority</th><th>Agent</th><th>Updated</th><th>Actions</th></tr></thead>
            <tbody>
              {tasks.map((t) => (
                <tr key={t.id}>
                  <td>#{t.id}</td>
                  <td><button className="font-bold underline" onClick={() => open(t.id)}>{t.title}</button><br /><span className="text-xs text-[#6b655e]">by {t.created_by}</span></td>
                  <td><ModePill mode={t.status} />{t.approval_id ? <span className="ml-1 text-xs">appr #{t.approval_id}</span> : null}</td>
                  <td>{t.priority}</td>
                  <td>{t.agent_id ? (agents.find((a) => a.id === t.agent_id)?.name || `#${t.agent_id}`) : '—'}</td>
                  <td className="text-sm text-[#6b655e]">{new Date(t.updated_at).toLocaleString()}</td>
                  <td><div className="flex flex-wrap gap-1.5">
                    {canWrite && (NEXT[t.status] || []).map((n) => <button key={n} className={btnSecondary} onClick={() => transition(t.id, n)}>→ {n}</button>)}
                    {canWrite && ['draft', 'queued', 'running'].includes(t.status) && <button className={btnSecondary} onClick={() => requestApproval(t.id)}>Request approval</button>}
                    {role === 'admin' && <button className={btnDanger} onClick={() => remove(t.id)}>Delete</button>}
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {show && (
        <Modal title="New task" onClose={() => setShow(false)}>
          <form onSubmit={create} className="flex flex-col gap-4">
            <Field label="Title" htmlFor="tt"><input id="tt" className={inputCls} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required maxLength={200} /></Field>
            <Field label="Description" htmlFor="td"><textarea id="td" className={inputCls} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} maxLength={5000} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Priority" htmlFor="tp"><select id="tp" className={inputCls} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>{['low', 'normal', 'high', 'urgent'].map((p) => <option key={p} value={p}>{p}</option>)}</select></Field>
              <Field label="Agent" htmlFor="ta"><select id="ta" className={inputCls} value={form.agent_id} onChange={(e) => setForm({ ...form, agent_id: e.target.value })}><option value="">Unassigned</option>{agents.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></Field>
            </div>
            <Field label="Worker job kind (when queued)" htmlFor="tk"><select id="tk" className={inputCls} value={form.job_kind} onChange={(e) => setForm({ ...form, job_kind: e.target.value })}>{['note', 'web_fetch', 'llm', 'telegram_notify'].map((k) => <option key={k} value={k}>{k}</option>)}</select></Field>
            {form.job_kind === 'web_fetch' && <Field label="URL" htmlFor="tu"><input id="tu" className={inputCls} value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://…" /></Field>}
            {form.job_kind === 'llm' && <Field label="Prompt" htmlFor="tpr"><textarea id="tpr" className={inputCls} rows={3} value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} placeholder="Requires a live provider credential." /></Field>}
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Create draft</button></div>
          </form>
        </Modal>
      )}
      {detail && (
        <Modal title={`Task #${detail.id}`} onClose={() => setDetail(null)}>
          <p className="font-bold">{detail.title}</p>
          <p className="mt-1 text-sm text-[#57534e]">{detail.description || 'No description.'}</p>
          <div className="mt-2 flex gap-2"><ModePill mode={detail.status} /><span className="text-sm">{detail.priority}</span></div>
          <h3 className="mt-4 font-extrabold">Payload</h3>
          <pre className="mt-1 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(detail.payload, null, 2)}</pre>
          <h3 className="mt-4 font-extrabold">Result</h3>
          <pre className="mt-1 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(detail.result ?? null, null, 2)}</pre>
          <h3 className="mt-4 font-extrabold">Jobs ({detail.jobs.length})</h3>
          <ul className="mt-1 text-sm">{detail.jobs.map((j) => <li key={j.id}>#{j.id} {j.kind} — <ModePill mode={j.status} /> {j.last_error ? <span className="text-red-700">{j.last_error}</span> : null}</li>)}</ul>
          <p className="mt-3 text-sm"><Link to="/queue" className="underline font-bold">Open queue →</Link></p>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
