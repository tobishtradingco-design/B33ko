"""MCP config, registry tools, approval gating and template mapping.
Uses the MOCK stdio server tests/test_mcp_fake_server.py; fully offline."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

from agent.integrations.approval import ApprovalGate
from agent.mcp import config as mcfg
from agent.mcp.config import McpConfigError, load_config, parse
from agent.mcp.manager import McpManager
from agent.mcp.protocol import (AUTH_REQUIRED, CONNECTED, DISCONNECTED, NOT_CONFIGURED,
                                VERIFIED, McpNotAllowed)
from agent.mcp.tools import build_tools, mcp_tool_name, tools

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = os.path.join(HERE, "test_mcp_fake_server.py")
TEMPLATES = os.path.join(os.path.dirname(HERE), "plugins", "examples.json")


class ConfigTest(unittest.TestCase):
    def test_no_config_means_no_tools(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HARK_MCP_CONFIG", None)
            self.assertIsNone(load_config())
            self.assertEqual(tools(None), [])
        self.assertIsNone(load_config("/nonexistent/mcp.json"))
        self.assertEqual(tools(types.SimpleNamespace(mcp_config_path="/nonexistent")), [])

    def test_literal_secrets_rejected(self):
        with self.assertRaises(McpConfigError):
            parse({"servers": {"a": {"command": ["x"], "env": {"API_TOKEN": "abc"}}}}, {})
        with self.assertRaises(McpConfigError):
            parse({"servers": {"a": {"url": "https://h/mcp",
                                     "headers": {"Authorization": "Bearer abc"}}}}, {})
        with self.assertRaises(McpConfigError):
            parse({"servers": {"a": {"url": "https://h/mcp", "auth_env": "not a name!"}}}, {})

    def test_bad_entries_rejected(self):
        for bad in ({"servers": {"bad name": {"command": ["x"]}}},
                    {"servers": {"a": {"command": ["x"], "typo_key": 1}}},
                    {"servers": {"a": {}}},
                    {"servers": {"a": {"url": "ftp://h"}}},
                    {"servers": {"a": {"command": ["x"], "allow_tools": "all"}}},
                    {"servers": []}):
            with self.assertRaises(McpConfigError, msg=bad):
                parse(bad, {})

    def test_env_refs_resolved_and_states(self):
        env = {"PATH": "/bin", "HOST_TOKEN": "s3cr3t", "GH_URL": "https://gh.example/mcp",
               "GH_KEY": "k", "UNRELATED_SECRET": "leak"}
        c = parse({"mcpServers": {
            "local": {"command": "srv", "args": ["--x"], "env": {"LOG": "1"},
                      "secret_env": {"TOKEN": "HOST_TOKEN"}},
            "gh": {"url_env": "GH_URL", "auth_env": "GH_KEY",
                   "secret_headers": {"X-Extra": {"env": "HOST_TOKEN", "prefix": "v1 "}}},
            "noauth": {"url": "https://h/mcp", "auth_env": "MISSING_KEY"},
            "nourl": {"url_env": "MISSING_URL"},
            "off": {"command": ["srv"], "enabled": False}}}, env)
        loc = c.servers["local"]
        self.assertEqual(loc.command, ["srv", "--x"])
        self.assertEqual(loc.env["TOKEN"], "s3cr3t")
        self.assertEqual(loc.env["PATH"], "/bin")
        self.assertNotIn("UNRELATED_SECRET", loc.env)  # child gets only what it is given
        gh = c.servers["gh"]
        self.assertEqual(gh.url, "https://gh.example/mcp")
        self.assertEqual(gh.headers["Authorization"], "Bearer k")
        self.assertEqual(gh.headers["X-Extra"], "v1 s3cr3t")
        states = {n: s.static_state() for n, s in c.servers.items()}
        self.assertEqual(states, {"local": DISCONNECTED, "gh": DISCONNECTED,
                                  "noauth": AUTH_REQUIRED, "nourl": NOT_CONFIGURED,
                                  "off": NOT_CONFIGURED})
        pub = json.dumps({n: s.public() for n, s in c.servers.items()})
        self.assertNotIn("s3cr3t", pub)
        self.assertIn("MISSING_KEY", pub)

    def test_allow_list_default_is_empty(self):
        c = parse({"servers": {"a": {"command": ["x"]}, "b": {"command": ["x"],
                                                            "allow_tools": "*"}}}, {})
        self.assertFalse(c.servers["a"].allows("anything"))
        self.assertTrue(c.servers["b"].allows("anything"))
        self.assertFalse(c.servers["b"].is_read_only("anything"))

    def test_tool_names(self):
        self.assertEqual(mcp_tool_name("fs", "read.file"), "mcp__fs__read_file")
        long = mcp_tool_name("s" * 32, "t" * 60)
        self.assertLessEqual(len(long), 64)
        self.assertNotEqual(long, mcp_tool_name("s" * 32, "t" * 61))


class TemplateTest(unittest.TestCase):
    def test_mcp_templates_mapped_never_connected(self):
        conf = mcfg.templates_to_config(TEMPLATES, {})
        names = sorted(conf["servers"])
        self.assertEqual(len(names), 11)
        self.assertIn("huggingface", names)
        self.assertIn("githubmcp", names)
        self.assertNotIn("autogen", names)  # http plugin templates are not MCP
        for raw in conf["servers"].values():
            self.assertFalse(raw["enabled"])
            self.assertEqual(raw["allow_tools"], [])
        parsed = parse(conf, {})
        self.assertEqual({s.static_state() for s in parsed.servers.values()}, {NOT_CONFIGURED})
        st = mcfg.template_status(TEMPLATES, {"GITHUB_MCP_URL": "https://x/mcp",
                                              "HERMES_URL": "https://y/mcp"})
        self.assertEqual(st["githubmcp"]["state"], AUTH_REQUIRED)  # key missing
        self.assertEqual(st["hermes"]["state"], DISCONNECTED)      # not contacted
        self.assertEqual(st["filesystem"]["state"], NOT_CONFIGURED)
        for v in st.values():
            self.assertNotIn(v["state"], (CONNECTED, VERIFIED))


class RegistryToolsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="mcp-tools-")
        self.notes = os.path.join(self.dir, "notes.txt")
        self.path = os.path.join(self.dir, "mcp.json")
        conf = {"audit_log": "audit.jsonl", "servers": {
            "fake": {"command": [sys.executable, FAKE],
                     "secret_env": {"FAKE_MCP_NOTES": "TEST_NOTES_PATH"},
                     "allow_tools": ["echo", "add", "write_note", "fail"],
                     "read_only_tools": ["echo"], "timeout": 10},
            "locked": {"url": "https://unused.invalid/mcp", "auth_env": "NOPE_KEY"}}}
        with open(self.path, "w") as f:
            json.dump(conf, f)
        self.env = mock.patch.dict(os.environ, {"HARK_MCP_CONFIG": self.path,
                                                "TEST_NOTES_PATH": self.notes})
        self.env.start()
        os.environ.pop("NOPE_KEY", None)
        self.gate = ApprovalGate(secret="test")
        self.mgr = McpManager(load_config())
        self.tools = {t["name"]: t for t in build_tools(self.mgr, self.gate)}

    def tearDown(self):
        self.mgr.close()
        self.env.stop()
        shutil.rmtree(self.dir, True)

    def notes_text(self):
        if not os.path.exists(self.notes):
            return ""
        with open(self.notes) as f:
            return f.read()

    def test_names_allow_list_and_kinds(self):
        self.assertEqual(sorted(self.tools), ["mcp__fake__add", "mcp__fake__echo",
                                              "mcp__fake__fail", "mcp__fake__write_note",
                                              "mcp_status"])
        echo = self.tools["mcp__fake__echo"]
        self.assertFalse(echo["needs_approval"])
        self.assertEqual(echo["params"], {"text": {"type": "string"}})
        # server claims readOnlyHint for write_note; the local config did not: gated
        for n in ("mcp__fake__add", "mcp__fake__write_note", "mcp__fake__fail"):
            t = self.tools[n]
            self.assertTrue(t["needs_approval"])
            self.assertTrue(callable(t["prepare"]) and callable(t["execute"]))
            self.assertIs(t["gate"], self.gate)
        status = json.loads(self.tools["mcp_status"]["handler"]())
        self.assertEqual(status["fake"]["state"], VERIFIED)
        self.assertEqual(status["locked"]["state"], AUTH_REQUIRED)
        self.assertIn("NOPE_KEY", status["locked"]["missing_env"])

    def test_read_only_runs_directly(self):
        self.assertEqual(self.tools["mcp__fake__echo"]["handler"](text="hello"), "hello")
        self.assertIn("ERROR: invalid tool arguments",
                      self.tools["mcp__fake__echo"]["handler"](text=5))

    def test_gated_direct_call_denied_no_effect(self):
        out = self.tools["mcp__fake__write_note"]["handler"](note="x")
        self.assertTrue(out.startswith("DENIED"))
        self.assertEqual(self.notes_text(), "")

    def test_gated_flow_with_human_token(self):
        t = self.tools["mcp__fake__write_note"]
        prev = t["prepare"](note="hi")
        self.assertIn("write_note", prev["summary"])
        self.assertEqual(self.notes_text(), "")  # preview has no effect
        self.assertTrue(t["execute"](prev["preview_id"], "forged.1.x", note="hi")
                        .startswith("DENIED"))
        tok = self.gate.approve(prev["preview_id"], "tester")
        self.assertTrue(t["execute"](prev["preview_id"], tok, note="changed")
                        .startswith("DENIED"))  # token bound to exact arguments
        self.assertEqual(self.notes_text(), "")
        prev = t["prepare"](note="hi")
        tok = self.gate.approve(prev["preview_id"], "tester")
        self.assertEqual(t["execute"](prev["preview_id"], tok, note="hi"), "noted")
        self.assertTrue(t["execute"](prev["preview_id"], tok, note="hi")
                        .startswith("DENIED"))  # single use
        self.assertEqual(self.notes_text(), "hi\n")

    def test_prepare_validates(self):
        self.assertTrue(self.tools["mcp__fake__add"]["prepare"](a=1).startswith("ERROR"))
        self.assertTrue(self.tools["mcp__fake__add"]["prepare"](a=1, b="2")
                        .startswith("ERROR"))

    def test_tool_error_rendered(self):
        t = self.tools["mcp__fake__fail"]
        prev = t["prepare"]()
        out = t["execute"](prev["preview_id"], self.gate.approve(prev["preview_id"], "x"))
        self.assertEqual(out, "ERROR: MCP tool reported an error: boom")

    def test_manager_rechecks_allow_list(self):
        with self.assertRaises(McpNotAllowed):
            self.mgr.call("fake", "crash", {})
        rows = self.mgr.audit.read()
        self.assertTrue(any(r.get("outcome") == "not_allowed" for r in rows))
        self.assertEqual(self.mgr.audit.path, os.path.join(self.dir, "audit.jsonl"))

    def test_core_approval_path(self):
        from agent.core import Agent
        decisions = []
        stub = types.SimpleNamespace(
            memory=types.SimpleNamespace(audit_approval=lambda *a: decisions.append(a[2])),
            approve=lambda name, shown: False, approver_label="human")
        t = self.tools["mcp__fake__write_note"]
        out = Agent._invoke_token_gated(stub, "mcp__fake__write_note", t, {"note": "no"})
        self.assertTrue(out.startswith("DENIED"))
        self.assertEqual(self.notes_text(), "")
        stub.approve = lambda name, shown: "approval_summary" in shown
        out = Agent._invoke_token_gated(stub, "mcp__fake__write_note", t, {"note": "yes"})
        self.assertEqual(out, "noted")
        self.assertEqual(self.notes_text(), "yes\n")
        self.assertEqual(decisions, ["denied", "approved"])
        out = Agent._invoke_token_gated(stub, "mcp__fake__write_note", t,
                                        {"note": "x", "approval_token": "self-made"})
        self.assertTrue(out.startswith("DENIED"))

    def test_tools_entrypoint_with_env_config(self):
        ctx = types.SimpleNamespace(approval_gate=self.gate, mcp_manager=self.mgr)
        names = {t["name"] for t in tools(ctx)}
        self.assertIn("mcp__fake__add", names)
        self.assertNotIn("mcp__fake__crash", names)


if __name__ == "__main__":
    unittest.main()


class HuggingFaceExampleTest(unittest.TestCase):
    def test_example_config_parses_read_only_and_needs_token(self):
        import json, os
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp.example.json")
        conf = json.load(open(path, encoding="utf-8"))
        hf = conf["servers"]["huggingface"]
        self.assertEqual(hf["url"], "https://huggingface.co/mcp")
        self.assertEqual(sorted(hf["allow_tools"]), sorted(hf["read_only_tools"]))
        parsed = parse(conf, {})
        self.assertNotEqual(parsed.servers["huggingface"].static_state(), "CONNECTED")
