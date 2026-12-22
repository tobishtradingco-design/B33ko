"""AI models family: embeddings and text-to-speech behind provider interfaces, and a
vector store in SQLite (cosine similarity over stored embeddings, pure Python).

Embeddings provider (HARK_EMBED_PROVIDER=openai|local, default: openai when a key is
set, else local):
  openai  OpenAI-compatible POST {base}/embeddings
          key HARK_EMBED_API_KEY (or OPENAI_API_KEY), base HARK_EMBED_BASE_URL
          (default https://api.openai.com/v1), model HARK_EMBED_MODEL
          (default text-embedding-3-small)
  local   deterministic hashed bag-of-words (agent.vector_memory.embed), offline.
TTS provider: OpenAI-compatible POST {base}/audio/speech
  key HARK_TTS_API_KEY (or OPENAI_API_KEY), base HARK_TTS_BASE_URL, model
  HARK_TTS_MODEL (default gpt-4o-mini-tts), voice HARK_TTS_VOICE (default alloy)."""
import json
import math
import os
import time

from ..integrations.status import NotConfigured
from ..integrations.transport import default_transport
from .common import I, S, Db, mk

LOCAL_DIM = 256


class EmbeddingProvider:
    name = "base"

    def embed(self, texts):  # -> list[list[float]]
        raise NotImplementedError


class LocalHashEmbeddings(EmbeddingProvider):
    name = "local"

    def embed(self, texts):
        from ..vector_memory import DIM, embed
        out = []
        for t in texts:
            v = [0.0] * DIM
            for k, x in embed(t).items():
                v[k] = x
            out.append(v)
        return out


