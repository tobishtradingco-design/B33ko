"""Stdlib document writers: PDF (minimal, Helvetica text), DOCX and XLSX (zip + XML),
CSV. No third-party packages. Output is bytes; callers decide where to write."""
import csv
import io
import re
import textwrap
import zipfile
from xml.sax.saxutils import escape, unescape

# ---------------------------------------------------------------- PDF

def _pdf_text(s):
    s = s.encode("latin-1", "replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(title, body, width=612, height=792, margin=56, size=11):
    """A valid single-font PDF 1.4. Lines wrap at ~95 chars; pages break as needed."""
    lead = size + 4
    per_page = int((height - 2 * margin - 30) // lead)
    lines = []
    for para in str(body or "").splitlines() or [""]:
        lines += textwrap.wrap(para, 95) or [""]
    pages = [lines[i:i + per_page] for i in range(0, max(len(lines), 1), per_page)] or [[]]
    objs = []  # index 0 -> obj 1

    def add(b):
        objs.append(b if isinstance(b, bytes) else b.encode("latin-1"))
        return len(objs)

    catalog = add("")  # placeholder, filled below
    pages_id = add("")
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    kids = []
    for n, pl in enumerate(pages):
        ops = ["BT", f"/F1 {size + 5} Tf", f"{margin} {height - margin} Td",
               f"({_pdf_text(title if n == 0 else title + ' (cont.)')}) Tj",
               f"/F1 {size} Tf", f"0 -{lead + 10} Td"]
        for ln in pl:
            ops.append(f"({_pdf_text(ln)}) Tj")
            ops.append(f"0 -{lead} Td")
        ops.append("ET")
        stream = "\n".join(ops).encode("latin-1")
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        kids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {width} {height}]"
                        f" /Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>"))
    objs[catalog - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
    objs[pages_id - 1] = (f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}]"
                          f" /Count {len(kids)} >>").encode()
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(buf.tell())
        buf.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    xref = buf.tell()
    buf.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for o in offs:
        buf.write(b"%010d 00000 n \n" % o)
    buf.write(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
              % (len(objs) + 1, catalog, xref))
    return buf.getvalue()


def pdf_text(data):
    """Extract literal text from PDFs produced by make_pdf (used by tests/verification)."""
    out = []
    for m in re.finditer(rb"\(((?:\\.|[^\\)])*)\) Tj", data):
        out.append(re.sub(rb"\\(.)", rb"\1", m.group(1)).decode("latin-1"))
    return "\n".join(out)

# ---------------------------------------------------------------- DOCX

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _x(s):
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s))
    return escape(s)


def make_docx(title, body):
    """Minimal valid .docx. Lines starting with '# ' become bold headings."""
    paras = [f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="36"/></w:rPr><w:t xml:space="preserve">'
             f'{_x(title)}</w:t></w:r></w:p>']
    for line in str(body or "").splitlines():
        if line.startswith("#"):
            paras.append(f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr>'
                         f'<w:t xml:space="preserve">{_x(line.lstrip("#").strip())}</w:t></w:r></w:p>')
        else:
            paras.append(f'<w:p><w:r><w:t xml:space="preserve">{_x(line)}</w:t></w:r></w:p>')
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           f'<w:document xmlns:w="{_W}"><w:body>{"".join(paras)}'
           f'<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr></w:body></w:document>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/word/document.xml" ContentType="application/'
          'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    return _zip({"[Content_Types].xml": ct, "_rels/.rels": rels, "word/document.xml": doc})


def docx_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode()
    return "\n".join(unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<w:p>.*?</w:p>", xml))

# ---------------------------------------------------------------- XLSX

def _col(n):
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref, v):
    if isinstance(v, bool):
        return f'<c r="{ref}" t="b"><v>{int(v)}</v></c>'
    if isinstance(v, (int, float)):
        return f'<c r="{ref}"><v>{v}</v></c>'
    if v is None:
        return ""
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_x(v)}</t></is></c>'


def make_xlsx(rows, sheet="Sheet1"):
    """Minimal valid .xlsx with one worksheet. rows: list of lists (str/int/float/bool)."""
    sheet = re.sub(r"[\[\]:*?/\\]", "_", str(sheet or "Sheet1"))[:31] or "Sheet1"
    body = []
    for r, row in enumerate(rows or [], 1):
        cells = "".join(_cell(f"{_col(c)}{r}", v) for c, v in enumerate(row))
        body.append(f'<row r="{r}">{cells}</row>')
    ws = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
          f'<sheetData>{"".join(body)}</sheetData></worksheet>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          f'<sheets><sheet name="{_x(sheet)}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
              'relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/'
          'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/'
          'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    return _zip({"[Content_Types].xml": ct, "_rels/.rels": rels, "xl/workbook.xml": wb,
                 "xl/_rels/workbook.xml.rels": wbrels, "xl/worksheets/sheet1.xml": ws})


def xlsx_rows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("xl/worksheets/sheet1.xml").decode()
    rows = []
    for row in re.findall(r"<row [^>]*>(.*?)</row>", xml):
        vals = []
        for attrs, inner in re.findall(r"<c ([^>]*)>(.*?)</c>", row):
            if 'inlineStr' in attrs:
                vals.append(unescape(re.sub(r"<[^>]+>", "", inner)))
            else:
                v = re.search(r"<v>(.*?)</v>", inner).group(1)
                vals.append(float(v) if "." in v else int(v))
        rows.append(vals)
    return rows

# ---------------------------------------------------------------- CSV

def make_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    for r in rows or []:
        w.writerow(["" if v is None else v for v in r])
    return buf.getvalue().encode("utf-8")


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("[Content_Types].xml",) + tuple(k for k in files if k != "[Content_Types].xml"):
            z.writestr(name, files[name])
    return buf.getvalue()
