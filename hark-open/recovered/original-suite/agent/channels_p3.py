"""Flag-gated P3 channel adapters (Slack & SMS) reusing allow-list and approval semantics."""
import os


def channel_enabled() -> bool:
    return os.getenv("HARK_ENABLE_CHANNELS", "0") == "1"


class ChannelAdapter:
    def __init__(self, channel_name: str, allowed_ids=None, approve=None, sender=None):
        self.channel_name = channel_name
        raw = allowed_ids if allowed_ids is not None else os.getenv(f" {channel_name.upper()}_ALLOWED_IDS", "")
        if isinstance(raw, (set, list, tuple)):
            self.allowed = {str(x).strip() for x in raw if str(x).strip()}
        else:
            self.allowed = {x.strip() for x in str(raw).split(",") if x.strip()}
        self.approve = approve or (lambda action, payload: False)
        self.sender = sender

    def is_allowed(self, actor_id: str) -> bool:
        return str(actor_id or "").strip() in self.allowed

    def send_outbound(self, actor_id: str, recipient: str, message: str):
        if not channel_enabled():
            return {"ok": False, "error": f"{self.channel_name} adapter disabled (set HARK_ENABLE_CHANNELS=1)"}
        if not self.is_allowed(actor_id):
            return {"ok": False, "error": "actor not in allow-list"}
        # Outbound external messaging is irreversible and requires explicit approval
        if not self.approve(f"{self.channel_name}_send", {"to": recipient, "message": message}):
            return {"ok": False, "error": "DENIED: outbound message requires explicit approval"}
        if self.sender:
            return self.sender(recipient, message)
        return {"ok": True, "channel": self.channel_name, "to": recipient, "delivered": False, "reason": "no_live_sender_configured"}
