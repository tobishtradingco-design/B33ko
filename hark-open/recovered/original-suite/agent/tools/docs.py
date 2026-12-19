"""Docs / Sheets / Decks. Stdlib outputs by default; upgrades to docx/xlsx/pptx
 when libs exist."""
import csv
import html
import io
from .context import tool


def _md_to_html(md: str) -> str:
    out, in_list = [], False
    for line in md.splitlines():
        e = html.escape(line)
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{html.escape(line[2:])}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        for n in (3, 2, 1):
            if line.startswith("#" * n + " "):
                out.append(f"<h{n}>{html.escape(line[n+1:])}</h{n}>")
                break
        else:
            out.append(f"<p>{e}</p>" if line.strip() else "")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def tools(ctx):
    def create_doc(filename, markdown, format="md"):
        base = ctx.path(filename.rsplit(".", 1)[0] if "." in filename else filename)
        base.parent.mkdir(parents=True, exist_ok=True)
        if format == "docx":
            try:
                import docx
            except ImportError:
                return "ERROR: python-docx not installed; use format md or html"
            d = docx.Document()
            for line in markdown.splitlines():
                if line.startswith("#"):
                    d.add_heading(line.lstrip("# "), level=min(line.count("#", 0, 4), 3))
                elif line.startswith("- "):
                    d.add_paragraph(line[2:], style="List Bullet")
                elif line.strip():
                    d.add_paragraph(line)
            out = base.with_suffix(".docx")
            d.save(str(out))
        elif format == "html":
            out = base.with_suffix(".html")
            out.write_text(
                "<!doctype html><meta charset=utf-8><body style='font-family:system-ui;max-width:42rem;margin:2rem auto'>"
                + _md_to_html(markdown)
            )
        else:
            out = base.with_suffix(".md")
            out.write_text(markdown)
        return f"Created {out.name}"

    def create_sheet(filename, rows):
        if not rows or not isinstance(rows, list):
            return "ERROR: rows must be a non-empty list of lists (first row = headers)"
        base = ctx.path(filename.rsplit(".", 1)[0] if "." in filename else filename)
        base.parent.mkdir(parents=True, exist_ok=True)
        try:
            import openpyxl

            wb = openpyxl.Workbook()
            for r in rows:
                wb.active.append(list(r))
            out = base.with_suffix(".xlsx")
            wb.save(str(out))
        except ImportError:
            out = base.with_suffix(".csv")
            buf = io.StringIO()
            csv.writer(buf).writerows(rows)
            out.write_text(buf.getvalue())
        return f"Created {out.name}"

    def create_deck(filename, slides):
        if not isinstance(slides, list) or not slides:
            return "ERROR: slides must be a non-empty list of {title, bullets}"
        base = ctx.path(filename.rsplit(".", 1)[0] if "." in filename else filename)
        base.parent.mkdir(parents=True, exist_ok=True)
        try:
            from pptx import Presentation

            prs = Presentation()
            for s in slides:
                sl = prs.slides.add_slide(prs.slide_layouts[1])
                sl.shapes.title.text = str(s.get("title", ""))
                tf = sl.placeholders[1].text_frame
                bullets = [str(b) for b in s.get("bullets", [])] or [""]
                tf.text = bullets[0]
                for b in bullets[1:]:
                    tf.add_paragraph().text = b
            out = base.with_suffix(".pptx")
            prs.save(str(out))
            return f"Created {out.name}"
        except ImportError:
            pass
        secs = "".join(
            f"<section><h1>{html.escape(str(s.get('title','')))}</h1><ul>"
            + "".join(f"<li>{html.escape(str(b))}</li>" for b in s.get("bullets", []))
            + "</ul></section>"
            for s in slides
        )
        page = (
            "<!doctype html><meta charset=utf-8><title>Deck</title><style>"
            "body{margin:0;font-family:system-ui}section{display:none;min-height:100vh;box-sizing:border-box;padding:8vh 10vw;background:#faf6f0}"
            "section.on{display:block}h1{font-size:3rem}li{font-size:1.6rem;margin:.5rem 0}</style>"
            f"{secs}<script>let i=0;const s=document.querySelectorAll('section');"
            "function go(n){i=Math.max(0,Math.min(s.length-1,n));s.forEach((e,k)=>e.classList.toggle('on',k==i))}"
            "addEventListener('keydown',e=>{if(e.key=='ArrowRight'||e.key==' ')go(i+1);if(e.key=='ArrowLeft')go(i-1)});go(0)</script>"
        )
        out = base.with_suffix(".html")
        out.write_text(page)
        return f"Created {out.name} (HTML deck; arrow keys to navigate)"

    s = {"type": "string"}
    return [
         tool(
              "create_doc",
              "Create a document from Markdown. format: md, html or docx.",
              {"filename": s, "markdown": s, "format": {"type": "string", "enum":
 ["md", "html", "docx"]}},
              ["filename", "markdown"],
              create_doc,
         ),
         tool(
              "create_sheet",
              "Create a spreadsheet (xlsx, or csv fallback). rows = list of lists, first row headers.",
              {"filename": s, "rows": {"type": "array", "items": {"type": "array",
 "items": {}}}},
              ["filename", "rows"],
              create_sheet,
         ),
         tool(
              "create_deck",
              "Create a slide deck (pptx, or HTML fallback). slides = [{title, bullets}].",
              {"filename": s, "slides": {"type": "array", "items": {"type":
 "object"}}},
              ["filename", "slides"],
              create_deck,
         ),
     ]
