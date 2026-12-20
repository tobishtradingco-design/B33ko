import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

// G30: a "Plain Text" mode that renders agent and catalog text as plain ASCII.
// The choice is kept in localStorage so it survives reloads.

import { PLAIN_TEXT_KEY, toAscii } from './ascii';

interface Ctx { plain: boolean; setPlain: (v: boolean) => void; toggle: () => void; t: (s: string | null | undefined) => string }

const PlainTextContext = createContext<Ctx>({ plain: false, setPlain: () => {}, toggle: () => {}, t: (s) => s ?? '' });

function readStored(): boolean {
  try { return typeof window !== 'undefined' && window.localStorage.getItem(PLAIN_TEXT_KEY) === '1'; } catch { return false; }
}

export function PlainTextProvider({ children }: { children: ReactNode }) {
  const [plain, setPlainState] = useState<boolean>(readStored);
  const setPlain = useCallback((v: boolean) => {
    setPlainState(v);
    try { window.localStorage.setItem(PLAIN_TEXT_KEY, v ? '1' : '0'); } catch { /* storage unavailable: keep in memory */ }
  }, []);
  // keep tabs in sync
  useEffect(() => {
    const on = (e: StorageEvent) => { if (e.key === PLAIN_TEXT_KEY) setPlainState(e.newValue === '1'); };
    window.addEventListener('storage', on);
    return () => window.removeEventListener('storage', on);
  }, []);
  const value = useMemo<Ctx>(() => ({
    plain,
    setPlain,
    toggle: () => setPlain(!plain),
    t: (s) => (plain ? toAscii(s) : (s ?? '')),
  }), [plain, setPlain]);
  return <PlainTextContext.Provider value={value}>{children}</PlainTextContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePlainText(): Ctx { return useContext(PlainTextContext); }

/** Renders text through the Plain Text setting. */
export function PT({ children }: { children: string | null | undefined }) {
  const { t } = usePlainText();
  return <>{t(children)}</>;
}

/** Switch button for the Plain Text mode. */
export function PlainTextToggle({ className = '', dark = false }: { className?: string; dark?: boolean }) {
  const { plain, toggle } = usePlainText();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={plain}
      onClick={toggle}
      title="Show agent and catalog text as plain ASCII"
      className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-bold focus:outline-none focus-visible:ring-2 focus-visible:ring-[#FFC800] focus-visible:ring-offset-2 ${dark ? 'border border-white/40 bg-black/60 text-white hover:bg-white/10 focus-visible:ring-offset-black' : 'bg-[#f0e6d4] text-[#141414] hover:bg-[#e6d9c2]'} ${className}`}
    >
      <span aria-hidden className={`relative inline-block h-4 w-7 rounded-full transition-colors ${plain ? 'bg-[#FFC800]' : dark ? 'bg-white/30' : 'bg-[#141414]/25'}`}>
        <span className={`absolute top-0.5 h-3 w-3 rounded-full bg-white shadow transition-all ${plain ? 'left-3.5' : 'left-0.5'}`} />
      </span>
      Plain Text
    </button>
  );
}
