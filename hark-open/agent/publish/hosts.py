"""Static-site hosts for G34 publish. Env-only secrets; every call goes through an
injectable transport (agent/integrations/transport.py) so tests run offline.

VercelHost (env VERCEL_TOKEN, optional VERCEL_ORG_ID = team id):
  1. POST https://api.vercel.com/v2/files            one per file, body = raw bytes,
     headers x-vercel-digest: <sha1 hex>, Content-Length (Vercel dedupes by sha1)
  2. POST https://api.vercel.com/v13/deployments     {"name", "files": [{file, sha, size}],
     "projectSettings": {"framework": null}, "target": "production"}
  Result: deployment id, https URL and readyState exactly as Vercel returned them.

CloudflarePagesHost (env CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID), Direct Upload API
as used by wrangler:
  1. GET  /accounts/{a}/pages/projects/{p}/upload-token      -> short-lived JWT
  2. POST /pages/assets/check-missing   {"hashes": [...]}    (Bearer JWT)
  3. POST /pages/assets/upload          [{key, value(base64), metadata, base64: true}]
  4. POST /pages/assets/upsert-hashes   {"hashes": [...]}
  5. POST /accounts/{a}/pages/projects/{p}/deployments  multipart field "manifest"
     = {"/path": hash}
  The asset hash is BLAKE3(base64(content) + extension) as hex, first 32 chars. Python's
  standard library has no BLAKE3, so this needs `pip install blake3`. Without it the host
  refuses and gives the wrangler fallback, which computes the hashes itself:
      CLOUDFLARE_API_TOKEN=... CLOUDFLARE_ACCOUNT_ID=... \
      npx wrangler pages deploy <site_dir> --project-name <project> --branch main
  The project must already exist in Cloudflare Pages (dashboard or `wrangler pages
  project create`).

Status is "configured" / "not configured" from env presence only; nothing here contacts a
host to report status, and no result is labelled live: the host's own state is reported.
"""
import base64
import hashlib
import json
import mimetypes
import os
import re
import secrets
import urllib.parse

from ..integrations.status import NotConfigured
from ..integrations.transport import default_transport

PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,57}[a-z0-9]$|^[a-z0-9]$")
VERCEL_API = "https://api.vercel.com"
CF_API = "https://api.cloudflare.com/client/v4"


class PublishError(Exception):
    pass


def check_project(name):
    name = str(name or "").strip()
    if not PROJECT_RE.match(name):
        raise PublishError("project must be 1-59 chars of a-z, 0-9 and '-' (no leading/"
                           "trailing '-')")
    return name


def _ctype(rel):
    t, _ = mimetypes.guess_type(rel)
    if t and t.startswith("text/") or t in ("application/javascript", "application/json",
                                            "image/svg+xml"):
        return (t or "text/plain") + "; charset=utf-8"
    return t or "application/octet-stream"


class Host:
    name = "host"
    required_env = ()

    def missing(self):
        return [n for n in self.required_env if not self._env(n)]

    def _env(self, n):
        return os.getenv(n, "")

    def status(self):
        miss = self.missing()
        return {"host": self.name, "status": "not configured" if miss else "configured",
                "missing": miss}

    def require(self):
        miss = self.missing()
        if miss:
            raise NotConfigured(f"{self.name} not configured: set " + ", ".join(miss))


class VercelHost(Host):
    name = "vercel"
    required_env = ("VERCEL_TOKEN",)

    def __init__(self, token=None, team_id=None, transport=None):
        self.token = token
        self.team_id = team_id
        self.http = transport or default_transport()

    def _env(self, n):
        if n == "VERCEL_TOKEN" and self.token:
            return self.token
        return os.getenv(n, "")

    def _q(self):
        team = self.team_id if self.team_id is not None else os.getenv("VERCEL_ORG_ID", "")
        return "?" + urllib.parse.urlencode({"teamId": team}) if team.startswith("team_") else ""

    def publish(self, project, files):
        """files: [(relative posix path, bytes)]. Returns the host's deployment record."""
        self.require()
        project = check_project(project)
        tok = self._env("VERCEL_TOKEN")
        auth = {"Authorization": f"Bearer {tok}"}
        manifest = []
        for rel, data in files:
            sha = hashlib.sha1(data).hexdigest()
            r = self.http("POST", f"{VERCEL_API}/v2/files{self._q()}",
                          {**auth, "Content-Type": "application/octet-stream",
                           "x-vercel-digest": sha, "Content-Length": str(len(data))}, data, 60)
            if not r.ok:
                raise PublishError(f"Vercel file upload {rel} HTTP {r.status}: "
                                   f"{_err(r)}")
            manifest.append({"file": rel, "sha": sha, "size": len(data)})
        body = {"name": project, "files": manifest, "target": "production",
                "projectSettings": {"framework": None}}
        r = self.http("POST", f"{VERCEL_API}/v13/deployments{self._q()}",
                      {**auth, "Content-Type": "application/json"},
                      json.dumps(body).encode(), 60)
        d = r.json() or {}
        if not r.ok:
            raise PublishError(f"Vercel deployment HTTP {r.status}: {_err(r)}")
        url = d.get("url") or ""
        return {"host": "vercel", "project": project, "deployment_id": d.get("id"),
                "url": ("https://" + url) if url and not url.startswith("http") else url,
                "state": d.get("readyState") or d.get("status") or "unknown",
                "files": len(manifest)}


