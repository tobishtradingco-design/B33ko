"""P3 Google Calendar/Gmail helpers. Flag-gated (HARK_ENABLE_GOOGLE_OAUTH=1), then
delegated to agent/integrations/google.py (OAuth code + PKCE, encrypted token vault).

No mock path: an unconfigured or unconnected account answers NOT CONFIGURED with the
missing env names. gmail_draft writes a draft into the user's own mailbox (no outside
effect). calendar_add only PREPARES the event (approval preview, default deny); creating
it is the approval-gated gcal_create tool, executed by core after a human yes."""
import os


def enabled():
    return os.getenv("HARK_ENABLE_GOOGLE_OAUTH") == "1"


def _guard():
    if not enabled():
        return "DISABLED: set HARK_ENABLE_GOOGLE_OAUTH=1."
    return None


def _oauth(transport=None, vault=None):
    from .integrations.google import GoogleOAuth
    o = GoogleOAuth(transport=transport, vault=vault)
    o._need()  # raises NotConfigured naming every missing GOOGLE_OAUTH_* variable
    return o


def _fail(e):
    from .integrations.status import NotConfigured
    from .integrations.approval import ApprovalError
    if isinstance(e, NotConfigured):
        return f"NOT CONFIGURED: {e}"
    if isinstance(e, ApprovalError):
        return f"DENIED: {e}"
    return f"ERROR: {e}"


def gmail_draft(to, subject, body, transport=None, vault=None):
    g = _guard()
    if g:
        return g
    from .integrations.google import GmailClient
    try:
        d = GmailClient(_oauth(transport, vault), transport=transport).draft(to, subject, body)
    except Exception as e:
        return _fail(e)
    return f"Gmail draft {d['draft_id']} created for {to} (not sent)."


def calendar_add(title, when, end=None, transport=None, vault=None, gate=None):
    """Prepare an event; returns the approval preview. Nothing is created here."""
    g = _guard()
    if g:
        return g
    from .integrations.google import CalendarClient
    try:
        oauth = _oauth(transport, vault)
        oauth.access_token()  # NotConfigured until the account is connected
        prev = CalendarClient(oauth, transport=transport, gate=gate).prepare_create(
            title, when, end or when)
    except Exception as e:
        return _fail(e)
    return (f"APPROVAL REQUIRED (preview {prev['preview_id']}): {prev['summary']}. "
            "Not created; use gcal_create so the user can approve it.")
