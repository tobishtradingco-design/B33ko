"""Image generation (provider interface, cost cap) and voice/photo/document understanding."""
import base64
import io
import json
import os
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from agent.integrations import imagegen, media
from agent.integrations.status import NotConfigured
from tests.test_integrations_fakes import FakeTransport, Response, make_ctx, tool_map

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def ledger(budget=10):
    return imagegen.CostLedger(os.path.join(tempfile.mkdtemp(), "l.json"), budget_cents=budget,
                               clock=lambda: 1_800_000_000)


class ImageGenTest(unittest.TestCase):
    def test_openai_provider_and_ledger(self):
        http = FakeTransport([(200, {"data": [{"b64_json": base64.b64encode(PNG_BYTES).decode()}]})])
        out = os.path.join(tempfile.mkdtemp(), "a.png")
        res = imagegen.generate_image("a bee logo", out, provider=imagegen.OpenAIImages(
            "key-test", "gpt-image-1", http), ledger=ledger(), cost_cents=4)
        self.assertEqual(Path(out).read_bytes(), PNG_BYTES)
        self.assertEqual(res["spent_today_cents"], 4)
        self.assertEqual(http.calls[0]["url"], "https://api.openai.com/v1/images/generations")
        self.assertEqual(json.loads(http.calls[0]["body"])["prompt"], "a bee logo")

    def test_cloudflare_binary_and_json(self):
        http = FakeTransport([Response(200, {"content-type": "image/png"}, PNG_BYTES),
                              (200, {"result": {"image": base64.b64encode(PNG_BYTES).decode()}})])
        p = imagegen.CloudflareImages("acc", "tok", "@cf/m", http)
        self.assertEqual(p.generate("x", "512x512"), PNG_BYTES)
        self.assertEqual(p.generate("x", "512x512"), PNG_BYTES)
        self.assertIn("/accounts/acc/ai/run/@cf/m", http.calls[0]["url"])

    def test_budget_cap_refuses_before_call_and_refunds_on_failure(self):
        lg = ledger(budget=5)
        http = FakeTransport([(500, {"error": {"message": "down"}})])
        prov = imagegen.OpenAIImages("key-test", "gpt-image-1", http)
        out = os.path.join(tempfile.mkdtemp(), "a.png")
        with self.assertRaises(imagegen.ImageError):
            imagegen.generate_image("x", out, provider=prov, ledger=lg, cost_cents=4)
        self.assertEqual(lg.spent_today(), 0)  # refunded
        lg.reserve(4)
        with self.assertRaises(imagegen.BudgetExceeded):
            imagegen.generate_image("x", out, provider=prov, ledger=lg, cost_cents=4)
        self.assertEqual(len(http.calls), 1)  # no call when over budget

    def test_validation_and_not_configured(self):
        with self.assertRaises(imagegen.ImageError):
            imagegen.generate_image("x", "/tmp/x.png", size="9x9",
                                    provider=imagegen.OpenAIImages("k", "m", FakeTransport([])),
                                    ledger=ledger())
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "CLOUDFLARE_ACCOUNT_ID": "",
                                          "CLOUDFLARE_API_TOKEN": "", "HARK_IMAGE_PROVIDER": ""}):
            with self.assertRaises(NotConfigured):
                imagegen.pick_provider()

    def test_tool_writes_into_workspace(self):
        http = FakeTransport([(200, {"data": [{"b64_json": base64.b64encode(PNG_BYTES).decode()}]})])
        d = tempfile.mkdtemp()
        env = {"OPENAI_API_KEY": "key-test", "HARK_IMAGE_PROVIDER": "openai",
               "HARK_IMAGE_LEDGER": os.path.join(d, "l.json"), "HARK_IMAGE_BUDGET_CENTS": "50"}
        with mock.patch.dict(os.environ, env):
            ctx = make_ctx(http)
            res = json.loads(tool_map(ctx)["image_generate"](prompt="bee", size="1024x1024"))
        self.assertTrue((ctx.workspace / res["path"]).read_bytes().startswith(b"\x89PNG"))


def make_pdf(text, compress=True):
    content = f"BT /F1 12 Tf 72 712 Td ({text}) Tj T* [(Sec) -20 (ond)] TJ ET".encode()
    body = zlib.compress(content) if compress else content
    filt = b" /Filter /FlateDecode" if compress else b""
    return (b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"4 0 obj << /Length " + str(len(body)).encode() + filt + b" >>\nstream\n" + body +
            b"\nendstream\nendobj\n%%EOF")


