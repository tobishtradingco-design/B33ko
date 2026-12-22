"""Verify requests signed by the Cloudflare Worker gateway (G19).

Mirror of cloudflare-worker-gateway/src/hmac.ts. Canonical string:
    "v1\\n<unix ts>\\n<METHOD>\\n<path+query>\\n<sha256 hex of body>"
Headers: X-Hark-Timestamp, X-Hark-Signature: v1=<hex HMAC-SHA256>.

Standalone (stdlib only) so the backend can import it without the agent package:
    from deploy.gateway_hmac import verify_request
    ok = verify_request(os.environ["HARK_GATEWAY_HMAC_SECRET"], headers, "POST",
                        "/api/telegram/update", raw_body)
Wired into agent/web.py as POST /api/telegram/update (agent.web.gateway_hmac loads this
file); parity with hmac.ts is checked by tests/test_deploy_hmac.py. See docs/DEPLOYMENT.md.
"""
import hashlib
import hmac
import time

SIG_VERSION = "v1"
MAX_SKEW_SECONDS = 300


def canonical_string(ts, method, path_and_query, body):
    if isinstance(body, str):
        body = body.encode()
    return "\n".join([SIG_VERSION, str(int(ts)), method.upper(), path_and_query,
                      hashlib.sha256(body or b"").hexdigest()])


def sign(secret, method, path_and_query, body, now=None):
    ts = int(now if now is not None else time.time())
    mac = hmac.new(secret.encode(), canonical_string(ts, method, path_and_query, body).encode(),
                   hashlib.sha256).hexdigest()
    return {"X-Hark-Timestamp": str(ts), "X-Hark-Signature": f"{SIG_VERSION}={mac}"}


def _get(headers, name):
    if hasattr(headers, "get"):
        v = headers.get(name)
        if v is None:
            low = {str(k).lower(): v for k, v in dict(headers).items()}
            v = low.get(name.lower())
        return v or ""
    return ""


def verify_request(secret, headers, method, path_and_query, body, now=None,
                   max_skew=MAX_SKEW_SECONDS):
    """True only for a fresh, correctly signed request. Empty secret always fails."""
    if not secret:
        return False
    ts_raw = _get(headers, "X-Hark-Timestamp")
    sig_raw = _get(headers, "X-Hark-Signature")
    if not ts_raw.isdigit() or len(ts_raw) > 12 or not sig_raw.startswith(SIG_VERSION + "="):
        return False
    now = time.time() if now is None else now
    if abs(now - int(ts_raw)) > max_skew:
        return False
    want = hmac.new(secret.encode(), canonical_string(int(ts_raw), method, path_and_query,
                                                       body).encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig_raw[len(SIG_VERSION) + 1:], want)
