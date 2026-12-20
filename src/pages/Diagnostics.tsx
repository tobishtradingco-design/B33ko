import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, btnPrimary, btnSecondary, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface Row { id: number; check_name: string; status: string; details: unknown; checked_at: string }

const CHECKS = ['all', 'database', 'tables', 'env', 'network', 'queue', 'build'];

export default function Diagnostics() {
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [open, setOpen] = useState<number | null>(null);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canRun = role === 'admin' || role === 'operator';

  const load = async () => {
    try { setError(''); setRows(await api<Row[]>('/api/diagnostics')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const run = async (check: string) => {
    setRunning(true);
    try {
      const r = await api<{ results: Row[] }>('/api/diagnostics', { method: 'POST', body: { action: 'run', check } });
      const fails = r.results.filter((x) => x.status === 'fail').length;
      notify(fails ? 'err' : 'ok', `Checks complete: ${r.results.length} run, ${fails} failed.`);
      load();
    } catch (e) { notify('err', errMsg(e)); }
    finally { setRunning(false); }
  };

  if (loading) return <Spinner label="Loading diagnostics" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="page-title">Diagnostics</h1><p className="page-sub">Real checks against the live system. Env check reports presence only — never values.</p></div>
        <button onClick={load} className={btnSecondary}>Refresh</button>
      </div>
      {canRun && (
        <div className="card mt-4 flex flex-wrap gap-2" role="group" aria-label="Run checks">
          {CHECKS.map((c) => <button key={c} className={c === 'all' ? btnPrimary : btnSecondary} disabled={running} onClick={() => run(c)}>{running ? 'Running…' : `Run ${c}`}</button>)}
        </div>
      )}
      {rows.length === 0 ? <div className="mt-5"><Empty title="No diagnostics yet" hint="Run a check to record the first result." /></div> : (
        <div className="mt-4 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>Checked at</th><th>Check</th><th>Status</th><th>Details</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="whitespace-nowrap text-sm text-[#6b655e]">{new Date(r.checked_at).toLocaleString()}</td>
                  <td className="font-bold">{r.check_name}</td>
                  <td><ModePill mode={r.status} /></td>
                  <td><button className="text-sm font-bold underline" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? 'Hide' : 'Show'}</button>
                    {open === r.id && <pre className="mt-1 max-h-64 overflow-auto rounded-lg bg-[#141414] p-2 text-xs text-[#FFC800]">{JSON.stringify(r.details, null, 2)}</pre>}</td>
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
