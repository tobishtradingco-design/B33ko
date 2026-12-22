"""Append-only JSONL audit log of MCP lifecycle events and tool executions.

Arguments are never written raw (they can hold personal data); the log keeps the
argument names and a SHA-256 digest so a call can be matched later. Results keep a
short text preview and the isError flag."""
import hashlib
import json
import os
import threading
import time


def digest(obj):
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self, path=None, keep=200):
        self.path = path
        self.keep = keep
        self.recent = []
        self._lock = threading.Lock()

    def record(self, event, **fields):
        row = {"ts": round(time.time(), 3), "event": event}
        row.update(fields)
        with self._lock:
            self.recent.append(row)
            del self.recent[:-self.keep]
            if self.path:
                try:
                    d = os.path.dirname(os.path.abspath(self.path))
                    os.makedirs(d, exist_ok=True)
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row, default=str, ensure_ascii=True) + "\n")
                except OSError:
                    pass  # auditing must never break a tool call; in-memory copy kept
        return row

    def read(self):
        if not self.path or not os.path.exists(self.path):
            return list(self.recent)
        with open(self.path, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
