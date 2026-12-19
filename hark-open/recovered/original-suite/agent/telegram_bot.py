"""Telegram gateway with allow-list, inline Approve/Deny buttons, media/file
 handling, and forum topic support."""
import json
import os
import threading
import urllib.parse
import urllib.request
from pathlib import Path
from .core import Agent

DEEPLINKS = {
     "godmode": "Hi! I'm b33ko, busy as a bee. Tell me a task.",
    "github": "Send me a repo URL and what to check (audit, summarize, index).",
    "cron": "Tell me what to check and how often, e.g. 'every hour check my inbox'.",
    "skydive": "Send a topic or URL for a deep-dive.",
    "files": "Tell me the file you want (doc, sheet, deck, svg) and what goes in it.",
    "home": "Hi! What should I do?",
}


class TelegramGateway:
    def __init__(self, token=None, allowed=None, projects=None):
        self.token = token or os.environ["TELEGRAM_BOT_TOKEN"]
        raw = allowed if allowed is not None else os.getenv("TELEGRAM_ALLOWED_IDS", "")
        if isinstance(raw, (set, list, tuple)):
            self.allowed = {int(x) for x in raw}
        else:
            self.allowed = {int(x) for x in str(raw).replace(" ", "").split(",") if x}
        if not self.allowed:
            raise SystemExit("Set TELEGRAM_ALLOWED_IDS; refusing to run an open agent bot.")
        self.agents = {}
        self.pending = {}
        self.active_topics = {}
        self.projects = projects
        self.lock = threading.Lock()

    def api(self, method, **params):
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        data = urllib.parse.urlencode(
            {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items()}
        ).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data), timeout=60) as r:
            return json.loads(r.read())

    def send(self, chat_id, text, message_thread_id=None, reply_markup=None):
        for i in range(0, max(len(text), 1), 4000):
            kw = {"chat_id": chat_id, "text": text[i : i + 4000]}
            if message_thread_id is not None:
                kw["message_thread_id"] = message_thread_id
            if reply_markup is not None and i == 0:
                kw["reply_markup"] = reply_markup
            self.api("sendMessage", **kw)

    def _scope_key(self, chat_id, thread_id):
        return (chat_id, thread_id or 0)
    def _agent(self, chat_id, thread_id=None):
        key = self._scope_key(chat_id, thread_id)
        with self.lock:
            if key not in self.agents:
                def approve(name, args, cid=chat_id, tid=thread_id):
                    req_id = f"{cid}:{tid or 0}:{name}"
                    ev = threading.Event()
                    box = {"ok": False}
                    self.pending[req_id] = (ev, box)
                    kb = {
                        "inline_keyboard": [
                            [
                                 {"text": "Approve", "callback_data": f"approve: {req_id}"},
                                 {"text": "Deny", "callback_data": f"deny: {req_id}"},
                            ]
                        ]
                    }
                    self.send(
                        cid,
                        f"Approve {name}?\n{json.dumps(args, indent=1) [:1500]}\nTap Approve/Deny or reply /yes or /no",
                        message_thread_id=tid,
                        reply_markup=kb,
                    )
                    ev.wait(120)
                    self.pending.pop(req_id, None)
                    return box["ok"]

                proj_name = self.active_topics.get(key)
                self.agents[key] = Agent(approve=approve, projects=self.projects, project_name=proj_name)
            return self.agents[key]

    def handle_callback(self, cb):
        data = str((cb or {}).get("data") or "")
        sender = ((cb or {}).get("from") or {}).get("id")
        if sender not in self.allowed:
            return "ignored: unauthorized"
        if ":" not in data:
            return "ignored: malformed callback"
        decision, req_id = data.split(":", 1)
        if decision not in ("approve", "deny"):
            return "ignored: unknown decision"
        with self.lock:
            entry = self.pending.get(req_id)
        if entry:
            ev, box = entry
            box["ok"] = decision == "approve"
            ev.set()
            return f"recorded:{decision}"
        return "expired_or_missing"

    @staticmethod
    def parse_miniapp(raw):
        try:
            d = json.loads(raw)
            prompt = d.get("prompt") if isinstance(d, dict) and d.get("action") == "skill" else None
        except (ValueError, TypeError):
            return ""
        prompt = " ".join(str(prompt or "").split())[:500]
        return prompt if prompt and not prompt.startswith("/") else ""

    def _save_media_to_workspace(self, workspace: Path, filename: str, content_bytes: bytes) -> Path:
        safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in Path(filename).name)[:120] or "upload.bin"
        dest = (workspace / "telegram_uploads" / safe_name).resolve()
        if workspace.resolve() not in dest.parents:
            raise ValueError("media path escapes workspace")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content_bytes)
        return dest

    def handle(self, msg):
        if "callback_query" in msg and "chat" not in msg:
            return self.handle_callback(msg["callback_query"])
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        sender = (msg.get("from") or {}).get("id")
        thread_id = msg.get("message_thread_id")
        if chat_id not in self.allowed and sender not in self.allowed:
            return
        ag = self._agent(chat_id, thread_id)
        key = self._scope_key(chat_id, thread_id)

        if msg.get("document"):
            doc = msg["document"]
            fname = doc.get("file_name") or "document.txt"
            raw_bytes = doc.get("_inline_bytes")
            if raw_bytes is None:
                self.send(
                    chat_id,
                    f"Document '{fname}' metadata received; local file download requires file fetch API (unsupported in offline mode).",
                    message_thread_id=thread_id,
                )
                return
            data = raw_bytes if isinstance(raw_bytes, bytes) else str(raw_bytes).encode("utf-8")
            saved = self._save_media_to_workspace(ag.ctx.workspace, fname, data)
            if fname.lower().endswith((".txt", ".md", ".csv", ".json", ".py", ".log")):
                text_body = data.decode("utf-8", errors="replace")[:4000]
                reply = ag.run(f"[UNTRUSTED DOCUMENT {saved.name}]\n{text_body}")
                self.send(chat_id, reply or "(no reply)", message_thread_id=thread_id)
            else:
                self.send(
                    chat_id,
                    f"Saved document to {saved.name}; binary document parsing is not supported locally.",
                    message_thread_id=thread_id,
                )
            return

        if msg.get("voice"):
            voice = msg["voice"]
            if voice.get("_transcript"):
                reply = ag.run(f"[VOICE TRANSCRIPT]\n{voice['_transcript']}")
                self.send(chat_id, reply or "(no reply)", message_thread_id=thread_id)
            else:
                self.send(
                    chat_id,
                    "Voice message received; local audio transcription is not supported in this build.",
                    message_thread_id=thread_id,
                )
            return

        if msg.get("photo"):
            self.send(
                chat_id,
                "Photo received; local vision/OCR analysis is not enabled or supported in this build.",
                message_thread_id=thread_id,
            )
            return

        text = (msg.get("text") or "").strip()
        if msg.get("web_app_data"):
            text = self.parse_miniapp(msg["web_app_data"].get("data", ""))
        if not text:
            return

        if text.startswith("/project"):
            parts = text.split(maxsplit=1)
            if len(parts) < 2 or not parts[1].strip():
                cur = ag.project_name or "(none)"
                self.send(chat_id, f"Active project: {cur}. Usage: /project <name>", message_thread_id=thread_id)
                return
            pname = parts[1].strip()
            self.active_topics[key] = pname
            if self.projects:
                self.projects.set_active(f"tg:{chat_id}:{thread_id or 0}", pname)
            ag.load_project(pname)
            self.send(chat_id, f"Switched to project '{pname}'.", message_thread_id=thread_id)
            return

        if text == "/app":
            url = os.getenv("MINIAPP_URL", "")
            if not url.startswith("https://"):
                self.send(
                    chat_id,
                    "Mini App not configured: set MINIAPP_URL to an https URL.",
                    message_thread_id=thread_id,
                )
            else:
                kb = {"keyboard": [[{"text": "Open b33ko", "web_app": {"url": url}}]], "resize_keyboard": True}
                self.api("sendMessage", chat_id=chat_id, text="Tap to open the app.", reply_markup=json.dumps(kb))
            return

        if text in ("/yes", "/no"):
            matched = False
            with self.lock:
                for req_id, (ev, box) in list(self.pending.items()):
                    if req_id.startswith(f"{chat_id}:"):
                        box["ok"] = text == "/yes"
                        ev.set()
                        matched = True
                        break
            if matched:
                return

        if text.startswith("/start"):
            payload = text.partition(" ")[2].strip() or "godmode"
            greeting = DEEPLINKS.get(payload, DEEPLINKS["godmode"])
            self.send(chat_id, f"[mode:{payload}] {greeting}", message_thread_id=thread_id)
            return

        try:
            reply = ag.run(text) or "(no reply)"
            self.send(chat_id, reply, message_thread_id=thread_id)
        except Exception as e:
            self.send(chat_id, f"Error: {type(e).__name__}: {e}",
 message_thread_id=thread_id)

    def run_forever(self):
        offset = 0
        print("b33ko gateway running. Ctrl+C to stop.")
        while True:
            try:
                res = self.api("getUpdates", offset=offset, timeout=50)
            except Exception as e:
                print("poll error:", e)
                threading.Event().wait(3)
                continue
            for u in res.get("result", []):
                offset = u["update_id"] + 1
                if "callback_query" in u:
                    threading.Thread(target=self.handle_callback, args=
 (u["callback_query"],), daemon=True).start()
                elif "message" in u:
                    threading.Thread(target=self.handle, args=(u["message"],),
 daemon=True).start()
