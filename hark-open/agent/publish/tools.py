"""Agent tools for G34: site_build, site_preview, site_publish (approval-gated).

Sites live in the workspace under sites/<name>/ (ctx.confine, no escape).
site_publish follows the token-gated pattern of agent/integrations/tools.py:
prepare() returns a preview (host, project, file count, digest) with no effect; core asks
the human and, only on a yes, mints the single-use token and calls execute(). Called
directly (no core), site_publish is denied. Registered by agent/tools/registry.py
(`from ..publish import tools as publish_tools`)."""
import json
import re

from ..integrations.approval import GATE, ApprovalError
from ..integrations.status import NotConfigured
from .hosts import PublishError, status_all
from .site import SiteSpecError, render_site

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _err(e):
    if isinstance(e, NotConfigured):
        return f"NOT CONFIGURED: {e}"
    if isinstance(e, ApprovalError):
        return str(e) if str(e).startswith("DENIED") else f"DENIED: {e}"
    return f"ERROR: {e}"


def tools(ctx):
    from ..tools.registry import tool
    from .service import PublishService

    gate = getattr(ctx, "approval_gate", None) or GATE
    http = getattr(ctx, "integration_transport", None)
    previews = {}  # name -> PreviewServer (one per site)

    def site_dir(name):
        name = str(name or "").strip()
        if not NAME_RE.match(name):
            raise SiteSpecError("site name must be a lowercase slug (a-z, 0-9, '-')")
        return ctx.confine(f"sites/{name}")

    def service():
        return getattr(ctx, "publish_service", None) or PublishService(gate=gate,
                                                                       transport=http)

    def safe(fn):
        def wrapped(**kw):
            try:
                out = fn(**kw)
                return out if isinstance(out, str) else json.dumps(out, default=str)
            except (SiteSpecError, PublishError, NotConfigured, ApprovalError, OSError,
                    ValueError, TypeError) as e:
                return _err(e)
        wrapped.__name__ = fn.__name__
        return wrapped

    def site_build(name, spec):
        """spec: JSON object (or JSON string) in the agent/publish/site.py format."""
        if isinstance(spec, str):
            try:
                spec = json.loads(spec)
            except ValueError as e:
                raise SiteSpecError(f"spec is not valid JSON: {e}")
        out = render_site(spec, site_dir(name))
        return {"site": name, "files": out["files"], "digest": out["digest"],
                "next": "site_preview to look at it locally; site_publish to go public "
                        "(needs the user's approval)."}

    def site_preview(name):
        d = site_dir(name)
        old = previews.pop(name, None)
        if old:
            old.stop()
        from .preview import start_preview
        srv = start_preview(d)
        previews[name] = srv
        return {"site": name, "url": srv.url, "note": "local only (127.0.0.1)"}

    def site_publish_status():
        return status_all()

    # ---- gated publish ----
    def publish_prepare(name, host, project):
        try:
            return service().prepare(site_dir(name), host, project)
        except Exception as e:  # preview step: any failure becomes a string, no approval
            return _err(e)

    def publish_execute(preview_id, approval_token, **_):
        try:
            return json.dumps(service().publish(preview_id, approval_token), default=str)
        except Exception as e:
            return _err(e)

    def publish_direct(**kw):
        prev = publish_prepare(**kw)
        if isinstance(prev, dict) and prev.get("preview_id"):
            return "DENIED: approval token required (default deny)"
        return prev
    publish_direct.__name__ = "site_publish"

    s = {"type": "string"}
    return [
        tool("site_build", "Render a static website from a JSON spec into workspace "
             "sites/<name>/ (escaped text, https/mailto links only).",
             {"name": s, "spec": s}, safe(site_build)),
        tool("site_preview", "Serve sites/<name>/ on 127.0.0.1 at a free port; returns the URL.",
             {"name": s}, safe(site_preview)),
        tool("site_publish_status", "Publish hosts: configured / not configured (env only).",
             {}, safe(site_publish_status)),
        tool("site_publish", "Publish sites/<name>/ to a public host (vercel or "
             "cloudflare_pages) under a project name. Needs the user's approval; the "
             "approved content digest is re-checked before upload.",
             {"name": s, "host": s, "project": s}, publish_direct, needs_approval=True,
             prepare=publish_prepare, execute=publish_execute, gate=gate),
    ]
