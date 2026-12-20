import { Link } from 'react-router-dom';
import { ArrowRight, Clock, FileText, ListChecks, Plus, Puzzle, ShieldCheck } from 'lucide-react';
import type { MemoryFact, ScheduleRow, StatusData } from './types';
import type { OpsStatus } from '../../lib/opsStatus';
import { usePlainText } from '../../lib/plainText';
import { Badge, Panel, PanelHead, SampleTag, num } from './shared';

export function RecentMemoryCard({ facts }: { facts: MemoryFact[] | null }) {
  const { t } = usePlainText();
  const live = (facts ?? []).slice(0, 3);
  if (live.length > 0) {
    return (
      <Panel label="Recent memory">
        <PanelHead icon={<FileText size={22} />} iconBg="bg-[#D8F5D8]" title="Recent memory" right={<Badge>Live</Badge>} />
        <ul className="flex flex-col gap-2 text-sm">
          {live.map((f) => (
            <li key={f.id} className="flex items-start gap-2.5">
              <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full bg-[#22C55E]" aria-hidden />
              <span className="min-w-0">
                <span className="line-clamp-2">{t(f.fact)}</span>
                {f.agent_id ? <Link to={`/agents/${f.agent_id}`} className="text-xs font-bold text-[#57534e] underline">Agent #{f.agent_id}</Link> : null}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-[#57534e]">Newest saved facts across agents. Manage them on <Link to="/agents" className="font-bold text-[#141414] underline">Agents</Link>.</p>
      </Panel>
    );
  }
  return (
    <Panel label="Recent memory">
      <PanelHead icon={<FileText size={22} />} iconBg="bg-[#D8F5D8]" title="Recent memory" right={<SampleTag />} />
      <ul className="flex flex-col gap-2 text-sm">
        <li className="flex items-start gap-2.5"><span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full bg-[#22C55E]" aria-hidden />Keep email short and friendly.</li>
        <li className="flex items-start gap-2.5"><span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full bg-[#22C55E]" aria-hidden />Reserve Friday afternoons for design work.</li>
      </ul>
      <p className="mt-3 text-xs text-[#57534e]">{facts ? 'No saved memory yet. Example notes shown.' : 'Example notes.'} Real memory is kept per agent on <Link to="/agents" className="font-bold text-[#141414] underline">Agents</Link>.</p>
    </Panel>
  );
}

function fmtUtc(iso: string): string {
  const d = new Date(iso);
  const date = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const time = d.toLocaleTimeString('en-GB', { hour12: false, timeZone: 'UTC' });
  return `${date} • ${time} UTC`;
}

interface SchedProps { data: StatusData | null; schedules: ScheduleRow[] | null; canOperate: boolean; ticking: boolean; onTick: () => void }

export function SchedulerCard({ data, schedules, canOperate, ticking, onTick }: SchedProps) {
  const total = data?.counts.schedules;
  const on = data?.counts.schedulesOn;
  const paused = typeof total === 'number' && typeof on === 'number' && total >= 0 && on >= 0 ? total - on : undefined;
  const now = Date.now();
  const enabled = (schedules ?? []).filter((s) => s.enabled);
  const due = schedules ? enabled.filter((s) => new Date(s.next_run_at).getTime() <= now).length : undefined;
  const next = enabled.map((s) => s.next_run_at).sort()[0];

  return (
    <Panel label="Scheduler">
      <PanelHead icon={<Clock size={22} />} iconBg="bg-[#EADCFF]" title="Scheduler" right={<Badge>Manual</Badge>} />
      <p className="text-sm font-bold">
        {num(on)} active • {num(paused)} paused{due !== undefined ? ` • ${due} due` : ''}
      </p>
      <p className="mt-1 text-sm text-[#2b2b2b]">{next ? `Next: ${fmtUtc(next)}` : data ? 'Next: nothing scheduled' : 'Next: —'}</p>
      <p className="mt-2 text-xs text-[#57534e]">Schedules run when the worker ticks. Nothing runs in the background on its own.</p>
      <div className="mt-3 flex items-center gap-2">
        {canOperate && (
          <button type="button" onClick={onTick} disabled={ticking} className="rounded-full bg-[#141414] px-4 py-1.5 text-xs font-bold text-[#FFC800] disabled:opacity-50">
            {ticking ? 'Ticking…' : 'Run worker tick'}
          </button>
        )}
        <Link to="/schedules" className="text-xs font-bold underline">Open schedules</Link>
      </div>
    </Panel>
  );
}

export function JobQueueCard({ data, ops }: { data: StatusData | null; ops: OpsStatus }) {
  const c = data?.counts;
  return (
    <Panel label="Job queue">
      <PanelHead icon={<ListChecks size={22} />} iconBg="bg-[#FFF0A8]" title="Job queue" right={<Badge>Simple</Badge>} />
      <p className="text-sm text-[#2b2b2b]">A batch run when you invoke it. No worker stays online.</p>
      <Link to="/queue" className="mt-2 grid grid-cols-3 gap-2 text-center">
        {[
          ['Pending', c?.jobsPending],
          ['Running', c?.jobsRunning],
          ['Dead', c?.jobsDead],
        ].map(([label, v]) => (
          <span key={label as string} className="rounded-xl bg-[#faf7f1] px-2 py-1.5">
            <span className="block text-base font-black">{num(v as number | undefined)}</span>
            <span className="block text-[10px] font-bold uppercase tracking-wide text-[#6b655e]">{label as string}</span>
          </span>
        ))}
      </Link>
      <div className="mt-3 flex items-center gap-2">
        <p className="flex-1 text-sm font-extrabold">Provider order</p>
        {ops.providers.live ? <Badge>Live</Badge> : <SampleTag />}
      </div>
      <p className="mt-1 text-sm font-bold">
        {ops.providers.items.map((p, i) => (
          <span key={p.name}>{i > 0 && <span aria-hidden className="text-[#57534e]"> → </span>}{i > 0 && <span className="sr-only">, then </span>}<span className={p.active ? 'rounded bg-[#141414] px-1.5 text-[#FFC800]' : ''}>{p.name}</span>{p.active && <span className="sr-only"> (active)</span>}</span>
        ))}
      </p>
      <p className="text-xs text-[#57534e]">Set in Secrets Desk & router. No connection is tested from this card.</p>
      <Link to="/integrations" className="mt-3 inline-flex items-center gap-2 rounded-full bg-[#141414] px-4 py-2 text-sm font-bold text-white hover:bg-black">
        Secrets Desk & router <ArrowRight size={16} className="text-[#FFC800]" aria-hidden />
      </Link>
    </Panel>
  );
}

export function SafetyLimitsCard({ ops }: { ops: OpsStatus }) {
  const { items, live } = ops.safety;
  return (
    <Panel label="Safety limits">
      <PanelHead icon={<ShieldCheck size={22} />} iconBg="bg-[#FFF0A8]" title="Safety Limits" right={live ? <Badge>Live</Badge> : <SampleTag />} />
      {live ? (
        <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 text-sm">
          {items.slice(0, 4).map((l) => <div key={l.label} className="contents"><dt className="text-[#57534e]">{l.label}</dt><dd className="text-right font-bold">{l.value}</dd></div>)}
        </dl>
      ) : (
        <p className="text-sm text-[#2b2b2b]">
          Sample defaults: {items.slice(0, 3).map((l) => `${l.value} ${l.label.toLowerCase()}`).join(', ')}. Use a private report to inspect actual settings on{' '}
          <Link to="/verification" className="font-bold underline">Verification</Link>.
        </p>
      )}
      <Link to="/queue" className="mt-2 inline-block text-xs font-bold underline">All limits on Queue</Link>
    </Panel>
  );
}

function GoogleIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-7 w-7" aria-hidden>
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}
function YouTubeIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-7 w-7" aria-hidden>
      <path fill="#FF0000" d="M43.2 14.2a5 5 0 0 0-3.5-3.5C36.6 10 24 10 24 10s-12.6 0-15.7.7a5 5 0 0 0-3.5 3.5C4 17.3 4 24 4 24s0 6.7.8 9.8a5 5 0 0 0 3.5 3.5C11.4 38 24 38 24 38s12.6 0 15.7-.7a5 5 0 0 0 3.5-3.5c.8-3.1.8-9.8.8-9.8s0-6.7-.8-9.8z" />
      <path fill="#fff" d="M20 30l10.4-6L20 18z" />
    </svg>
  );
}
function MetaIcon() {
  return (
    <svg viewBox="0 0 48 48" className="h-7 w-7" aria-hidden>
      <path fill="none" stroke="#0866FF" strokeWidth="5" strokeLinecap="round" d="M7 31c0-8 4-15 8.5-15C21 16 26 32 32.5 32 37 32 41 28 41 23s-3-7-6-7c-6 0-11 15-17.5 15C11 31 7 28 7 31z" />
    </svg>
  );
}

export function IntegrationsCard({ data }: { data: StatusData | null }) {
  const list = data?.integrations ?? [];
  const find = (...keys: string[]) => list.find((i) => keys.some((k) => `${i.provider} ${i.name}`.toLowerCase().includes(k)));
  const items = [
    { label: 'Google', icon: <GoogleIcon />, hit: find('google', 'gmail') },
    { label: 'YouTube', icon: <YouTubeIcon />, hit: find('youtube') },
    { label: 'Meta', icon: <MetaIcon />, hit: find('meta', 'facebook', 'instagram') },
  ];
  return (
    <Panel label="Integrations">
      <PanelHead
        icon={<Puzzle size={22} className="text-[#22A045]" />}
        iconBg="bg-[#D8F5D8]"
        title="Integrations"
        right={<Link to="/integrations" className="rounded-full bg-[#f4efe6] px-3 py-1 text-xs font-extrabold hover:bg-[#ebe3d4]">Manage</Link>}
      />
      <ul className="grid grid-cols-4 gap-2 text-center">
        {items.map((it) => (
          <li key={it.label}>
            <Link to="/integrations" className="flex flex-col items-center gap-1" title={it.hit ? `${it.hit.name}: ${it.hit.mode}` : `${it.label}: not configured`}>
              <span className="grid h-14 w-14 place-items-center rounded-2xl bg-white shadow-[0_6px_16px_-8px_rgba(20,20,20,0.35)] ring-1 ring-[#141414]/5">{it.icon}</span>
              <span className="text-xs font-semibold">{it.label}</span>
              <span className={`text-[10px] font-bold uppercase ${it.hit?.mode === 'live' ? 'text-green-700' : 'text-[#6b655e]'}`}>{it.hit ? it.hit.mode : data ? 'not set' : '—'}</span>
            </Link>
          </li>
        ))}
        <li>
          <Link to="/integrations" className="flex flex-col items-center gap-1">
            <span className="grid h-14 w-14 place-items-center rounded-2xl bg-white shadow-[0_6px_16px_-8px_rgba(20,20,20,0.35)] ring-1 ring-[#141414]/5"><Plus size={26} aria-hidden /></span>
            <span className="text-xs font-semibold">More</span>
            <span className="text-[10px] font-bold uppercase text-[#6b655e]">{data ? `${list.length} total` : '—'}</span>
          </Link>
        </li>
      </ul>
    </Panel>
  );
}
