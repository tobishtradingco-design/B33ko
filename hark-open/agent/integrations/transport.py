"""Minimal injectable HTTP transport. Default uses urllib; tests pass a fake."""
import json
import urllib.error
import urllib.request


class HttpError(Exception):
    def __init__(self, status, body=b"", message=""):
        self.status = status
        self.body = body
        super().__init__(message or f"HTTP {status}")


class Response:
    def __init__(self, status, headers=None, body=b""):
        self.status = int(status)
        self.headers = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        self.body = body if isinstance(body, (bytes, bytearray)) else str(body).encode()

    @property
    def ok(self):
        return 200 <= self.status < 300

    def json(self):
        try:
            return json.loads(self.body.decode("utf-8") or "null")
        except (ValueError, UnicodeDecodeError):
            return None

    def text(self):
        return self.body.decode("utf-8", "replace")


def urllib_transport(method, url, headers=None, body=None, timeout=30, max_bytes=50 * 1024 * 1024):
    """Real transport. Returns a Response for any HTTP status (errors included)."""
    if not url.startswith("https://") and not url.startswith("http://127.0.0.1"):
        raise ValueError("integrations only call https endpoints")
    req = urllib.request.Request(url, data=body, method=method, headers=dict(headers or {}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return Response(r.status, dict(r.headers), r.read(max_bytes))
    except urllib.error.HTTPError as e:
        return Response(e.code, dict(e.headers or {}), e.read(1024 * 1024) if e.fp else b"")


def default_transport():
    return urllib_transport


class FakeTransport:
    """Records requests and replays queued responses. Used by offline tests."""

    def __init__(self, responses=None, handler=None):
        self.calls = []
        self.responses = list(responses or [])
        self.handler = handler

    def __call__(self, method, url, headers=None, body=None, timeout=30, **kw):
        self.calls.append({"method": method, "url": url, "headers": dict(headers or {}),
                           "body": body})
        if self.handler:
            return self.handler(method, url, dict(headers or {}), body)
        if not self.responses:
            raise AssertionError(f"unexpected request {method} {url}")
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        if isinstance(r, Response):
            return r
        status, payload = r
        if isinstance(payload, (dict, list)):
            return Response(status, {"content-type": "application/json"},
                            json.dumps(payload).encode())
        return Response(status, {}, payload)
