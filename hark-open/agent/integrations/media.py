"""Voice, photo and document understanding (G32).

- voice -> Transcriber (OpenAI-compatible POST {base}/audio/transcriptions)
  env HARK_STT_API_KEY, HARK_STT_BASE_URL (default https://api.openai.com/v1),
  HARK_STT_MODEL (default whisper-1). Works with Groq's OpenAI-compatible API too.
- photo -> VisionProvider (OpenAI-compatible chat/completions with an image_url data URI)
  env HARK_VISION_API_KEY, HARK_VISION_BASE_URL, HARK_VISION_MODEL (default gpt-4o-mini).
- document -> local text extraction: .txt/.md/.csv/.json, .docx (zip XML), .pdf
  (stdlib parser for text-layer PDFs; scanned PDFs report "no text layer").
Size limits: voice 20 MB, photo 10 MB, document 10 MB (HARK_MEDIA_MAX_BYTES overrides
the document limit). Never fabricates: unconfigured providers say so."""
import base64
import json
import os
import re
import secrets
import zipfile
import zlib
from io import BytesIO
from xml.etree import ElementTree as ET

from .status import NotConfigured, is_configured
from .transport import default_transport

LIMITS = {"voice": 20 * 1024 * 1024, "photo": 10 * 1024 * 1024, "document": 10 * 1024 * 1024}
MAX_TEXT = 200000


class MediaError(Exception):
    pass


def _limit(kind):
    if kind == "document" and os.getenv("HARK_MEDIA_MAX_BYTES"):
        return int(os.getenv("HARK_MEDIA_MAX_BYTES"))
    return LIMITS[kind]


