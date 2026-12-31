import { useEffect, useState, type ReactNode } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, Bot, ListChecks, Layers, CalendarClock, BookOpen, Workflow, ScrollText, Plug, Stamp, Stethoscope, Users, Settings as SettingsIcon, Database, FileText, ShieldCheck, LogOut, Menu, X, Send, House, LayoutGrid, Lock, CircleDot, Sparkles } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { BrandLockup } from './home/BrandLogo';
import { honeycombDark } from './home/shared';
import { PlainTextToggle } from '../lib/plainText';

const NAV = [
  { section: 'Operate' },
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/agent', label: 'Agent', icon: Sparkles },
  { to: '/agents', label: 'Agents', icon: Bot },
  { to: '/tasks', label: 'Tasks', icon: ListChecks },
  { to: '/queue', label: 'Queue', icon: Layers },
  { to: '/schedules', label: 'Schedules', icon: CalendarClock },
  { to: '/approvals', label: 'Approvals', icon: Stamp },
  { section: 'Build' },
  { to: '/catalog', label: 'Catalog', icon: BookOpen },
  { to: '/workflows', label: 'Workflows', icon: Workflow },
  { to: '/integrations', label: 'Integrations', icon: Plug },
  { to: '/telegram', label: 'Telegram', icon: Send },
  { section: 'Observe' },
  { to: '/activity', label: 'Activity', icon: ScrollText },
  { to: '/diagnostics', label: 'Diagnostics', icon: Stethoscope },
  { to: '/verification', label: 'Verification', icon: ShieldCheck },
  { section: 'Administer' },
  { to: '/users', label: 'Users', icon: Users },
  { to: '/settings', label: 'Settings', icon: SettingsIcon },
  { to: '/backups', label: 'Backups', icon: Database },
  { to: '/docs', label: 'Docs & Recovery', icon: FileText },
];

// Primary pill nav from the approved theme. Developer opens Diagnostics (and its siblings via the menu).
const PILLS = [
  { to: '/', label: 'Home', icon: House, end: true },
  { to: '/agent', label: 'Agent', icon: Sparkles, end: false },
  { to: '/catalog', label: 'Catalog', icon: LayoutGrid, end: false },
  { to: '/diagnostics', label: 'Developer', icon: Lock, end: false, match: ['/diagnostics', '/verification', '/docs'] },
];

