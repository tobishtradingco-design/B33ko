"""Approval tokens for external effects. Default deny.

Flow:
  preview = GATE.prepare(action, params, summary)   # no effect; shows payee/amount etc.
  token   = GATE.approve(preview["preview_id"], by)  # ONLY from a human decision path
  client.execute(..., approval_token=token)          # verify(): exact action + params,
                                                     # not expired, single use
A missing, forged, expired, reused or mismatched token is refused.
The HMAC key comes from HARK_APPROVAL_SECRET, or a random per-process key."""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

DEFAULT_TTL = 600


class ApprovalError(Exception):
    pass


def params_digest(action, params):
    blob = json.dumps({"a": action, "p": params}, sort_keys=True, separators=(",", ":"),
                      default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


class ApprovalGate:
    def __init__(self, secret=None, ttl=DEFAULT_TTL, clock=time.time):
        raw = secret or os.getenv("HARK_APPROVAL_SECRET") or secrets.token_hex(32)
        self._key = hashlib.sha256(("hark-approval:" + raw).encode()).digest()
        self.ttl = int(ttl)
        self.clock = clock
        self._previews = {}
        self._used = set()
        self._lock = threading.Lock()
        self.audit = []  # (ts, preview_id, action, decision, by)

    def _log(self, pid, action, decision, by):
        self.audit.append((self.clock(), pid, action, decision, by))
        del self.audit[:-500]

    def prepare(self, action, params, summary):
        pid = secrets.token_urlsafe(12)
        now = self.clock()
        with self._lock:
            self._previews[pid] = {"preview_id": pid, "action": action, "params": params,
                                   "digest": params_digest(action, params),
                                   "summary": summary, "created": now,
                                   "expires": now + self.ttl, "approved": False}
        self._log(pid, action, "prepared", "")
        return {"preview_id": pid, "action": action, "summary": summary,
                "expires_in": self.ttl,
                "approval": "required: an explicit human approval is needed (default deny)"}

    def get(self, pid):
        with self._lock:
            p = self._previews.get(pid)
        if not p or p["expires"] <= self.clock():
            return None
        return dict(p)

    def _sign(self, pid, digest, exp):
        msg = f"{pid}|{digest}|{exp}".encode()
        return hmac.new(self._key, msg, hashlib.sha256).hexdigest()

    def approve(self, pid, by):
        """Mint a single-use token for exactly this preview. Call from a human decision."""
        if not by:
            raise ApprovalError("approver identity required")
        with self._lock:
            p = self._previews.get(pid)
            if not p or p["expires"] <= self.clock():
                raise ApprovalError("preview unknown or expired")
            p["approved"] = True
            exp = int(p["expires"])
            digest = p["digest"]
        self._log(pid, p["action"], "approved", by)
        return f"{pid}.{exp}.{self._sign(pid, digest, exp)}"

    def deny(self, pid, by="user"):
        with self._lock:
            p = self._previews.pop(pid, None)
        if p:
            self._log(pid, p["action"], "denied", by)
        return bool(p)

    def verify(self, token, action, params):
        """Consume a token. Raises ApprovalError unless it matches action+params exactly."""
        if not token or not isinstance(token, str) or token.count(".") != 2:
            raise ApprovalError("DENIED: approval token required (default deny)")
        pid, exp_s, sig = token.split(".")
        try:
            exp = int(exp_s)
        except ValueError:
            raise ApprovalError("DENIED: malformed approval token")
        digest = params_digest(action, params)
        if not hmac.compare_digest(self._sign(pid, digest, exp), sig):
            raise ApprovalError("DENIED: approval token does not match this exact action")
        if exp <= self.clock():
            raise ApprovalError("DENIED: approval token expired")
        with self._lock:
            p = self._previews.get(pid)
            if pid in self._used:
                raise ApprovalError("DENIED: approval token already used")
            if not p or not p["approved"] or p["digest"] != digest:
                raise ApprovalError("DENIED: no matching approved preview")
            self._used.add(pid)
            self._previews.pop(pid, None)
        self._log(pid, action, "executed", "")
        return True


GATE = ApprovalGate()
