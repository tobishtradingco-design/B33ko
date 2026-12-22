"""Backwards-compatible env resolution for Telegram allowlist."""
from __future__ import annotations
import logging
import os

log = logging.getLogger("b33ko.env")

CANONICAL = "TELEGRAM_ALLOWED_IDS"
LEGACY = ("TELEGRAM_ALLOWED_USER_IDS", "telegram_ALLOWED_USER_IDS")


def get_allowed_ids_raw() -> str:
    val = os.environ.get(CANONICAL, "").strip()
    if val:
        return val
    for legacy in LEGACY:
        v = os.environ.get(legacy, "").strip()
        if v:
            log.warning("Env var %s is deprecated; use %s", legacy, CANONICAL)
            return v
    return ""


def parse_allowed_ids(raw: str | None = None) -> set[int]:
    raw = raw if raw is not None else get_allowed_ids_raw()
    out: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.add(int(part))
        except ValueError:
            log.warning("Ignoring non-numeric allowlist entry: %r", part)
    return out


def require_allowed_ids() -> set[int]:
    ids = parse_allowed_ids()
    if not ids:
        raise SystemExit(f"{CANONICAL} is empty or missing. Refusing to start (fail-closed).")
    return ids
