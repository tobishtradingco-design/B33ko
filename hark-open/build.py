#!/usr/bin/env python3
"""build.py - offline build check for the Python suite.

  python build.py              run the unittest suite (python -m unittest discover -s tests)
  python build.py --backend    also run a backend smoke: start the HTTP API on an ephemeral
                               127.0.0.1 port with the MOCK provider and temp data dirs,
                               check 401 without token, 200 /api/status, /api/chat reply
  python build.py --backend-only   smoke only (no unittest run)

Exit code 0 only when every selected step passed. All data goes to a temp dir; nothing
is written to hark-open/data or hark-open/workspace. No external service is contacted.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def isolated_env(tmp):
    env = dict(os.environ)
    env.update({"MEMORY_DB": os.path.join(tmp, "memory.sqlite"),
                "PROJECTS_DB": os.path.join(tmp, "projects.sqlite"),
                "SCHEDULER_DB": os.path.join(tmp, "scheduler.sqlite"),
                "HARK_WORKSPACE": os.path.join(tmp, "workspace")})
    return env


def run_tests(verbose=False):
    with tempfile.TemporaryDirectory(prefix="hark-build-") as tmp:
        cmd = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
        if verbose:
            cmd.append("-v")
        print("$ " + " ".join(cmd), flush=True)
        return subprocess.call(cmd, cwd=HERE, env=isolated_env(tmp))


def _direct_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def backend_smoke(out=print):
    """Returns (ok, report). Runs in-process with temp dirs and the mock provider."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    tmp = tempfile.mkdtemp(prefix="hark-smoke-")
    saved = {k: os.environ.get(k) for k in ("MEMORY_DB", "PROJECTS_DB", "SCHEDULER_DB",
                                            "HARK_WORKSPACE", "LLM_PROVIDER", "LLM_FALLBACK",
                                            "HARK_API_TOKEN")}
    for k, v in isolated_env(tmp).items():
        if k in saved:
            os.environ[k] = v
    os.environ["LLM_PROVIDER"] = "mock"
    os.environ.pop("LLM_FALLBACK", None)
    os.environ["HARK_API_TOKEN"] = "smoke-token"
    from http.server import ThreadingHTTPServer
    from agent.web import Backend, make_handler
    report = {}
    srv = None
    try:
        backend = Backend(catalog_path=os.path.join(HERE, "catalog", "catalog.json"))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(backend))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        op = _direct_opener()

        def call(path, body=None, token=True):
            req = urllib.request.Request(base + path, method="POST" if body is not None else "GET",
                                         data=json.dumps(body).encode() if body is not None else None)
            if token:
                req.add_header("Authorization", "Bearer smoke-token")
            req.add_header("Content-Type", "application/json")
            try:
                with op.open(req, timeout=10) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, {}

        report["no_token"] = call("/api/status", token=False)[0]
        code, status = call("/api/status")
        report["status"] = code
        report["provider_chain"] = status.get("provider_chain")
        code, chat = call("/api/chat", {"message": "smoke hello", "project": "smoke"})
        report["chat"] = code
        report["reply"] = (chat.get("reply") or "")[:120]
        code, projs = call("/api/projects")
        report["projects"] = [p["name"] for p in projs.get("projects", [])]
        ok = (report["no_token"] == 401 and report["status"] == 200 and report["chat"] == 200
              and "MOCK" in report["reply"] and "smoke" in report["projects"])
        out(("backend smoke OK (mock provider): " if ok else "backend smoke FAILED: ") +
            json.dumps(report))
        return ok, report
    finally:
        if srv:
            srv.shutdown()
            srv.server_close()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main(argv=None):
    ap = argparse.ArgumentParser(prog="build.py", description=__doc__.split("\n")[0])
    ap.add_argument("--backend", action="store_true", help="also run the backend smoke")
    ap.add_argument("--backend-only", action="store_true", help="run only the backend smoke")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    rc = 0
    if not args.backend_only:
        rc = run_tests(args.verbose)
        print(f"unittest exit code: {rc}")
    if args.backend or args.backend_only:
        ok, _ = backend_smoke()
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == "__main__":
    sys.exit(main())
