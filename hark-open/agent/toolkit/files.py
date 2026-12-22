"""Files and documents family: read/write/edit/search/list confined to the workspace,
plus PDF/DOCX/XLSX/CSV generation (stdlib writers in docgen)."""
import json
import os
import re

from . import docgen
from .common import I, S, mk

MAX_READ = 200_000
MAX_WRITE = 5 * 1024 * 1024
MAX_SEARCH_FILE = 2 * 1024 * 1024


def _rows(rows):
    if isinstance(rows, str):
        rows = json.loads(rows or "[]")
    if not isinstance(rows, list) or not all(isinstance(r, (list, tuple)) for r in rows):
        raise ValueError("rows must be a JSON list of lists")
    return [list(r) for r in rows]


def tools(ctx):
    ws = ctx.workspace

    def rel(p):
        return str(p.relative_to(ws))

    def fs_list(path="."):
        p = ctx.confine(path)
        if not p.is_dir():
            raise ValueError("not a directory in workspace")
        return [{"path": rel(c), "dir": c.is_dir(),
                 "bytes": c.stat().st_size if c.is_file() else None}
                for c in sorted(p.iterdir())][:500]

    def fs_read(path, offset=0, limit=MAX_READ):
        p = ctx.confine(path)
        if not p.is_file():
            raise ValueError("file not found in workspace")
        data = p.read_bytes()
        o, n = max(0, int(offset or 0)), max(1, min(int(limit or MAX_READ), MAX_READ))
        return data[o:o + n].decode("utf-8", "replace")

    def fs_write(path, content, append=False):
        data = str(content).encode("utf-8")
        if len(data) > MAX_WRITE:
            raise ValueError("content too large")
        p = ctx.confine(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "ab" if append in (True, "true", "1", 1) else "wb") as f:
            f.write(data)
        return {"path": rel(p), "bytes": p.stat().st_size}

    def fs_edit(path, old, new, replace_all=False):
        p = ctx.confine(path)
        if not p.is_file():
            raise ValueError("file not found in workspace")
        text = p.read_text("utf-8")
        n = text.count(old) if old else 0
        if n == 0:
            raise ValueError("old text not found")
        all_ = replace_all in (True, "true", "1", 1)
        if n > 1 and not all_:
            raise ValueError(f"old text matches {n} times; make it unique or set replace_all")
        p.write_text(text.replace(old, new) if all_ else text.replace(old, new, 1), "utf-8")
        return {"path": rel(p), "replacements": n if all_ else 1}

    def fs_search(pattern, path=".", regex=False, max_results=100):
        root = ctx.confine(path)
        rx = re.compile(pattern if regex in (True, "true", "1", 1) else re.escape(pattern))
        hits, cap = [], max(1, min(int(max_results or 100), 1000))
        for dp, dns, fns in os.walk(root, followlinks=False):
            dns[:] = [d for d in dns if not d.startswith(".")]
            for fn in sorted(fns):
                fp = os.path.join(dp, fn)
                if os.path.islink(fp) or os.path.getsize(fp) > MAX_SEARCH_FILE:
                    continue
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        for i, line in enumerate(f, 1):
                            if rx.search(line):
                                hits.append({"path": os.path.relpath(fp, ws), "line": i,
                                             "text": line.rstrip()[:300]})
                                if len(hits) >= cap:
                                    return hits
                except (UnicodeDecodeError, OSError):
                    continue
        return hits

    def _save(path, data, ext):
        if not str(path).lower().endswith(ext):
            path = f"{path}{ext}"
        p = ctx.confine(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return {"path": rel(p), "bytes": len(data)}

    def pdf_generate(path, title, body):
        return _save(path, docgen.make_pdf(title, body), ".pdf")

    def docx_generate(path, title, body):
        return _save(path, docgen.make_docx(title, body), ".docx")

    def xlsx_generate(path, rows, sheet="Sheet1"):
        return _save(path, docgen.make_xlsx(_rows(rows), sheet), ".xlsx")

    def csv_generate(path, rows):
        return _save(path, docgen.make_csv(_rows(rows)), ".csv")

    F = "files"
    return [
        mk("fs_list", "List a workspace directory.", {"path": S}, fs_list, F, "read"),
        mk("fs_read", "Read a workspace text file (offset/limit in bytes).",
           {"path": S, "offset": I, "limit": I}, fs_read, F, "read"),
        mk("fs_write", "Write (or append to) a workspace file.",
           {"path": S, "content": S, "append": {"type": "boolean"}}, fs_write, F, "write"),
        mk("fs_edit", "Replace exact text in a workspace file (unique unless replace_all).",
           {"path": S, "old": S, "new": S, "replace_all": {"type": "boolean"}},
           fs_edit, F, "write"),
        mk("fs_search", "Search workspace text files (substring or regex).",
           {"pattern": S, "path": S, "regex": {"type": "boolean"}, "max_results": I},
           fs_search, F, "read"),
        mk("pdf_generate", "Generate a PDF in the workspace from a title and text body.",
           {"path": S, "title": S, "body": S}, pdf_generate, F, "write"),
        mk("docx_generate", "Generate a Word .docx ('# ' lines become headings).",
           {"path": S, "title": S, "body": S}, docx_generate, F, "write"),
        mk("xlsx_generate", "Generate an Excel .xlsx from rows (JSON list of lists).",
           {"path": S, "rows": S, "sheet": S}, xlsx_generate, F, "write"),
        mk("csv_generate", "Generate a CSV from rows (JSON list of lists).",
           {"path": S, "rows": S}, csv_generate, F, "write"),
    ]