def _err(r):
    d = r.json()
    if isinstance(d, dict):
        e = d.get("error")
        if isinstance(e, dict):
            return str(e.get("message") or e.get("code") or "")[:200]
        errs = d.get("errors")
        if isinstance(errs, list) and errs:
            return str(errs[0].get("message", ""))[:200]
    return r.text()[:200]


def blake3_hasher():
    """The BLAKE3 hex function, or None when the optional `blake3` package is absent."""
    try:
        from blake3 import blake3  # optional dependency
    except ImportError:
        return None
    return lambda b: blake3(b).hexdigest()


def pages_hash(data, rel, hexfn):
    ext = rel.rpartition(".")[2] if "." in rel.rpartition("/")[2] else ""
    return hexfn(base64.b64encode(data) + ext.encode())[:32]


def _multipart(fields):
    boundary = "hark" + secrets.token_hex(12)
    out = b""
    for k, v in fields.items():
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n"
                .encode() + v.encode() + b"\r\n")
    out += f"--{boundary}--\r\n".encode()
    return out, f"multipart/form-data; boundary={boundary}"


class CloudflarePagesHost(Host):
    name = "cloudflare_pages"
    required_env = ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")

    def __init__(self, token=None, account_id=None, transport=None, hasher=None):
        self.token = token
        self.account_id = account_id
        self.http = transport or default_transport()
        self.hasher = hasher

    def _env(self, n):
        if n == "CLOUDFLARE_API_TOKEN" and self.token:
            return self.token
        if n == "CLOUDFLARE_ACCOUNT_ID" and self.account_id:
            return self.account_id
        return os.getenv(n, "")

    @staticmethod
    def wrangler_command(site_dir, project):
        return (f"npx wrangler pages deploy {site_dir} --project-name {project} "
                "--branch main")

    def _call(self, method, url, bearer, body=None, ctype="application/json"):
        headers = {"Authorization": f"Bearer {bearer}"}
        if body is not None:
            headers["Content-Type"] = ctype
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
        r = self.http(method, url, headers, body, 60)
        d = r.json()
        if not r.ok or not isinstance(d, dict) or d.get("success") is False:
            raise PublishError(f"Cloudflare {url.rsplit('/', 2)[-2:]} HTTP {r.status}: "
                               f"{_err(r)}")
        return d.get("result")

    def publish(self, project, files, site_dir="<site_dir>"):
        self.require()
        project = check_project(project)
        hexfn = self.hasher or blake3_hasher()
        if hexfn is None:
            raise PublishError(
                "Cloudflare Pages direct upload needs BLAKE3 asset hashes and the `blake3` "
                "package is not installed (pip install blake3). Fallback: "
                + self.wrangler_command(site_dir, project)
                + " with CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID in the environment.")
        acct = urllib.parse.quote(self._env("CLOUDFLARE_ACCOUNT_ID"), safe="")
        api_tok = self._env("CLOUDFLARE_API_TOKEN")
        base = f"{CF_API}/accounts/{acct}/pages/projects/{project}"
        jwt = (self._call("GET", base + "/upload-token", api_tok) or {}).get("jwt")
        if not jwt:
            raise PublishError("Cloudflare returned no upload token")
        assets = {}
        manifest = {}
        for rel, data in files:
            h = pages_hash(data, rel, hexfn)
            assets[h] = (rel, data)
            manifest["/" + rel] = h
        missing = self._call("POST", f"{CF_API}/pages/assets/check-missing", jwt,
                             {"hashes": sorted(assets)}) or []
        batch, size = [], 0
        for h in missing:
            if h not in assets:
                continue
            rel, data = assets[h]
            item = {"key": h, "value": base64.b64encode(data).decode(), "base64": True,
                    "metadata": {"contentType": _ctype(rel)}}
            batch.append(item)
            size += len(item["value"])
            if len(batch) >= 50 or size > 20 * 1024 * 1024:
                self._call("POST", f"{CF_API}/pages/assets/upload", jwt, batch)
                batch, size = [], 0
        if batch:
            self._call("POST", f"{CF_API}/pages/assets/upload", jwt, batch)
        self._call("POST", f"{CF_API}/pages/assets/upsert-hashes", jwt,
                   {"hashes": sorted(assets)})
        body, ctype = _multipart({"manifest": json.dumps(manifest, sort_keys=True)})
        d = self._call("POST", base + "/deployments", api_tok, body, ctype) or {}
        stage = (d.get("latest_stage") or {})
        return {"host": "cloudflare_pages", "project": project, "deployment_id": d.get("id"),
                "url": d.get("url") or "",
                "state": f"{stage.get('name', 'unknown')}:{stage.get('status', 'unknown')}",
                "files": len(manifest), "uploaded": len(missing)}


HOSTS = {"vercel": VercelHost, "cloudflare_pages": CloudflarePagesHost}


def make_host(name, transport=None, **kw):
    cls = HOSTS.get(str(name or "").strip().lower().replace("-", "_"))
    if cls is None:
        raise PublishError("host must be one of: " + ", ".join(sorted(HOSTS)))
    return cls(transport=transport, **kw)


def status_all():
    return {n: cls().status() for n, cls in HOSTS.items()}
