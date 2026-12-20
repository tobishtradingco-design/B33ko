import { Link } from 'react-router-dom';
import { ArrowRight, Clock, MessageCircle, RefreshCw } from 'lucide-react';
import type { StatusData } from './types';
import { Panel, SampleTag } from './shared';
import { usePlainText } from '../../lib/plainText';

interface Props { data: StatusData | null; loading: boolean; onRefresh: () => void }

const SAMPLE = [
  { who: 'You • #12', text: 'Ask Moyo to review the layouts at 10.', dot: 'bg-[#A855F7]' },
  { who: 'You • #11', text: 'When can I fill in a design review tomorrow?', dot: 'bg-[#A855F7]' },
  { who: 'Harvi', text: 'You have 45 minutes free at 10:00. Your next call starts at 11:00.', dot: 'bg-[#FFC800]' },
];

export default function ConversationCard({ data, loading, onRefresh }: Props) {
  const rows = data?.recentActivity ?? [];
  const waiting = data?.counts.approvalsPending ?? 0;
  const showSample = !!data && rows.length === 0;

  return (
    <Panel label="Conversation">
      <div className="mb-3 flex items-center gap-3">
        <span className="grid h-10 w-10 place-items-center rounded-full bg-[#FFC800]" aria-hidden><MessageCircle size={22} /></span>
        <h2 className="flex-1 text-lg font-black tracking-tight sm:text-xl">Conversation</h2>
        {showSample && <SampleTag />}
        <span className="hidden whitespace-nowrap text-sm font-semibold text-[#57534e] sm:inline">Recent items</span>
        <button type="button" onClick={onRefresh} className="rounded-full p-1.5 text-[#57534e] hover:bg-[#f4efe6] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]" aria-label="Refresh live status">
          <RefreshCw size={16} className={loading ? 'animate-spin' : ''} aria-hidden />
        </button>
      </div>

      <ul className="flex flex-col gap-2">
        {!data && <li className="rounded-2xl bg-[#faf7f1] px-4 py-3 text-sm text-[#6b655e]">{loading ? 'Loading recent items…' : 'Recent items are unavailable right now.'}</li>}

        {data && rows.slice(0, 2).map((a) => <ActivityRow key={a.id} a={a} />)}
        {showSample && <SampleRow r={SAMPLE[0]} />}

        {waiting > 0 ? (
          <li className="flex items-center gap-3 rounded-2xl bg-gradient-to-r from-[#FFF0A0] to-[#FFE27A] px-4 py-2.5">
            <Clock size={18} aria-hidden />
            <span className="flex-1 text-sm font-extrabold">Waiting for approval · {waiting}</span>
            <Link to="/approvals" className="inline-flex items-center gap-1.5 rounded-full bg-[#FFC800] px-4 py-1.5 text-sm font-extrabold shadow-sm hover:bg-[#F5B400]">Review <ArrowRight size={16} aria-hidden /></Link>
          </li>
        ) : showSample ? (
          <li className="flex items-center gap-3 rounded-2xl bg-gradient-to-r from-[#FFF0A0] to-[#FFE27A] px-4 py-2.5">
            <Clock size={18} aria-hidden />
            <span className="flex-1 text-sm font-extrabold">Waiting for approval <span className="font-semibold text-[#57534e]">(sample)</span></span>
            <Link to="/approvals" className="inline-flex items-center gap-1.5 rounded-full bg-[#FFC800] px-4 py-1.5 text-sm font-extrabold shadow-sm">Review <ArrowRight size={16} aria-hidden /></Link>
          </li>
        ) : null}

        {data && rows.slice(2, 5).map((a) => <ActivityRow key={a.id} a={a} />)}
        {showSample && SAMPLE.slice(1).map((r) => <SampleRow key={r.who} r={r} />)}
      </ul>

      {data && (
        <p className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[#6b655e]">
          <span>{showSample ? 'No activity yet. Sample items shown.' : 'Live activity'} · updated {new Date(data.time).toLocaleTimeString()}</span>
          <Link to="/activity" className="font-bold text-[#141414] underline">View all</Link>
        </p>
      )}
    </Panel>
  );
}

function ActivityRow({ a }: { a: StatusData['recentActivity'][number] }) {
  const { t } = usePlainText();
  return (
    <li className="flex gap-3 rounded-2xl bg-[#faf7f1] px-4 py-2.5">
      <span className="mt-1.5 h-3 w-3 shrink-0 rounded-full bg-[#A855F7]" aria-hidden />
      <div className="min-w-0">
        <p className="truncate text-sm font-extrabold">{t(`${a.actor} • ${a.entity_type}${a.entity_id ? ` #${a.entity_id}` : ''}`)}</p>
        <p className="text-sm text-[#2b2b2b]">{t(a.action)} <span className="text-[#6b655e]">· {new Date(a.created_at).toLocaleString()}</span></p>
      </div>
    </li>
  );
}

function SampleRow({ r }: { r: { who: string; text: string; dot: string } }) {
  const { t } = usePlainText();
  return (
    <li className="flex gap-3 rounded-2xl bg-[#faf7f1] px-4 py-2.5">
      <span className={`mt-1.5 h-3 w-3 shrink-0 rounded-full ${r.dot}`} aria-hidden />
      <div className="min-w-0">
        <p className="text-sm font-extrabold">{t(r.who)}</p>
        <p className="text-sm text-[#2b2b2b]">{t(r.text)}</p>
      </div>
    </li>
  );
}
