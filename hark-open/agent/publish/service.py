"""PublishService: approval-gated publish of a rendered site (G34). Default deny.

  prev = svc.prepare(site_dir, host, project)   # no effect; preview names host, project,
                                                # file count, size and content digest
  token = GATE.approve(prev["preview_id"], by)  # ONLY core, after a human yes
  svc.publish(prev["preview_id"], token)        # GATE.verify (exact params, single use),
                                                # then re-reads the files and re-checks the
                                                # digest; changed content is refused
The bytes that are uploaded are the same in-memory snapshot whose digest was re-checked,
so nothing edited after approval can slip through between check and upload."""
import hashlib
from pathlib import Path

from ..integrations.approval import GATE, ApprovalError
from .hosts import PublishError, check_project, make_host
from .site import SiteSpecError, site_files

ACTION = "site.publish"
MAX_FILES = 2000
MAX_BYTES = 50 * 1024 * 1024


def snapshot(site_dir):
    """[(rel, bytes)] plus the digest, computed exactly like site.site_digest."""
    files = []
    total = 0
    for rel, p in site_files(site_dir):
        data = p.read_bytes()
        total += len(data)
        files.append((rel, data))
        if len(files) > MAX_FILES or total > MAX_BYTES:
            raise PublishError(f"site is over the publish cap ({MAX_FILES} files / "
                               f"{MAX_BYTES // (1024 * 1024)} MB)")
    if not files:
        raise SiteSpecError("site directory has no files")
    h = hashlib.sha256()
    for rel, data in files:
        h.update(rel.encode() + b"\0" + hashlib.sha256(data).hexdigest().encode() + b"\n")
    return files, h.hexdigest(), total


class PublishService:
    def __init__(self, gate=None, transport=None, host_factory=None):
        self.gate = gate or GATE
        self.transport = transport
        self.host_factory = host_factory or (lambda name: make_host(name, self.transport))

    def prepare(self, site_dir, host, project):
        d = Path(site_dir).resolve()
        if not d.is_dir():
            raise PublishError(f"site directory not found: {site_dir}")
        h = self.host_factory(host)
        h.require()  # NotConfigured before anything is offered for approval
        project = check_project(project)
        files, digest, total = snapshot(d)
        params = {"host": h.name, "project": project, "site_dir": str(d), "digest": digest,
                  "files": len(files), "bytes": total}
        summary = (f"Publish {len(files)} files ({total / 1024:.1f} KB) from {d.name} to "
                   f"{h.name} project '{project}' (publicly reachable); "
                   f"content sha256 {digest[:12]}")
        prev = self.gate.prepare(ACTION, params, summary)
        prev.update({"host": h.name, "project": project, "digest": digest,
                     "files": len(files)})
        return prev

    def publish(self, preview_id, approval_token):
        prev = self.gate.get(preview_id)
        if not prev or prev["action"] != ACTION:
            raise ApprovalError("DENIED: unknown or expired preview")
        p = prev["params"]
        host = self.host_factory(p["host"])
        host.require()
        self.gate.verify(approval_token, ACTION, p)  # consumes the token
        files, digest, _ = snapshot(p["site_dir"])
        if digest != p["digest"]:
            raise ApprovalError("DENIED: site content changed after approval "
                                f"(approved {p['digest'][:12]}, now {digest[:12]}); "
                                "prepare and approve again")
        kw = {"site_dir": p["site_dir"]} if host.name == "cloudflare_pages" else {}
        res = host.publish(p["project"], files, **kw)
        res["digest"] = digest
        return res
