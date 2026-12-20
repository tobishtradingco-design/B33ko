"""External integrations (Stripe, Google, Slack, Twilio, Telegram WebApp, S3/R2,
image generation, media understanding).

Rules shared by every module here:
- Secrets come from environment variables only; nothing is hard-coded or logged.
- Anything with an external effect (charge, send, post, create) needs an approval
  token from approval.ApprovalGate. No token means deny.
- Status is reported as "configured" or "not configured" (env present or not).
  Nothing here claims "live": no module contacts a service just to report status.
- All network calls go through an injectable transport (transport.py) so tests
  run offline against fakes.
"""
from .status import status_all, CONFIGURED, NOT_CONFIGURED  # noqa: F401
