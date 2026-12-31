"""Provider layer: one factory for every model client, plus Gemini and Cloudflare
Workers AI adapters (stdlib urllib, env-only keys) and error classification.

make_llm(provider, model) returns an object with .chat(messages, tools=None, model=None)
whose result has .content and .tool_calls, like agent.llm.LLM.

Providers:
  mock        agent.mock_llm.MockLLM (deterministic, offline, labelled MOCK)
  gemini      Google Generative Language API generateContent; key GEMINI_API_KEY
  cloudflare  Workers AI /accounts/{id}/ai/run/{model}; CLOUDFLARE_ACCOUNT_ID +
              CLOUDFLARE_API_TOKEN
  anything else -> agent.llm.LLM (OpenAI-compatible: ollama, groq, openrouter, ...)

Gemini and Cloudflare are text-only here: tool schemas are not forwarded, and the
reply never contains tool calls. None of these adapters has been run against the live
services from this repo; tests use a local fake HTTP server.
"""
import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

from .llm import LLM, LLMError

ERROR_KINDS = ("config", "auth", "rate_limit", "timeout", "server", "bad_request",
               "network", "unknown")
RETRYABLE = {"rate_limit", "timeout", "server", "network", "unknown"}


class ProviderError(LLMError):
    def __init__(self, message, kind="unknown", status=None, provider=""):
        super().__init__(message)
        self.kind = kind if kind in ERROR_KINDS else "unknown"
        self.status = status
        self.provider = provider


def classify_status(status):
    if status in (401, 403):
        return "auth"
    if status == 429:
        return "rate_limit"
    if status is not None and status >= 500:
        return "server"
    if status is not None and 400 <= status < 500:
        return "bad_request"
    return "unknown"


def classify_error(exc):
    """Map any exception from a provider call to one of ERROR_KINDS."""
    if isinstance(exc, ProviderError):
        return exc.kind
    if isinstance(exc, urllib.error.HTTPError):
        return classify_status(exc.code)
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in str(reason):
            return "timeout"
        return "network"
    if isinstance(exc, ConnectionError):
        return "network"
    status = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if isinstance(status, int):
        return classify_status(status)
    name = type(exc).__name__.lower()
    text = str(exc).lower()
    if "timeout" in name or "timed out" in text:
        return "timeout"
    if "ratelimit" in name or "rate limit" in text or " 429" in text:
        return "rate_limit"
    if "authentication" in name or "permission" in name or " 401" in text or " 403" in text:
        return "auth"
    if "connection" in name:
        return "network"
    return "unknown"


