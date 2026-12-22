try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import csv
import io
import json
import os
import unittest
import zipfile
from xml.etree import ElementTree as ET

from tests.test_toolkit_common import handlers, make_ctx


class FsTest(unittest.TestCase):
    def setUp(self):
        self.ctx = make_ctx()
        self.f, _ = handlers(self.ctx)

    def test_write_read_edit_search_list(self):
        f = self.f
        self.assertIn('"bytes": 11', f["fs_write"](path="d/a.txt", content="hello world"))
        f["fs_write"](path="d/a.txt", content="\nsecond hello", append=True)
        self.assertEqual(f["fs_read"](path="d/a.txt"), "hello world\nsecond hello")
        self.assertEqual(f["fs_read"](path="d/a.txt", offset=6, limit=5), "world")
        self.assertIn("matches 2 times", f["fs_edit"](path="d/a.txt", old="hello", new="bye"))
        self.assertIn('"replacements": 2',
                      f["fs_edit"](path="d/a.txt", old="hello", new="bye", replace_all=True))
        self.assertIn("not found", f["fs_edit"](path="d/a.txt", old="zzz", new="y"))
        hits = json.loads(f["fs_search"](pattern="bye"))
        self.assertEqual([(h["path"], h["line"]) for h in hits], [("d/a.txt", 1), ("d/a.txt", 2)])
        hits = json.loads(f["fs_search"](pattern=r"^sec\w+", regex=True))
        self.assertEqual(len(hits), 1)
        self.assertEqual(json.loads(f["fs_list"](path="d"))[0]["path"], "d/a.txt")

    def test_confinement(self):
        for out in (self.f["fs_read"](path="../../etc/passwd"),
                    self.f["fs_write"](path="/etc/x", content="no"),
                    self.f["fs_search"](pattern="root", path="..")):
            self.assertTrue(out.startswith("ERROR"), out)
        os.symlink("/etc", self.ctx.workspace / "link")
        self.assertTrue(self.f["fs_read"](path="link/hostname").startswith("ERROR"))


class DocGenTest(unittest.TestCase):
    def setUp(self):
        self.ctx = make_ctx()
        self.f, _ = handlers(self.ctx)

    def test_pdf_valid_structure_and_text(self):
        from agent.toolkit.docgen import pdf_text
        body = "Line (one) with \\ backslash\n" + "\n".join(f"row {i}" for i in range(120))
        res = json.loads(self.f["pdf_generate"](path="r", title="Report", body=body))
        self.assertEqual(res["path"], "r.pdf")
        data = (self.ctx.workspace / "r.pdf").read_bytes()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        self.assertIn(b"/Count 3", data)  # 121 lines over 3 pages
        txt = pdf_text(data)
        self.assertIn("Line (one) with \\ backslash", txt)
        self.assertIn("row 119", txt)
        # xref offsets point at "N 0 obj"
        xref = int(data.rsplit(b"startxref", 1)[1].split()[0])
        entries = data[xref:].split(b"\n")[3:]
        off = int(entries[0][:10])
        self.assertTrue(data[off:].startswith(b"1 0 obj"))

    def test_docx(self):
        from agent.toolkit.docgen import docx_text
        self.f["docx_generate"](path="n.docx", title="Notes <&>", body="# Head\nplain & text")
        data = (self.ctx.workspace / "n.docx").read_bytes()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.namelist()[0], "[Content_Types].xml")
            for n in z.namelist():
                if n.endswith((".xml", ".rels")):
                    ET.fromstring(z.read(n))
        self.assertEqual(docx_text(data).splitlines(), ["Notes <&>", "Head", "plain & text"])

    def test_xlsx_and_csv(self):
        from agent.toolkit.docgen import xlsx_rows
        rows = [["name", "qty", "price"], ["bee", 3, 1.5], ["a,b", 10, 2]]
        self.f["xlsx_generate"](path="s.xlsx", rows=json.dumps(rows), sheet="Q1/2026")
        data = (self.ctx.workspace / "s.xlsx").read_bytes()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                ET.fromstring(z.read(n))
            self.assertIn('name="Q1_2026"', z.read("xl/workbook.xml").decode())
        self.assertEqual(xlsx_rows(data), rows)
        self.f["csv_generate"](path="s", rows=json.dumps(rows))
        back = list(csv.reader(io.StringIO((self.ctx.workspace / "s.csv").read_text())))
        self.assertEqual(back[2], ["a,b", "10", "2"])
        self.assertIn("rows must be", self.f["csv_generate"](path="x", rows='{"a":1}'))

    def test_xlsx_many_columns(self):
        from agent.toolkit.docgen import _col
        self.assertEqual([_col(0), _col(25), _col(26), _col(701), _col(702)],
                         ["A", "Z", "AA", "ZZ", "AAA"])


if __name__ == "__main__":
    unittest.main()
