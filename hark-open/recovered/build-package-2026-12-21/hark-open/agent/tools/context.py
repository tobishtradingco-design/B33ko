"""Shared context handed to every tool factory."""
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Context:
    memory: object
    sandbox: object
    workspace: Path = field(default_factory=lambda: Path(os.getenv("HARK_WORKSPACE", "./workspace")))
    llm_factory: object = None      # callable -> LLM
    depth: int = 0                  # nesting depth for agent-in-agent runs (specialties)
    jobs: object = None
    projects: object = None
    interactive_approval: bool = False

    def __post_init__(self):
        self.workspace = Path(self.workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def path(self, rel: str) -> Path:
        """Resolve a user/model-supplied path, refusing anything outside the workspace."""
        p = (self.workspace / rel).resolve()
        if p != self.workspace and self.workspace not in p.parents:
            raise ValueError(f"path escapes workspace: {rel}")
        return p

    def llm(self):
        if self.llm_factory:
            return self.llm_factory()
        from ..llm import LLM
        return LLM()


def tool(name, description, properties=None, required=None, handler=None, needs_approval=False):
    return {
        "name": name,
        "description": description,
        "parameters": {"type": "object", "properties": properties or {}, "required": required or []},
        "handler": handler,
        "needs_approval": needs_approval,
    }
