import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, Field, inputCls, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import supabase from '../lib/supabase';

interface B { id: number; name: string; status: string; tables: string[]; row_counts: Record<string, number>; created_by: string; created_at: string }

export default function Backups() {
  const [rows, setRows] = useState<B[]>([]);
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<unknown>(null);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const isAdmin = role === 'admin';

  const load = async () => {
    try { setError(''); setRows(await api<B[]>('/api/backups')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try { await api('/api/backups', { method: 'POST', body: { action: 'create', name: name || undefined } }); notify('ok', 'Backup created.'); setName(''); load(); }
    catch (e) { notify('err', errMsg(e)); }
    finally { setBusy(false); }
  };
  const download = async (id: number) => {
    try {
      const { data } = await supabase.auth.getSession();
      const res = await fetch(`/api/backups?id=${id}&download=1`, { headers: { Authorization: `Bearer ${data.session?.access_token || ''}` } });
      if (!res.ok) throw new Error(`Download failed (${res.status})`);
      const blob = await res.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `b33ko-backup-${id}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
      notify('ok', 'Backup downloaded.');
    } catch (e) { notify('err', errMsg(e)); }
  };
  const restore = async (id: number) => {
    if (!confirm('Restore non-referential tables from this backup? Current rows in those tables will be replaced.')) return;
    try {
      const r = await api<{ report: unknown; note: string }>('/api/backups', { method: 'POST', body: { action: 'restore', id } });
      setReport({ report: r.report, note: r.note });
      notify('ok', 'Restore completed. See report below.'); load();
    } catch (e) { notify('err', errMsg(e)); }
  };
  const remove = async (id: number) => {
    if (!confirm('Delete this backup?')) return;
    try { await api('/api/backups', { method: 'DELETE', body: { id } }); notify('ok', 'Backup deleted.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading backups" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <h1 className="page-title">Backups & recovery</h1>
      <p className="page-sub">JSON snapshots of 14 tables. The database holds no credentials, so exports are safe to store.</p>
      <form onSubmit={create} className="card mt-4 flex flex-wrap items-end gap-3">
        <div className="min-w-[220px] flex-1"><Field label="Backup name (optional)" htmlFor="bn"><input id="bn" className={inputCls} value={name} onChange={(e) => setName(e.target.value)} maxLength={160} placeholder="auto-timestamped if blank" /></Field></div>
        <button className={btnPrimary} type="submit" disabled={busy}>{busy ? 'Backing up…' : 'Create backup'}</button>
        <button type="button" className={btnSecondary} onClick={load}>Refresh</button>
      </form>
      {report !== null && <pre className="mt-4 overflow-x-auto rounded-2xl bg-[#141414] p-4 text-xs text-[#FFC800]" role="status">{JSON.stringify(report, null, 2)}</pre>}
      {rows.length === 0 ? <div className="mt-5"><Empty title="No backups yet" hint="Create the first backup above." /></div> : (
        <div className="mt-4 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>ID</th><th>Name</th><th>Status</th><th>Rows</th><th>By</th><th>Created</th><th>Actions</th></tr></thead>
            <tbody>
              {rows.map((b) => (
                <tr key={b.id}>
                  <td>#{b.id}</td>
                  <td className="font-bold">{b.name}</td>
                  <td><ModePill mode={b.status === 'complete' ? 'done' : b.status} /></td>
                  <td className="text-sm">{Object.values(b.row_counts || {}).reduce((a, n) => a + (Number(n) || 0), 0)} rows / {(b.tables || []).length} tables</td>
                  <td className="text-sm">{b.created_by}</td>
                  <td className="text-sm text-[#6b655e]">{new Date(b.created_at).toLocaleString()}</td>
                  <td><div className="flex flex-wrap gap-1.5">
                    <button className={btnSecondary} onClick={() => download(b.id)}>Download</button>
                    {isAdmin && <button className={btnSecondary} onClick={() => restore(b.id)}>Restore</button>}
                    {isAdmin && <button className={btnDanger} onClick={() => remove(b.id)}>Delete</button>}
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
