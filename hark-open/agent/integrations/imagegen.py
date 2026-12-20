"""Image generation for the design subagent (G10). No approval; cost-capped.

Providers (pick with HARK_IMAGE_PROVIDER=openai|cloudflare, else first configured):
  openai     OPENAI_API_KEY, HARK_IMAGE_MODEL (default gpt-image-1)
  cloudflare CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN,
             HARK_CF_IMAGE_MODEL (default @cf/stabilityai/stable-diffusion-xl-base-1.0)
Cost cap: HARK_IMAGE_BUDGET_CENTS per UTC day (default 100), per-image estimate
HARK_IMAGE_COST_CENTS (default openai 4, cloudflare 1). Ledger: HARK_IMAGE_LEDGER
(default ./data/image_ledger.json). Over budget -> refused before any call."""
import base64
import json
import os
import threading
import time
from pathlib import Path

from .status import NotConfigured, is_configured, status_of
from .transport import default_transport

DEFAULT_COST = {"openai": 4, "cloudflare": 1}
SIZES = {"1024x1024", "1024x1536", "1536x1024", "512x512", "256x256"}
PNG = b"\x89PNG\r\n\x1a\n"


class ImageError(Exception):
    pass


class BudgetExceeded(ImageError):
    pass


class CostLedger:
    def __init__(self, path=None, budget_cents=None, clock=time.time):
        self.path = Path(path or os.getenv("HARK_IMAGE_LEDGER", "./data/image_ledger.json"))
        self.budget = int(budget_cents if budget_cents is not None
                          else os.getenv("HARK_IMAGE_BUDGET_CENTS", "100"))
        self.clock = clock
        self._lock = threading.Lock()

    def _day(self):
        return time.strftime("%Y-%m-%d", time.gmtime(self.clock()))

    def _load(self):
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def spent_today(self):
        return int(self._load().get(self._day(), 0))

    def reserve(self, cents):
        """Atomically reserve spend; raise BudgetExceeded if over the cap."""
        with self._lock:
            data = self._load()
            day = self._day()
            spent = int(data.get(day, 0))
            if spent + cents > self.budget:
                raise BudgetExceeded(f"image budget reached: {spent}+{cents} > "
                                     f"{self.budget} cents today (HARK_IMAGE_BUDGET_CENTS)")
            data = {day: spent + cents}  # keep only today
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(data))
            return spent + cents

    def refund(self, cents):
        with self._lock:
            data = self._load()
            day = self._day()
            data[day] = max(0, int(data.get(day, 0)) - cents)
            self.path.write_text(json.dumps(data))


class ImageProvider:
    name = "base"

    def generate(self, prompt, size):  # -> bytes (PNG/JPEG)
        raise NotImplementedError


class OpenAIImages(ImageProvider):
    name = "openai"

    def __init__(self, api_key=None, model=None, transport=None):
        self.key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model or os.getenv("HARK_IMAGE_MODEL", "gpt-image-1")
        self.http = transport or default_transport()

    def generate(self, prompt, size):
        if not self.key:
            raise NotConfigured("OPENAI_API_KEY not configured")
        body = {"model": self.model, "prompt": prompt, "size": size, "n": 1}
        if self.model.startswith("dall-e"):
            body["response_format"] = "b64_json"
        r = self.http("POST", "https://api.openai.com/v1/images/generations",
                      {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                      json.dumps(body).encode(), 120)
        data = r.json() or {}
        if not r.ok:
            raise ImageError(f"OpenAI images HTTP {r.status}: "
                             f"{(data.get('error') or {}).get('message', '')}")
        items = data.get("data") or []
        if not items or not items[0].get("b64_json"):
            raise ImageError("OpenAI images returned no b64_json")
        return base64.b64decode(items[0]["b64_json"])


class CloudflareImages(ImageProvider):
    name = "cloudflare"

    def __init__(self, account_id=None, token=None, model=None, transport=None):
        self.account = account_id or os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        self.token = token or os.getenv("CLOUDFLARE_API_TOKEN", "")
        self.model = model or os.getenv("HARK_CF_IMAGE_MODEL",
                                        "@cf/stabilityai/stable-diffusion-xl-base-1.0")
        self.http = transport or default_transport()

    def generate(self, prompt, size):
        if not (self.account and self.token):
            raise NotConfigured("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN not configured")
        w, _, h = size.partition("x")
        url = (f"https://api.cloudflare.com/client/v4/accounts/{self.account}/ai/run/{self.model}")
        r = self.http("POST", url, {"Authorization": f"Bearer {self.token}",
                                    "Content-Type": "application/json"},
                      json.dumps({"prompt": prompt, "width": int(w), "height": int(h)}).encode(), 120)
        if not r.ok:
            raise ImageError(f"Cloudflare AI HTTP {r.status}: {r.text()[:200]}")
        if r.body.startswith(PNG) or r.body[:3] == b"\xff\xd8\xff":
            return r.body
        data = r.json() or {}
        img = (data.get("result") or {}).get("image")  # flux-style JSON response
        if not img:
            raise ImageError("Cloudflare AI returned no image")
        return base64.b64decode(img)


def pick_provider(transport=None):
    want = os.getenv("HARK_IMAGE_PROVIDER", "").lower()
    order = [want] if want else ["openai", "cloudflare"]
    for n in order:
        if n == "openai" and is_configured("image_openai"):
            return OpenAIImages(transport=transport)
        if n == "cloudflare" and is_configured("image_cloudflare"):
            return CloudflareImages(transport=transport)
    raise NotConfigured("no image provider configured (OPENAI_API_KEY or "
                        "CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN)")


def status():
    return {"openai": status_of("image_openai"), "cloudflare": status_of("image_cloudflare")}


def generate_image(prompt, out_path, size="1024x1024", provider=None, ledger=None,
                   cost_cents=None):
    """Generate one image into out_path (a confined workspace Path). Returns a dict."""
    prompt = str(prompt or "").strip()
    if not prompt or len(prompt) > 4000:
        raise ImageError("prompt must be 1..4000 characters")
    if size not in SIZES:
        raise ImageError(f"size must be one of {sorted(SIZES)}")
    provider = provider or pick_provider()
    ledger = ledger or CostLedger()
    cost = int(cost_cents if cost_cents is not None
               else os.getenv("HARK_IMAGE_COST_CENTS", DEFAULT_COST.get(provider.name, 4)))
    total = ledger.reserve(cost)
    try:
        img = provider.generate(prompt, size)
    except Exception:
        ledger.refund(cost)
        raise
    if not (img.startswith(PNG) or img[:3] == b"\xff\xd8\xff" or img[:4] == b"RIFF"):
        raise ImageError("provider returned bytes that are not an image")
    Path(out_path).write_bytes(img)
    return {"path": str(out_path), "bytes": len(img), "provider": provider.name,
            "cost_cents": cost, "spent_today_cents": total, "budget_cents": ledger.budget}
