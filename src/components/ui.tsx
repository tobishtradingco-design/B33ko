import { useEffect, useState, type ReactNode } from 'react';
import { Loader2, AlertTriangle, Inbox } from 'lucide-react';

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-8 justify-center text-[#6b655e]" role="status" aria-live="polite">
      <Loader2 className="animate-spin" size={20} aria-hidden />
      <span>{label}…</span>
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 flex items-start gap-3" role="alert">
      <AlertTriangle size={18} className="mt-0.5 shrink-0" aria-hidden />
      <div className="flex-1">
        <p className="font-semibold">Something went wrong</p>
        <p className="mt-1 break-words">{message}</p>
        {onRetry && <button onClick={onRetry} className="mt-2 rounded-full bg-red-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-red-800">Retry</button>}
      </div>
    </div>
  );
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-[#e0d7c6] bg-white/60 p-8 text-center text-[#6b655e]">
      <Inbox size={28} className="mx-auto mb-2" aria-hidden />
      <p className="font-semibold text-[#141414]">{title}</p>
      {hint && <p className="mt-1 text-sm">{hint}</p>}
    </div>
  );
}

export function ModePill({ mode }: { mode: string }) {
  const map: Record<string, string> = {
    live: 'bg-green-100 text-green-900 border-green-300',
    mock: 'bg-purple-100 text-purple-900 border-purple-300',
    mocked: 'bg-purple-100 text-purple-900 border-purple-300',
    unavailable: 'bg-stone-200 text-stone-700 border-stone-300',
    ready: 'bg-amber-100 text-amber-900 border-amber-300',
    active: 'bg-green-100 text-green-900 border-green-300',
    enabled: 'bg-green-100 text-green-900 border-green-300',
    approved: 'bg-green-100 text-green-900 border-green-300',
    done: 'bg-green-100 text-green-900 border-green-300',
    pass: 'bg-green-100 text-green-900 border-green-300',
    pending: 'bg-amber-100 text-amber-900 border-amber-300',
    running: 'bg-blue-100 text-blue-900 border-blue-300',
    queued: 'bg-blue-100 text-blue-900 border-blue-300',
    paused: 'bg-amber-100 text-amber-900 border-amber-300',
    awaiting_approval: 'bg-amber-100 text-amber-900 border-amber-300',
    needs_approval: 'bg-amber-100 text-amber-900 border-amber-300',
    failed: 'bg-red-100 text-red-900 border-red-300',
    fail: 'bg-red-100 text-red-900 border-red-300',
    dead: 'bg-red-100 text-red-900 border-red-300',
    denied: 'bg-red-100 text-red-900 border-red-300',
    disabled: 'bg-stone-200 text-stone-700 border-stone-300',
    draft: 'bg-stone-200 text-stone-700 border-stone-300',
    cancelled: 'bg-stone-200 text-stone-700 border-stone-300',
    expired: 'bg-stone-200 text-stone-700 border-stone-300',
  };
  const cls = map[mode] || 'bg-stone-100 text-stone-700 border-stone-300';
  return <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-bold uppercase tracking-wide ${cls}`}>{mode.replace(/_/g, ' ')}</span>;
}

export function Field({ label, children, hint, htmlFor }: { label: string; children: ReactNode; hint?: string; htmlFor?: string }) {
  return (
    <label htmlFor={htmlFor} className="block">
      <span className="mb-1 block text-sm font-semibold text-[#141414]">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-[#6b655e]">{hint}</span>}
    </label>
  );
}

export const inputCls = 'w-full rounded-xl border border-[#e0d7c6] bg-white px-3 py-2.5 text-sm text-[#141414] placeholder:text-[#78716c] focus:outline-none focus:ring-2 focus:ring-[#FFC800] focus:border-[#141414]';
export const btnPrimary = 'rounded-full bg-[#141414] px-4 py-2 text-sm font-bold text-[#FFC800] hover:bg-black focus:outline-none focus:ring-2 focus:ring-[#FFC800] focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed';
export const btnSecondary = 'rounded-full bg-[#f0e6d4] px-4 py-2 text-sm font-bold text-[#141414] hover:bg-[#e6d9c2] focus:outline-none focus:ring-2 focus:ring-[#141414] focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed';
export const btnDanger = 'rounded-full bg-red-700 px-4 py-2 text-sm font-bold text-white hover:bg-red-800 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed';

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-black/50" onClick={onClose} aria-hidden />
      <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-extrabold">{title}</h2>
          <button onClick={onClose} className="rounded-full px-3 py-1 text-sm font-bold bg-[#f0e6d4] hover:bg-[#e6d9c2]" aria-label="Close dialog">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Toasts({ toasts }: { toasts: { id: number; kind: 'ok' | 'err'; text: string }[] }) {
  return (
    <div className="fixed bottom-4 right-4 z-[60] flex flex-col gap-2" aria-live="polite" aria-atomic="false">
      {toasts.map((t) => (
        <div key={t.id} className={`max-w-sm rounded-2xl px-4 py-3 text-sm font-semibold shadow-lg ${t.kind === 'ok' ? 'bg-[#141414] text-[#FFC800]' : 'bg-red-700 text-white'}`} role={t.kind === 'err' ? 'alert' : 'status'}>{t.text}</div>
      ))}
    </div>
  );
}

export function useToasts() {
  const [toasts, setToasts] = useState<{ id: number; kind: 'ok' | 'err'; text: string }[]>([]);
  const push = (kind: 'ok' | 'err', text: string) => {
    const id = Date.now() + Math.random();
    setToasts((p) => [...p, { id, kind, text }]);
    setTimeout(() => setToasts((p) => p.filter((t) => t.id !== id)), 4500);
  };
  return { toasts, notify: push };
}
