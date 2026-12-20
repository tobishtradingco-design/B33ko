import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface Schedule { id: number; name: string; interval_minutes: number; task_template: { title?: string; description?: string; job_kind?: string }; enabled: boolean; last_run_at: string | null; next_run_at: string }

export default function Schedules() {
  const [rows, setRows] = useState<Schedule[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [form, setForm] = useState({ name: '', interval_minutes: '60', title: '', job_kind: 'note', enabled: true });
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async () => {
    try { setError(''); setRows(await api<Schedule[]>('/api/schedules')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api('/api/schedules', { method: 'POST', body: { name: form.name, interval_minutes: Number(form.interval_minutes), enabled: form.enabled, task_template: { title: form.title || form.name, job_kind: form.job_kind, payload: { note: 'from schedule' } } } });
      notify('ok', 'Schedule created.'); setShow(false);
      setForm({ name: '', interval_minutes: '60', title: '', job_kind: 'note', enabled: true });
      load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const toggle = async (s: Schedule) => {
    try { await api('/api/schedules', { method: 'PUT', body: { id: s.id, enabled: !s.enabled } }); notify('ok', s.enabled ? 'Schedule disabled.' : 'Schedule enabled.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (id: number) => {
    if (!confirm('Delete this schedule?')) return;
    try { await api('/api/schedules', { method: 'DELETE', body: { id } }); notify('ok', 'Schedule deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading schedules" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex items-end justify-between gap-3">
        <div><h1 className="page-title">Schedules</h1><p className="page-sub">Persistent schedules. Due schedules fire on worker ticks (cron or Run tick).</p></div>
        {canWrite && <button onClick={() => setShow(true)} className={btnPrimary}>New schedule</button>}
      </div>
      {rows.length === 0 ? <div className="mt-5"><Empty title="No schedules" hint="Create one to automate recurring work." /></div> : (
        <div className="mt-5 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>Name</th><th>Every</th><th>Template</th><th>Enabled</th><th>Last run</th><th>Next run</th><th>Actions</th></tr></thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.id}>
                  <td className="font-bold">{s.name}</td>
                  <td>{s.interval_minutes} min</td>
                  <td className="text-sm">{s.task_template?.title || '—'} ({s.task_template?.job_kind || 'note'})</td>
                  <td>{s.enabled ? 'Yes' : 'No'}</td>
                  <td className="text-sm text-[#6b655e]">{s.last_run_at ? new Date(s.last_run_at).toLocaleString() : 'never'}</td>
                  <td className="text-sm text-[#6b655e]">{new Date(s.next_run_at).toLocaleString()}</td>
                  <td><div className="flex gap-1.5">
                    {canWrite && <button className={btnSecondary} onClick={() => toggle(s)}>{s.enabled ? 'Disable' : 'Enable'}</button>}
                    {role === 'admin' && <button className={btnDanger} onClick={() => remove(s.id)}>Delete</button>}
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {show && (
        <Modal title="New schedule" onClose={() => setShow(false)}>
          <form onSubmit={create} className="flex flex-col gap-4">
            <Field label="Name" htmlFor="sn"><input id="sn" className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required maxLength={200} /></Field>
            <Field label="Interval (minutes)" htmlFor="si"><input id="si" type="number" min={1} max={43200} className={inputCls} value={form.interval_minutes} onChange={(e) => setForm({ ...form, interval_minutes: e.target.value })} required /></Field>
            <Field label="Task title template" htmlFor="st"><input id="st" className={inputCls} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} maxLength={200} /></Field>
            <Field label="Job kind" htmlFor="sk"><select id="sk" className={inputCls} value={form.job_kind} onChange={(e) => setForm({ ...form, job_kind: e.target.value })}>{['note', 'web_fetch', 'llm'].map((k) => <option key={k} value={k}>{k}</option>)}</select></Field>
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Create</button></div>
          </form>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
