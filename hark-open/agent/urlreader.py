"""SSRF-guarded URL reader with redirect re-checks, byte caps, ASCII mode."""
import os
import re
import urllib.request
from .tools.netsafe import validate_url

MAX_BYTES = 1_500_000


def to_ascii(text):
    out = []
    for ch in text:
        o = ord(ch)
        out.append(ch if 32 <= o < 127 or ch in "\n\t" else "?")
    return "".join(out)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener(proxies=None):
    """proxies=None uses the environment's HTTP(S)_PROXY; {} connects directly."""
    if proxies is None:
        return urllib.request.build_opener(_NoRedirect)
    return urllib.request.build_opener(urllib.request.ProxyHandler(proxies), _NoRedirect)


def fetch_url(url, max_chars=30000, timeout=20, validator=None, proxies=None,
              max_bytes=None):
    """validator defaults to the SSRF guard and is re-applied on every redirect hop.
    Only tests pass a different validator (to reach a local fixture server)."""
    url = str(url)
    opener = _opener(proxies)
    validator = validator or validate_url
    cap = int(max_bytes or MAX_BYTES)
    for _ in range(5):
        validator(url)
        req = urllib.request.Request(url, headers={"User-Agent": "b33ko-hark/1.0"})
        try:
            resp = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                from urllib.parse import urljoin
                url = urljoin(url, e.headers["Location"])
                continue
            raise ValueError(f"fetch failed: HTTP {e.code}")
        if resp.status in (301, 302, 303, 307, 308):
            loc = resp.headers.get("Location")
            if not loc:
                raise ValueError("fetch failed: redirect without Location")
            from urllib.parse import urljoin
            url = urljoin(url, loc)
            continue
        raw = resp.read(cap + 1)
        truncated = len(raw) > cap
        text = raw[:cap].decode("utf-8", errors="replace")
        text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", text, flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        if os.getenv("HARK_PLAIN_ASCII") == "1":
            text = to_ascii(text)
        cut = len(text) > max_chars or truncated
        return {"url": url, "status": resp.status, "chars": len(text),
                "text": text[:max_chars],
                "bytes_truncated": truncated,
                "cut": ("explicit: output truncated" if cut else "none")}
    raise ValueError("fetch failed: too many redirects")
