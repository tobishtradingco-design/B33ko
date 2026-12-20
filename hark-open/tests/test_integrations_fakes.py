"""Shared offline fakes for tests/test_integrations_*.py (no network, no tests here)."""
import tempfile

from agent.integrations.approval import ApprovalGate
from agent.integrations.transport import FakeTransport, Response  # noqa: F401


class NoLLM:
    def chat(self, messages, tools=None):
        raise AssertionError("LLM must not be called in these tests")


def make_ctx(transport=None, gate=None, token_vault=None):
    from agent.memory import Memory
    from agent.sandbox import Sandbox
    from agent.tools.context import Context
    ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
    ctx.integration_transport = transport
    ctx.approval_gate = gate or ApprovalGate(secret="test")
    ctx.token_vault = token_vault
    return ctx


def tool_map(ctx):
    """Direct handlers (no core approval). Token-gated tools are denied this way."""
    from agent.integrations import tools
    return {t["name"]: t["handler"] for t in tools.tools(ctx)}


def core_map(ctx, approve=lambda n, a: True):
    """Each tool invoked through Agent._invoke, as the agent loop would: core asks
    `approve`, and only on a yes mints the token and calls the tool's execute()."""
    from agent.core import Agent
    from agent.integrations import tools
    agent = Agent(llm=NoLLM(), memory=ctx.memory, workspace=tempfile.mkdtemp(),
                  approve=approve)
    agent.ctx = ctx
    defs = {t["name"]: t for t in tools.tools(ctx)}

    class _Reg:
        def get(self, name):
            return defs.get(name)
    agent.tools = _Reg()
    return {n: (lambda n=n: (lambda **kw: agent._invoke(n, kw)))() for n in defs}
