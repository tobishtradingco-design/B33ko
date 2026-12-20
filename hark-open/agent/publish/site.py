"""Render a static website from a small JSON spec.

Spec:
  {"title": "...", "description": "...", "theme": {"accent": "#0a7", "background": "#fff",
   "text": "#111"},
   "pages": [{"slug": "index", "title": "Home", "sections": [
       {"type": "hero", "heading": "...", "body": "..."},
       {"type": "text", "heading": "...", "body": "para 1\\n\\npara 2"},
       {"type": "list", "heading": "...", "items": ["a", "b"]},
       {"type": "cta", "heading": "...", "body": "...", "link": {"label": "Go", "href": "https://..."}},
       {"type": "image", "src": "https://...", "alt": "..."}]}]}

All text is HTML-escaped; raw HTML is not accepted. Links allow https:, mailto: and
internal page slugs only. The first page is always written as index.html.
"""
import hashlib
import html
import json
import os
import re
import shutil
from pathlib import Path

MARKER = ".hark-site"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$")
SECTION_TYPES = ("hero", "text", "list", "cta", "image")
MAX_PAGES = 50
MAX_SECTIONS = 100
MAX_TEXT = 20000
DEFAULT_THEME = {"accent": "#2563eb", "background": "#ffffff", "text": "#111827"}


class SiteSpecError(ValueError):
    pass


def _text(v, field, required=False, limit=MAX_TEXT):
    if v is None or v == "":
        if required:
            raise SiteSpecError(f"{field} is required")
        return ""
    if not isinstance(v, str):
        raise SiteSpecError(f"{field} must be a string")
    if len(v) > limit:
        raise SiteSpecError(f"{field} is longer than {limit} characters")
    return v


def _href(v, field, slugs):
    v = _text(v, field, required=True, limit=2000).strip()
    if v.startswith("https://") or v.startswith("mailto:"):
        if any(c in v for c in "\"'<> \n\r\t"):
            raise SiteSpecError(f"{field} has characters not allowed in a link")
        return v
    if v in slugs:
        return "index.html" if v == slugs[0] else f"{v}.html"
    if v.startswith("#") and re.fullmatch(r"#[A-Za-z0-9_-]{1,64}", v):
        return v
    raise SiteSpecError(f"{field}: only https:, mailto:, #anchors or page slugs are allowed")


def validate_spec(spec):
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except ValueError as e:
            raise SiteSpecError(f"spec is not valid JSON: {e}")
    if not isinstance(spec, dict):
        raise SiteSpecError("spec must be an object")
    title = _text(spec.get("title"), "title", required=True, limit=200)
    desc = _text(spec.get("description"), "description", limit=500)
    theme = dict(DEFAULT_THEME)
    for k, v in (spec.get("theme") or {}).items():
        if k not in DEFAULT_THEME:
            raise SiteSpecError(f"theme.{k} is not a known theme key")
        if not isinstance(v, str) or not COLOR_RE.match(v):
            raise SiteSpecError(f"theme.{k} must be a hex colour like #2563eb")
        theme[k] = v
    pages = spec.get("pages")
    if not isinstance(pages, list) or not pages:
        raise SiteSpecError("pages must be a non-empty list")
    if len(pages) > MAX_PAGES:
        raise SiteSpecError(f"at most {MAX_PAGES} pages")
    slugs = []
    for i, p in enumerate(pages):
        if not isinstance(p, dict):
            raise SiteSpecError(f"pages[{i}] must be an object")
        slug = p.get("slug") or ("index" if i == 0 else "")
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            raise SiteSpecError(f"pages[{i}].slug must match {SLUG_RE.pattern}")
        if slug in slugs or (i > 0 and slug == "index"):
            raise SiteSpecError(f"pages[{i}].slug '{slug}' is duplicated or reserved")
        slugs.append(slug)
    out_pages = []
    for i, p in enumerate(pages):
        sections = p.get("sections") or []
        if not isinstance(sections, list) or len(sections) > MAX_SECTIONS:
            raise SiteSpecError(f"pages[{i}].sections must be a list of at most {MAX_SECTIONS}")
        clean = []
        for j, s in enumerate(sections):
            f = f"pages[{i}].sections[{j}]"
            if not isinstance(s, dict) or s.get("type") not in SECTION_TYPES:
                raise SiteSpecError(f"{f}.type must be one of {', '.join(SECTION_TYPES)}")
            t = s["type"]
            c = {"type": t, "heading": _text(s.get("heading"), f + ".heading", limit=300)}
            if t in ("hero", "text", "cta"):
                c["body"] = _text(s.get("body"), f + ".body")
            if t == "list":
                items = s.get("items")
                if not isinstance(items, list) or not items:
                    raise SiteSpecError(f"{f}.items must be a non-empty list")
                c["items"] = [_text(x, f"{f}.items[{k}]", True, 2000) for k, x in enumerate(items)]
            if t == "cta":
                link = s.get("link") or {}
                if not isinstance(link, dict):
                    raise SiteSpecError(f"{f}.link must be an object")
                c["link"] = {"label": _text(link.get("label"), f + ".link.label", True, 100),
                             "href": _href(link.get("href"), f + ".link.href", slugs)}
            if t == "image":
                src = _text(s.get("src"), f + ".src", True, 2000).strip()
                if not src.startswith("https://") or any(ch in src for ch in "\"'<> "):
                    raise SiteSpecError(f"{f}.src must be an https URL")
                c["src"] = src
                c["alt"] = _text(s.get("alt"), f + ".alt", True, 300)
            clean.append(c)
        out_pages.append({"slug": slugs[i],
                          "title": _text(p.get("title"), f"pages[{i}].title", limit=200) or title,
                          "file": "index.html" if i == 0 else f"{slugs[i]}.html",
                          "sections": clean})
    return {"title": title, "description": desc, "theme": theme, "pages": out_pages}


