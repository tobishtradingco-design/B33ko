import { Link } from 'react-router-dom';
import { ArrowRight, LayoutGrid } from 'lucide-react';
import { SKILL_CATEGORIES, SKILL_TOTAL, skillsIn } from './catalogStats';
import { BrandLockup, LogoMark } from './BrandLogo';
import { honeycombDark } from './shared';

export function AllSkillsBar() {
  const has = SKILL_TOTAL > 0;
  return (
    <Link
      to="/catalog"
      className="flex items-center gap-4 rounded-[24px] bg-gradient-to-r from-[#E9DAFF] to-[#D6BFFF] px-4 py-3.5 shadow-[0_10px_24px_-14px_rgba(80,40,140,0.55)] hover:brightness-[1.02] sm:px-5"
    >
      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-white/70" aria-hidden><LayoutGrid size={24} /></span>
      <span className="min-w-0 flex-1">
        <span className="block text-lg font-black leading-tight sm:text-xl">All skills</span>
        <span className="block text-sm text-[#2b2b2b]">
          {has ? `${SKILL_TOTAL} templates across ${SKILL_CATEGORIES} categories` : 'Sample: templates across categories'}
        </span>
      </span>
      <ArrowRight size={24} aria-hidden />
    </Link>
  );
}

export function BrandGallery() {
  const n = skillsIn('Brand Gallery');
  return (
    <section aria-label="Brand gallery">
      <div className="mb-2 flex items-end justify-between px-1">
        <h2 className="text-lg font-black tracking-tight sm:text-xl">Brand gallery</h2>
        <span className="text-xs font-bold text-[#57534e] sm:text-sm">Build • Grow • Sell{n ? <span className="hidden sm:inline">{` · ${n} templates`}</span> : null}</span>
      </div>
      <div className="grid grid-cols-3 gap-2.5">
        <Link to="/catalog" className="grid h-24 place-items-center overflow-hidden rounded-2xl bg-[#0d0d0d] sm:h-28" aria-label="Brand gallery: logo">
          <LogoMark className="h-16 w-16 sm:h-20 sm:w-20" alt="" />
        </Link>
        <Link to="/catalog" className="grid h-24 place-items-center overflow-hidden rounded-2xl bg-[#141414] sm:h-28" style={{ backgroundImage: honeycombDark, backgroundSize: '28px 48px' }} aria-label="Brand gallery: wordmark">
          <span className="scale-[0.55] sm:scale-75"><BrandLockup /></span>
        </Link>
        <Link to="/catalog" className="relative flex h-24 flex-col justify-center overflow-hidden rounded-2xl bg-gradient-to-br from-[#FFE04D] to-[#F5B400] p-3 sm:h-28" aria-label="Brand gallery: Your Business, Our Priority">
          <span className="text-[10px] font-black uppercase tracking-wide">b33ko</span>
          <span className="text-xs font-black leading-tight sm:text-base">Your Business</span>
          <span className="text-[11px] font-bold leading-tight sm:text-xs">Our Priority</span>
          <span aria-hidden className="absolute -bottom-6 -right-5 h-14 w-14 sm:-bottom-4 sm:-right-3 sm:h-16 sm:w-16 rounded-full bg-[#3f9b3a]/80 blur-[1px]" />
        </Link>
      </div>
    </section>
  );
}
