import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import OpsLimits from '../components/OpsLimits';
import { readOps, type OpsStatus } from '../lib/opsStatus';

interface Job { id: number; task_id: number | null; kind: string; label: string; status: string; attempts: number; max_attempts: number; run_after: string; payload: Record<string, unknown>; result: unknown; last_error: string | null; updated_at: string }

export default function Queue() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [ops, setOps] = useState<OpsStatus>(() => readOps(null));
  const [show, setShow] = useState(false);
  const [detail, setDetail] = useState<Job | null>(null);
  const [ticking, setTicking] = useState(false);
  const [form, setForm] = useState({ label: '', kind: 'note', url: '', prompt: '', note: '', delay_seconds: '0' });
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async () => {
    try { setError(''); setJobs(await api<Job[]>(`/api/queue${status ? `?status=${status}` : ''}`)); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, [status]);
  // Provider chain and limits: /api/status first, /api/providers for the chain; Sample otherwise.
  useEffect(() => {
    let live = true;
    Promise.allSettled([api<unknown>('/api/status'), api<unknown>('/api/providers')]).then(([st, pr]) => {
      if (live) setOps(readOps(st.status === 'fulfilled' ? st.value : null, pr.status === 'fulfilled' ? pr.value : null));
    });
    return () => { live = false; };
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, unknown> = {};
    if (form.kind === 'web_fetch') payload.url = form.url;
    if (form.kind === 'llm') payload.prompt = form.prompt;
    if (form.kind === 'note') payload.note = form.note;
    try {
      await api('/api/queue', { method: 'POST', body: { label: form.label, kind: form.kind, payload, delay_seconds: Number(form.delay_seconds) || 0 } });
      notify('ok', 'Job queued.'); setShow(false);
      setForm({ label: '', kind: 'note', url: '', prompt: '', note: '', delay_seconds: '0' });
      load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const act = async (id: number, action: 'requeue' | 'cancel') => {
    try { await api('/api/queue', { method: 'POST', body: { action, id } }); notify('ok', `Job ${action}d.`); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (id: number) => {
    if (!confirm('Delete this job record?')) return;
    try { await api('/api/queue', { method: 'DELETE', body: { id } }); notify('ok', 'Job deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const tick = async () => {
    setTicking(true);
    try {
      const r = await api<{ jobs_claimed: number; jobs_done: number; jobs_failed: number }>('/api/worker', { method: 'POST', body: { action: 'tick' } });
      notify('ok', `Tick: ${r.jobs_claimed} claimed, ${r.jobs_done} done, ${r.jobs_failed} failed.`); load();
    } catch (e) { notify('err', errMsg(e)); }
    finally { setTicking(false); }
  };

  if (loading) return <Spinner label="Loading queue" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="page-title">Queue</h1><p className="page-sub">Durable jobs with leases, retries and dead-letter. Executed by worker ticks — outcomes are real.</p></div>
        <div className="flex gap-2">
          <select aria-label="Filter by status" className={inputCls} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            {['pending', 'running', 'awaiting_approval', 'done', 'failed', 'dead'].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          {canWrite && <button onClick={tick} disabled={ticking} className={btnSecondary}>{ticking ? 'Ticking…' : 'Run tick'}</button>}
          {canWrite && <button onClick={() => setShow(true)} className={btnPrimary}>Enqueue</button>}
        </div>
      </div>
      <OpsLimits ops={ops} />
      {jobs.length === 0 ? <div className="mt-5"><Empty title="Queue is empty" hint="Enqueue a job or queue a task." /></div> : (
        <div className="mt-5 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>ID</th><th>Label</th><th>Kind</th><th>Status</th><th>Attempts</th><th>Run after</th><th>Error</th><th>Actions</th></tr></thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td>#{j.id}{j.task_id ? <><br /><span className="text-xs">task #{j.task_id}</span></> : null}</td>
                  <td><button className="font-bold underline" onClick={() => setDetail(j)}>{j.label}</button></td>
                  <td>{j.kind}</td>
                  <td><ModePill mode={j.status} /></td>
                  <td>{j.attempts}/{j.max_attempts}</td>
                  <td className="text-sm text-[#6b655e]">{new Date(j.run_after).toLocaleString()}</td>
                  <td className="max-w-[220px] truncate text-sm text-red-700" title={j.last_error || ''}>{j.last_error || '—'}</td>
                  <td><div className="flex flex-wrap gap-1.5">
                    {canWrite && ['failed', 'dead', 'done'].includes(j.status) && <button className={btnSecondary} onClick={() => act(j.id, 'requeue')}>Requeue</button>}
                    {canWrite && ['pending', 'running', 'failed'].includes(j.status) && <button className={btnSecondary} onClick={() => act(j.id, 'cancel')}>Cancel</button>}
                    {role === 'admin' && <button className={btnDanger} onClick={() => remove(j.id)}>Delete</button>}
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {show && (
        <Modal title="Enqueue job" onClose={() => setShow(false)}>
          <form onSubmit={create} className="flex flex-col gap-4">
            <Field label="Label" htmlFor="ql"><input id="ql" className={inputCls} value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} required maxLength={200} /></Field>
            <Field label="Kind" htmlFor="qk"><select id="qk" className={inputCls} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{['note', 'web_fetch', 'llm'].map((k) => <option key={k} value={k}>{k}</option>)}</select></Field>
            {form.kind === 'note' && <Field label="Note" htmlFor="qn"><input id="qn" className={inputCls} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} maxLength={2000} /></Field>}
            {form.kind === 'web_fetch' && <Field label="URL" htmlFor="qu" hint="SSRF-guarded: public http/https only."><input id="qu" className={inputCls} value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://…" /></Field>}
            {form.kind === 'llm' && <Field label="Prompt" htmlFor="qp" hint="Needs a live provider credential or the job fails honestly."><textarea id="qp" className={inputCls} rows={3} value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} /></Field>}
            <Field label="Delay (seconds)" htmlFor="qd"><input id="qd" type="number" min={0} max={604800} className={inputCls} value={form.delay_seconds} onChange={(e) => setForm({ ...form, delay_seconds: e.target.value })} /></Field>
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Enqueue</button></div>
          </form>
        </Modal>
      )}
      {detail && (
        <Modal title={`Job #${detail.id}`} onClose={() => setDetail(null)}>
          <div className="flex gap-2"><ModePill mode={detail.status} /><span className="text-sm">{detail.kind} · {detail.attempts}/{detail.max_attempts}</span></div>
          {detail.last_error && <p className="mt-2 rounded-xl bg-red-50 p-3 text-sm text-red-900" role="alert">{detail.last_error}</p>}
          <h3 className="mt-4 font-extrabold">Payload</h3>
          <pre className="mt-1 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(detail.payload, null, 2)}</pre>
          <h3 className="mt-4 font-extrabold">Result</h3>
          <pre className="mt-1 max-h-64 overflow-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(detail.result ?? null, null, 2)}</pre>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
