import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface WF { id: number; name: string; description: string | null; steps: { title?: string; job_kind?: string }[]; enabled: boolean }

export default function Workflows() {
  const [rows, setRows] = useState<WF[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [form, setForm] = useState({ name: '', description: '', stepsText: '[{"title": "Step 1", "job_kind": "note", "payload": {"note": "hello"}}]' });
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async () => {
    try { setError(''); setRows(await api<WF[]>('/api/workflows')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    let steps: unknown[];
    try { steps = JSON.parse(form.stepsText); if (!Array.isArray(steps)) throw new Error('not array'); }
    catch { notify('err', 'Steps must be a JSON array.'); return; }
    try {
      await api('/api/workflows', { method: 'POST', body: { name: form.name, description: form.description, steps } });
      notify('ok', 'Workflow created.'); setShow(false);
      setForm({ name: '', description: '', stepsText: '[{"title": "Step 1", "job_kind": "note"}]' });
      load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const run = async (id: number) => {
    try {
      const r = await api<{ task_ids: number[] }>('/api/workflows', { method: 'POST', body: { action: 'run', id } });
      notify('ok', `Workflow started: ${r.task_ids.length} tasks queued.`); load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const toggle = async (w: WF) => {
    try { await api('/api/workflows', { method: 'PUT', body: { id: w.id, enabled: !w.enabled } }); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (id: number) => {
    if (!confirm('Delete this workflow?')) return;
    try { await api('/api/workflows', { method: 'DELETE', body: { id } }); notify('ok', 'Workflow deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading workflows" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex items-end justify-between gap-3">
        <div><h1 className="page-title">Workflows</h1><p className="page-sub">Repeatable step templates. Running fans out to real tasks + jobs.</p></div>
        {canWrite && <button onClick={() => setShow(true)} className={btnPrimary}>New workflow</button>}
      </div>
      {rows.length === 0 ? <div className="mt-5"><Empty title="No workflows" /></div> : (
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {rows.map((w) => (
            <article key={w.id} className="card">
              <div className="flex items-start justify-between gap-2">
                <h2 className="font-extrabold">{w.name}</h2>
                <span className="text-xs font-bold uppercase text-[#6b655e]">{w.enabled ? 'enabled' : 'disabled'}</span>
              </div>
              <p className="mt-1 text-sm text-[#57534e]">{w.description || 'No description.'}</p>
              <ol className="mt-2 list-decimal pl-5 text-sm">
                {(w.steps || []).map((s, i) => <li key={i}>{s.title || `step ${i + 1}`} <span className="text-[#6b655e]">({s.job_kind || 'note'})</span></li>)}
              </ol>
              {canWrite && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <button className={btnPrimary} onClick={() => run(w.id)} disabled={!w.enabled}>Run</button>
                  <button className={btnSecondary} onClick={() => toggle(w)}>{w.enabled ? 'Disable' : 'Enable'}</button>
                  {role === 'admin' && <button className={btnDanger} onClick={() => remove(w.id)}>Delete</button>}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
      {show && (
        <Modal title="New workflow" onClose={() => setShow(false)}>
          <form onSubmit={create} className="flex flex-col gap-4">
            <Field label="Name" htmlFor="wn"><input id="wn" className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required maxLength={200} /></Field>
            <Field label="Description" htmlFor="wd"><input id="wd" className={inputCls} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} maxLength={2000} /></Field>
            <Field label="Steps (JSON array)" htmlFor="ws" hint='Each step: {"title", "job_kind": note|web_fetch|llm, "payload": {...}}'>
              <textarea id="ws" className={`${inputCls} font-mono`} rows={6} value={form.stepsText} onChange={(e) => setForm({ ...form, stepsText: e.target.value })} />
            </Field>
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Create</button></div>
          </form>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
