#!/usr/bin/env python3
"""Report common web project quality and security signals without modifying files."""
from pathlib import Path
import json
import sys
root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
checks = []
def add(name, ok, detail):
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
pkg = root / "package.json"
if pkg.exists():
    try:
        data = json.loads(pkg.read_text())
        add("package.json parses", True, "valid JSON")
        scripts = data.get("scripts", {})
        for script in ("lint", "test", "build", "typecheck"):
            add(f"npm script: {script}", script in scripts, "present" if script in scripts else "missing")
    except Exception as exc:
        add("package.json parses", False, str(exc))
else:
    add("package.json", False, "not found")
for name in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb"):
    if (root / name).exists():
        add("lockfile", True, name)
        break
else:
    add("lockfile", False, "no recognized lockfile")
env_files = [p.name for p in root.glob(".env*") if p.name not in (".env.example", ".env.sample")]
add("no committed env files", not env_files, ", ".join(env_files) if env_files else "none found")
add("CI configuration",
    any((root / p).exists() for p in (".github/workflows", ".gitlab-ci.yml", "azure-pipelines.yml", ".circleci")),
    "found" if any((root / p).exists() for p in (".github/workflows", ".gitlab-ci.yml", "azure-pipelines.yml", ".circleci")) 
else "none found")
add("README", (root / "README.md").exists(), "found" if (root / "README.md").exists() else "missing")
for item in checks:
    print(("PASS" if item["ok"] else "WARN"), item["check"], "-", item["detail"])
