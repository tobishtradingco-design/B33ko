"""Large-payload store (G35): S3-compatible (AWS S3, Cloudflare R2, MinIO) with SigV4
signing, plus a local-filesystem fallback, behind one size threshold.

Env: HARK_S3_ENDPOINT (e.g. https://<account>.r2.cloudflarestorage.com),
HARK_S3_BUCKET, HARK_S3_ACCESS_KEY_ID, HARK_S3_SECRET_ACCESS_KEY,
HARK_S3_REGION (default us-east-1; use "auto" for R2),
HARK_PAYLOAD_INLINE_MAX (bytes kept inline, default 65536),
HARK_PAYLOAD_DIR (local fallback, default ./data/payloads),
HARK_PAYLOAD_MAX (hard cap, default 100 MB)."""
import datetime
import hashlib
import hmac
import os
import re
import urllib.parse
from pathlib import Path

from .status import NotConfigured, status_of
from .transport import default_transport

EMPTY_SHA = hashlib.sha256(b"").hexdigest()
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,500}$")


class ObjectStoreError(Exception):
    pass


def _check_key(key):
    if not KEY_RE.match(key or "") or ".." in key or "//" in key:
        raise ObjectStoreError("object key must be [A-Za-z0-9._/-], no '..'")
    return key


def _hmac(k, msg):
    return hmac.new(k, msg.encode(), hashlib.sha256).digest()


def sigv4_headers(method, url, headers, payload_hash, access_key, secret_key, region,
                  service="s3", now=None):
    """Return headers + Authorization for AWS Signature Version 4 (header auth)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    day = amz_date[:8]
    u = urllib.parse.urlsplit(url)
    hdrs = {k.lower(): str(v).strip() for k, v in (headers or {}).items()}
    hdrs["host"] = u.netloc
    hdrs["x-amz-date"] = amz_date
    hdrs["x-amz-content-sha256"] = payload_hash
    path = urllib.parse.quote(urllib.parse.unquote(u.path or "/"), safe="/-_.~")
    q = sorted(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
    cq = "&".join(f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
                  for k, v in q)
    signed = sorted(hdrs)
    canon_headers = "".join(f"{k}:{' '.join(hdrs[k].split())}\n" for k in signed)
    signed_names = ";".join(signed)
    creq = "\n".join([method, path, cq, canon_headers, signed_names, payload_hash])
    scope = f"{day}/{region}/{service}/aws4_request"
    sts = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope,
                     hashlib.sha256(creq.encode()).hexdigest()])
    k = _hmac(("AWS4" + secret_key).encode(), day)
    k = _hmac(k, region)
    k = _hmac(k, service)
    k = _hmac(k, "aws4_request")
    sig = hmac.new(k, sts.encode(), hashlib.sha256).hexdigest()
    hdrs["authorization"] = (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
                             f"SignedHeaders={signed_names}, Signature={sig}")
    return hdrs


class S3Client:
    """Path-style requests: {endpoint}/{bucket}/{key} (works for R2, MinIO, S3)."""

    def __init__(self, endpoint=None, bucket=None, access_key=None, secret_key=None,
                 region=None, transport=None):
        self.endpoint = (endpoint or os.getenv("HARK_S3_ENDPOINT", "")).rstrip("/")
        self.bucket = bucket or os.getenv("HARK_S3_BUCKET", "")
        self.access_key = access_key or os.getenv("HARK_S3_ACCESS_KEY_ID", "")
        self.secret_key = secret_key or os.getenv("HARK_S3_SECRET_ACCESS_KEY", "")
        self.region = region or os.getenv("HARK_S3_REGION", "us-east-1")
        self.http = transport or default_transport()

    @staticmethod
    def status():
        return status_of("object_store_s3")

    def configured(self):
        return bool(self.endpoint and self.bucket and self.access_key and self.secret_key)

    def _req(self, method, key, body=b"", extra=None):
        if not self.configured():
            raise NotConfigured("S3/R2 not configured (HARK_S3_ENDPOINT, HARK_S3_BUCKET, "
                                "HARK_S3_ACCESS_KEY_ID, HARK_S3_SECRET_ACCESS_KEY)")
        if not self.endpoint.startswith("https://"):
            raise ObjectStoreError("HARK_S3_ENDPOINT must be https")
        url = f"{self.endpoint}/{urllib.parse.quote(self.bucket)}/{urllib.parse.quote(_check_key(key))}"
        ph = hashlib.sha256(body or b"").hexdigest()
        hdrs = sigv4_headers(method, url, extra or {}, ph, self.access_key, self.secret_key,
                             self.region)
        return self.http(method, url, hdrs, body if body else None, 60)

    def put(self, key, data, content_type="application/octet-stream"):
        r = self._req("PUT", key, data, {"content-type": content_type})
        if not r.ok:
            raise ObjectStoreError(f"S3 PUT HTTP {r.status}: {r.text()[:200]}")
        return {"etag": r.headers.get("etag", "").strip('"')}

    def get(self, key):
        r = self._req("GET", key)
        if r.status == 404:
            raise FileNotFoundError(key)
        if not r.ok:
            raise ObjectStoreError(f"S3 GET HTTP {r.status}")
        return r.body

    def delete(self, key):
        r = self._req("DELETE", key)
        if r.status not in (200, 204, 404):
            raise ObjectStoreError(f"S3 DELETE HTTP {r.status}")
        return True


class PayloadStore:
    """put(name, data) -> ref dict. Small payloads stay inline; large go to S3/R2 when
    configured, else to the local directory. get(ref) verifies sha256."""

    def __init__(self, s3=None, local_dir=None, inline_max=None, hard_max=None):
        self.s3 = s3 if s3 is not None else S3Client()
        self.local = Path(local_dir or os.getenv("HARK_PAYLOAD_DIR", "./data/payloads")).resolve()
        self.inline_max = int(inline_max if inline_max is not None
                              else os.getenv("HARK_PAYLOAD_INLINE_MAX", "65536"))
        self.hard_max = int(hard_max or os.getenv("HARK_PAYLOAD_MAX", str(100 * 1024 * 1024)))

    def backend(self):
        return "s3" if self.s3.configured() else "local"

    def put(self, name, data: bytes, prefix="payloads"):
        data = bytes(data)
        if len(data) > self.hard_max:
            raise ObjectStoreError(f"payload {len(data)} bytes over cap {self.hard_max}")
        digest = hashlib.sha256(data).hexdigest()
        if len(data) <= self.inline_max:
            return {"backend": "inline", "size": len(data), "sha256": digest,
                    "data": data.decode("latin-1")}
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(name or "blob"))[:80] or "blob"
        key = f"{prefix}/{digest[:16]}-{safe}"
        if self.s3.configured():
            self.s3.put(key, data)
            return {"backend": "s3", "key": key, "size": len(data), "sha256": digest}
        p = (self.local / key).resolve()
        if self.local not in p.parents:
            raise ObjectStoreError("local path escape")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return {"backend": "local", "key": key, "size": len(data), "sha256": digest}

    def get(self, ref):
        b = ref.get("backend")
        if b == "inline":
            data = ref["data"].encode("latin-1")
        elif b == "s3":
            data = self.s3.get(_check_key(ref["key"]))
        elif b == "local":
            p = (self.local / _check_key(ref["key"])).resolve()
            if self.local not in p.parents:
                raise ObjectStoreError("local path escape")
            data = p.read_bytes()
        else:
            raise ObjectStoreError("unknown backend")
        if hashlib.sha256(data).hexdigest() != ref.get("sha256"):
            raise ObjectStoreError("payload checksum mismatch")
        return data
