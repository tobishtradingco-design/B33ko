"""Design tools: sanitized SVG generation, landing pages, app scaffolds,
 optional image asset."""
import html
import os
import re
import xml.etree.ElementTree as ET
from .context import tool
BAD_TAGS = {"script", "foreignobject", "iframe", "object", "embed"}


def sanitize_svg(svg: str) -> str:
    """Parse as XML and reject scripts, event handlers and external references."""
    m = re.search(r"<svg\b.*</svg>", svg, re.S | re.I)
    if not m:
        raise ValueError("no <svg> element found")
    svg = m.group(0)
    root = ET.fromstring(svg)
    for el in root.iter():
        tag = el.tag.split("}")[-1].lower()
        if tag in BAD_TAGS:
            raise ValueError(f"forbidden element <{tag}>")
        for k, v in el.attrib.items():
            kl = k.split("}")[-1].lower()
            if kl.startswith("on"):
                raise ValueError(f"forbidden attribute {k}")
            if kl == "href" and not v.startswith("#"):
                raise ValueError("external href not allowed")
            if "javascript:" in v.lower():
                raise ValueError("javascript: URL not allowed")
    return svg


def tools(ctx):
    def generate_svg(filename, prompt):
        from ..subagents import SubAgent

        raw = SubAgent("design", llm=ctx.llm()).solve(
            "Return ONLY one self-contained <svg> element with a viewBox, no scripts, no external links. Brief: " + prompt
        )
        try:
            svg = sanitize_svg(raw)
        except Exception as e:
            return f"ERROR: model output rejected: {e}"
        out = ctx.path(filename if filename.endswith(".svg") else filename + ".svg")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg)
        return f"Saved {out.name}"

    def build_landing_page(filename, title, tagline, sections, accent="#FFC800"):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            return "ERROR: accent must be a #RRGGBB color"
        cards = "".join(
            f"<section><h2>{html.escape(str(s.get('heading','')))}</h2><p> {html.escape(str(s.get('body','')))}</p></section>"

             for s in sections
         )
        page = f"""<!doctype html><html lang="en"><meta charset="utf-8"> <meta name="viewport" content="width=device-width,initial-scale=1"><title> {html.escape(title)}</title> <style>:root{{--a:{accent}}}body{{margin:0;font-family:system-ui;background:#faf6f0;color:#141414}} header{{background:var(--a);padding:4rem 1.5rem;text-align:center}}h1{{margin:0;font-size:2.4rem}} main{{max-width:44rem;margin:0 auto;padding:1.5rem;display:grid;gap:1rem}} section{{background:#fff;border-radius:24px;padding:1.25rem 1.5rem;border:1px solid #eae2d6}}</style> <header><h1>{html.escape(title)}</h1><p>{html.escape(tagline)}</p></header> <main>{cards}</main></html>"""
        out = ctx.path(filename if filename.endswith(".html") else filename + ".html")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page)
        return f"Saved {out.name}"

    def scaffold_app(name, kind="static"):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
            return "ERROR: name must be letters, digits, - or _"
        root = ctx.path(name)
        if root.exists():
            return f"ERROR: {name} already exists"
        root.mkdir(parents=True)
        if kind == "flask":
            (root / "app.py").write_text(
                "from flask import Flask, jsonify\napp = Flask(__name__)\n\n"
                "@app.get('/health')\ndef health():\n    return jsonify(status='ok')\n\n"
                "if __name__ == '__main__':\n    app.run()\n"
            )
            (root / "requirements.txt").write_text("flask\n")
        elif kind == "static":
            (root / "index.html").write_text(
                f"<!doctype html><html lang='en'><meta charset='utf-8'><title> {name}</title><h1>{name}</h1></html>"
            )
        else:
            return "ERROR: kind must be static or flask"
        (root / "README.md").write_text(f"# {name}\n\nScaffolded by Hark Open ({kind}).\n")
        return f"Scaffolded {name}/ ({kind})"

    def generate_image_asset(filename, prompt):
        """Optional P3 image generation helper behind HARK_ENABLE_IMAGE_GEN=1."""
        if os.getenv("HARK_ENABLE_IMAGE_GEN", "0") != "1":
            return "ERROR: image generation disabled (set HARK_ENABLE_IMAGE_GEN=1)"
        out = ctx.path(filename if filename.endswith(".png") else filename + ".png")
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image, ImageDraw

            img = Image.new("RGB", (512, 256), color=(250, 246, 240))
            draw = ImageDraw.Draw(img)
            draw.rectangle([16, 16, 496, 240], outline=(20, 20, 20), width=3)
            draw.text((32, 48), f"B33KO ASSET: {str(prompt)[:80]}", fill=(20, 20, 20))
            img.save(str(out))
            return f"Saved {out.name}"
        except ImportError:
            svg_out = out.with_suffix(".svg")
            svg_out.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"> <rect width="200" height="100" fill="#faf6f0"/></svg>'
            )
            return f"Saved {svg_out.name} (Pillow fallback)"

    s = {"type": "string"}
    out = [
        tool(
            "generate_svg",
            "Generate an SVG graphic (logo, illustration) from a brief; output is sanitized.",
            {"filename": s, "prompt": s},
            ["filename", "prompt"],
            generate_svg,
        ),
        tool(
            "build_landing_page",
            "Build a single-file landing page. sections = [{heading, body}].",
            {
                "filename": s,
                "title": s,
                "tagline": s,
                "sections": {"type": "array", "items": {"type": "object"}},
                "accent": s,
            },
            ["filename", "title", "tagline", "sections"],
            build_landing_page,
        ),
        tool(
            "scaffold_app",
            "Scaffold a starter web app (static or flask) in the workspace.",
            {"name": s, "kind": {"type": "string", "enum": ["static", "flask"]}},
            ["name"],
            scaffold_app,
        ),
    ]
    if os.getenv("HARK_ENABLE_IMAGE_GEN", "0") == "1":
        out.append(
            tool(
                "generate_image_asset",
                "Optional flag-gated image asset helper (requires HARK_ENABLE_IMAGE_GEN=1).",
                {"filename": s, "prompt": s},
                ["filename", "prompt"],
                generate_image_asset,
            )
        )
    return out
