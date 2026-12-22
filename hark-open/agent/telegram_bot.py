"""Telegram gateway: allow-list, inline Approve/Deny, /project threads, media, topics.
Stdlib long-polling. Refuses to start without token + allow-list."""
import json
import os
import threading
import urllib.parse
import urllib.request
from .core import Agent

DEEPLINKS = {
    "godmode": "Hi! I'm b33ko, busy as a bee. Tell me a task.",
    "github": "Send me a repo URL and what to check (audit, summarize, index).",
    "cron": "Tell me what to check and how often, e.g. 'every hour check my inbox'.",
    "skydive": "Send a topic or URL for a deep-dive.",
    "files": "Tell me the file you want (doc, sheet, deck, svg) and what goes in it.",
    "home": "Hi! What should I do?",
}

SUPPORTED_MEDIA = ("document", "photo", "voice")


class TelegramGateway:
    def __init__(self, token=None, allowed=None):
        self.token = token or os.environ["TELEGRAM_BOT_TOKEN"]
        from .env_compat import get_allowed_ids_raw, parse_allowed_ids
        raw = allowed if allowed is not None else get_allowed_ids_raw()
        self.allowed = parse_allowed_ids(str(raw))
        if not self.allowed:
            raise SystemExit("Set TELEGRAM_ALLOWED_IDS; refusing to run an open agent bot.")
        self.agents, self.pending, self.projects = {}, {}, {}
        self.lock = threading.Lock()
        self._bridge = None  # ProjectBridge, created from the first agent's memory

    def api(self, method, **params):
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        data = urllib.parse.urlencode(params).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data), timeout=60) as r:
            return json.loads(r.read())

    def send(self, chat_id, text, thread_id=None, markup=None):
        from .chunking import split_ascii, multipart_label, needs_file, ASCII_CHUNK
        chunks = split_ascii(text, ASCII_CHUNK)
        if needs_file(chunks):  # more than three chunks -> send as file
            self.send_file(chat_id, ("b33ko-reply.txt", text.encode()), thread_id=thread_id,
                           caption=f"Reply too long ({len(text)} chars); sent as file, nothing truncated.")
            return
        n = len(chunks)
        for i, c in enumerate(chunks):
            body = (multipart_label(i, n) + c) if n > 1 else c
            kw = {"chat_id": chat_id, "text": body[:4096]}
            if thread_id:
                kw["message_thread_id"] = thread_id
            if markup is not None and i == 0:
                kw["reply_markup"] = json.dumps(markup)
            self.api("sendMessage", **kw)

    def send_file(self, chat_id, file_tuple, thread_id=None, caption=""):
        import uuid
        boundary = uuid.uuid4().hex
        name, data = file_tuple
        parts = []
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n")
        if caption:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption[:1000]}\r\n")
        if thread_id:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"message_thread_id\"\r\n\r\n{thread_id}\r\n")
        head = "".join(parts).encode() + (f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"{name}\"\r\nContent-Type: text/plain\r\n\r\n").encode()
        body = head + data[:5 * 1024 * 1024] + f"\r\n--{boundary}--\r\n".encode()
        url = f"https://api.telegram.org/bot{self.token}/sendDocument"
        req = urllib.request.Request(url, body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())

    def _agent(self, chat_id):
        with self.lock:
            if chat_id not in self.agents:
                def approve(name, args, cid=chat_id):
                    ev = threading.Event()
                    box = {}
                    with self.lock:
                        self.pending[cid] = (ev, box)
                    self.send(cid, f"Approve {name}?\n{json.dumps(args, indent=2)[:1500]}",
                              markup={"inline_keyboard": [
                                  [{"text": "Approve", "callback_data": "yes"},
                                   {"text": "Deny", "callback_data": "no"}]]})
                    ev.wait(120)
                    with self.lock:
                        self.pending.pop(cid, None)
                    return box.get("ok", False)

                self.agents[chat_id] = Agent(approve=approve)
            return self.agents[chat_id]

    def _download_to(self, file_id, dest_name, agent):
        """Returns (note, saved_path or None)."""
        info = self.api("getFile", file_id=file_id)
        path = (info.get("result") or {}).get("file_path", "")
        if not path or ".." in path:
            return "ERROR: bad file path.", None
        url = f"https://api.telegram.org/file/bot{self.token}/{path}"
        dest = agent.ctx.confine(dest_name)
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read(10 * 1024 * 1024 + 1)
        if len(data) > 10 * 1024 * 1024:
            return "ERROR: file over 10 MB; rejected.", None
        dest.write_bytes(data)
        return f"Saved to workspace: {dest.name} ({len(data)} bytes).", dest

    def _download(self, file_id, dest_name, agent):
        return self._download_to(file_id, dest_name, agent)[0]

    def bridge(self, agent):
        from .project_bridge import ProjectBridge
        with self.lock:
            if self._bridge is None:
                self._bridge = ProjectBridge(agent.memory)
            return self._bridge

    def _active_project(self, chat_id, agent):
        with self.lock:
            proj = self.projects.get(chat_id)
        if proj is None:  # restart: restore the chat's active project from ProjectStore
            proj = self.bridge(agent).store.get_active(f"tg:{chat_id}")
            if proj:
                with self.lock:
                    self.projects[chat_id] = proj
        return proj

    def handle_callback(self, query):
        chat_id = query["message"]["chat"]["id"]
        data = query.get("data", "")
        with self.lock:
            pend = self.pending.get(chat_id)
        if pend and data in ("yes", "no"):
            ev, box = pend
            box["ok"] = data == "yes"
            ev.set()
            self.api("answerCallbackQuery", callback_query_id=query["id"],
                     text="Approved." if data == "yes" else "Denied.")
            return True
        return False

    def handle_message(self, msg):
        chat_id = msg["chat"]["id"]
        sender = msg.get("from", {}).get("id")
        if chat_id not in self.allowed and sender not in self.allowed:
            return
        thread_id = msg.get("message_thread_id")  # forum topics
        agent = self._agent(chat_id)
        # G28: Mini App "Send to Telegram" (WebApp.sendData). The handler re-checks the
        # initData HMAC, freshness and TELEGRAM_ALLOWED_IDS before queueing a job.
        if msg.get("web_app_data"):
            from .integrations.telegram_hooks import web_app_data_reply
            try:
                wa_reply = web_app_data_reply(msg, agent.memory)
            except Exception as e:  # never crash the polling loop
                wa_reply = f"Not queued: {type(e).__name__}: {e}"
            if wa_reply is not None:
                self.send(chat_id, wa_reply, thread_id=thread_id)
                return
        text = (msg.get("text") or "").strip()
        if text.startswith("/project"):
            name = text.partition(" ")[2].strip() or "default"
            br = self.bridge(agent)
            pname = br.open(name, scope=f"tg:{chat_id}")
            with self.lock:
                self.projects[chat_id] = pname
            hist = br.history(pname, 20)
            agent.history = list(hist)
            self.send(chat_id, f"Project '{pname}' ready. {len(hist)} recent messages restored.",
                      thread_id=thread_id)
            return
        if not text:
            for kind in SUPPORTED_MEDIA:
                if kind in msg:
                    if kind == "photo":
                        fid = msg["photo"][-1]["file_id"]
                        ext = "jpg"
                    else:
                        fid = msg[kind]["file_id"]
                        ext = {"document": "bin", "voice": "ogg"}[kind]
                        if kind == "document":  # keep a safe real extension for extraction
                            suf = str(msg[kind].get("file_name", "")).rpartition(".")[2].lower()
                            if suf.isalnum() and 0 < len(suf) <= 5:
                                ext = suf
                    note, saved = self._download_to(fid, f"tg-{msg['message_id']}.{ext}", agent)
                    if saved is not None:
                        from .integrations.telegram_hooks import media_note
                        try:
                            note = note + "\n" + media_note(kind, saved)
                        except Exception as e:  # report honestly, keep the file
                            note = note + f"\n{kind.capitalize()} kept in workspace; " \
                                          f"understanding failed: {type(e).__name__}"
                    self.send(chat_id, note, thread_id=thread_id)
                    return
            self.send(chat_id, "Unsupported message type. I handle text, documents, photos, voice.",
                      thread_id=thread_id)
            return
        if text.startswith("/start"):
            payload = text.partition(" ")[2].strip() or "godmode"
            self.send(chat_id, DEEPLINKS.get(payload, DEEPLINKS["godmode"]), thread_id=thread_id)
            return
        if text.startswith("/help"):
            self.send(chat_id, ("Commands: /project <name>, /help, /status, /updates, /yes, /no.\n"
                                 "Deep links: godmode, github, cron, skydive, files, home.\n"
                                 "Approvals arrive as inline Approve/Deny (120 s, timeout = deny)."),
                      thread_id=thread_id)
            return
        if text.startswith("/status"):
            from .jobs import JobStore
            jobs = JobStore(agent.memory).pending()
            facts = len(agent.memory.all_facts(1000))
            self.send(chat_id, f"b33ko online. facts={facts} open_jobs={len(jobs)}",
                      thread_id=thread_id)
            return
        if text.startswith("/updates"):
            log = agent.memory.approvals_log(5)
            lines = [f"- {r['tool']}: {r['decision']}" for r in log] or ["(no recent approval activity)"]
            self.send(chat_id, "Recent approvals:\n" + "\n".join(lines), thread_id=thread_id)
            return
        proj = self._active_project(chat_id, agent)
        if proj:
            if not agent.history:
                agent.history = self.bridge(agent).history(proj, 20)
            self.bridge(agent).add(proj, "user", text)
        reply = agent.run(text)
        if proj:
            self.bridge(agent).add(proj, "assistant", reply)
        self.send(chat_id, reply, thread_id=thread_id)

    def run_forever(self):
        offset = 0
        print("Telegram gateway polling (allow-listed).")
        while True:
            updates = self.api("getUpdates", offset=offset, timeout=50).get("result", [])
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    if "callback_query" in u:
                        self.handle_callback(u["callback_query"])
                    elif "message" in u:
                        self.handle_message(u["message"])
                except Exception as e:
                    print(f"update error: {type(e).__name__}: {e}")
