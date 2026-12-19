"""Flag-gated website publishing and large-payload object store adapters (G34, G35)."""
import hashlib
import os
from pathlib import Path


def publish_enabled() -> bool:
    return os.getenv("HARK_ENABLE_PUBLISH", "0") == "1"


def publish_site(workspace_dir: Path, source_rel: str, target_dir: str = None):
    if not publish_enabled():
        return {"ok": False, "error": "publishing disabled (set HARK_ENABLE_PUBLISH=1)"}
    src = (workspace_dir / source_rel).resolve()
    if workspace_dir not in src.parents and src != workspace_dir:
        raise ValueError("source path escapes workspace")
    if not src.exists():
        return {"ok": False, "error": f"source not found: {source_rel}"}
    dest_root = Path(target_dir or os.getenv("HARK_PUBLISH_DIR", "") or (workspace_dir / "_published")).resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    target = dest_root / src.name
    target.write_bytes(src.read_bytes())
    return {"ok": True, "published_to": str(target), "bytes": target.stat().st_size, "live_remote": False}


class ObjectStoreAdapter:
    """Stores large payloads in a local object directory (or S3/R2 when wired)."""

    def __init__(self, root_dir=None, backend=None):
        self.backend = backend or os.getenv("HARK_OBJECT_STORE_BACKEND", "local")
        self.root = Path(root_dir or os.getenv("HARK_OBJECT_STORE_DIR", "./data/object_store")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put_bytes(self, key: str, data: bytes):
        safe_key = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(key or "blob"))[:120]
        raw = bytes(data)
        digest = hashlib.sha256(raw).hexdigest()
        obj_path = self.root / f"{safe_key}_{digest[:12]}.bin"
        obj_path.write_bytes(raw)
        return {"key": safe_key, "sha256": digest, "size": len(raw), "path": str(obj_path), "backend": self.backend}

    def get_bytes(self, path_str: str) -> bytes:
        p = Path(path_str).resolve()
        if self.root not in p.parents:
            raise ValueError("object path outside object store root")
        return p.read_bytes()
