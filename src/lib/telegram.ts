// G28: Telegram Mini App bridge. Feature-detected: outside Telegram nothing is loaded
// and callers fall back to a t.me deep link.

export const TELEGRAM_BOT = 'b33ko_bot';
export const TELEGRAM_BOT_URL = `https://t.me/${TELEGRAM_BOT}`;

interface TelegramWebApp {
  initData?: string;
  platform?: string;
  version?: string;
  ready?: () => void;
  sendData?: (data: string) => void;
}
declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
    TelegramWebviewProxy?: unknown;
  }
}

/** `skill` mirrors `id` for the Python WebAppDataHandler; `initData` is filled in by
 *  sendSkillToTelegram so the bot can verify the HMAC and the sender allow-list. */
export interface SkillPayload { type: 'skill'; id: string; skill: string; version: string; initData?: string }

/** True when the page was opened inside a Telegram client (Mini App / web view). */
export function looksLikeTelegram(): boolean {
  if (typeof window === 'undefined') return false;
  if (window.TelegramWebviewProxy) return true;
  const h = window.location.hash || '';
  const q = window.location.search || '';
  return h.includes('tgWebAppData') || h.includes('tgWebAppVersion') || q.includes('tgWebAppStartParam');
}

/** The Telegram WebApp object when it is usable for sendData, otherwise null. */
export function telegramWebApp(): TelegramWebApp | null {
  const wa = typeof window !== 'undefined' ? window.Telegram?.WebApp : undefined;
  if (!wa || typeof wa.sendData !== 'function') return null;
  // telegram-web-app.js defines WebApp everywhere; it is only live inside a Telegram client.
  if (!wa.initData && !looksLikeTelegram()) return null;
  return wa;
}

let loading: Promise<TelegramWebApp | null> | null = null;

/** Loads telegram-web-app.js only when running inside Telegram. Resolves to the WebApp or null. */
export function ensureTelegram(): Promise<TelegramWebApp | null> {
  const ready = telegramWebApp();
  if (ready) return Promise.resolve(ready);
  if (!looksLikeTelegram()) return Promise.resolve(null);
  if (!loading) {
    loading = new Promise((resolve) => {
      const s = document.createElement('script');
      s.src = 'https://telegram.org/js/telegram-web-app.js';
      s.async = true;
      s.onload = () => { const wa = telegramWebApp(); wa?.ready?.(); resolve(wa); };
      s.onerror = () => resolve(null);
      document.head.appendChild(s);
    });
  }
  return loading;
}

export function skillPayload(id: string, version: string): SkillPayload {
  return { type: 'skill', id, skill: id, version };
}

/** Sends the payload to the bot through the Mini App. Returns false when not inside Telegram. */
export function sendSkillToTelegram(payload: SkillPayload): boolean {
  const wa = telegramWebApp();
  if (!wa?.sendData) return false;
  // initData lets the backend verify the Telegram HMAC and the owner allow-list.
  const withInit: SkillPayload = { ...payload, initData: wa.initData || '' };
  wa.sendData(JSON.stringify(withInit)); // Telegram closes the Mini App after sendData
  return true;
}

/** Deep link that opens the bot with the skill as the /start parameter (max 64 chars, [A-Za-z0-9_-]). */
export function skillDeepLink(id: string): string {
  const param = `skill_${id}`.replace(/[^A-Za-z0-9_-]/g, '_').slice(0, 64);
  return `${TELEGRAM_BOT_URL}?start=${param}`;
}
