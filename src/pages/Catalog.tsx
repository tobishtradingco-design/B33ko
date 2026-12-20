import { useCallback, useEffect, useState } from 'react';
import { ChevronRight } from 'lucide-react';
import { api, errMsg } from '../lib/api';
import { Spinner, ErrorBox, Empty, inputCls, btnSecondary, Toasts, useToasts } from '../components/ui';
import { useAuth } from '../contexts/AuthContext';
import { PlainTextToggle, usePlainText } from '../lib/plainText';
import SkillSheet, { type SheetSkill } from '../components/SkillSheet';
import { BUNDLED_SKILLS, CATALOG_VERSION, findBundledSkill } from '../components/home/catalogStats';

interface Item { id: number | string; category: string; about: string | null; name: string; status: string; tool: string | null; enabled: boolean | null }

const STATUS_STYLE: Record<string, string> = {
  'In v1.0': 'bg-green-100 text-green-900 border-green-300',
  'Record only': 'bg-amber-100 text-amber-900 border-amber-300',
  'Blueprint': 'bg-stone-200 text-stone-800 border-stone-300',
  implemented: 'bg-green-100 text-green-900 border-green-300',
};

/** Bundled skills/catalog.json as catalog rows, used when the live catalog API is unreachable. */
function bundledItems(): Item[] {
  return BUNDLED_SKILLS.map((s) => ({ id: s.id, category: s.category, about: s.description ?? null, name: s.name, status: s.status ?? 'unknown', tool: null, enabled: null }));
}

function toSheet(i: Item): SheetSkill {
  const b = findBundledSkill(i.name, i.category) ?? (typeof i.id === 'string' ? findBundledSkill(i.id) : undefined);
  return {
    id: b?.id ?? String(i.id),
    version: b?.version ?? CATALOG_VERSION,
    versioned: !!b,
    name: i.name,
    category: i.category,
    status: i.status,
    about: i.about ?? b?.description ?? null,
    tool: i.tool,
    enabled: i.enabled,
  };
}

export default function Catalog() {
  const [items, setItems] = useState<Item[]>([]);
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [offline, setOffline] = useState(false);
  const [loading, setLoading] = useState(true);
  const [sheet, setSheet] = useState<SheetSkill | null>(null);
  const { toasts, notify } = useToasts();
  const { role } = useAuth();
  const { t } = usePlainText();
  const isAdmin = role === 'admin';
  const canWrite = !offline && (role === 'admin' || role === 'operator');

  const load = async () => {
    try {
      setError('');
      const p = new URLSearchParams();
      if (q) p.set('q', q);
      if (status) p.set('status', status);
      const rows = await api<Item[]>(`/api/catalog?${p.toString()}`);
      setItems(Array.isArray(rows) ? rows : []);
      setOffline(false);
    } catch (e) {
      const fallback = bundledItems();
      if (fallback.length) {
        const ql = q.toLowerCase();
        setItems(fallback.filter((i) => (!ql || `${i.name} ${i.about ?? ''} ${i.category}`.toLowerCase().includes(ql)) && (!status || i.status === status)));
        setOffline(true);
        setError(errMsg(e));
      } else setError(errMsg(e));
    } finally { setLoading(false); }
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, []);

  const toggle = async (it: Item) => {
    try { await api('/api/catalog', { method: 'PUT', body: { id: it.id, enabled: !it.enabled } }); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const promote = async (it: Item, s: string) => {
    try { await api('/api/catalog', { method: 'PUT', body: { id: it.id, status: s } }); notify('ok', `Status → ${s}.`); load(); }
    catch (e) { notify('err', errMsg(e)); }
  };
  const closeSheet = useCallback(() => setSheet(null), []);

  const cats = [...new Set(items.map((i) => i.category))].sort();
  if (loading) return <Spinner label="Loading catalog" />;
  if (error && !offline) return <ErrorBox message={error} onRetry={load} />;
  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="page-title">Catalog</h1>
          <p className="page-sub">{items.length} skills in {cats.length} categories. Labels are honest: only “In v1.0” has a real tool mapping. Open a skill for its sheet.</p>
        </div>
        <PlainTextToggle />
      </div>
      {offline && (
        <p className="mt-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950" role="status">
          Live catalog unavailable ({error}). Showing the bundled skills/catalog.json instead; enable and promote are off.{' '}
          <button className="font-bold underline" onClick={load}>Retry</button>
        </p>
      )}
      <form onSubmit={(e) => { e.preventDefault(); load(); }} className="mt-4 flex flex-wrap gap-2">
        <input aria-label="Search catalog" className={`${inputCls} !w-56`} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search skills…" />
        <select aria-label="Filter by status" className={`${inputCls} !w-40`} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option><option>In v1.0</option><option>Record only</option><option>Blueprint</option>
        </select>
        <button className={btnSecondary} type="submit">Apply</button>
        <span className="ml-auto self-center text-sm text-[#57534e]">{items.length} shown</span>
      </form>
      {items.length === 0 ? <div className="mt-5"><Empty title="No catalog entries" /></div> : (
        <div className="mt-4 flex flex-col gap-4">
          {cats.map((c) => (
            <section key={c} className="card" aria-label={c}>
              <h2 className="font-extrabold">{t(c)}</h2>
              <ul className="mt-2 grid gap-2 md:grid-cols-2">
                {items.filter((i) => i.category === c).map((i) => (
                  <li key={i.id} className="rounded-xl bg-[#FAF6F0] text-sm">
                    <button
                      type="button"
                      onClick={() => setSheet(toSheet(i))}
                      className="flex w-full items-start justify-between gap-2 rounded-xl px-3 pt-2 text-left hover:bg-[#f4ecdc] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]"
                      aria-label={`Open skill sheet: ${i.name}`}
                    >
                      <span className="font-semibold">{t(i.name)}</span>
                      <span className="flex shrink-0 items-center gap-1">
                        <span className={`rounded-full border px-2 py-0.5 text-[11px] font-bold uppercase ${STATUS_STYLE[i.status] || 'bg-stone-100 text-stone-800 border-stone-300'}`}>{t(i.status)}</span>
                        <ChevronRight size={16} aria-hidden />
                      </span>
                    </button>
                    <p className="px-3 pb-2 text-xs text-[#57534e]">
                      {t(i.about || '')}{i.tool ? ` · tool: ${t(i.tool)}` : ''}{i.enabled === null ? '' : ` · ${i.enabled ? 'enabled' : 'disabled'}`}
                    </p>
                    {canWrite && (
                      <div className="flex flex-wrap gap-3 px-3 pb-2">
                        <button className="rounded text-xs font-bold underline focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]" onClick={() => toggle(i)}>{i.enabled ? 'Disable' : 'Enable'}</button>
                        {isAdmin && i.status !== 'In v1.0' && <button className="rounded text-xs font-bold underline focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]" onClick={() => promote(i, 'In v1.0')}>Promote to v1.0</button>}
                        {isAdmin && i.status === 'In v1.0' && <button className="rounded text-xs font-bold underline focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]" onClick={() => promote(i, 'Record only')}>Demote</button>}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      {sheet && <SkillSheet skill={sheet} onClose={closeSheet} notify={notify} />}
      <Toasts toasts={toasts} />
    </div>
  );
}
