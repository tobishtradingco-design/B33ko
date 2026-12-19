"""Flag-gated two-way Google Calendar & Gmail OAuth integration adapter (default off)."""
import os


def google_oauth_enabled() -> bool:
    return os.getenv("HARK_ENABLE_GOOGLE_OAUTH", "0") == "1"


class GoogleWorkspaceOAuthAdapter:
    def __init__(self, client_id=None, access_token=None, transport=None):
        self.client_id = client_id or os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
        self.access_token = access_token or os.getenv("GOOGLE_OAUTH_ACCESS_TOKEN", "")
        self.transport = transport

    def status(self):
        return {
            "enabled": google_oauth_enabled(),
            "has_client_id": bool(self.client_id),
            "has_access_token": bool(self.access_token),
            "live_verified": False,
        }

    def sync_calendar(self, direction="pull", events=None):
        if not google_oauth_enabled():
            return {"ok": False, "error": "Google OAuth disabled (set HARK_ENABLE_GOOGLE_OAUTH=1)"}
        if not self.access_token:
            return {"ok": False, "error": "missing GOOGLE_OAUTH_ACCESS_TOKEN"}
        if self.transport:
            return self.transport("calendar", direction, {"events": events or []})
        return {"ok": False, "error": "live Google Calendar transport not executed in offline sandbox"}

    def sync_gmail(self, action="list_drafts", payload=None):
        if not google_oauth_enabled():
            return {"ok": False, "error": "Google OAuth disabled (set HARK_ENABLE_GOOGLE_OAUTH=1)"}
        if not self.access_token:
            return {"ok": False, "error": "missing GOOGLE_OAUTH_ACCESS_TOKEN"}
        if self.transport:
            return self.transport("gmail", action, payload or {})
        return {"ok": False, "error": "live Gmail transport not executed in offline sandbox"}
