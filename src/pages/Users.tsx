import { useEffect, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, inputCls, btnSecondary, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';

interface U { id: number; email: string; display_name: string; role: string; active: boolean; created_at: string }
interface AuditRow { id: number; actor: string; action: string; resource: string; allowed: boolean; details: unknown; created_at: string }

export default function Users() {
  const [users, setUsers] = useState<U[]>([]);
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [deniedOnly, setDeniedOnly] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();

  const load = async () => {
    try {
      setError('');
      setUsers(await api<U[]>('/api/users'));
      setAudit(await api<AuditRow[]>(`/api/audit?limit=100${deniedOnly ? '&allowed=false' : ''}`));
    } catch (e) { setError(errMsg(e)); }
    finally { setLoading(false); }
  };
  useEffect(() => { load(); }, [deniedOnly]);

  const update = async (id: number, patch: Record<string, unknown>) => {
    try { await api('/api/users', { method: 'PUT', body: { id, ...patch } }); notify('ok', 'User updated.'); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  if (loading) return <Spinner label="Loading users" />;
  if (error) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex items-end justify-between gap-3">
        <div><h1 className="page-title">Users & audit</h1><p className="page-sub">Admin only. Roles: viewer (read), operator (operate), admin (configure).</p></div>
        <button onClick={load} className={btnSecondary}>Refresh</button>
      </div>
      {users.length === 0 ? <div className="mt-5"><Empty title="No users" /></div> : (
        <div className="mt-5 overflow-x-auto card !p-0">
          <table className="data">
            <thead><tr><th>Email</th><th>Display</th><th>Role</th><th>Active</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="font-bold">{u.email}</td>
                  <td>{u.display_name}</td>
                  <td>
                    <select aria-label={`Role for ${u.email}`} className={inputCls} value={u.role} onChange={(e) => update(u.id, { role: e.target.value })} disabled={role !== 'admin'}>
                      <option value="viewer">viewer</option><option value="operator">operator</option><option value="admin">admin</option>
                    </select>
                  </td>
                  <td>{u.active ? 'Yes' : 'No'}</td>
                  <td className="text-sm text-[#6b655e]">{new Date(u.created_at).toLocaleString()}</td>
                  <td><button className={btnSecondary} onClick={() => update(u.id, { active: !u.active })}>{u.active ? 'Disable' : 'Enable'}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="mt-6 flex items-center justify-between">
        <h2 className="text-lg font-extrabold">Audit log</h2>
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input type="checkbox" checked={deniedOnly} onChange={(e) => setDeniedOnly(e.target.checked)} /> Denied only
        </label>
      </div>
      <div className="mt-2 overflow-x-auto card !p-0">
        <table className="data">
          <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Resource</th><th>Allowed</th></tr></thead>
          <tbody>
            {audit.map((a) => (
              <tr key={a.id}>
                <td className="whitespace-nowrap text-sm text-[#6b655e]">{new Date(a.created_at).toLocaleString()}</td>
                <td className="text-sm">{a.actor}</td>
                <td className="font-bold">{a.action}</td>
                <td className="text-sm">{a.resource}</td>
                <td><span className={`font-bold ${a.allowed ? 'text-green-700' : 'text-red-700'}`}>{a.allowed ? 'allow' : 'DENY'}</span></td>
              </tr>
            ))}
            {audit.length === 0 && <tr><td colSpan={5} className="text-center text-[#6b655e]">No audit entries.</td></tr>}
          </tbody>
        </table>
      </div>
      <Toasts toasts={toasts} />
    </div>
  );
}