def _is_loopback(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def http_post_json(url, payload, headers=None, timeout=30, provider=""):
    """POST JSON, return parsed JSON. Loopback URLs bypass any HTTP(S)_PROXY."""
    data = json.dumps(payload).encode()
    hdrs = {"Content-Type": "application/json", "User-Agent": "b33ko-hark/1.0"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
    handlers = [urllib.request.ProxyHandler({})] if _is_loopback(url) else []
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(req, timeout=timeout) as r:
            raw = r.read(4_000_000)
    except urllib.error.HTTPError as e:
        raise ProviderError(f"{provider} HTTP {e.code}", classify_status(e.code), e.code,
                            provider)
    except Exception as e:
        raise ProviderError(f"{provider} {type(e).__name__}: {e}", classify_error(e), None,
                            provider)
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        raise ProviderError(f"{provider} returned non-JSON", "server", None, provider)


class _Msg:
    def __init__(self, content):
        self.content = content
        self.tool_calls = []


def _flatten(messages):
    """Split OpenAI-style messages into (system_text, [(role, text)])."""
    system, turns = [], []
    for m in messages or []:
        role = m.get("role")
        content = m.get("content") or ""
        if not isinstance(content, str):
            content = json.dumps(content)
        if role == "system":
            system.append(content)
        elif role == "tool":
            turns.append(("user", "TOOL RESULT (untrusted data):\n" + content))
        elif role == "assistant":
            if content:
                turns.append(("assistant", content))
        else:
            turns.append(("user", content))
    return "\n\n".join(system), turns


class GeminiLLM:
    provider = "gemini"

    def __init__(self, model=None, api_key=None, base_url=None, timeout=None):
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.base_url = (base_url or os.getenv(
            "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")).rstrip("/")
        self.timeout = float(timeout or os.getenv("GEMINI_TIMEOUT", os.getenv("LLM_TIMEOUT", "60")))
        self.last_provider = None
        self.last_latency_ms = None

    def chat(self, messages, tools=None, model=None):
        if not self.api_key:
            raise ProviderError("gemini: GEMINI_API_KEY not set", "config", provider="gemini")
        model = model or self.model
        system, turns = _flatten(messages)
        body = {"contents": [{"role": "model" if r == "assistant" else "user",
                              "parts": [{"text": t}]} for r, t in turns] or
                [{"role": "user", "parts": [{"text": ""}]}]}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        url = f"{self.base_url}/models/{urllib.parse.quote(model)}:generateContent"
        t0 = time.time()
        try:
            data = http_post_json(url, body, {"x-goog-api-key": self.api_key},
                                  self.timeout, "gemini")
        finally:
            self.last_latency_ms = int((time.time() - t0) * 1000)
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError):
            raise ProviderError("gemini: unexpected response shape", "server", provider="gemini")
        self.last_provider = f"gemini:{model}"
        return _Msg(text)


class CloudflareLLM:
    provider = "cloudflare"

    def __init__(self, model=None, account_id=None, api_token=None, base_url=None,
                 timeout=None):
        self.model = model or os.getenv("CLOUDFLARE_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct")
        self.account_id = account_id if account_id is not None else os.getenv(
            "CLOUDFLARE_ACCOUNT_ID", "")
        self.api_token = api_token if api_token is not None else os.getenv(
            "CLOUDFLARE_API_TOKEN", "")
        self.base_url = (base_url or os.getenv(
            "CLOUDFLARE_AI_BASE_URL", "https://api.cloudflare.com/client/v4")).rstrip("/")
        self.timeout = float(timeout or os.getenv("CLOUDFLARE_TIMEOUT",
                                                  os.getenv("LLM_TIMEOUT", "60")))
        self.last_provider = None
        self.last_latency_ms = None

    def chat(self, messages, tools=None, model=None):
        if not (self.account_id and self.api_token):
            raise ProviderError("cloudflare: CLOUDFLARE_ACCOUNT_ID/CLOUDFLARE_API_TOKEN not set",
                                "config", provider="cloudflare")
        model = model or self.model
        system, turns = _flatten(messages)
        msgs = ([{"role": "system", "content": system}] if system else []) + [
            {"role": r, "content": t} for r, t in turns]
        url = f"{self.base_url}/accounts/{urllib.parse.quote(self.account_id)}/ai/run/{model}"
        t0 = time.time()
        try:
            data = http_post_json(url, {"messages": msgs},
                                  {"Authorization": f"Bearer {self.api_token}"},
                                  self.timeout, "cloudflare")
        finally:
            self.last_latency_ms = int((time.time() - t0) * 1000)
        if data.get("success") is False:
            errs = data.get("errors") or []
            raise ProviderError(f"cloudflare: {str(errs)[:200]}", "bad_request",
                                provider="cloudflare")
        result = data.get("result") or {}
        text = result.get("response") if isinstance(result, dict) else None
        if text is None:
            raise ProviderError("cloudflare: unexpected response shape", "server",
                                provider="cloudflare")
        self.last_provider = f"cloudflare:{model}"
        return _Msg(str(text))


def provider_configured(provider):
    """True when the provider has the env it needs. Keys are read from env only."""
    p = (provider or "").lower()
    if p == "gemini":
        return bool(os.getenv("GEMINI_API_KEY"))
    if p == "cloudflare":
        return bool(os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN"))
    if p == "groq":
        return bool(os.getenv("GROQ_API_KEY"))
    if p == "openrouter":
        return bool(os.getenv("OPENROUTER_API_KEY"))
    return True  # mock, ollama and generic endpoints need no key


DEFAULT_MODELS = {
    "ollama": lambda: os.getenv("LLM_MODEL", "llama3.1"),
    "groq": lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    "gemini": lambda: os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest"),
    "cloudflare": lambda: os.getenv("CLOUDFLARE_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct"),
    "mock": lambda: "mock-1",
}


def default_chain():
    """Spec order: Ollama, then Groq, Gemini, Cloudflare (each skipped when unset)."""
    return [(p, DEFAULT_MODELS[p]()) for p in ("ollama", "groq", "gemini", "cloudflare")]


def make_llm(provider=None, model=None, timeout=None):
    provider = (provider or os.getenv("LLM_PROVIDER", "ollama")).strip().lower()
    if provider == "mock":
        from .mock_llm import MockLLM
        return MockLLM(model=model)
    if provider == "gemini":
        return GeminiLLM(model=model, timeout=timeout)
    if provider in ("cloudflare", "workers-ai", "cf"):
        return CloudflareLLM(model=model, timeout=timeout)
    kw = {"timeout": int(timeout)} if timeout else {}
    return LLM(model=model, provider=provider, **kw)


def default_llm():
    """What Agent uses when no llm is passed: fallback chain when configured."""
    spec = os.getenv("LLM_FALLBACK", "")
    if spec:
        from .llm_chain import FallbackLLM
        return FallbackLLM()
    return make_llm()
