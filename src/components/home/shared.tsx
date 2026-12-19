import type { ReactNode } from 'react';

/** Marks content that is example data, not live state. */
export function SampleTag({ children = 'Sample', dark = false }: { children?: ReactNode; dark?: boolean }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide ${dark ? 'bg-white/10 text-[#FFE27A] ring-1 ring-white/20' : 'bg-[#141414]/5 text-[#57534e] ring-1 ring-[#141414]/10'}`}>
      {children}
    </span>
  );
}

export function Badge({ children, tone = 'light' }: { children: ReactNode; tone?: 'light' | 'gold' }) {
  return (
    <span className={`inline-flex shrink-0 items-center rounded-full px-3 py-1 text-xs font-extrabold ${tone === 'gold' ? 'bg-[#FFC800] text-[#141414]' : 'bg-[#f4efe6] text-[#141414] ring-1 ring-[#141414]/5'}`}>
      {children}
    </span>
  );
}

export function Panel({ children, className = '', label }: { children: ReactNode; className?: string; label?: string }) {
  return (
    <section aria-label={label} className={`rounded-[26px] border border-white/70 bg-white/90 p-4 shadow-[0_10px_30px_-12px_rgba(20,20,20,0.25)] backdrop-blur sm:p-5 ${className}`}>
      {children}
    </section>
  );
}

export function PanelHead({ icon, title, right, iconBg = 'bg-[#FFF3C4]' }: { icon: ReactNode; title: string; right?: ReactNode; iconBg?: string }) {
  return (
    <div className="mb-3 flex items-center gap-3">
      <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-2xl ${iconBg}`} aria-hidden>{icon}</span>
      <h2 className="min-w-0 flex-1 truncate text-lg font-black tracking-tight">{title}</h2>
      {right}
    </div>
  );
}

/** Live number, or a dash while loading / unavailable. Never invents a value. */
export function num(v: number | undefined | null): string {
  return typeof v === 'number' && v >= 0 ? String(v) : '—';
}

export const honeycombDark =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='97' viewBox='0 0 56 97'%3E%3Cpath d='M28 1l27 15.6v31.2L28 63.4 1 47.8V16.6z M28 63.4v33' fill='none' stroke='%23FFC800' stroke-opacity='0.28' stroke-width='1.5'/%3E%3C/svg%3E\")";
export const honeycombLight =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='97' viewBox='0 0 56 97'%3E%3Cpath d='M28 1l27 15.6v31.2L28 63.4 1 47.8V16.6z M28 63.4v33' fill='none' stroke='%23141414' stroke-opacity='0.10' stroke-width='1.5'/%3E%3C/svg%3E\")";
