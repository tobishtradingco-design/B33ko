"""MOCK provider: deterministic, offline, NOT a real model.

Selected with `python hark.py --provider mock` or LLM_PROVIDER=mock. Every reply is
prefixed with MOCK_LABEL so nobody mistakes it for model output. Used for end-to-end
offline runs and tests. It never calls tools and never contacts the network.
"""
import hashlib
import re

MOCK_LABEL = "[MOCK PROVIDER - deterministic offline stub, not a real model]"


class MockMsg:
    def __init__(self, content):
        self.content = content
        self.tool_calls = []


def _digest(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:10]


def _last(messages, role):
    for m in reversed(messages or []):
        if m.get("role") == role:
            return str(m.get("content") or "")
    return ""


class MockLLM:
    provider = "mock"

    def __init__(self, model=None, **_ignored):
        self.model = model or "mock-1"
        self.last_provider = None
        self.last_latency_ms = None
        self.calls = 0

    def chat(self, messages, tools=None, model=None):
        self.calls += 1
        model = model or self.model
        self.last_provider = f"mock:{model}"
        self.last_latency_ms = 0
        system = _last(messages, "system")
        user = _last(messages, "user")
        return MockMsg(self._reply(system, user, model))

    def _reply(self, system, user, model):
        # Planner prompt used by agent.subagents.Orchestrator.
        if "ROLE|subtask" in system:
            goal = " ".join(user.split())[:80]
            return f"research|find facts for: {goal}\nwriter|draft an answer for: {goal}"
        # Blind judge prompt used by agent.arena.Arena: longer response wins, tie -> A.
        if "blind judge" in system.lower():
            a = re.search(r"Response A:\n(.*?)\n\nResponse B:\n", user, re.S)
            b = re.search(r"Response B:\n(.*)\Z", user, re.S)
            la = len(a.group(1)) if a else 0
            lb = len(b.group(1)) if b else 0
            pick = "A" if la >= lb else "B"
            return f"WINNER: {pick} (mock judge: picked the longer response; {MOCK_LABEL})"
        # Merge prompt used by Orchestrator.
        if system.startswith("Merge these specialist results"):
            sections = len(re.findall(r"^### ", user, re.M))
            return f"{MOCK_LABEL} merged {sections} specialist results. sha={_digest(user)}"
        # Chunk summariser used by URL attachment / long input.
        if system.startswith("Summarize this chunk"):
            words = " ".join(user.split()[:12])
            return f"[mock summary] {words}"
        snippet = " ".join(user.split())[:160]
        return (f"{MOCK_LABEL} model={model} received {len(user)} chars "
                f"sha={_digest(user)}: {snippet}")
