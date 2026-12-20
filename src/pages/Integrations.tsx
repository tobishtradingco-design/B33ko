import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, ModePill, btnPrimary, btnSecondary, btnDanger, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface Integ { id: number; name: string; kind: string; provider: string; mode: string; config: Record<string, unknown>; last_check_at: string | null; last_result: string | null }
interface Providers { active_provider: string; fallback_order: string[]; providers: { provider: string; credential_env: string; credential_configured: boolean; mode: string; last_result: string | null; active: boolean }[] }

export default function Integrations() {
  const [rows, setRows] = useState<Integ[]>([]);
  const [prov, setProv] = useState<Providers | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [probing, setProbing] = useState<number | null>(null);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canWrite = role === 'admin' || role === 'operator';

  const load = async () => {
    try { setError(''); setRows(await api<Integ[]>('/api/integrations')); setProv(await api<Providers>('/api/providers')); }
    catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const probe = async (id: number) => {
    setProbing(id);
    try { const r = await api<Integ>('/api/integrations', { method: 'POST', body: { action: 'probe', id } }); notify(r.mode === 'live' ? 'ok' : 'err', `${r.name}: ${r.mode}. ${r.last_result || ''}`.slice(0, 300)); load(); }
    catch (e) { notify('err', errMsg(e)); }
    finally { setProbing(null); }
  };
  const setActive = async (provider: string) => {
    try { await api('/api/providers', { method: 'POST', body: { action: 'set_active', provider } }); notify('ok', `Active provider → ${provider}.`); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const markUnavailable = async (id: number) => {
    try { await api('/api/integrations', { method: 'PUT', body: { id, mode: 'unavailable' } }); notify('ok', 'Marked unavailable.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading integrations" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="page-title">Integrations & providers</h1><p className="page-sub">Live / mock / unavailable are probe results — never assumptions. Credentials live in server env only.</p></div>
        <button onClick={load} className={btnSecondary}>Refresh</button>
      </div>
      {prov && (
        <section className="card mt-5" aria-label="Provider routing">
          <h2 className="text-lg font-extrabold">Model routing</h2>
          <p className="text-sm text-[#57534e]">Fallback order: {prov.fallback_order.join(' → ')} · Active: <strong>{prov.active_provider}</strong></p>
          <div className="mt-3 overflow-x-auto">
            <table className="data">
              <thead><tr><th>Provider</th><th>Credential env</th><th>Configured</th><th>Mode</th><th>Last probe</th><th>Actions</th></tr></thead>
              <tbody>
                {prov.providers.map((p) => (
                  <tr key={p.provider}>
                    <td className="font-bold">{p.provider}{p.active ? ' ★' : ''}</td>
                    <td className="font-mono text-xs">{p.credential_env}</td>
                    <td>{p.credential_configured ? 'Yes' : 'No'}</td>
                    <td><ModePill mode={p.mode} /></td>
                    <td className="max-w-[260px] truncate text-xs text-[#6b655e]" title={p.last_result || ''}>{p.last_result || 'never probed'}</td>
                    <td>{canWrite && !p.active && <button className={btnSecondary} onClick={() => setActive(p.provider)}>Set active</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {rows.length === 0 ? <div className="mt-5"><Empty title="No integrations" /></div> : (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {rows.map((i) => (
            <article key={i.id} className="card">
              <div className="flex items-start justify-between gap-2">
                <div><h2 className="font-extrabold">{i.name}</h2><p className="text-xs text-[#6b655e]">{i.kind} · {i.provider}</p></div>
                <ModePill mode={i.mode} />
              </div>
              <p className="mt-2 text-xs text-[#57534e]">Config (non-secret): <span className="font-mono">{JSON.stringify(i.config)}</span></p>
              <p className="mt-1 text-xs text-[#6b655e]">{i.last_check_at ? `Last check ${new Date(i.last_check_at).toLocaleString()}` : 'Never probed'}</p>
              {i.last_result && <p className="mt-1 break-words text-xs text-[#57534e]">{i.last_result}</p>}
              {canWrite && (
                <div className="mt-3 flex gap-1.5">
                  <button className={btnPrimary} disabled={probing === i.id} onClick={() => probe(i.id)}>{probing === i.id ? 'Probing…' : 'Probe now'}</button>
                  {role === 'admin' && i.mode !== 'unavailable' && <button className={btnDanger} onClick={() => markUnavailable(i.id)}>Mark unavailable</button>}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
      <Toasts toasts={toasts} />
    </div>
  );
}
