import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import Layout from './components/Layout';
import { lazy, Suspense, useEffect, useState } from 'react';
import { api } from './lib/api';
import { Spinner } from './components/ui';
import { PlainTextProvider } from './lib/plainText';
// Routes are code-split: each page loads on first visit.
const Login = lazy(() => import('./pages/Login'));
const Overview = lazy(() => import('./pages/Overview'));
const Agents = lazy(() => import('./pages/Agents'));
const Assistant = lazy(() => import('./pages/Assistant'));
const AgentDetail = lazy(() => import('./pages/AgentDetail'));
const Tasks = lazy(() => import('./pages/Tasks'));
const Queue = lazy(() => import('./pages/Queue'));
const Schedules = lazy(() => import('./pages/Schedules'));
const Catalog = lazy(() => import('./pages/Catalog'));
const Workflows = lazy(() => import('./pages/Workflows'));
const Activity = lazy(() => import('./pages/Activity'));
const Integrations = lazy(() => import('./pages/Integrations'));
const Telegram = lazy(() => import('./pages/Telegram'));
const Approvals = lazy(() => import('./pages/Approvals'));
const Diagnostics = lazy(() => import('./pages/Diagnostics'));
const Users = lazy(() => import('./pages/Users'));
const Settings = lazy(() => import('./pages/Settings'));
const Backups = lazy(() => import('./pages/Backups'));
const Docs = lazy(() => import('./pages/Docs'));
const Verification = lazy(() => import('./pages/Verification'));

function RegisterGate({ children }: { children: React.ReactNode }) {
  const { registered, role, refreshMe } = useAuth();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  if (registered) return <>{children}</>;
  const register = async () => {
    setBusy(true); setErr('');
    try { await api('/api/users', { method: 'POST', body: { action: 'register' } }); await refreshMe(); }
    catch (e) { setErr(e instanceof Error ? e.message : 'Registration failed'); }
    finally { setBusy(false); }
  };
  return (
    <div className="card mx-auto mt-10 max-w-md text-center">
      <h1 className="text-xl font-black">Complete registration</h1>
      <p className="mt-2 text-sm text-[#57534e]">Your sign-in works, but you have no platform role yet{role === null ? '' : `: ${role}`}. Register as a viewer (an admin can promote you). If you are the first user, you become admin.</p>
      {err && <p className="mt-2 rounded-xl bg-red-100 p-2 text-sm text-red-900" role="alert">{err}</p>}
      <button onClick={register} disabled={busy} className="mt-4 rounded-full bg-[#141414] px-5 py-2 text-sm font-bold text-[#FFC800] disabled:opacity-50">{busy ? 'Registering…' : 'Register me'}</button>
    </div>
  );
}

function AdminOnly({ children }: { children: React.ReactNode }) {
  const { role } = useAuth();
  if (role !== 'admin') return <Navigate to="/" replace />;
  return <>{children}</>;
}

function Shell({ children }: { children: React.ReactNode }) {
  return <ProtectedRoute><Layout><RegisterGate><Suspense fallback={<Spinner label="Loading page" />}>{children}</Suspense></RegisterGate></Layout></ProtectedRoute>;
}

function Boot() {
  const [ready, setReady] = useState(false);
  useEffect(() => { setReady(true); }, []);
  if (!ready) return <div className="min-h-screen bg-[#FAF6F0]"><Spinner label="Starting" /></div>;
  return (
    <Routes>
      <Route path="/login" element={<Suspense fallback={<div className="min-h-screen bg-[#FAF6F0]"><Spinner label="Loading" /></div>}><Login /></Suspense>} />
      <Route path="/" element={<Shell><Overview /></Shell>} />
      <Route path="/agent" element={<Shell><Assistant /></Shell>} />
      <Route path="/agents" element={<Shell><Agents /></Shell>} />
      <Route path="/agents/:id" element={<Shell><AgentDetail /></Shell>} />
      <Route path="/tasks" element={<Shell><Tasks /></Shell>} />
      <Route path="/queue" element={<Shell><Queue /></Shell>} />
      <Route path="/schedules" element={<Shell><Schedules /></Shell>} />
      <Route path="/catalog" element={<Shell><Catalog /></Shell>} />
      <Route path="/workflows" element={<Shell><Workflows /></Shell>} />
      <Route path="/activity" element={<Shell><Activity /></Shell>} />
      <Route path="/integrations" element={<Shell><Integrations /></Shell>} />
      <Route path="/telegram" element={<Shell><Telegram /></Shell>} />
      <Route path="/approvals" element={<Shell><Approvals /></Shell>} />
      <Route path="/diagnostics" element={<Shell><Diagnostics /></Shell>} />
      <Route path="/verification" element={<Shell><Verification /></Shell>} />
      <Route path="/users" element={<Shell><AdminOnly><Users /></AdminOnly></Shell>} />
      <Route path="/settings" element={<Shell><AdminOnly><Settings /></AdminOnly></Shell>} />
      <Route path="/backups" element={<Shell><AdminOnly><Backups /></AdminOnly></Shell>} />
      <Route path="/docs" element={<Shell><Docs /></Shell>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <PlainTextProvider>
          <Boot />
        </PlainTextProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}