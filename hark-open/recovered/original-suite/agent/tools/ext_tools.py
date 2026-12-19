"""Extended tools: github_read, skydive_inspect, cron_add, queue_add, and flag-
 gated stripe_order."""
import json
import os
from urllib.parse import urlparse
from ..jobs import JobStore
from . import netsafe
from .context import tool


def tools(ctx):
    jobs = ctx.jobs or JobStore()

    def github_read(repo, path="", ref="main", max_chars=6000):
        repo = str(repo or "").strip().strip("/")
        if "/" not in repo or len(repo.split("/")) != 2:
            return "ERROR: repo must be in 'owner/name' format"
        clean_path = str(path or "").lstrip("/")
        if ".." in clean_path.split("/"):
            return "ERROR: path traversal not allowed"
        api_url = (
             f"https://api.github.com/repos/{repo}/contents/{clean_path}?ref= {ref}"
            if clean_path
            else f"https://api.github.com/repos/{repo}"
         )
        parsed = urlparse(api_url)
        if parsed.hostname != "api.github.com":
            return "ERROR: host not allowed for github_read"
        try:
            _, body = netsafe.fetch_raw(api_url, timeout=15)
            data = json.loads(body)
            if isinstance(data, dict) and data.get("message") and "name" not in data and "full_name" not in data:
                return f"ERROR: GitHub API: {data.get('message')}"
            rendered = json.dumps(data, indent=2) if not isinstance(data, str) else data
            return (
                 f"[UNTRUSTED GITHUB DATA from {repo}@{ref}:{clean_path or '/'}]\n"
                 f"{rendered[:int(max_chars)]}\n[END GITHUB DATA]"
             )
        except Exception as exc:
            return f"ERROR: github_read failed: {exc}"

    def skydive_inspect(target, query="topology"):
        skydive_url = os.getenv("SKYDIVE_URL", "").strip()
        if not skydive_url:
            return "ERROR: SKYDIVE_URL plugin adapter is not configured"
        try:
            if os.getenv("HARK_PLUGINS_PUBLIC_ONLY") == "1":
                netsafe.check_url(skydive_url)
            endpoint = skydive_url.rstrip("/") + "/inspect"
            _, raw = netsafe.fetch_raw(endpoint, timeout=15) if os.getenv("SKYDIVE_METHOD") == "GET" else ("", "")
            if raw:
                return f"[UNTRUSTED SKYDIVE DATA]\n{raw[:6000]}\n[END SKYDIVE DATA]"
            # Use POST via plugins client helper
            from ..plugins import _post, _headers

            body, _ = _post(
                endpoint,
                {"target": target, "query": query},
                _headers({"auth_env": "SKYDIVE_TOKEN"}),
                timeout=15,
            )
            return f"[UNTRUSTED SKYDIVE DATA]\n{body[:6000]}\n[END SKYDIVE DATA]"
        except Exception as exc:
            return f"ERROR: skydive_inspect failed: {exc}"
    def cron_add(task, schedule):
        jid = jobs.add(task, schedule=schedule, status="queued", run_immediately=False)
        return f"scheduled job #{jid} ({schedule}): {task}"

    def queue_add(task, schedule=""):
        jid = jobs.add(task, schedule=schedule, status="queued", run_immediately=True)
        return f"queued job #{jid}: {task}"

    def stripe_order(item, amount_cents, currency="usd", payee="merchant"):
        if os.getenv("HARK_ENABLE_PAYMENTS", "0") != "1":
            return "ERROR: Stripe payments disabled (set HARK_ENABLE_PAYMENTS=1)"
        if not os.getenv("STRIPE_API_KEY"):
            return "ERROR: STRIPE_API_KEY not configured"
        amt = int(amount_cents)
        if amt <= 0:
            return "ERROR: amount_cents must be positive"
        # Live external Stripe charge is not executed in offline sandbox without verified live API endpoint
        return (
            f"Prepared order for {item} ({amt} {currency.upper()}) to payee '{payee}' "
            "(live Stripe network call skipped in offline mode)."
        )

    s = {"type": "string"}
    out_tools = [
        tool(
            "github_read",
            "Read public GitHub repository metadata or file contents (read-only, SSRF-guarded).",
            {"repo": s, "path": s, "ref": s, "max_chars": {"type": "integer"}},
            ["repo"],
            github_read,
            needs_approval=False,
        ),
        tool(
            "skydive_inspect",
            "Inspect a target via configured Skydive plugin adapter, or report clear configuration error.",
            {"target": s, "query": s},
            ["target"],
            skydive_inspect,
            needs_approval=True,
        ),
        tool(
            "cron_add",
            "Add a recurring or scheduled job to the persistent job store.",
             {"task": s, "schedule": s},
             ["task", "schedule"],
             cron_add,
             needs_approval=False,
         ),
         tool(
              "queue_add",
              "Add a task to the execution queue and return queued status.",
              {"task": s, "schedule": s},
              ["task"],
              queue_add,
              needs_approval=False,
         ),
         tool(
              "stripe_order",
              "Flag-gated order/payment action requiring explicit user approval showing amount and payee.",
              {"item": s, "amount_cents": {"type": "integer"}, "currency": s,
 "payee": s},
              ["item", "amount_cents", "payee"],
              stripe_order,
              needs_approval=True,
         ),
     ]
    return out_tools
