import { useEffect, useRef, useState } from 'react';
import { Check, Copy, ExternalLink, Send, X } from 'lucide-react';
import { usePlainText } from '../lib/plainText';
import { ensureTelegram, sendSkillToTelegram, skillDeepLink, skillPayload, telegramWebApp } from '../lib/telegram';

export interface SheetSkill {
  id: string;
  version: string;
  name: string;
  category: string;
  status: string;
  about: string | null;
  tool: string | null;
  enabled: boolean | null;
  /** true when id/version come from skills/catalog.json, false when derived from the live row only */
  versioned: boolean;
}

/** G28: skill sheet with preview, Copy, and Send to Telegram (Mini App sendData, or a t.me deep link outside Telegram). */
export default function SkillSheet({ skill, onClose, notify }: { skill: SheetSkill; onClose: () => void; notify: (k: 'ok' | 'err', t: string) => void }) {
  const { t } = usePlainText();
  const [inTelegram, setInTelegram] = useState<boolean>(() => !!telegramWebApp());
  const [copied, setCopied] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);
  const payload = skillPayload(skill.id, skill.version);
  const json = JSON.stringify(payload);

  useEffect(() => {
    let live = true;
    ensureTelegram().then((wa) => { if (live) setInTelegram(!!wa); });
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => { live = false; window.removeEventListener('keydown', onKey); };
  }, [onClose]);

  const text = [
    t(skill.name),
    `${t(skill.category)} | ${t(skill.status)}${skill.enabled === null ? '' : skill.enabled ? ' | enabled' : ' | disabled'}`,
    skill.about ? t(skill.about) : '',
    skill.tool ? `Tool: ${t(skill.tool)}` : '',
    `Skill: ${skill.id}@${skill.version}`,
    `Payload: ${json}`,
  ].filter(Boolean).join('\n');

  const copy = async () => {
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
      else {
        const ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
        document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove();
      }
      setCopied(true); setTimeout(() => setCopied(false), 1800);
      notify('ok', 'Skill copied.');
    } catch { notify('err', 'Copy failed. Select the preview text instead.'); }
  };

  const send = () => {
    if (sendSkillToTelegram(payload)) notify('ok', 'Sent to the bot.');
    else notify('err', 'Not inside Telegram. Use the deep link instead.');
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-labelledby="skill-sheet-title">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} aria-hidden />
      <div className="relative max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-t-3xl bg-white p-5 shadow-xl sm:rounded-3xl sm:p-6">
        <div aria-hidden className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-[#e0d7c6] sm:hidden" />
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-extrabold uppercase tracking-wide text-[#57534e]">{t(skill.category)}</p>
            <h2 id="skill-sheet-title" className="text-xl font-black leading-tight">{t(skill.name)}</h2>
          </div>
          <button ref={closeRef} onClick={onClose} className="rounded-full bg-[#f0e6d4] p-2 hover:bg-[#e6d9c2] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414]" aria-label="Close skill sheet"><X size={18} aria-hidden /></button>
        </div>

        <section aria-label="Preview" className="mt-4 rounded-2xl bg-[#FAF6F0] p-4">
          <h3 className="text-sm font-extrabold">Preview</h3>
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            <dt className="font-semibold text-[#57534e]">Status</dt><dd>{t(skill.status)}{skill.enabled === null ? '' : skill.enabled ? ' · enabled' : ' · disabled'}</dd>
            {skill.about && <><dt className="font-semibold text-[#57534e]">About</dt><dd>{t(skill.about)}</dd></>}
            {skill.tool && <><dt className="font-semibold text-[#57534e]">Tool</dt><dd className="font-mono text-xs leading-5">{t(skill.tool)}</dd></>}
            <dt className="font-semibold text-[#57534e]">Skill</dt><dd className="font-mono text-xs leading-5">{skill.id}@{skill.version}</dd>
          </dl>
          {!skill.versioned && <p className="mt-2 text-xs text-[#57534e]">Not in skills/catalog.json: id and version are taken from the live catalog row.</p>}
          <pre className="mt-3 overflow-x-auto rounded-xl bg-[#141414] p-3 text-xs text-[#FFC800]" aria-label="Telegram payload">{JSON.stringify(payload, null, 2)}</pre>
        </section>

        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" onClick={copy} className="inline-flex items-center gap-2 rounded-full bg-[#f0e6d4] px-4 py-2 text-sm font-bold text-[#141414] hover:bg-[#e6d9c2] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#141414] focus-visible:ring-offset-2">
            {copied ? <Check size={16} aria-hidden /> : <Copy size={16} aria-hidden />} {copied ? 'Copied' : 'Copy'}
          </button>
          {inTelegram ? (
            <button type="button" onClick={send} className="inline-flex items-center gap-2 rounded-full bg-[#141414] px-4 py-2 text-sm font-bold text-[#FFC800] hover:bg-black focus:outline-none focus-visible:ring-2 focus-visible:ring-[#FFC800] focus-visible:ring-offset-2">
              <Send size={16} aria-hidden /> Send to Telegram
            </button>
          ) : (
            <a href={skillDeepLink(skill.id)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 rounded-full bg-[#141414] px-4 py-2 text-sm font-bold text-[#FFC800] hover:bg-black focus:outline-none focus-visible:ring-2 focus-visible:ring-[#FFC800] focus-visible:ring-offset-2">
              <Send size={16} aria-hidden /> Open in Telegram <ExternalLink size={14} aria-hidden /><span className="sr-only">(opens t.me/b33ko_bot in a new tab)</span>
            </a>
          )}
        </div>
        <p className="mt-2 text-xs text-[#57534e]">
          {inTelegram ? 'Sends the payload above to the bot and closes this Mini App.' : 'Outside Telegram: the link opens t.me/b33ko_bot with this skill as the start parameter.'}
        </p>
        <span className="sr-only" aria-live="polite">{copied ? 'Copied to clipboard' : ''}</span>
      </div>
    </div>
  );
}
