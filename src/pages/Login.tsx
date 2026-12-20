import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import supabase from '../lib/supabase';
import { signInWithGoogle } from '../lib/googleAuth';
import { Field, inputCls, btnPrimary } from '../components/ui';

export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mode, setMode] = useState<'in' | 'up'>('in');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) { setError('Email and password are required.'); return; }
    setBusy(true);
    try {
      const fn = mode === 'in'
        ? supabase.auth.signInWithPassword({ email: email.trim(), password })
        : supabase.auth.signUp({ email: email.trim(), password });
      const { error: err } = await fn;
      if (err) { setError(err.message); return; }
      navigate('/');
    } finally { setBusy(false); }
  };

  const google = () => {
    const err = signInWithGoogle('B33KO Ops');
    if (err) setError(err);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#141414] px-4 py-10">
      <div className="w-full max-w-md rounded-3xl bg-[#FAF6F0] p-8 shadow-2xl">
        <div className="mb-6 text-center">
          <img src="/brand/b33ko-logo.png" alt="B33KO logo" className="mx-auto h-20 w-20 rounded-3xl object-cover" />
          <h1 className="mt-3 text-2xl font-black">b33ko ops</h1>
          <p className="text-xs font-bold uppercase tracking-[0.25em] text-[#6b655e]">busy as a bee</p>
        </div>
        <form onSubmit={submit} className="flex flex-col gap-4" aria-label={mode === 'in' ? 'Sign in' : 'Sign up'}>
          <Field label="Email" htmlFor="email">
            <input id="email" type="email" autoComplete="email" className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </Field>
          <Field label="Password" htmlFor="password">
            <input id="password" type="password" autoComplete={mode === 'in' ? 'current-password' : 'new-password'} className={inputCls} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
          </Field>
          {error && <p className="rounded-xl bg-red-100 px-3 py-2 text-sm font-semibold text-red-900" role="alert">{error}</p>}
          <button type="submit" disabled={busy} className={btnPrimary}>{busy ? 'Please wait…' : mode === 'in' ? 'Sign in' : 'Create account'}</button>
        </form>
        <div className="my-4 text-center text-sm text-[#6b655e]">or</div>
        <button onClick={google} className="w-full rounded-full border border-[#e0d7c6] bg-white px-4 py-2.5 text-sm font-bold hover:bg-stone-50">Continue with Google</button>
        <button onClick={() => { setMode(mode === 'in' ? 'up' : 'in'); setError(''); }} className="mt-4 w-full text-center text-sm font-semibold text-[#57534e] underline">
          {mode === 'in' ? 'Need an account? Sign up' : 'Have an account? Sign in'}
        </button>
        <p className="mt-4 text-center text-xs text-[#6b655e]">Demo: demo@b33ko.local · first registered user becomes admin.</p>
        <p className="mt-2 text-center text-xs"><Link to="/docs" className="underline text-[#57534e]">Read the docs &amp; recovery notes</Link></p>
      </div>
    </div>
  );
}
