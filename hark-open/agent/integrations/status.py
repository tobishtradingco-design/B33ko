"""Configuration status for every integration: "configured" / "not configured".
Never reports "live": status is derived from env presence only, no network call."""
import os

CONFIGURED = "configured"
NOT_CONFIGURED = "not configured"

# name -> (required env vars, optional env vars, what it does)
INTEGRATIONS = {
    "stripe": (["STRIPE_SECRET_KEY"], ["STRIPE_WEBHOOK_SECRET", "STRIPE_MAX_AMOUNT_CENTS",
                                       "STRIPE_PAYEE_NAME", "STRIPE_SUCCESS_URL",
                                       "STRIPE_CANCEL_URL"],
               "PaymentIntent / Checkout Session (approval-gated)"),
    "stripe_webhooks": (["STRIPE_WEBHOOK_SECRET"], [], "Stripe-Signature verification"),
    "google": (["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET",
                "GOOGLE_OAUTH_REDIRECT_URI", "HARK_TOKEN_KEY"], ["HARK_TOKEN_STORE"],
               "OAuth code+PKCE, Gmail, Calendar (send/create approval-gated)"),
    "slack": (["SLACK_BOT_TOKEN"], ["SLACK_SIGNING_SECRET", "SLACK_ALLOWED_USERS"],
              "chat.postMessage (approval-gated)"),
    "slack_events": (["SLACK_SIGNING_SECRET", "SLACK_ALLOWED_USERS"], [],
                     "signed Events API intake"),
    "twilio_sms": (["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"],
                   ["HARK_SMS_ALLOWED_TO"], "SMS send (approval-gated)"),
    "telegram_webapp": (["TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_IDS"], [],
                        "WebApp.sendData intake with initData HMAC"),
    "object_store_s3": (["HARK_S3_ENDPOINT", "HARK_S3_BUCKET", "HARK_S3_ACCESS_KEY_ID",
                         "HARK_S3_SECRET_ACCESS_KEY"], ["HARK_S3_REGION",
                                                        "HARK_PAYLOAD_INLINE_MAX",
                                                        "HARK_PAYLOAD_DIR"],
                        "SigV4 S3/R2 large payloads (local fallback always on)"),
    "image_openai": (["OPENAI_API_KEY"], ["HARK_IMAGE_MODEL", "HARK_IMAGE_BUDGET_CENTS"],
                     "OpenAI images (cost-capped)"),
    "image_cloudflare": (["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"],
                         ["HARK_CF_IMAGE_MODEL", "HARK_IMAGE_BUDGET_CENTS"],
                         "Cloudflare Workers AI images (cost-capped)"),
    "transcription": (["HARK_STT_API_KEY"], ["HARK_STT_BASE_URL", "HARK_STT_MODEL"],
                      "voice -> text (OpenAI-compatible /audio/transcriptions)"),
    "vision": (["HARK_VISION_API_KEY"], ["HARK_VISION_BASE_URL", "HARK_VISION_MODEL"],
               "photo -> description (OpenAI-compatible chat with image)"),
    "documents": ([], ["HARK_MEDIA_MAX_BYTES"], "pdf/docx/txt text extraction (local)"),
}


def missing(names):
    return [n for n in names if not os.getenv(n)]


def status_of(name):
    req, opt, what = INTEGRATIONS[name]
    miss = missing(req)
    return {"status": CONFIGURED if not miss else NOT_CONFIGURED,
            "missing": miss, "optional": opt, "does": what}


def status_all():
    return {n: status_of(n) for n in INTEGRATIONS}


def is_configured(name):
    return status_of(name)["status"] == CONFIGURED


class NotConfigured(Exception):
    """Raised when an integration is used without its env configuration."""