export default function Layout({ children }: { children: ReactNode }) {
  const { user, role, registered, signOut } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const isHome = pathname === '/';

  useEffect(() => { setOpen(false); }, [pathname]);

  const logout = async () => { await signOut(); navigate('/login'); };
  const canSee = (label: string) => {
    if (role === 'admin') return true;
    if (label === 'Users' || label === 'Settings' || label === 'Backups') return false;
    return true;
  };

  const menu = (
    <nav aria-label="All pages" className="flex h-full flex-col">
      <div className="flex items-center justify-between px-5 pb-3 pt-5">
        <BrandLockup />
        <button onClick={() => setOpen(false)} className="rounded-full bg-white/10 p-2 text-white hover:bg-white/20" aria-label="Close menu"><X size={18} aria-hidden /></button>
      </div>
      <div className="flex-1 overflow-y-auto px-3 pb-4">
        {NAV.map((item, i) =>
          item.section ? (
            <p key={i} className="px-3 pb-1 pt-4 text-[11px] font-extrabold uppercase tracking-widest text-[#a8a29e]">{item.section}</p>
          ) : canSee(item.label!) ? (
            <NavLink
              key={item.to}
              to={item.to!}
              end={item.to === '/'}
              className={({ isActive }) => `mb-0.5 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-colors ${isActive ? 'bg-[#FFC800] text-[#141414]' : 'text-[#e7e5e4] hover:bg-white/10'}`}
            >
              {item.icon && <item.icon size={18} aria-hidden />}
              {item.label}
            </NavLink>
          ) : null
        )}
      </div>
      <div className="border-t border-white/10 p-4">
        <a href="https://t.me/Be3ko_bot" target="_blank" rel="noopener noreferrer" className="mb-3 flex items-center gap-2 rounded-xl bg-[#FFC800] px-3 py-2 text-sm font-bold text-[#141414]">
          <Send size={16} aria-hidden /> Open Telegram
        </a>
        <PlainTextToggle dark className="mb-3" />
        <p className="truncate text-xs text-[#d6d3d1]" title={user?.email || ''}>{user?.email}</p>
        <p className="mt-0.5 text-xs font-bold text-[#FFC800]">{registered ? (role || '…') : 'unregistered'}</p>
        <button onClick={logout} className="mt-2 flex w-full items-center gap-2 rounded-xl bg-white/10 px-3 py-2 text-sm font-bold text-white hover:bg-white/20">
          <LogOut size={16} aria-hidden /> Sign out
        </button>
      </div>
    </nav>
  );

  const pills = (
    <nav aria-label="Primary" className="flex items-center gap-1 rounded-full bg-white p-1 shadow-[0_6px_20px_-6px_rgba(255,200,0,0.6)] ring-2 ring-[#FFC800]">
      {PILLS.map((p) => {
        const active = p.end ? pathname === p.to : (p.match ?? [p.to]).some((m) => pathname.startsWith(m));
        return (
          <NavLink
            key={p.label}
            to={p.to}
            end={p.end}
            aria-current={active ? 'page' : undefined}
            className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-extrabold transition-colors sm:px-5 sm:py-2 ${active ? 'bg-gradient-to-b from-[#FFD93B] to-[#FFC200] text-[#141414] shadow-inner' : 'text-[#141414] hover:bg-[#FFF7D6]'}`}
          >
            <p.icon size={17} aria-hidden /> {p.label}
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen overflow-x-clip bg-[#FAF6F0] text-[#141414]" style={isHome ? { background: 'radial-gradient(1200px 500px at 10% 0%, #FFF4C7 0%, transparent 60%), radial-gradient(900px 500px at 100% 40%, #FFF0B3 0%, transparent 55%), #FBF8F1' } : undefined}>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[70] focus:rounded-full focus:bg-[#141414] focus:px-4 focus:py-2 focus:text-[#FFC800]">Skip to content</a>
      {open && (
        <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-black/60" onClick={() => setOpen(false)} aria-hidden />
          <div className="absolute inset-y-0 right-0 w-72 max-w-[85vw] bg-[#141414]">{menu}</div>
        </div>
      )}
      <header
        className="sticky top-0 z-30 border-b-2 border-[#FFC800] shadow-[0_6px_24px_-10px_rgba(0,0,0,0.7)]"
        style={{
          backgroundColor: '#0b0b0b',
          backgroundImage: `linear-gradient(115deg, transparent 0 58%, rgba(255,200,0,0.95) 58% 61%, transparent 61% 66%, rgba(255,176,0,0.85) 66% 67.5%, transparent 67.5%), ${honeycombDark}`,
          backgroundSize: '100% 100%, 28px 48px',
        }}
      >
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5 sm:px-6 lg:flex-nowrap lg:py-3">
          <NavLink to="/" className="shrink-0" aria-label="B33KO home">
            <BrandLockup />
          </NavLink>
          <div className="order-3 flex w-full justify-center lg:order-none lg:w-auto lg:flex-1">{pills}</div>
          <div className="ml-auto flex items-center gap-2">
            {isHome && (
              <span className="flex items-center gap-1.5 rounded-full border border-white/40 bg-black/60 px-3 py-1.5 text-xs font-bold text-white sm:px-4 sm:py-2 sm:text-sm" title="Cards marked Sample show example content, not live data">
                <CircleDot size={15} aria-hidden /> Sample preview
              </span>
            )}
            <PlainTextToggle dark className="hidden sm:inline-flex" />
            <button className="rounded-full border border-white/30 bg-black/60 p-2 text-white hover:bg-white/10" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}>
              <Menu size={18} aria-hidden />
            </button>
          </div>
        </div>
      </header>
      <main id="main" className={`mx-auto w-full px-3 py-4 sm:px-6 sm:py-6 ${isHome ? 'max-w-[1280px]' : 'max-w-6xl lg:px-8'}`} tabIndex={-1}>{children}</main>
    </div>
  );
}
