"""SMS via the Twilio REST API (G8). Approval-gated.

Env: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER (E.164),
optional HARK_SMS_ALLOWED_TO (comma list of E.164 numbers; when set, others are refused)."""
import base64
import hashlib
import hmac
import os
import re
import urllib.parse

from .approval import GATE, ApprovalError
from .status import NotConfigured, status_of
from .transport import default_transport

E164 = re.compile(r"^\+[1-9]\d{6,14}$")


class SmsError(Exception):
    pass


class TwilioSms:
    def __init__(self, sid=None, token=None, from_number=None, transport=None, gate=None,
                 allowed_to=None):
        self.sid = sid or os.getenv("TWILIO_ACCOUNT_SID", "")
        self.token = token or os.getenv("TWILIO_AUTH_TOKEN", "")
        self.from_number = from_number or os.getenv("TWILIO_FROM_NUMBER", "")
        self.http = transport or default_transport()
        self.gate = gate or GATE
        raw = os.getenv("HARK_SMS_ALLOWED_TO", "") if allowed_to is None else allowed_to
        self.allowed_to = {x.strip() for x in str(raw).split(",") if x.strip()}

    @staticmethod
    def status():
        return status_of("twilio_sms")

    def prepare(self, to, body):
        to = str(to or "").replace(" ", "")
        if not E164.match(to):
            raise SmsError("recipient must be an E.164 number like +254700000000")
        if self.allowed_to and to not in self.allowed_to:
            raise SmsError("recipient not in HARK_SMS_ALLOWED_TO")
        body = str(body or "")
        if not body.strip() or len(body) > 1600:
            raise SmsError("message must be 1..1600 characters")
        return self.gate.prepare("sms.send", {"to": to, "body": body},
                                 f"Send SMS to {to}: {body[:120]!r}")

    def send(self, preview_id, approval_token):
        miss = [n for n, v in (("TWILIO_ACCOUNT_SID", self.sid), ("TWILIO_AUTH_TOKEN", self.token),
                               ("TWILIO_FROM_NUMBER", self.from_number)) if not v]
        if miss:
            raise NotConfigured("Twilio not configured: set " + ", ".join(miss))
        prev = self.gate.get(preview_id)
        if not prev or prev["action"] != "sms.send":
            raise ApprovalError("DENIED: unknown or expired preview")
        self.gate.verify(approval_token, "sms.send", prev["params"])
        p = prev["params"]
        auth = base64.b64encode(f"{self.sid}:{self.token}".encode()).decode()
        url = (f"https://api.twilio.com/2010-04-01/Accounts/"
               f"{urllib.parse.quote(self.sid)}/Messages.json")
        r = self.http("POST", url, {"Authorization": f"Basic {auth}",
                                    "Content-Type": "application/x-www-form-urlencoded"},
                      urllib.parse.urlencode({"To": p["to"], "From": self.from_number,
                                              "Body": p["body"]}).encode(), 20)
        data = r.json() or {}
        if not r.ok:
            raise SmsError(f"Twilio HTTP {r.status}: {data.get('message', '')}")
        return {"sent": True, "sid": data.get("sid"), "status": data.get("status"), "to": p["to"]}


def verify_twilio_signature(url, params, signature, token=None):
    """Validate X-Twilio-Signature on inbound webhooks (HMAC-SHA1, base64)."""
    token = token or os.getenv("TWILIO_AUTH_TOKEN", "")
    if not token:
        raise NotConfigured("TWILIO_AUTH_TOKEN not configured")
    data = url + "".join(k + str(params[k]) for k in sorted(params or {}))
    expected = base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(expected, str(signature or ""))
