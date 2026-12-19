import { useState } from 'react';
// The brand file ships as SVG markup under a .png name. Browsers refuse to decode it
// when it is served as image/png, so fall back to the same file inlined as an SVG data URL.
import logoRaw from '../../../public/brand/b33ko-logo.png?raw';

const LOGO_URL = '/brand/b33ko-logo.png';
const FALLBACK = logoRaw.trimStart().startsWith('<svg')
  ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(logoRaw)}`
  : LOGO_URL;

export function LogoMark({ className = 'h-10 w-10', alt = 'B33KO logo' }: { className?: string; alt?: string }) {
  const [src, setSrc] = useState(FALLBACK === LOGO_URL ? LOGO_URL : FALLBACK);
  return <img src={src} alt={alt} onError={() => setSrc(LOGO_URL)} className={`${className} object-contain`} draggable={false} />;
}

/** Logo mark plus the b33ko wordmark and tagline, as in the brand lockup. */
export function BrandLockup({ size = 'sm' }: { size?: 'sm' | 'lg' }) {
  const lg = size === 'lg';
  return (
    <span className={`flex items-center ${lg ? 'flex-col gap-2' : 'gap-2'}`}>
      <LogoMark className={lg ? 'h-20 w-20 sm:h-28 sm:w-28 drop-shadow-[0_6px_18px_rgba(255,200,0,0.35)]' : 'h-10 w-10'} alt="" />
      <span className={`flex flex-col ${lg ? 'items-center' : ''}`}>
        <span className={`font-black leading-none tracking-tight text-white ${lg ? 'text-4xl sm:text-6xl' : 'text-2xl'}`}>
          b<span className="text-[#FFC800]">33</span>ko<sup className="ml-0.5 text-[0.35em] font-bold text-white/80">™</sup>
        </span>
        <span className={`mt-1 font-extrabold uppercase text-white/80 ${lg ? 'text-[10px] tracking-[0.45em] sm:text-xs' : 'text-[8px] tracking-[0.35em]'}`}>Busy as a bee</span>
      </span>
    </span>
  );
}
