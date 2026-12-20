import { useCallback, useEffect, useRef, useState } from 'react';
import { api, errMsg } from '../lib/api';
import { ErrorBox, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import type { PendingApproval, ScheduleRow, StatusData } from '../components/home/types';
import HeroCard from '../components/home/HeroCard';
import ApprovalsCard from '../components/home/ApprovalsCard';
import TelegramBento from '../components/home/TelegramBento';
import ConversationCard from '../components/home/ConversationCard';
import { AllSkillsBar, BrandGallery } from '../components/home/SkillsAndGallery';
import { IntegrationsCard, JobQueueCard, RecentMemoryCard, SafetyLimitsCard, SchedulerCard } from '../components/home/SideCards';
import Composer from '../components/home/Composer';
import { honeycombDark } from '../components/home/shared';
import { readOps, type OpsStatus } from '../lib/opsStatus';
import type { MemoryFact } from '../components/home/types';

export default function Overview() {
  const [data, setData] = useState<StatusData | null>(null);
  const [pending, setPending] = useState<PendingApproval[] | null>(null);
  const [schedules, setSchedules] = useState<ScheduleRow[] | null>(null);
  const [memory, setMemory] = useState<MemoryFact[] | null>(null);
  const [ops, setOps] = useState<OpsStatus>(() => readOps(null));
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [ticking, setTicking] = useState(false);
  const composerRef = useRef<HTMLInputElement>(null);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const canOperate = role === 'admin' || role === 'operator';

  const load = useCallback(async () => {
    setLoading(true);
    const [st, ap, sc, mem, prov] = await Promise.allSettled([
      api<StatusData>('/api/status'),
      api<PendingApproval[]>('/api/approvals?status=pending'),
      api<ScheduleRow[]>('/api/schedules'),
      api<MemoryFact[]>('/api/agent-memory'),
      api<unknown>('/api/providers'),
    ]);
    setMemory(mem.status === 'fulfilled' && Array.isArray(mem.value) ? mem.value : null);
    setOps(readOps(st.status === 'fulfilled' ? st.value : null, prov.status === 'fulfilled' ? prov.value : null));
    if (st.status === 'fulfilled') { setData(st.value); setError(''); } else setError(errMsg(st.reason));
    setPending(ap.status === 'fulfilled' && Array.isArray(ap.value) ? ap.value : null);
    setSchedules(sc.status === 'fulfilled' && Array.isArray(sc.value) ? sc.value : null);
    setLoading(false);
  }, []);
  useEffect(() => { load(); }, [load]);

  const tick = async () => {
    setTicking(true);
    try {
      const r = await api<{ schedules_run: number; jobs_claimed: number; jobs_done: number; jobs_failed: number; jobs_held: number }>('/api/worker', { method: 'POST', body: { action: 'tick' } });
      notify('ok', `Tick done: ${r.jobs_claimed} claimed, ${r.jobs_done} done, ${r.jobs_failed} failed, ${r.schedules_run} schedules.`);
      load();
    } catch (e) { notify('err', errMsg(e)); }
    finally { setTicking(false); }
  };

  const decide = async (id: number, decision: 'approved' | 'denied') => {
    if (!confirm(`${decision === 'approved' ? 'Approve' : 'Deny'} request #${id}?`)) return;
    try { await api('/api/approvals', { method: 'POST', body: { action: 'decide', id, decision } }); notify('ok', `Request ${decision}.`); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };

  const createDraft = async (text: string) => {
    try {
      const title = text.split('\n')[0].slice(0, 200);
      const t = await api<{ id: number }>('/api/tasks', { method: 'POST', body: { title, description: text } });
      notify('ok', `Draft task #${t.id} created. Open Tasks to queue it.`);
      load();
      return true;
    } catch (e) { notify('err', errMsg(e)); return false; }
  };

  const focusComposer = () => {
    composerRef.current?.focus();
    composerRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  };

  const approvals = <ApprovalsCard pending={pending} canDecide={canOperate} onDecide={decide} />;

  return (
    <div className="relative pb-36 sm:pb-40">
      {/* honeycomb accents at the page edges, desktop only */}
      <div aria-hidden className="pointer-events-none absolute -right-8 top-[46%] hidden h-72 w-24 rounded-l-[48px] bg-[#0b0b0b] opacity-90 xl:block" style={{ backgroundImage: honeycombDark, backgroundSize: '28px 48px' }} />

      {error && <div className="mb-4"><ErrorBox message={`Live status unavailable: ${error}`} onRetry={load} /></div>}

      <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-4">
          <HeroCard onNewMessage={focusComposer} />
          <div className="lg:hidden">{approvals}</div>
          <TelegramBento />
          <ConversationCard data={data} loading={loading} onRefresh={load} />
          <AllSkillsBar />
          <BrandGallery />
        </div>
        <aside className="flex min-w-0 flex-col gap-4" aria-label="Status">
          <div className="hidden lg:block">{approvals}</div>
          <RecentMemoryCard facts={memory} />
          <SchedulerCard data={data} schedules={schedules} canOperate={canOperate} ticking={ticking} onTick={tick} />
          <JobQueueCard data={data} ops={ops} />
          <SafetyLimitsCard ops={ops} />
          <IntegrationsCard data={data} />
          {data && <p className="px-2 text-[11px] text-[#6b655e]">Live database state · {data.build} · {new Date(data.time).toLocaleString()}</p>}
        </aside>
      </div>

      <Composer ref={composerRef} canCreate={canOperate} onSubmit={createDraft} />
      <div className="fixed inset-x-0 bottom-28 z-[60] h-0" style={{ transform: 'translateZ(0)' }}>
        <Toasts toasts={toasts} />
      </div>
    </div>
  );
}
