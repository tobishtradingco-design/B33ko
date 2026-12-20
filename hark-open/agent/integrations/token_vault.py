"""Encrypted-at-rest token storage. Key from HARK_TOKEN_KEY (env only).

Cipher: stdlib only (the `cryptography` package is not a dependency).
  enc_key, mac_key = HKDF-SHA256(HARK_TOKEN_KEY)
  keystream block i = HMAC-SHA256(enc_key, nonce || i)   (PRF in counter mode)
  tag = HMAC-SHA256(mac_key, "HV1" || nonce || ciphertext)  (encrypt-then-MAC)
Blob = base64url("HV1" || nonce(16) || ciphertext || tag(32)).
No key -> refuse to store or read (never falls back to plaintext)."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
from pathlib import Path

from .status import NotConfigured

MAGIC = b"HV1"


class VaultError(Exception):
    pass


def _hkdf(ikm, info, length=32, salt=b"hark-token-vault"):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def _keys(raw):
    if not raw or len(raw) < 16:
        raise NotConfigured("HARK_TOKEN_KEY not configured (need at least 16 characters)")
    ikm = raw.encode() if isinstance(raw, str) else raw
    return _hkdf(ikm, b"enc"), _hkdf(ikm, b"mac")


def _stream(key, nonce, n):
    out = bytearray()
    i = 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def encrypt(plaintext: bytes, raw_key) -> str:
    ek, mk = _keys(raw_key)
    nonce = secrets.token_bytes(16)
    ct = bytes(a ^ b for a, b in zip(plaintext, _stream(ek, nonce, len(plaintext))))
    tag = hmac.new(mk, MAGIC + nonce + ct, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(MAGIC + nonce + ct + tag).decode()


def decrypt(blob: str, raw_key) -> bytes:
    ek, mk = _keys(raw_key)
    try:
        data = base64.urlsafe_b64decode(blob.encode())
    except (ValueError, TypeError):
        raise VaultError("ciphertext is not base64")
    if len(data) < 3 + 16 + 32 or not data.startswith(MAGIC):
        raise VaultError("ciphertext malformed")
    nonce, ct, tag = data[3:19], data[19:-32], data[-32:]
    if not hmac.compare_digest(tag, hmac.new(mk, MAGIC + nonce + ct, hashlib.sha256).digest()):
        raise VaultError("ciphertext failed authentication (wrong key or tampered)")
    return bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct))))


class TokenVault:
    """JSON file of name -> encrypted blob. File mode 0600."""

    def __init__(self, path=None, key=None):
        self.path = Path(path or os.getenv("HARK_TOKEN_STORE", "./data/tokens.enc.json"))
        self._key = key if key is not None else os.getenv("HARK_TOKEN_KEY", "")
        self._lock = threading.Lock()

    def _load(self):
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text())
        except ValueError:
            raise VaultError("token store is corrupt")

    def put(self, name, value: dict):
        blob = encrypt(json.dumps(value).encode(), self._key)
        with self._lock:
            data = self._load()
            data[name] = blob
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(data, f)
            os.replace(tmp, self.path)
            os.chmod(self.path, 0o600)

    def get(self, name):
        with self._lock:
            blob = self._load().get(name)
        if blob is None:
            return None
        return json.loads(decrypt(blob, self._key).decode())

    def delete(self, name):
        with self._lock:
            data = self._load()
            if data.pop(name, None) is None:
                return False
            self.path.write_text(json.dumps(data))
            return True