def multipart(fields, files):
    """fields: {name: str}; files: {name: (filename, bytes, content_type)}."""
    b = "----hark" + secrets.token_hex(12)
    out = BytesIO()
    for k, v in fields.items():
        out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for k, (fn, data, ct) in files.items():
        fn = re.sub(r"[^A-Za-z0-9._-]", "_", fn)[:100]
        out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\n"
                  f"Content-Type: {ct}\r\n\r\n".encode())
        out.write(data)
        out.write(b"\r\n")
    out.write(f"--{b}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={b}"


class Transcriber:
    def __init__(self, api_key=None, base_url=None, model=None, transport=None):
        self.key = api_key or os.getenv("HARK_STT_API_KEY", "")
        self.base = (base_url or os.getenv("HARK_STT_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("HARK_STT_MODEL", "whisper-1")
        self.http = transport or default_transport()

    def transcribe(self, data, filename="voice.ogg", content_type="audio/ogg"):
        if not self.key:
            raise NotConfigured("transcription not configured: set HARK_STT_API_KEY")
        body, ct = multipart({"model": self.model, "response_format": "json"},
                             {"file": (filename, data, content_type)})
        r = self.http("POST", f"{self.base}/audio/transcriptions",
                      {"Authorization": f"Bearer {self.key}", "Content-Type": ct}, body, 120)
        d = r.json() or {}
        if not r.ok:
            raise MediaError(f"transcription HTTP {r.status}: {(d.get('error') or {}).get('message', '')}")
        text = d.get("text")
        if not isinstance(text, str):
            raise MediaError("transcription response had no text")
        return text


class VisionProvider:
    def __init__(self, api_key=None, base_url=None, model=None, transport=None):
        self.key = api_key or os.getenv("HARK_VISION_API_KEY", "")
        self.base = (base_url or os.getenv("HARK_VISION_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("HARK_VISION_MODEL", "gpt-4o-mini")
        self.http = transport or default_transport()

    def describe(self, data, mime="image/jpeg",
                 question="Describe this image. Transcribe any visible text exactly."):
        if not self.key:
            raise NotConfigured("vision not configured: set HARK_VISION_API_KEY")
        uri = f"data:{mime};base64," + base64.b64encode(data).decode()
        body = {"model": self.model, "max_tokens": 800, "messages": [{"role": "user", "content": [
            {"type": "text", "text": question[:2000]},
            {"type": "image_url", "image_url": {"url": uri}}]}]}
        r = self.http("POST", f"{self.base}/chat/completions",
                      {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                      json.dumps(body).encode(), 120)
        d = r.json() or {}
        if not r.ok:
            raise MediaError(f"vision HTTP {r.status}: {(d.get('error') or {}).get('message', '')}")
        try:
            return d["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise MediaError("vision response had no content")


# ---------------- document extraction (local, stdlib) ----------------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_docx(data):
    try:
        z = zipfile.ZipFile(BytesIO(data))
        info = z.getinfo("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise MediaError("not a valid .docx")
    if info.file_size > 50 * 1024 * 1024:
        raise MediaError("docx document.xml too large (zip bomb guard)")
    root = ET.fromstring(z.read(info))
    paras = []
    for p in root.iter(W + "p"):
        parts = []
        for node in p.iter():
            if node.tag == W + "t" and node.text:
                parts.append(node.text)
            elif node.tag == W + "tab":
                parts.append("\t")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        paras.append("".join(parts))
    return "\n".join(paras).strip()


_PDF_ESC = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "(": "(", ")": ")", "\\": "\\"}


def _pdf_string(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n in _PDF_ESC:
                out.append(_PDF_ESC[n])
                i += 2
                continue
            m = re.match(r"[0-7]{1,3}", s[i + 1:])
            if m:
                out.append(chr(int(m.group(), 8)))
                i += 1 + len(m.group())
                continue
            if n in "\r\n":
                i += 2
                continue
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


_TOKEN = re.compile(rb"\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>|\[|\]|T\*|Tj|TJ|Td|TD|Tm|'|\"|ET|BT",
                    re.S)


def _decode_hex(h):
    h = re.sub(rb"\s", b"", h)
    if len(h) % 2:
        h += b"0"
    raw = bytes.fromhex(h.decode())
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    if len(raw) % 2 == 0 and raw[:1] == b"\x00":
        return raw.decode("utf-16-be", "replace")
    return raw.decode("latin-1")


def _text_from_content(content):
    lines, cur, in_arr, arr = [], [], False, []
    for m in _TOKEN.finditer(content):
        t = m.group()
        if t.startswith(b"("):
            s = _pdf_string(t[1:-1].decode("latin-1"))
            (arr if in_arr else cur).append(s)
        elif t.startswith(b"<"):
            s = _decode_hex(t[1:-1])
            (arr if in_arr else cur).append(s)
        elif t == b"[":
            in_arr, arr = True, []
        elif t == b"]":
            in_arr = False
            cur.append("".join(arr))
        elif t in (b"T*", b"Td", b"TD", b"'", b'"', b"ET", b"Tm"):
            if cur:
                lines.append("".join(cur))
                cur = []
    if cur:
        lines.append("".join(cur))
    return "\n".join(x for x in (line.strip() for line in lines) if x)


def extract_pdf(data):
    if not data.startswith(b"%PDF"):
        raise MediaError("not a PDF")
    texts = []
    for m in re.finditer(rb"(?<!end)stream\r?\n", data):
        start = m.end()
        head = data[data.rfind(b"obj", 0, m.start()):m.start()]
        end = data.find(b"endstream", start)
        if end < 0:
            continue
        raw = data[start:end]
        if b"/Subtype /Image" in head or b"/Subtype/Image" in head:
            continue
        if b"FlateDecode" in head:
            try:
                d = zlib.decompressobj()
                raw = d.decompress(raw, 20 * 1024 * 1024)
            except zlib.error:
                continue
        elif b"/Filter" in head:
            continue  # other filters (DCT, LZW, ...) are not text streams we can read
        if b"BT" in raw and (b"Tj" in raw or b"TJ" in raw):
            t = _text_from_content(raw)
            if t:
                texts.append(t)
    return "\n".join(texts).strip()


def extract_text(data, filename):
    name = str(filename or "").lower()
    if name.endswith((".txt", ".md", ".csv", ".json", ".log", ".html", ".xml", ".py")):
        for enc in ("utf-8-sig", "utf-16"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("latin-1")
    if name.endswith(".docx") or data[:2] == b"PK":
        return extract_docx(data)
    if name.endswith(".pdf") or data.startswith(b"%PDF"):
        return extract_pdf(data)
    raise MediaError(f"unsupported document type: {filename} (pdf, docx, txt supported)")


def _image_mime(data):
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


class MediaRouter:
    def __init__(self, transcriber=None, vision=None):
        self.transcriber = transcriber
        self.vision = vision

    def understand(self, kind, data, filename=""):
        """Returns {"ok", "kind", "text", "provider", "note"}; never invents content."""
        if kind not in LIMITS:
            return {"ok": False, "kind": kind, "text": "", "note": f"unsupported kind {kind}"}
        if len(data) > _limit(kind):
            return {"ok": False, "kind": kind, "text": "",
                    "note": f"{kind} over size limit ({len(data)} > {_limit(kind)} bytes)"}
        try:
            if kind == "voice":
                if self.transcriber is None and not is_configured("transcription"):
                    return {"ok": False, "kind": kind, "text": "",
                            "note": "transcription not configured (HARK_STT_API_KEY); audio kept, "
                                    "no transcript produced"}
                t = self.transcriber or Transcriber()
                return {"ok": True, "kind": kind, "provider": t.model,
                        "text": t.transcribe(data, filename or "voice.ogg")[:MAX_TEXT], "note": ""}
            if kind == "photo":
                mime = _image_mime(data)
                if not mime:
                    return {"ok": False, "kind": kind, "text": "", "note": "not a recognised image"}
                if self.vision is None and not is_configured("vision"):
                    return {"ok": False, "kind": kind, "text": "",
                            "note": "vision not configured (HARK_VISION_API_KEY); photo kept, "
                                    "no description produced"}
                v = self.vision or VisionProvider()
                return {"ok": True, "kind": kind, "provider": v.model,
                        "text": v.describe(data, mime)[:MAX_TEXT], "note": ""}
            text = extract_text(data, filename)
            if not text.strip():
                return {"ok": False, "kind": kind, "text": "",
                        "note": "no text layer found (scanned document?); OCR is not available"}
            cut = len(text) > MAX_TEXT
            return {"ok": True, "kind": kind, "provider": "local-extract",
                    "text": text[:MAX_TEXT],
                    "note": f"truncated to {MAX_TEXT} of {len(text)} chars" if cut else ""}
        except (MediaError, NotConfigured) as e:
            return {"ok": False, "kind": kind, "text": "", "note": str(e)}