class OpenAICompatibleEmbeddings(EmbeddingProvider):
    name = "openai"

    def __init__(self, api_key=None, base_url=None, model=None, transport=None):
        self.key = api_key or os.getenv("HARK_EMBED_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        self.base = (base_url or os.getenv("HARK_EMBED_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("HARK_EMBED_MODEL", "text-embedding-3-small")
        self.http = transport or default_transport()

    def embed(self, texts):
        if not self.key:
            raise NotConfigured("embeddings not configured: set HARK_EMBED_API_KEY or OPENAI_API_KEY")
        body = json.dumps({"model": self.model, "input": list(texts)}).encode()
        r = self.http("POST", self.base + "/embeddings",
                      {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                      body, 30)
        data = r.json() or {}
        if not r.ok:
            raise RuntimeError(f"embeddings HTTP {r.status}: "
                               f"{(data.get('error') or {}).get('message', '')[:200]}")
        items = sorted(data.get("data") or [], key=lambda d: d.get("index", 0))
        if len(items) != len(texts):
            raise RuntimeError("embeddings response size mismatch")
        return [[float(x) for x in d["embedding"]] for d in items]


def pick_embeddings(transport=None):
    want = os.getenv("HARK_EMBED_PROVIDER", "").lower()
    has_key = bool(os.getenv("HARK_EMBED_API_KEY") or os.getenv("OPENAI_API_KEY"))
    if want == "local" or (not want and not has_key):
        return LocalHashEmbeddings()
    return OpenAICompatibleEmbeddings(transport=transport)


class TTSProvider:
    name = "base"

    def speak(self, text, voice=None, fmt="mp3"):  # -> bytes
        raise NotImplementedError


class OpenAICompatibleTTS(TTSProvider):
    name = "openai"
    FORMATS = {"mp3", "wav", "opus", "aac", "flac"}

    def __init__(self, api_key=None, base_url=None, model=None, transport=None):
        self.key = api_key or os.getenv("HARK_TTS_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        self.base = (base_url or os.getenv("HARK_TTS_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("HARK_TTS_MODEL", "gpt-4o-mini-tts")
        self.http = transport or default_transport()

    def speak(self, text, voice=None, fmt="mp3"):
        if not self.key:
            raise NotConfigured("TTS not configured: set HARK_TTS_API_KEY or OPENAI_API_KEY")
        if fmt not in self.FORMATS:
            raise ValueError(f"format must be one of {sorted(self.FORMATS)}")
        text = str(text or "").strip()
        if not text or len(text) > 4096:
            raise ValueError("text must be 1..4096 characters")
        body = json.dumps({"model": self.model, "input": text,
                           "voice": voice or os.getenv("HARK_TTS_VOICE", "alloy"),
                           "response_format": fmt}).encode()
        r = self.http("POST", self.base + "/audio/speech",
                      {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                      body, 60)
        if not r.ok:
            raise RuntimeError(f"TTS HTTP {r.status}: {r.text()[:200]}")
        if not r.body:
            raise RuntimeError("TTS returned no audio")
        return bytes(r.body)


def cosine(a, b):
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class VectorStore:
    """Embeddings stored as JSON in the app's SQLite; brute-force cosine search."""

    def __init__(self, ctx, provider=None, clock=time.time):
        self.db = Db(ctx)
        self.provider = provider
        self.clock = clock
        self.db.execute("""CREATE TABLE IF NOT EXISTS vectors(
            id INTEGER PRIMARY KEY AUTOINCREMENT, namespace TEXT NOT NULL DEFAULT 'default',
            doc_key TEXT NOT NULL, text TEXT NOT NULL, provider TEXT NOT NULL,
            dim INTEGER NOT NULL, vec TEXT NOT NULL, meta TEXT DEFAULT '{}', ts REAL NOT NULL,
            UNIQUE(namespace, doc_key))""", commit=True)

    def _prov(self):
        return self.provider or pick_embeddings()

    def upsert(self, namespace, doc_key, text, meta=None):
        p = self._prov()
        vec = p.embed([text])[0]
        self.db.execute(
            "INSERT INTO vectors(namespace, doc_key, text, provider, dim, vec, meta, ts) "
            "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(namespace, doc_key) DO UPDATE SET "
            "text=excluded.text, provider=excluded.provider, dim=excluded.dim, "
            "vec=excluded.vec, meta=excluded.meta, ts=excluded.ts",
            (namespace or "default", str(doc_key), str(text)[:20000], p.name, len(vec),
             json.dumps(vec), json.dumps(meta or {}), self.clock()), commit=True)
        return {"namespace": namespace or "default", "doc_key": str(doc_key),
                "provider": p.name, "dim": len(vec)}

    def search(self, namespace, query, k=5):
        p = self._prov()
        q = p.embed([query])[0]
        rows, _ = self.db.execute(
            "SELECT doc_key, text, vec, meta FROM vectors WHERE namespace=? AND provider=? AND dim=?",
            (namespace or "default", p.name, len(q)))
        scored = [(cosine(q, json.loads(r["vec"])), r) for r in rows]
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"doc_key": r["doc_key"], "score": round(s, 6), "text": r["text"][:500],
                 "meta": json.loads(r["meta"] or "{}")}
                for s, r in scored[:max(1, min(int(k), 100))]]

    def delete(self, namespace, doc_key):
        _, cur = self.db.execute("DELETE FROM vectors WHERE namespace=? AND doc_key=?",
                                 (namespace or "default", str(doc_key)), commit=True)
        return {"deleted": cur.rowcount}


def tools(ctx):
    http = getattr(ctx, "integration_transport", None)

    def store():
        return VectorStore(ctx, provider=pick_embeddings(transport=http))

    def embed_text(text):
        p = pick_embeddings(transport=http)
        v = p.embed([text])[0]
        return {"provider": p.name, "dim": len(v), "preview": [round(x, 5) for x in v[:8]]}

    def vector_upsert(doc_key, text, namespace="default", meta="{}"):
        m = json.loads(meta) if isinstance(meta, str) and meta else (meta or {})
        return store().upsert(namespace, doc_key, text, m)

    def vector_search(query, namespace="default", k=5):
        return store().search(namespace, query, k)

    def vector_delete(doc_key, namespace="default"):
        return store().delete(namespace, doc_key)

    def tts_speak(text, path="", voice="", fmt="mp3"):
        audio = OpenAICompatibleTTS(transport=http).speak(text, voice or None, fmt)
        name = path or f"speech-{int(time.time() * 1000)}.{fmt}"
        p = ctx.confine(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(audio)
        return {"path": str(p.relative_to(ctx.workspace)), "bytes": len(audio)}

    A = "ai"
    return [
        mk("embed_text", "Embed text with the configured provider (local fallback).",
           {"text": S}, embed_text, A, "read"),
        mk("vector_upsert", "Store a document embedding in the SQLite vector store.",
           {"doc_key": S, "text": S, "namespace": S, "meta": S}, vector_upsert, A, "write"),
        mk("vector_search", "Cosine-similarity search over stored embeddings.",
           {"query": S, "namespace": S, "k": I}, vector_search, A, "read"),
        mk("vector_delete", "Remove one document from the vector store.",
           {"doc_key": S, "namespace": S}, vector_delete, A, "write"),
        mk("tts_speak", "Text-to-speech to a workspace audio file (OpenAI-compatible).",
           {"text": S, "path": S, "voice": S, "fmt": S}, tts_speak, A, "external",
           env_any=[["HARK_TTS_API_KEY", "OPENAI_API_KEY"]]),
    ]
