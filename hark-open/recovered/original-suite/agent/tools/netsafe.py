"""SSRF-safe fetching: http(s) only, no private/link-local targets, redirects
 re-checked."""
import ipaddress
import os
import socket
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urlparse

MAX_BYTES = 1_500_000


def check_url(url: str) -> str:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("only http(s) URLs are allowed")
    if os.getenv("HARK_ALLOW_PRIVATE") == "1":
        return url
    for info in socket.getaddrinfo(p.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if (
             ip.is_private
             or ip.is_loopback
             or ip.is_link_local
             or ip.is_reserved
             or ip.is_multicast
             or ip.is_unspecified
        ):
            raise ValueError(f"blocked address for {p.hostname}")
    return url


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}

    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def html_to_text(html: str) -> str:
    p = _Text()
    p.feed(html)
    return "\n".join(p.parts)


def fetch_raw(url: str, timeout=15) -> tuple[str, str]:
    check_url(url)
    opener = urllib.request.build_opener(_SafeRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "HarkOpen/1.0"})
    with opener.open(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        body = r.read(MAX_BYTES).decode(r.headers.get_content_charset() or "utf-8", "replace")
    return ctype, body


def fetch_text(url: str, limit=6000) -> str:
    ctype, body = fetch_raw(url)
    text = html_to_text(body) if "html" in ctype.lower() or body.lstrip().startswith("<") else body
    return text[:limit]
