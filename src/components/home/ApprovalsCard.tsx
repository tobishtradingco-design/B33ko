import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronRight, Mail, ShieldCheck, X } from 'lucide-react';
import type { PendingApproval } from './types';
import { SampleTag, honeycombDark } from './shared';

interface Props {
  pending: PendingApproval[] | null; // null = not loaded / unavailable
  canDecide: boolean;
  onDecide: (id: number, decision: 'approved' | 'denied') => void;
}

function payloadText(p: Record<string, unknown>): string {
  const v = p?.note ?? p?.message ?? p?.body ?? p?.text;
  return typeof v === 'string' ? v : '';
}

export default function ApprovalsCard({ pending, canDecide, onDecide }: Props) {
  const [idx, setIdx] = useState(0);
  const live = pending && pending.length > 0;
  const item = live ? pending[Math.min(idx, pending.length - 1)] : null;

  return (
    <section
      aria-label="Approvals"
      className="relative overflow-hidden rounded-[26px] bg-gradient-to-b from-[#1d1d1d] to-[#0a0a0a] p-4 text-white shadow-[0_18px_40px_-16px_rgba(0,0,0,0.6)] ring-1 ring-[#FFC800]/40 sm:p-5"
    >
      <div aria-hidden className="pointer-events-none absolute -bottom-6 -right-6 h-32 w-40 opacity-70" style={{ backgroundImage: honeycombDark, backgroundSize: '28px 48px' }} />
      <div className="relative flex items-center gap-3">
        <span className="grid h-10 w-10 place-items-center rounded-2xl bg-[#FFC800] text-[#141414]" aria-hidden><ShieldCheck size={22} /></span>
        <h2 className="flex-1 text-xl font-black tracking-tight">Approvals</h2>
        {pending === null ? (
          <span className="text-xs text-white/60">—</span>
        ) : live ? (
          <Link to="/approvals" className="rounded-full bg-[#FFC800] px-3 py-1 text-xs font-extrabold text-[#141414]">{pending.length} pending</Link>
        ) : (
          <span className="rounded-full bg-white/10 px-3 py-1 text-xs font-extrabold text-white/80">0 pending</span>
        )}
      </div>

      <div className="relative mt-4 rounded-2xl bg-white/[0.04] p-3 ring-1 ring-white/10">
        {item ? (
          <>
            <div className="flex items-center gap-2">
              <Mail size={18} aria-hidden className="text-[#FFC800]" />
              <p className="min-w-0 flex-1 truncate font-bold">{item.title}</p>
              <span className="rounded-lg bg-white/10 px-2 py-0.5 text-xs font-bold">{Math.min(idx, pending!.length - 1) + 1}/{pending!.length}</span>
              {pending!.length > 1 && (
                <button type="button" onClick={() => setIdx((i) => (i + 1) % pending!.length)} className="rounded-full p-1 hover:bg-white/10" aria-label="Next pending request"><ChevronRight size={16} aria-hidden /></button>
              )}
            </div>
            <dl className="mt-2 grid grid-cols-[4.5rem_1fr] gap-y-1 text-sm">
              <dt className="text-white/55">Type</dt><dd className="truncate">{item.action_type}</dd>
              <dt className="text-white/55">From</dt><dd className="truncate">{item.requested_by}</dd>
              <dt className="text-white/55">Asked</dt><dd>{new Date(item.created_at).toLocaleString()}</dd>
            </dl>
            {payloadText(item.payload) && <p className="mt-3 rounded-xl bg-white/10 p-3 text-sm leading-snug">{payloadText(item.payload)}</p>}
          </>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <Mail size={18} aria-hidden className="text-[#FFC800]" />
              <p className="flex-1 font-bold">Send email</p>
              <SampleTag dark />
            </div>
            <dl className="mt-2 grid grid-cols-[4.5rem_1fr] gap-y-1 text-sm">
              <dt className="text-white/55">To</dt><dd>moyole@example.org</dd>
              <dt className="text-white/55">Subject</dt><dd className="font-semibold">Design review</dd>
            </dl>
            <p className="mt-3 rounded-xl bg-white/10 p-3 text-sm leading-snug">Hi Moyo, can you review the new layout tomorrow at 10?</p>
          </>
        )}
      </div>

      <p className="relative mt-3 text-xs text-white/70">
        {item
          ? canDecide ? 'Live request. Nothing runs until you decide.' : 'Live request. Your role can view but not decide.'
          : pending === null ? 'Approvals could not be loaded. Sample request: no email will be sent.' : 'Sample request: No email will be sent.'}
      </p>
      <div className="relative mt-3 flex gap-2">
        <button
          type="button"
          disabled={!item || !canDecide}
          onClick={() => item && onDecide(item.id, 'denied')}
          className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-extrabold text-[#141414] disabled:cursor-not-allowed disabled:opacity-80"
        >
          Deny <X size={16} aria-hidden />
        </button>
        <button
          type="button"
          disabled={!item || !canDecide}
          onClick={() => item && onDecide(item.id, 'approved')}
          className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-[#FFC800] px-4 py-2 text-sm font-extrabold text-[#141414] disabled:cursor-not-allowed disabled:opacity-80"
        >
          Approve <Check size={16} aria-hidden />
        </button>
      </div>
    </section>
  );
}
