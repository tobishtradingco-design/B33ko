"""Agent tools for the integrations. Registered by agent/tools/registry.py.

Approval model: every tool with an external effect is needs_approval=True, so
Agent._invoke asks the human first (default deny; nested/unattended runs are refused
with DENIED_NO_APPROVER). Only after that yes does the handler mint a single-use token
bound to the exact arguments and call the client, which verifies it. Tool arguments
carry the payee/amount/recipient so the approval prompt shows them."""
import json
import os
import time

from .approval import GATE, ApprovalError
from .status import NotConfigured, status_all

CORE_APPROVER = "agent-core-approval"


def _err(e):
    if isinstance(e, NotConfigured):
        return f"NOT CONFIGURED: {e}"
    if isinstance(e, ApprovalError):
        return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
    return f"ERROR: {e}"


def tools(ctx):
    from ..tools.registry import tool
    from . import google, imagegen, media, slack, stripe_pay, twilio_sms

    gate = getattr(ctx, "approval_gate", None) or GATE
    http = getattr(ctx, "integration_transport", None)
    state = {}

    def oauth():
        if "oauth" not in state:
            state["oauth"] = google.GoogleOAuth(transport=http,
                                                vault=getattr(ctx, "token_vault", None))
        return state["oauth"]

    def run_gated(prepare, execute):
        """Called only after Agent._invoke got the human's yes for these exact args."""
        prev = prepare()
        token = gate.approve(prev["preview_id"], CORE_APPROVER)
        return execute(prev["preview_id"], token)

    def safe(fn):
        def wrapped(**kw):
            try:
                out = fn(**kw)
                return out if isinstance(out, str) else json.dumps(out, default=str)
            except Exception as e:  # report, never crash the agent loop
                return _err(e)
        wrapped.__name__ = fn.__name__
        return wrapped

    # ---------- status ----------
    def integrations_status():
        return status_all()

    # ---------- Stripe ----------
    def stripe_payment_prepare(amount, currency, payee, description="", kind="payment_intent"):
        c = stripe_pay.StripeClient(transport=http, gate=gate)
        if kind == "checkout_session":
            p = c.prepare_checkout_session(amount, currency, payee, description)
        elif kind == "payment_intent":
            p = c.prepare_payment_intent(amount, currency, payee, description)
        else:
            return "ERROR: kind must be payment_intent or checkout_session"
        p["next"] = ("Call stripe_payment_execute with this preview_id and the same amount, "
                     "currency and payee; the user must approve.")
        return p

    def stripe_payment_execute(preview_id, amount, currency, payee):
        prev = gate.get(preview_id)
        if not prev or not prev["action"].startswith("stripe."):
            return "DENIED: unknown or expired preview"
        minor, cur = stripe_pay.to_minor_units(amount, currency)
        pp = prev["params"]
        if (minor, cur, str(payee).strip()) != (pp["amount"], pp["currency"], pp["payee"]):
            return "DENIED: amount/currency/payee differ from the approved preview"
        c = stripe_pay.StripeClient(transport=http, gate=gate)
        token = gate.approve(preview_id, CORE_APPROVER)
        if prev["action"] == "stripe.checkout_session":
            return c.create_checkout_session(preview_id, token)
        return c.create_payment_intent(preview_id, token)

    # ---------- Google ----------
    def google_oauth_start():
        return oauth().start()

    def google_oauth_finish(code, state_value):
        return oauth().exchange(code, state_value)

    def gmail_list(query="", max_results=10):
        return google.GmailClient(oauth(), transport=http, gate=gate).list(query, max_results)

    def gmail_read(message_id):
        return google.GmailClient(oauth(), transport=http, gate=gate).read(message_id)

    def gmail_draft(to, subject, body):
        return google.GmailClient(oauth(), transport=http, gate=gate).draft(to, subject, body)

    def gmail_send(to, subject, body):
        g = google.GmailClient(oauth(), transport=http, gate=gate)
        return run_gated(lambda: g.prepare_send(to, subject, body), g.send)

    def gcal_list(days=7):
        now = time.time()
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        d = max(1, min(int(days), 60))
        return google.CalendarClient(oauth(), transport=http, gate=gate).list(
            time.strftime(fmt, time.gmtime(now)), time.strftime(fmt, time.gmtime(now + d * 86400)))

    def gcal_create(summary, start, end, attendees=""):
        c = google.CalendarClient(oauth(), transport=http, gate=gate)
        return run_gated(lambda: c.prepare_create(summary, start, end, attendees), c.create)

    # ---------- Slack / SMS ----------
    def slack_post(channel, text):
        c = slack.SlackClient(transport=http, gate=gate)
        if not c.token:
            raise NotConfigured("Slack not configured: set SLACK_BOT_TOKEN")
        return run_gated(lambda: c.prepare_post(channel, text), c.post)

    def sms_send(to, body):
        c = twilio_sms.TwilioSms(transport=http, gate=gate)
        return run_gated(lambda: c.prepare(to, body), c.send)

    # ---------- images ----------
    def image_generate(prompt, size="1024x1024"):
        name = f"image-{int(time.time() * 1000)}.png"
        out = ctx.confine(name)
        res = imagegen.generate_image(prompt, out, size=size,
                                      provider=imagegen.pick_provider(transport=http))
        res["path"] = name
        return res

    # ---------- media ----------
    def media_understand(path, kind=""):
        p = ctx.confine(path)
        if not p.is_file():
            return "ERROR: file not found in workspace"
        k = kind or ("voice" if p.suffix.lower() in (".ogg", ".oga", ".mp3", ".m4a", ".wav")
                     else "photo" if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
                     else "document")
        router = media.MediaRouter(
            transcriber=media.Transcriber(transport=http) if os.getenv("HARK_STT_API_KEY") else None,
            vision=media.VisionProvider(transport=http) if os.getenv("HARK_VISION_API_KEY") else None)
        return router.understand(k, p.read_bytes(), p.name)

    s = {"type": "string"}
    return [
        tool("integrations_status", "Each integration: configured / not configured (env only).",
             {}, safe(integrations_status)),
        tool("stripe_payment_prepare",
             "Preview a Stripe charge (no effect). kind: payment_intent or checkout_session.",
             {"amount": s, "currency": s, "payee": s, "description": s, "kind": s},
             safe(stripe_payment_prepare)),
        tool("stripe_payment_execute",
             "Create the previewed Stripe PaymentIntent/Checkout Session (approval).",
             {"preview_id": s, "amount": s, "currency": s, "payee": s},
             safe(stripe_payment_execute), needs_approval=True),
        tool("google_oauth_start", "Get the Google consent URL (OAuth code + PKCE).", {},
             safe(google_oauth_start)),
        tool("google_oauth_finish", "Finish Google OAuth with the redirect's code and state.",
             {"code": s, "state_value": s}, safe(google_oauth_finish)),
        tool("gmail_list", "List Gmail messages matching a query.",
             {"query": s, "max_results": {"type": "integer"}}, safe(gmail_list)),
        tool("gmail_read", "Read one Gmail message.", {"message_id": s}, safe(gmail_read)),
        tool("gmail_draft", "Create a Gmail draft (not sent).",
             {"to": s, "subject": s, "body": s}, safe(gmail_draft)),
        tool("gmail_send", "Send an email via Gmail (approval).",
             {"to": s, "subject": s, "body": s}, safe(gmail_send), needs_approval=True),
        tool("gcal_list", "List Google Calendar events for the next N days.",
             {"days": {"type": "integer"}}, safe(gcal_list)),
        tool("gcal_create", "Create a Google Calendar event (approval). RFC3339 times.",
             {"summary": s, "start": s, "end": s, "attendees": s}, safe(gcal_create),
             needs_approval=True),
        tool("slack_post", "Post a Slack message with the bot token (approval).",
             {"channel": s, "text": s}, safe(slack_post), needs_approval=True),
        tool("sms_send", "Send an SMS via Twilio (approval).", {"to": s, "body": s},
             safe(sms_send), needs_approval=True),
        tool("image_generate", "Generate an image for design work (cost-capped).",
             {"prompt": s, "size": s}, safe(image_generate)),
        tool("media_understand",
             "Transcribe voice, describe photo, or extract document text from a workspace file.",
             {"path": s, "kind": s}, safe(media_understand)),
    ]
