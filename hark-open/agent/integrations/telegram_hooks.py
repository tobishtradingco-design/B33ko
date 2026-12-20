"""One-call helpers the Telegram gateway can use (core hook; see GAP_STATUS G28/G32).

    from .integrations.telegram_hooks import web_app_data_reply, media_note
    r = web_app_data_reply(msg, agent.memory)     # None when msg has no web_app_data
    note = media_note(kind, saved_path)           # after _download() saved the file
"""
from pathlib import Path

from .media import MediaRouter
from .telegram_webapp import WebAppDataHandler


def web_app_data_reply(msg, memory, handler=None):
    """Route a web_app_data message to the job queue. Returns reply text or None."""
    if not (msg or {}).get("web_app_data"):
        return None
    if handler is None:
        from ..jobs import JobStore
        handler = WebAppDataHandler(JobStore(memory).add)
    res = handler.handle_update(msg)
    if res and res.get("ok"):
        return f"Queued skill '{res['skill']}' as job #{res['queued']}. I'll report back."
    return f"Not queued: {(res or {}).get('error', 'unknown error')}"


def media_note(kind, path, router=None):
    """Understand a saved voice/photo/document and return text for the chat."""
    p = Path(path)
    if not p.is_file():
        return "File not found for understanding."
    res = (router or MediaRouter()).understand(kind, p.read_bytes(), p.name)
    if res["ok"]:
        label = {"voice": "Transcript", "photo": "What I see", "document": "Extracted text"}[kind]
        body = res["text"]
        more = f" ({res['note']})" if res.get("note") else ""
        return f"{label}{more}:\n{body[:3500]}"
    return f"{kind.capitalize()} kept in workspace; not understood: {res['note']}"
