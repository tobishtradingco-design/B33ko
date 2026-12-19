import { forwardRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUp, Mic, Plus } from 'lucide-react';
import { honeycombDark } from './shared';

interface Props { canCreate: boolean; onSubmit: (text: string) => Promise<boolean> }

/** Fixed bottom composer. Submitting creates a draft task through the existing /api/tasks endpoint. */
const Composer = forwardRef<HTMLInputElement, Props>(function Composer({ canCreate, onSubmit }, ref) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const t = text.trim();
    if (!t || busy || !canCreate) return;
    setBusy(true);
    const ok = await onSubmit(t);
    setBusy(false);
    if (ok) setText('');
  };

  return (
    <div data-home-composer className="pointer-events-none fixed inset-x-0 bottom-0 z-40">
      {/* wavy honeycomb edge */}
      <svg aria-hidden viewBox="0 0 1440 60" preserveAspectRatio="none" className="block h-6 w-full sm:h-9">
        <path d="M0 40 C 240 0, 480 60, 720 30 S 1200 0, 1440 34 L1440 60 L0 60 Z" fill="#0b0b0b" />
        <path d="M0 40 C 240 0, 480 60, 720 30 S 1200 0, 1440 34" fill="none" stroke="#FFC800" strokeWidth="3" />
      </svg>
      <div className="pointer-events-auto bg-[#0b0b0b] px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-1 sm:px-6" style={{ backgroundImage: honeycombDark, backgroundSize: '28px 48px' }}>
        <form onSubmit={submit} className="mx-auto flex max-w-[1240px] items-center gap-2 rounded-full bg-gradient-to-r from-[#FFE27A] via-[#FFF7D6] to-[#FFE27A] p-1.5 shadow-[0_0_0_2px_#FFC800,0_12px_30px_-8px_rgba(255,200,0,0.45)] sm:gap-3 sm:p-2">
          <Link to="/tasks" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white text-[#141414] shadow-sm hover:bg-[#FFF7D6] sm:h-12 sm:w-12" aria-label="Open tasks">
            <Plus size={24} aria-hidden />
          </Link>
          <label htmlFor="home-composer" className="sr-only">Describe what you want to build</label>
          <input
            id="home-composer"
            ref={ref}
            type="text"
            autoComplete="off"
            value={text}
            onChange={(e) => setText(e.target.value)}
            disabled={!canCreate}
            maxLength={2000}
            placeholder={canCreate ? 'Describe what you want to build…' : 'Viewers can browse; ask an operator to create tasks.'}
            className="min-w-0 flex-1 truncate bg-transparent py-2.5 text-[14px] text-[#141414] placeholder:text-[#57534e] sm:text-lg focus:outline-none disabled:cursor-not-allowed"
          />
          <button type="button" disabled className="grid h-10 w-10 shrink-0 place-items-center rounded-full text-[#141414] disabled:opacity-60 sm:h-11 sm:w-11" aria-label="Voice input is not available yet" title="Voice input is not available yet">
            <Mic size={22} aria-hidden />
          </button>
          <button type="submit" disabled={!canCreate || busy || !text.trim()} className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-[#FFC800] text-[#141414] shadow-[inset_0_-3px_0_rgba(0,0,0,0.15)] hover:bg-[#F5B400] disabled:opacity-60 sm:h-12 sm:w-12" aria-label="Create draft task">
            <ArrowUp size={24} strokeWidth={2.6} aria-hidden />
          </button>
        </form>
        <p className="mx-auto mt-1 max-w-[1240px] truncate px-4 text-center text-[10px] font-semibold text-white/55">Creates a draft task. Nothing runs until approved.</p>
      </div>
    </div>
  );
});

export default Composer;
