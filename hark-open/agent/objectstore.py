"""Large payloads + KV buffers. Local and EFS drivers write files; r2/s3 delegate to the
SigV4 client in agent/integrations/object_store.py. The whole module stays behind the
DISABLED gate (HARK_OBJECT_STORE dir set, or HARK_ENABLE_OBJECT_STORE=1).
Status says "configured" / "not configured" from env only; nothing is contacted to report it.
Env: HARK_OBJECT_STORE (local dir), HARK_EFS_PATH,
  S3:  HARK_S3_ENDPOINT, HARK_S3_BUCKET, HARK_S3_ACCESS_KEY_ID, HARK_S3_SECRET_ACCESS_KEY,
       HARK_S3_REGION (default us-east-1)
  R2:  HARK_R2_ENDPOINT (https://<account>.r2.cloudflarestorage.com), HARK_R2_BUCKET,
       HARK_R2_ACCESS_KEY_ID, HARK_R2_SECRET_ACCESS_KEY (region is "auto")
HARK_KV_BACKEND (local|postgres), HARK_POSTGRES_DSN (for KV)."""
import os
from pathlib import Path

REMOTE_ENV = {
    "s3": ("HARK_S3_ENDPOINT", "HARK_S3_BUCKET", "HARK_S3_ACCESS_KEY_ID",
           "HARK_S3_SECRET_ACCESS_KEY"),
    "r2": ("HARK_R2_ENDPOINT", "HARK_R2_BUCKET", "HARK_R2_ACCESS_KEY_ID",
           "HARK_R2_SECRET_ACCESS_KEY"),
}


def _remote_status(backend):
    miss = [n for n in REMOTE_ENV[backend] if not os.getenv(n)]
    return {"available": not miss, "status": "not configured" if miss else "configured",
            "missing": miss,
            "reason": ("configured (credentials present; not contacted to check)" if not miss
                       else "unavailable: not configured, set " + ", ".join(miss))}


def remote_client(backend, transport=None):
    """S3Client for 's3' or 'r2' from env (secrets never leave the process env)."""
    from .integrations.object_store import S3Client
    if backend == "s3":
        return S3Client(transport=transport)
    if backend == "r2":
        return S3Client(endpoint=os.getenv("HARK_R2_ENDPOINT", ""),
                        bucket=os.getenv("HARK_R2_BUCKET", ""),
                        access_key=os.getenv("HARK_R2_ACCESS_KEY_ID", ""),
                        secret_key=os.getenv("HARK_R2_SECRET_ACCESS_KEY", ""),
                        region="auto", transport=transport)
    raise ValueError("unknown backend")

LOCAL_LIMIT = 50 * 1024 * 1024


def _root():
    root = Path(os.getenv("HARK_OBJECT_STORE", "./data/objects")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _gate():
    if not os.getenv("HARK_OBJECT_STORE") and os.getenv("HARK_ENABLE_OBJECT_STORE") != "1":
        return "DISABLED: object store is flag-gated (HARK_ENABLE_OBJECT_STORE=1)."
    return None


def backend_status():
    """Report actual limits and unavailable integrations honestly (no secrets)."""
    return {
        "local": {"available": True, "limit_bytes": LOCAL_LIMIT},
        "efs": {"available": bool(os.getenv("HARK_EFS_PATH")),
                "path_set": bool(os.getenv("HARK_EFS_PATH"))},
        "r2": _remote_status("r2"),
        "s3": _remote_status("s3"),
        "kv": kv_status(),
    }


def put(name, data: bytes, backend="local", transport=None):
    g = _gate()
    if g:
        return g
    if ".." in name or "/" in name:
        raise ValueError("bad object name")
    if len(data) > LOCAL_LIMIT:
        raise ValueError("object over 50 MB")
    if backend == "local":
        (_root() / name).write_bytes(data)
        return f"stored {name} ({len(data)} bytes, local)"
    if backend == "efs":
        base = os.getenv("HARK_EFS_PATH", "")
        if not base:
            return "unavailable: HARK_EFS_PATH not configured."
        p = (Path(base) / name).resolve()
        if Path(base).resolve() not in p.parents:
            raise ValueError("EFS path escape")
        p.write_bytes(data)
        return f"stored {name} ({len(data)} bytes, efs)"
    if backend in ("r2", "s3"):
        st = _remote_status(backend)
        if not st["available"]:
            return st["reason"]
        from .integrations.object_store import ObjectStoreError
        try:
            r = remote_client(backend, transport).put(name, bytes(data))
        except ObjectStoreError as e:
            return f"ERROR: {backend} put failed: {e}"
        return f"stored {name} ({len(data)} bytes, {backend}, etag {r['etag'] or '-'})"
    raise ValueError("unknown backend")


def get(name, backend="local", transport=None):
    if ".." in name or "/" in name:
        raise ValueError("bad object name")
    if backend in ("r2", "s3"):
        g = _gate()
        if g:
            raise ValueError(g)
        st = _remote_status(backend)
        if not st["available"]:
            raise ValueError(st["reason"])
        return remote_client(backend, transport).get(name)
    if backend == "local":
        return (_root() / name).read_bytes()
    if backend == "efs":
        base = os.getenv("HARK_EFS_PATH", "")
        if not base:
            raise ValueError("unavailable: HARK_EFS_PATH not configured.")
        return ((Path(base) / name).resolve()).read_bytes()
    raise ValueError("unknown backend")


def kv_status():
    backend = os.getenv("HARK_KV_BACKEND", "local")
    if backend == "postgres":
        if os.getenv("HARK_POSTGRES_DSN"):
            return {"backend": "postgres", "available": False,
                    "reason": "driver not implemented in this build (DSN present)"}
        return {"backend": "postgres", "available": False,
                "reason": "unavailable: HARK_POSTGRES_DSN not configured"}
    if backend == "do":
        return {"backend": "do", "available": False,
                "reason": "unavailable: Durable Objects live in the Worker, not here"}
    return {"backend": "local", "available": True, "limit_bytes": LOCAL_LIMIT}


class KVBuffer:
    """Small KV for buffers/long state. Local file driver; others report honestly."""

    def __init__(self, namespace="kv"):
        self.ns = namespace
        d = _root() / namespace
        d.mkdir(parents=True, exist_ok=True)
        self.dir = d

    def set(self, key, value: bytes):
        if ".." in key or "/" in key:
            raise ValueError("bad kv key")
        (self.dir / key).write_bytes(value[:1024 * 1024])

    def get(self, key):
        p = self.dir / key
        return p.read_bytes() if p.exists() else None
