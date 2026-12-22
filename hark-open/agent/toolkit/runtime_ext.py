"""Real execution paths for the two flag-gated baseline tools.

The baseline registry advertised stripe_order (preview string only) and
generate_image_asset (local Pillow placeholder). These versions keep the same names
and parameters and wrap the real integrations:

  stripe_order          off unless HARK_ENABLE_PAYMENTS=1; then a token-gated Stripe
                        PaymentIntent via agent.integrations.stripe_pay (preview -> human
                        approval -> single-use token -> create). Needs STRIPE_SECRET_KEY
                        to execute; the preview works without it.
  generate_image_asset  off unless HARK_ENABLE_IMAGE_GEN=1; then
                        agent.integrations.imagegen (OpenAI or Cloudflare, cost-capped).

The registry installs these over the builtin entries (same names, same params).
The builtin modules agent/tools/commerce.py and design.py are left unchanged."""
import json
import os
import time

from ..integrations.approval import GATE, ApprovalError
from ..integrations.status import NotConfigured
from ..tools.registry import tool
from .common import S

PAY_FLAG = "HARK_ENABLE_PAYMENTS"
IMG_FLAG = "HARK_ENABLE_IMAGE_GEN"


def _err(e):
    if isinstance(e, NotConfigured):
        return f"NOT CONFIGURED: {e}"
    if isinstance(e, ApprovalError):
        return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
    return f"ERROR: {e}"


def tools(ctx):
    from ..integrations import imagegen, stripe_pay
    gate = getattr(ctx, "approval_gate", None) or GATE
    http = getattr(ctx, "integration_transport", None)

    def client():
        return stripe_pay.StripeClient(transport=http, gate=gate)

    # ---------------- stripe_order ----------------
    def order_prepare(amount, currency, payee, description=""):
        if os.getenv(PAY_FLAG) != "1":
            return f"DISABLED: payments are flag-gated ({PAY_FLAG}=1) and need approval."
        try:
            p = client().prepare_payment_intent(amount, currency, payee, description)
        except Exception as e:
            return _err(e)
        prev = gate.get(p["preview_id"]) or {}
        pp = prev.get("params", {})
        p["summary"] = (f"ORDER PREVIEW (not charged): "
                        f"{stripe_pay.fmt_amount(pp.get('amount', 0), pp.get('currency', 'usd'))}"
                        f" to {pp.get('payee', payee)} - {description}")
        return p

    def order_execute(preview_id, approval_token, amount=None, currency=None, payee=None,
                      description=""):
        if os.getenv(PAY_FLAG) != "1":
            return f"DISABLED: payments are flag-gated ({PAY_FLAG}=1)."
        prev = gate.get(preview_id)
        if not prev or prev["action"] != "stripe.payment_intent":
            return "DENIED: unknown or expired preview"
        try:
            minor, cur = stripe_pay.to_minor_units(amount, currency)
            pp = prev["params"]
            if (minor, cur, str(payee).strip()) != (pp["amount"], pp["currency"], pp["payee"]):
                return "DENIED: amount/currency/payee differ from the approved preview"
            return json.dumps(client().create_payment_intent(preview_id, approval_token))
        except Exception as e:
            return _err(e)

    def stripe_order(amount, currency, payee, description=""):
        """Direct call (no core approver): show the preview, never charge."""
        p = order_prepare(amount, currency, payee, description)
        if isinstance(p, dict):
            gate.deny(p["preview_id"], "no-approver")
            return (p["summary"] + ". Approval required: run through the agent so the user "
                    "can approve this exact amount and payee (default deny).")
        return p

    pay = tool("stripe_order", "Flag-gated Stripe payment (preview, then approval).",
               {"amount": S, "currency": S, "payee": S}, stripe_order, needs_approval=True,
               prepare=order_prepare, execute=order_execute, gate=gate)
    pay.update(family="business", risk="money", env=[PAY_FLAG, "STRIPE_SECRET_KEY"], env_any=[])

    # ---------------- generate_image_asset ----------------
    def generate_image_asset(prompt, size="1024x1024"):
        if os.getenv(IMG_FLAG) != "1":
            return f"DISABLED: set {IMG_FLAG}=1 to enable image generation."
        try:
            name = f"image-asset-{int(time.time() * 1000)}.png"
            res = imagegen.generate_image(prompt, ctx.confine(name), size=size,
                                          provider=imagegen.pick_provider(transport=http))
            res["path"] = name
            return json.dumps(res)
        except Exception as e:
            return _err(e)

    img = tool("generate_image_asset", "Flag-gated image generation (cost-capped provider).",
               {"prompt": S}, generate_image_asset)
    img.update(family="media", risk="external", env=[IMG_FLAG],
               env_any=[["OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN"]])
    return [pay, img]
