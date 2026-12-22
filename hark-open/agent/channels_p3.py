"""P3 Slack/SMS adapters. Flag-gated (HARK_ENABLE_CHANNELS=1). Reuses allow-list logic.

send_sms delegates to agent/integrations/twilio_sms.py (Twilio REST, E.164 check,
optional HARK_SMS_ALLOWED_TO). It is approval-gated, default deny: called with text and
recipient it only prepares a preview; it sends only with that preview_id and an approval
token minted by core after a human yes (agent/integrations/approval.py)."""
import os


def enabled():
    return os.getenv("HARK_ENABLE_CHANNELS") == "1"


def send_slack(text, channel=None):
    if not enabled():
        return "DISABLED: set HARK_ENABLE_CHANNELS=1."
    hook = os.getenv("SLACK_WEBHOOK_URL", "")
    if not hook:
        return "ERROR: SLACK_WEBHOOK_URL not configured."
    import json
    import urllib.request
    req = urllib.request.Request(hook, json.dumps({"text": text[:4000]}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return f"Slack send HTTP {r.status}."


def send_sms(text, to=None, preview_id=None, approval_token=None, transport=None, gate=None):
    if not enabled():
        return "DISABLED: set HARK_ENABLE_CHANNELS=1."
    from .integrations.approval import ApprovalError
    from .integrations.status import NotConfigured, status_of
    from .integrations.twilio_sms import SmsError, TwilioSms
    st = status_of("twilio_sms")
    if st["missing"]:
        return "NOT CONFIGURED: Twilio not configured: set " + ", ".join(st["missing"])
    sms = TwilioSms(transport=transport, gate=gate)
    try:
        if preview_id or approval_token:
            r = sms.send(preview_id or "", approval_token or "")
            return f"SMS sent to {r['to']} (sid {r['sid']}, status {r['status']})."
        if not to:
            return "ERROR: recipient (to) is required, E.164 like +254700000000."
        prev = sms.prepare(to, text)
    except (ApprovalError, NotConfigured, SmsError) as e:
        msg = str(e)
        return msg if msg.startswith("DENIED") else ("DENIED: " + msg if isinstance(
            e, ApprovalError) else "ERROR: " + msg)
    return (f"APPROVAL REQUIRED (preview {prev['preview_id']}): {prev['summary']}. "
            "Not sent; it needs a human-approved token (sms_send tool).")
