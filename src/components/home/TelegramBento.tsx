import { Link } from 'react-router-dom';
import { ArrowRight, ChartNoAxesColumnIncreasing, ChevronRight, Clock, CodeXml, Database, Link2, Megaphone, Pin, Search, Users, type LucideIcon } from 'lucide-react';
import { LogoMark } from './BrandLogo';
import { Panel } from './shared';
import { skillsIn } from './catalogStats';

export const TELEGRAM_URL = 'https://t.me/b33ko_bot';

interface Tile { title: string; sub: string; category: string; icon: LucideIcon; bg: string }

const TILES: Tile[] = [
  { title: 'Topics', sub: 'Get conversation started', category: 'Topics', icon: Search, bg: 'from-[#C9F5C9] to-[#9DE6A8]' },
  { title: 'Groups work', sub: 'Add Group', category: 'Groups Work', icon: Users, bg: 'from-[#FFF0A8] to-[#FFDC5E]' },
  { title: 'Memory', sub: 'Recall saved details', category: 'Memory', icon: Database, bg: 'from-[#D3E9FF] to-[#A9D2FF]' },
  { title: 'Browser', sub: 'Public pages only', category: 'Browser', icon: Megaphone, bg: 'from-[#F0E0FF] to-[#DCC2FF]' },
  { title: 'Ideas & voice', sub: 'Generate content support kit', category: 'Ideas & Voice', icon: ChartNoAxesColumnIncreasing, bg: 'from-[#EADCFF] to-[#D3B9FF]' },
  { title: 'Computer', sub: 'Limited sandbox', category: 'Computer', icon: CodeXml, bg: 'from-[#D6ECFF] to-[#A6D0FF]' },
  { title: 'Reminders', sub: 'Set time to check', category: 'Reminders', icon: Clock, bg: 'from-[#FFF1B0] to-[#FFD84D]' },
  { title: 'Websites', sub: 'Draft local page', category: 'Websites', icon: Link2, bg: 'from-[#D2F7D2] to-[#A8EAB0]' },
];

type Chip = { label: string } & ({ to: string } | { href: string });
const CHIPS: Chip[] = [
  { label: 'Start', href: `${TELEGRAM_URL}?start=home` },
  { label: 'GitHub', to: '/integrations' },
  { label: 'Cron', to: '/schedules' },
  { label: 'SkyDrive', to: '/catalog' },
  { label: 'Files', to: '/docs' },
];

const chipCls = 'inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-3.5 py-2 text-sm sm:gap-1.5 sm:px-4 font-extrabold text-[#141414] shadow-[0_4px_14px_-6px_rgba(20,20,20,0.35)] ring-1 ring-[#141414]/5 hover:bg-[#FFF7D6]';

export default function TelegramBento() {
  return (
    <Panel label="Open in Telegram">
      <div className="mb-3 flex items-center gap-3">
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-[#141414]" aria-hidden><LogoMark className="h-7 w-7" alt="" /></span>
        <h2 className="min-w-0 flex-1 whitespace-nowrap text-[17px] font-black tracking-tight sm:text-xl">
          <a href={TELEGRAM_URL} target="_blank" rel="noopener noreferrer" className="hover:underline">Open in Telegram</a>
        </h2>
        <span className="flex items-center gap-1 text-xs font-bold text-[#57534e] sm:text-sm" title="These pins are a sample layout, not your saved pins">
          Sample<span className="hidden sm:inline"> Pins</span> <Pin size={15} aria-hidden />
        </span>
      </div>
      <ul className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 sm:gap-3">
        {TILES.map((t) => {
          const n = skillsIn(t.category);
          return (
            <li key={t.title}>
              <a
                href={TELEGRAM_URL}
                target="_blank"
                rel="noopener noreferrer"
                className={`group flex h-full min-h-[118px] flex-col rounded-[20px] bg-gradient-to-br ${t.bg} p-3 text-[#141414] shadow-[inset_0_1px_0_rgba(255,255,255,0.7),0_8px_18px_-10px_rgba(20,20,20,0.35)] transition-transform hover:-translate-y-0.5`}
                aria-label={`${t.title}: ${t.sub}. Opens Telegram.`}
              >
                <t.icon size={30} strokeWidth={2.2} aria-hidden />
                <span className="mt-2 text-[15px] font-black leading-tight">{t.title}</span>
                <span className="text-xs font-medium leading-snug text-[#2b2b2b]">{t.sub}</span>
                <span className="mt-auto flex items-center justify-between pt-1.5">
                  <span className="text-[10px] font-bold uppercase tracking-wide text-[#141414]/55">{n > 0 ? `${n} skill${n === 1 ? '' : 's'}` : ''}</span>
                  <ArrowRight size={17} className="transition-transform group-hover:translate-x-0.5" aria-hidden />
                </span>
              </a>
            </li>
          );
        })}
      </ul>
      <nav aria-label="Quick links" className="mt-3 flex flex-wrap justify-center gap-2 sm:flex-nowrap sm:justify-between">
        {CHIPS.map((c) =>
          'to' in c ? (
            <Link key={c.label} to={c.to} className={chipCls}>{c.label} <ChevronRight size={16} aria-hidden /></Link>
          ) : (
            <a key={c.label} href={c.href} target="_blank" rel="noopener noreferrer" className={chipCls}>{c.label} <ChevronRight size={16} aria-hidden /></a>
          )
        )}
      </nav>
    </Panel>
  );
}