def _e(s):
    return html.escape(s, quote=True)


def _paras(body):
    return "".join(f"<p>{_e(p.strip())}</p>" for p in re.split(r"\n\s*\n", body) if p.strip())


def _section(s):
    h = f"<h2>{_e(s['heading'])}</h2>" if s["heading"] else ""
    t = s["type"]
    if t == "hero":
        h1 = f"<h1>{_e(s['heading'])}</h1>" if s["heading"] else ""
        return f'<section class="hero">{h1}{_paras(s["body"])}</section>'
    if t == "text":
        return f'<section class="text">{h}{_paras(s["body"])}</section>'
    if t == "list":
        lis = "".join(f"<li>{_e(x)}</li>" for x in s["items"])
        return f'<section class="list">{h}<ul>{lis}</ul></section>'
    if t == "cta":
        rel = ' rel="noopener noreferrer"' if s["link"]["href"].startswith("https://") else ""
        return (f'<section class="cta">{h}{_paras(s["body"])}'
                f'<a class="button" href="{_e(s["link"]["href"])}"{rel}>{_e(s["link"]["label"])}</a>'
                f"</section>")
    return (f'<section class="image">{h}<img src="{_e(s["src"])}" alt="{_e(s["alt"])}" '
            f'loading="lazy"></section>')


CSS = """*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",
Roboto,sans-serif;line-height:1.6;background:%(background)s;color:%(text)s}
header,main,footer{max-width:960px;margin:0 auto;padding:1rem 1.25rem}
nav a{margin-right:1rem;color:%(accent)s;text-decoration:none}nav a[aria-current]{font-weight:700}
.hero{padding:3rem 0}.hero h1{font-size:2.5rem;line-height:1.15;margin:0 0 1rem}
section{margin:2rem 0}img{max-width:100%%;height:auto;border-radius:8px}
.button{display:inline-block;padding:.7rem 1.2rem;border-radius:8px;background:%(accent)s;
color:#fff;text-decoration:none;font-weight:600}footer{opacity:.7;font-size:.9rem}
"""


def _page(site, page):
    nav = "".join(
        f'<a href="{p["file"]}"{" aria-current=\"page\"" if p is page else ""}>{_e(p["title"])}</a>'
        for p in site["pages"]) if len(site["pages"]) > 1 else ""
    title = page["title"] if page["title"] == site["title"] else f'{page["title"]} - {site["title"]}'
    desc = f'<meta name="description" content="{_e(site["description"])}">' if site["description"] else ""
    body = "".join(_section(s) for s in page["sections"])
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{_e(title)}</title>{desc}"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self'; "
            "img-src https: data:; style-src 'self'; script-src 'none'; base-uri 'none'\">"
            "<link rel=\"stylesheet\" href=\"style.css\"></head><body>"
            f"<header><strong>{_e(site['title'])}</strong>{'<nav>' + nav + '</nav>' if nav else ''}"
            f"</header><main>{body}</main><footer>{_e(site['title'])}</footer></body></html>\n")


def site_files(site_dir):
    """Sorted list of (relative posix path, absolute Path) for the files to publish."""
    root = Path(site_dir).resolve()
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise SiteSpecError(f"symlinks are not published: {p.relative_to(root)}")
        if p.is_file() and p.name != MARKER and not p.name.startswith("."):
            out.append((p.relative_to(root).as_posix(), p))
    return out


def site_digest(site_dir):
    """sha256 over every published file (path + content). Binds an approval to exact content."""
    h = hashlib.sha256()
    files = site_files(site_dir)
    if not files:
        raise SiteSpecError("site directory has no files")
    for rel, p in files:
        h.update(rel.encode() + b"\0" + hashlib.sha256(p.read_bytes()).hexdigest().encode() + b"\n")
    return h.hexdigest()


def render_site(spec, out_dir):
    """Write the site into out_dir. Refuses a non-empty directory not made by render_site."""
    site = validate_spec(spec)
    out = Path(out_dir)
    if out.exists():
        if any(out.iterdir()):
            if not (out / MARKER).exists():
                raise SiteSpecError(f"{out} is not empty and was not created by render_site")
            shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("generated by agent/publish/site.py\n")
    (out / "style.css").write_text(CSS % site["theme"])
    written = ["style.css"]
    for page in site["pages"]:
        (out / page["file"]).write_text(_page(site, page), encoding="utf-8")
        written.append(page["file"])
    (out / "404.html").write_text(_page(site, {"title": "Not found", "file": "404.html",
        "sections": [{"type": "hero", "heading": "Page not found",
                      "body": "That page does not exist."}]}), encoding="utf-8")
    written.append("404.html")
    return {"dir": str(out.resolve()), "files": sorted(written), "digest": site_digest(out),
            "pages": [p["file"] for p in site["pages"]]}
