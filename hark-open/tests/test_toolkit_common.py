"""Shared offline helpers for tests/test_toolkit_*.py (no tests in this module)."""
import contextlib
import os
import tempfile

from agent.integrations.approval import ApprovalGate
from agent.integrations.transport import FakeTransport, Response  # noqa: F401


class NoLLM:
    def chat(self, messages, tools=None):
        raise AssertionError("LLM must not be called")


def make_ctx(transport=None, memory=None):
    from agent.memory import Memory
    from agent.sandbox import Sandbox
    from agent.tools.context import Context
    ctx = Context(memory=memory or Memory(":memory:"), sandbox=Sandbox(),
                  workspace=tempfile.mkdtemp(prefix="tk-"))
    ctx.integration_transport = transport
    ctx.approval_gate = ApprovalGate(secret="toolkit-test")
    return ctx


def registry(ctx):
    from agent.tools.registry import ToolRegistry
    return ToolRegistry(ctx)


def handlers(ctx):
    reg = registry(ctx)
    return {n: reg.get(n)["handler"] for n in reg.names()}, reg


def agent_for(ctx, approve=lambda n, a: True, depth=0):
    """Agent whose _invoke runs over this ctx's registry (core approval path)."""
    from agent.core import Agent
    a = Agent(llm=NoLLM(), memory=ctx.memory, workspace=str(ctx.workspace),
              approve=approve, depth=depth)
    a.ctx = ctx
    a.tools = registry(ctx)
    return a


@contextlib.contextmanager
def env(**kw):
    old = {k: os.environ.get(k) for k in kw}
    try:
        for k, v in kw.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
