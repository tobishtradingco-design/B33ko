"""Specialties: saved, repeatable workflows (prompt templates with {placeholders})."""
import json
import os
import re
import threading
from pathlib import Path


class Specialties:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("SPECIALTIES_FILE", "./data/specialties.json"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _load(self):
        try:
            return json.loads(self.path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def save(self, name, description, template):
        if not re.fullmatch(r"[a-z0-9_-]{1,40}", name):
            raise ValueError("name must be lowercase letters, digits, - or _")
        with self._lock:
            data = self._load()
            data[name] = {"description": description, "template": template}
            self.path.write_text(json.dumps(data, indent=2))

    def get(self, name):
        return self._load().get(name)

    def all(self):
        return self._load()

    def render(self, name, args=None):
        spec = self.get(name)
        if not spec:
            raise KeyError(name)
        args = {k: str(v) for k, v in (args or {}).items()}
        return re.sub(r"\{(\w+)\}", lambda m: args.get(m.group(1), m.group(0)), spec["template"])
