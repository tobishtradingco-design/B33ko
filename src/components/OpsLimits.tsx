import { ArrowRight, Gauge, Route, ShieldCheck } from 'lucide-react';
import type { Limit, OpsStatus, ProviderLink } from '../lib/opsStatus';
import { SampleTag } from './home/shared';

function LiveTag() {
  return <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-[11px] font-extrabold uppercase tracking-wide text-green-900 ring-1 ring-green-300">Live</span>;
}

function Head({ icon, title, live }: { icon: React.ReactNode; title: string; live: boolean }) {
  return (
    <div className="mb-2 flex items-center gap-2">
      <span className="grid h-8 w-8 place-items-center rounded-xl bg-[#FFF3C4]" aria-hidden>{icon}</span>
      <h2 className="flex-1 font-extrabold">{title}</h2>
      {live ? <LiveTag /> : <SampleTag />}
    </div>
  );
}

function Limits({ items }: { items: Limit[] }) {
  return (
    <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 text-sm">
      {items.map((l) => (
        <div key={l.label} className="contents">
          <dt className="text-[#57534e]">{l.label}</dt>
          <dd className="text-right font-bold">{l.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Chain({ items }: { items: ProviderLink[] }) {
  return (
    <ol className="flex flex-wrap items-center gap-1.5 text-sm" aria-label="Provider fallback order">
      {items.map((p, i) => (
        <li key={p.name} className="flex items-center gap-1.5">
          <span className={`rounded-full px-3 py-1 font-bold ${p.active ? 'bg-[#141414] text-[#FFC800]' : 'bg-[#f4efe6] text-[#141414]'}`}>
            <span className="sr-only">{i + 1}. </span>{p.name}
            {p.mode && <span className={`ml-1 text-[11px] font-semibold ${p.active ? 'text-[#FFE27A]' : 'text-[#57534e]'}`}>· {p.mode}</span>}
            {p.configured === false && <span className={`ml-1 text-[11px] font-semibold ${p.active ? 'text-[#FFE27A]' : 'text-[#57534e]'}`}>· no key</span>}
            {p.active && <span className="sr-only"> (active)</span>}
          </span>
          {i < items.length - 1 && <ArrowRight size={14} aria-hidden className="text-[#57534e]" />}
        </li>
      ))}
    </ol>
  );
}

/** G29: provider chain, safety limits and queue limits; each section says whether it is Live or Sample. */
export default function OpsLimits({ ops }: { ops: OpsStatus }) {
  const anySample = !ops.providers.live || !ops.safety.live || !ops.queue.live;
  return (
    <div className="mt-5">
      <div className="grid gap-4 md:grid-cols-3">
        <section className="card" aria-label="Provider chain">
          <Head icon={<Route size={18} />} title="Provider chain" live={ops.providers.live} />
          <Chain items={ops.providers.items} />
          <p className="mt-2 text-xs text-[#57534e]">Tried in this order; the dark pill is the active provider.</p>
        </section>
        <section className="card" aria-label="Safety limits">
          <Head icon={<ShieldCheck size={18} />} title="Safety limits" live={ops.safety.live} />
          <Limits items={ops.safety.items} />
        </section>
        <section className="card" aria-label="Queue limits">
          <Head icon={<Gauge size={18} />} title="Queue limits" live={ops.queue.live} />
          <Limits items={ops.queue.items} />
        </section>
      </div>
      {anySample && <p className="mt-2 text-xs text-[#57534e]">Sample sections show the defaults written in the worker source at build time. They become Live when /api/status reports them.</p>}
    </div>
  );
}
