"""Web tools: SSRF-safe fetch, research, and optional Playwright browser."""
import os
import re
import urllib.parse
from html.parser import HTMLParser
from .context import tool
from . import netsafe


class _DDG(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and "result__a" in (a.get("class") or ""):
            href = a.get("href", "")
            q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
            self.links.append(q.get("uddg", [href])[0])


def tools(ctx):
    def web_fetch(url, max_chars=6000):
        try:
            return netsafe.fetch_text(url, int(max_chars))
        except Exception as e:
            return f"ERROR: {e}"

    def web_research(query, pages=3):
        try:
            searx = os.getenv("SEARX_URL")
            if searx:
                import json

                _, body = netsafe.fetch_raw(f"{searx.rstrip('/')}/search? format=json&q={urllib.parse.quote(query)}")
                links = [r["url"] for r in json.loads(body).get("results", [])]
            else:
                _, body = netsafe.fetch_raw("https://html.duckduckgo.com/html/? q=" + urllib.parse.quote(query))
                p = _DDG()
                p.feed(body)
                links = p.links
        except Exception as e:
            return f"ERROR: search failed: {e}"
        out = []
        for url in links[: int(pages)]:
            try:
                out.append(f"## {url}\n{netsafe.fetch_text(url, 1500)}")
            except Exception as e:
                out.append(f"## {url}\n(unreadable: {e})")
        return "\n\n".join(out) or "No results."

    def browser(url, action="text", selector=""):
        try:
            netsafe.check_url(url)
            from playwright.sync_api import sync_playwright
        except ImportError:
            return web_fetch(url) + "\n(note: Playwright not installed; used plain fetch)"
        except Exception as e:
            return f"ERROR: {e}"
        try:
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                page = b.new_page()
                page.goto(url, timeout=20000)
                if action == "screenshot":
                    out = ctx.path("screenshot.png")
                    page.screenshot(path=str(out))
                    b.close()
                    return f"Saved screenshot to {out.name}"
                text = page.inner_text(selector) if selector else page.inner_text("body")
                b.close()
                return re.sub(r"\n{3,}", "\n\n", text)[:6000]
        except Exception as e:
            return f"ERROR: {e}"

    s = {"type": "string"}
    return [
        tool(
            "browser",
            "Open a page in a real browser (Playwright) and return text or a screenshot.",
            {"url": s, "action": {"type": "string", "enum": ["text", "screenshot"]}, "selector": s},
            ["url"],
            browser,
        ),
        tool(
            "web_fetch",
            "Fetch a public web page as plain text.",
            {"url": s, "max_chars": {"type": "integer"}},
            ["url"],
            web_fetch,
        ),
        tool(
            "web_research",
              "Search the web and read the top pages. Cite the URLs you use.",
              {"query": s, "pages": {"type": "integer"}},
              ["query"],
              web_research,
         ),
     ]
