"""Thin wrapper over an OpenAI-compatible chat API (works with Ollama too)."""
import os


class LLM:
    def __init__(self, model=None):
        provider = os.getenv("LLM_PROVIDER", "ollama")
        base = (
            os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
            if provider == "ollama"
            else (os.getenv("LLM_BASE_URL") or None)
        )
        key = os.getenv("LLM_API_KEY", "not-needed")
        self.provider = provider
        self.model = model or os.getenv("LLM_MODEL", "llama3.1")
        self.base_url = base
        self.api_key = key
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key)
        return self._client

    def chat(self, messages, tools=None, model=None):
        kwargs = dict(model=model or self.model, messages=messages)
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        resp = self.client.chat.completions.create(**kwargs)
        return resp.choices[0].message
