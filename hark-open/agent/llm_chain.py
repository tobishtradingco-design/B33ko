"""Ordered environment-configured LLM fallback: backoff, jitter, circuit breaker,
per-provider timeout, error classification, and skipping of providers whose keys are
unset (LLM_FALLBACK=auto uses Ollama, Groq, Gemini, Cloudflare in that order)."""
import os
import random
import threading
import time
from .llm import LLM, LLMError  # noqa: F401  (LLM kept for compatibility)


def parse_fallback(spec):
    """'prov:model,prov:model' -> [(prov, model)]. Ignores malformed parts."""
    out = []
    for part in (spec or "").split(","):
        part = part.strip()
        if ":" not in part:
            continue
        prov, _, model = part.partition(":")
        prov, model = prov.strip(), model.strip()
        if prov and model:
            out.append((prov, model))
    return out


class CircuitBreaker:
    """Opens after N consecutive failures; half-opens after cooldown."""

    def __init__(self, threshold=3, cooldown=60):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = {}
        self.opened = {}

    def allow(self, key):
        if key in self.opened and time.time() - self.opened[key] < self.cooldown:
            return False
        return True

    def record(self, key, ok):
        if ok:
            self.failures.pop(key, None)
            self.opened.pop(key, None)
        else:
            self.failures[key] = self.failures.get(key, 0) + 1
            if self.failures[key] >= self.threshold:
                self.opened[key] = time.time()


def backoff_delay(attempt, base=1.0, cap=30.0):
    return min(cap, base * (2 ** attempt)) + random.uniform(0, 1.0)


def provider_timeout(prov, default=None):
    """Per-provider timeout: HARK_TIMEOUT_<PROVIDER> seconds, else LLM_TIMEOUT, else 60."""
    env = os.getenv("HARK_TIMEOUT_" + prov.upper().replace("-", "_"))
    try:
        return float(env or default or os.getenv("LLM_TIMEOUT", "60"))
    except ValueError:
        return 60.0


def call_with_deadline(fn, timeout, provider=""):
    """Run fn() with a hard wall-clock deadline (the provider call keeps running in a
    daemon thread if it overruns; its result is discarded)."""
    from .providers import ProviderError
    box = {}

    def run():
        try:
            box["v"] = fn()
        except BaseException as e:  # noqa: BLE001 - re-raised below
            box["e"] = e

    t = threading.Thread(target=run, daemon=True, name=f"llm-{provider}")
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise ProviderError(f"{provider}: no answer within {timeout:g}s", "timeout",
                            provider=provider)
    if "e" in box:
        raise box["e"]
    return box.get("v")


def resolve_chain(spec=None):
    spec = os.getenv("LLM_FALLBACK", "") if spec is None else spec
    if spec.strip().lower() == "auto":
        from .providers import default_chain
        return default_chain()
    return parse_fallback(spec)


class FallbackLLM:
    """Try providers in order; report which one answered and why others did not."""

    def __init__(self, chain=None, factory=None, breaker=None, sleep=None, timeouts=None,
                 skip_unconfigured=True):
        if chain is None:
            chain = resolve_chain() or [
                (os.getenv("LLM_PROVIDER", "ollama"), os.getenv("LLM_MODEL", "llama3.1"))]
        self.chain = chain
        if factory is None:
            from .providers import make_llm
            factory = lambda p, m: make_llm(p, m, timeout=provider_timeout(p, (self.timeouts or {}).get(p)))  # noqa: E731
        self.factory = factory
        self.timeouts = timeouts or {}
        self.skip_unconfigured = skip_unconfigured
        self.last_provider = None
        self.attempts = []
        self.breaker = breaker or CircuitBreaker()
        self.sleep = sleep or time.sleep

    def chat(self, messages, tools=None):
        from .providers import provider_configured, classify_error, RETRYABLE
        self.attempts = []
        errors = []
        prev_kind = None
        for prov, model in self.chain:
            key = f"{prov}:{model}"
            if self.skip_unconfigured and not provider_configured(prov):
                self.attempts.append({"provider": key, "ok": False, "kind": "config",
                                      "error": "skipped: provider key not set in env"})
                continue
            if not self.breaker.allow(key):
                self.attempts.append({"provider": key, "ok": False, "kind": "circuit",
                                      "error": "circuit-open: skipped"})
                continue
            if prev_kind is not None and prev_kind in RETRYABLE:
                self.sleep(backoff_delay(len(errors) - 1))
            llm = self.factory(prov, model)
            timeout = provider_timeout(prov, self.timeouts.get(prov))
            try:
                msg = call_with_deadline(lambda: llm.chat(messages, tools=tools), timeout, key)
                self.last_provider = getattr(llm, "last_provider", None) or key
                self.attempts.append({"provider": self.last_provider, "ok": True,
                                      "latency_ms": getattr(llm, "last_latency_ms", None)})
                self.breaker.record(key, True)
                return msg
            except Exception as e:
                kind = classify_error(e)
                prev_kind = kind
                self.attempts.append({"provider": key, "ok": False, "kind": kind,
                                      "error": f"{type(e).__name__}: {e}"[:200]})
                if kind != "config":
                    self.breaker.record(key, False)
                errors.append(f"{key} [{kind}] -> {e}")
        if not errors:
            raise LLMError("all providers failed: no provider was configured or available: " +
                           ", ".join(a["provider"] for a in self.attempts))
        raise LLMError("all providers failed: " + " | ".join(errors)[:800])
