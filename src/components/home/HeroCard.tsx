import { ArrowRight } from 'lucide-react';
import { motion } from 'framer-motion';
import { BrandLockup, LogoMark } from './BrandLogo';
import { honeycombDark } from './shared';

export default function HeroCard({ onNewMessage }: { onNewMessage: () => void }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      aria-label="Agent chat"
      className="relative isolate overflow-hidden rounded-[28px] bg-gradient-to-br from-[#FFE04D] via-[#FFC800] to-[#F5B400] shadow-[0_18px_40px_-18px_rgba(20,20,20,0.55)]"
    >
      {/* black side with honeycomb, cut on a curve */}
      <div
        aria-hidden
        className="absolute inset-y-0 right-0 -z-10 w-[36%] bg-[#0d0d0d] sm:w-[50%]"
        style={{ clipPath: 'polygon(28% 0, 100% 0, 100% 100%, 0 100%, 12% 60%)', backgroundImage: honeycombDark, backgroundSize: '28px 48px' }}
      />
      <div aria-hidden className="absolute inset-y-0 right-0 -z-10 w-[36%] sm:w-[50%]" style={{ clipPath: 'polygon(28% 0, 31% 0, 15% 60%, 3% 100%, 0 100%, 12% 60%)', background: '#FFE27A', opacity: 0.8 }} />
      <div className="grid min-h-[230px] grid-cols-[1fr_36%] items-center sm:min-h-[260px] sm:grid-cols-[1fr_50%]">
        <div className="relative z-10 py-5 pl-5 pr-2 sm:p-7">
          <p className="flex items-center gap-2 text-xs font-black uppercase tracking-wide text-[#141414] sm:text-sm">
            <span className="inline-block h-[3px] w-5 rounded bg-[#141414]" aria-hidden /> Hark open
          </p>
          <h1 className="mt-2 whitespace-nowrap text-[34px] font-black leading-[0.95] tracking-tight text-[#141414] sm:text-6xl">Agent chat</h1>
          <p className="mt-3 max-w-[22rem] text-sm font-semibold leading-snug text-[#2a2410] sm:text-lg">
            Plan your day, draft reply or pick up where you left off.
          </p>
          <button
            type="button"
            onClick={onNewMessage}
            className="mt-5 inline-flex items-center gap-2 whitespace-nowrap rounded-full bg-[#141414] px-5 py-2.5 text-sm font-bold text-white shadow-lg hover:bg-black focus:outline-none focus-visible:ring-2 focus-visible:ring-white sm:text-base"
          >
            New message <ArrowRight size={18} aria-hidden />
          </button>
        </div>
        <div className="relative z-10 flex items-center justify-center pl-3 pr-1 sm:pl-10">
          <span className="flex flex-col items-center gap-1 sm:hidden">
            <LogoMark className="h-16 w-16 drop-shadow-[0_6px_18px_rgba(255,200,0,0.35)]" alt="" />
            <span className="text-2xl font-black leading-none tracking-tight text-white">b<span className="text-[#FFC800]">33</span>ko</span>
          </span>
          <span className="hidden sm:block">
            <BrandLockup size="lg" />
          </span>
        </div>
      </div>
    </motion.section>
  );
}
