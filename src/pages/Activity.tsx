import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, inputCls, btnSecondary } from '../components/ui';

interface Row { id: number; actor: string; action: string; entity_type: string; entity_id: string | null; details: unknown; created_at: string }

export default function Activity() {
  const [rows, setRows] = useState<Row[]>([]);
  const [action, setAction] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState<number | null>(null);

  const load = async () => {
    try { setError(''); setRows(await api<Row[]>(`/api/activity${action ? `?action=${encodeURIComponent(action)}` : ''}`)); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  if (loading) return <Spinner label="Loading activity" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <h1 className="page-title">Activity history</h1>
      <p className="page-sub">Append-only record of who did what. Secrets are never stored here.</p>
      <form onSubmit={(e) => { e.preventDefault(); load(); }} className="mt-4 flex gap-2">
        <input aria-label="Filter by action" className={`${inputCls} !w-64`} value={action} onChange={(e) => setAction(e.target.value)} placeholder="e.g. task.created" />
        <button className={btnSecondary} type="submit">Filter</button>
      </form>
      {rows.length === 0 ? <div className="mt-5"><Empty title="No activity yet" /></div> : (
        <div className="mt-4 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="whitespace-nowrap text-sm text-[#6b655e]">{new Date(r.created_at).toLocaleString()}</td>
                  <td className="text-sm">{r.actor}</td>
                  <td className="font-bold">{r.action}</td>
                  <td className="text-sm">{r.entity_type}{r.entity_id ? ` #${r.entity_id}` : ''}</td>
                  <td><button className="text-sm font-bold underline" onClick={() => setOpen(open === r.id ? null : r.id)} aria-expanded={open === r.id}>{open === r.id ? 'Hide' : 'Show'}</button>
                    {open === r.id && <pre className="mt-1 max-h-40 overflow-auto rounded-lg bg-[#141414] p-2 text-xs text-[#FFC800]">{JSON.stringify(r.details, null, 2)}</pre>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