def make_docx(paras):
    xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           "<w:body>" + "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paras) +
           "</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


class DocumentTest(unittest.TestCase):
    def test_pdf_flate_and_plain(self):
        self.assertEqual(media.extract_pdf(make_pdf("Invoice total 42")),
                         "Invoice total 42\nSecond")
        self.assertIn("Hello \\(x\\)".replace("\\", ""),
                      media.extract_pdf(make_pdf("Hello \\(x\\)", compress=False)))

    def test_docx_txt_and_unsupported(self):
        self.assertEqual(media.extract_text(make_docx(["One", "Two"]), "a.docx"), "One\nTwo")
        self.assertEqual(media.extract_text("caf\u00e9".encode(), "n.txt"), "caf\u00e9")
        with self.assertRaises(media.MediaError):
            media.extract_text(b"\x00\x01", "x.exe")

    def test_router_limits_and_scanned(self):
        r = media.MediaRouter()
        big = r.understand("document", b"x" * (media.LIMITS["document"] + 1), "a.txt")
        self.assertFalse(big["ok"])
        self.assertIn("size limit", big["note"])
        scanned = b"%PDF-1.4\n1 0 obj << /Subtype /Image /Length 3 >>\nstream\nabc\nendstream\n"
        res = r.understand("document", scanned, "scan.pdf")
        self.assertFalse(res["ok"])
        self.assertIn("OCR", res["note"])
        ok = r.understand("document", make_pdf("Hi"), "a.pdf")
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["provider"], "local-extract")


class VoicePhotoTest(unittest.TestCase):
    def test_transcriber_multipart(self):
        http = FakeTransport([(200, {"text": "buy milk tomorrow"})])
        t = media.Transcriber("key-test", "https://api.groq.com/openai/v1", "whisper-large-v3", http)
        res = media.MediaRouter(transcriber=t).understand("voice", b"OggS....", "v.ogg")
        self.assertEqual(res["text"], "buy milk tomorrow")
        call = http.calls[0]
        self.assertEqual(call["url"], "https://api.groq.com/openai/v1/audio/transcriptions")
        self.assertIn("multipart/form-data; boundary=", call["headers"]["Content-Type"])
        self.assertIn(b'name="model"\r\n\r\nwhisper-large-v3', call["body"])
        self.assertIn(b"OggS....", call["body"])

    def test_vision_data_uri(self):
        http = FakeTransport([(200, {"choices": [{"message": {"content": "A receipt for 12.00"}}]})])
        v = media.VisionProvider("key-test", None, "gpt-4o-mini", http)
        res = media.MediaRouter(vision=v).understand("photo", PNG_BYTES, "p.png")
        self.assertEqual(res["text"], "A receipt for 12.00")
        body = json.loads(http.calls[0]["body"])
        self.assertTrue(body["messages"][0]["content"][1]["image_url"]["url"]
                        .startswith("data:image/png;base64,"))

    def test_unconfigured_never_fakes(self):
        with mock.patch.dict(os.environ, {"HARK_STT_API_KEY": "", "HARK_VISION_API_KEY": ""}):
            r = media.MediaRouter()
            v = r.understand("voice", b"OggS", "v.ogg")
            p = r.understand("photo", PNG_BYTES, "p.png")
        self.assertFalse(v["ok"])
        self.assertEqual(v["text"], "")
        self.assertIn("not configured", v["note"])
        self.assertFalse(p["ok"])
        self.assertFalse(media.MediaRouter().understand("photo", b"notimage", "x.jpg")["ok"])

    def test_tool_and_hook(self):
        ctx = make_ctx(FakeTransport([]))
        (ctx.workspace / "doc.pdf").write_bytes(make_pdf("Quarterly plan"))
        res = json.loads(tool_map(ctx)["media_understand"](path="doc.pdf", kind=""))
        self.assertIn("Quarterly plan", res["text"])
        self.assertIn("ERROR", tool_map(ctx)["media_understand"](path="nope.txt", kind=""))
        self.assertIn("ERROR", tool_map(ctx)["media_understand"](path="../../etc/passwd", kind=""))
        from agent.integrations.telegram_hooks import media_note
        self.assertIn("Extracted text", media_note("document", ctx.workspace / "doc.pdf"))


if __name__ == "__main__":
    unittest.main()
