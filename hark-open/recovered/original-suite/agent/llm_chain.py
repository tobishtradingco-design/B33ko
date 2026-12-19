"""Provider fallback chain: ordered providers from env, fall through on error/timeout."""
import os
from .llm import LLM

PROVIDER_DEFAULTS = {
    "ollama": ("http://localhost:11434/v1", "llama3.1", "not-needed"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", ""),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-2.5-flash", ""),
    "cloudflare": ("https://api.cloudflare.com/client/v4/accounts/default/ai/v1", "@cf/meta/llama-3.1-8b-instruct", ""),
}


class FallbackLLM:
    def __init__(self, providers=None, factory=None):
        chain_env = os.getenv("HARK_PROVIDER_CHAIN", "")
        if providers is not None:
            self.chain = [p.strip().lower() for p in providers if p.strip()]
        elif chain_env.strip():
            self.chain = [p.strip().lower() for p in chain_env.split(",") if p.strip()]
        else:
            self.chain = [os.getenv("LLM_PROVIDER", "ollama").strip().lower() or "ollama"]
        self.factory = factory or self._default_factory
        self.model = os.getenv("LLM_MODEL", "llama3.1")
        self.provider = self.chain[0] if self.chain else "ollama"
        self.last_provider = None
        self.last_errors = []

    def _default_factory(self, provider_name: str):
        base_default, model_default, key_default = PROVIDER_DEFAULTS.get(
            provider_name, (os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"), "llama3.1", "not-needed")
        )
        prefix = provider_name.upper()
        base_url = os.getenv(f"{prefix}_BASE_URL") or (
            os.getenv("LLM_BASE_URL") if provider_name == self.chain[0] else None
        ) or base_default
        model = os.getenv(f"{prefix}_MODEL") or os.getenv("LLM_MODEL") or model_default
        api_key = os.getenv(f"{prefix}_API_KEY") or os.getenv("LLM_API_KEY") or key_default
        llm = LLM(model=model)
        llm.provider = provider_name
        llm.base_url = base_url
        llm.api_key = api_key
        return llm

    def chat(self, messages, tools=None, model=None):
        self.last_errors = []
        last_exc = None
        for pname in self.chain:
            client = self.factory(pname)
            try:
                msg = client.chat(messages, tools=tools, model=model or getattr(client, "model", self.model))
                self.last_provider = pname
                return msg
            except Exception as exc:
                last_exc = exc
                self.last_errors.append(f"{pname}: {type(exc).__name__}: {exc}")
        raise RuntimeError(
            f"All providers in fallback chain failed ({', '.join(self.chain)}): {'; '.join(self.last_errors)}"
        ) from last_exc
