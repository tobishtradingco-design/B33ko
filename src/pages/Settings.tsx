import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, Modal, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';

export default function Settings() {
  const [rows, setRows] = useState<{ key: string; value: unknown; updated_at: string }[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);
  const [form, setForm] = useState({ key: '', valueText: '{}' });
  const { toasts, notify } = useToasts();

  const load = async () => {
    try { setError(''); setRows(await api('/api/settings')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    let value: unknown;
    try { value = JSON.parse(form.valueText); } catch { notify('err', 'Value must be valid JSON.'); return; }
    try {
      await api('/api/settings', { method: 'POST', body: { key: form.key, value } });
      notify('ok', 'Setting saved.'); setShow(false);
      setForm({ key: '', valueText: '{}' }); load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (key: string) => {
    if (!confirm(`Delete setting "${key}"?`)) return;
    try { await api('/api/settings', { method: 'DELETE', body: { key } }); notify('ok', 'Setting deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const edit = (key: string, value: unknown) => {
    setForm({ key, valueText: JSON.stringify(value, null, 2) });
    setShow(true);
  };

  if (loading) return <Spinner label="Loading settings" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex items-end justify-between gap-3">
        <div><h1 className="page-title">Settings</h1><p className="page-sub">Admin only. Non-secret values — secret names and secret-like keys are refused.</p></div>
        <button onClick={() => setShow(true)} className={btnPrimary}>New setting</button>
      </div>
      {rows.length === 0 ? <div className="mt-5"><Empty title="No settings" /></div> : (
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {rows.map((r) => (
            <article key={r.key} className="card">
              <div className="flex items-start justify-between gap-2">
                <h2 className="font-mono font-extrabold">{r.key}</h2>
                <span className="text-xs text-[#6b655e]">{new Date(r.updated_at).toLocaleString()}</span>
              </div>
              <pre className="mt-2 max-h-40 overflow-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]">{JSON.stringify(r.value, null, 2)}</pre>
              <div className="mt-2 flex gap-2">
                <button className={btnSecondary} onClick={() => edit(r.key, r.value)}>Edit</button>
                <button className={btnDanger} onClick={() => remove(r.key)}>Delete</button>
              </div>
            </article>
          ))}
        </div>
      )}
      {show && (
        <Modal title="Save setting" onClose={() => setShow(false)}>
          <form onSubmit={save} className="flex flex-col gap-4">
            <Field label="Key" htmlFor="sk" hint="Letters, digits, _ . - only. Secret-like names are refused."><input id="sk" className={`${inputCls} font-mono`} value={form.key} onChange={(e) => setForm({ ...form, key: e.target.value })} required maxLength={120} /></Field>
            <Field label="Value (JSON)" htmlFor="sv"><textarea id="sv" className={`${inputCls} font-mono`} rows={6} value={form.valueText} onChange={(e) => setForm({ ...form, valueText: e.target.value })} /></Field>
            <div className="flex justify-end gap-2"><button type="button" className={btnSecondary} onClick={() => setShow(false)}>Cancel</button><button className={btnPrimary} type="submit">Save</button></div>
          </form>
        </Modal>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
