"""Integrations: status words, approval gate, encrypted token vault, registry wiring."""
import json
import os
import tempfile
import unittest
from unittest import mock

from agent.integrations import status as st
from agent.integrations.approval import ApprovalGate, ApprovalError
from agent.integrations.token_vault import TokenVault, encrypt, decrypt, VaultError
from agent.integrations.status import NotConfigured

ALL_ENV = sorted({n for req, opt, _ in st.INTEGRATIONS.values() for n in req + opt})


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ALL_ENV}
    env.update(extra)
    return mock.patch.dict(os.environ, env, clear=True)


class StatusTest(unittest.TestCase):
    def test_only_configured_or_not(self):
        with clean_env():
            s = st.status_all()
        self.assertEqual(s["stripe"]["status"], "not configured")
        self.assertIn("STRIPE_SECRET_KEY", s["stripe"]["missing"])
        for v in s.values():
            self.assertIn(v["status"], ("configured", "not configured"))
            self.assertNotIn("live", json.dumps(v).lower())
        with clean_env(STRIPE_SECRET_KEY="sk_test_fake"):
            self.assertEqual(st.status_of("stripe")["status"], "configured")


class GateTest(unittest.TestCase):
    def setUp(self):
        self.now = [1000.0]
        self.g = ApprovalGate(secret="s", ttl=60, clock=lambda: self.now[0])

    def test_default_deny_and_exact_match(self):
        p = self.g.prepare("x.do", {"a": 1}, "do a")
        with self.assertRaises(ApprovalError):
            self.g.verify(None, "x.do", {"a": 1})
        with self.assertRaises(ApprovalError):
            self.g.verify("forged.1.abc", "x.do", {"a": 1})
        tok = self.g.approve(p["preview_id"], "user")
        with self.assertRaises(ApprovalError):
            self.g.verify(tok, "x.do", {"a": 2})  # params changed
        with self.assertRaises(ApprovalError):
            self.g.verify(tok, "y.do", {"a": 1})  # action changed
        self.assertTrue(self.g.verify(tok, "x.do", {"a": 1}))
        with self.assertRaises(ApprovalError):
            self.g.verify(tok, "x.do", {"a": 1})  # single use

    def test_expiry_and_deny(self):
        p = self.g.prepare("x.do", {}, "s")
        tok = self.g.approve(p["preview_id"], "user")
        self.now[0] += 61
        with self.assertRaises(ApprovalError):
            self.g.verify(tok, "x.do", {})
        p2 = self.g.prepare("x.do", {}, "s")
        self.assertTrue(self.g.deny(p2["preview_id"]))
        with self.assertRaises(ApprovalError):
            self.g.approve(p2["preview_id"], "user")
        with self.assertRaises(ApprovalError):
            self.g.approve(self.g.prepare("x", {}, "s")["preview_id"], "")

    def test_other_gate_key_rejected(self):
        p = self.g.prepare("x.do", {}, "s")
        tok = self.g.approve(p["preview_id"], "user")
        other = ApprovalGate(secret="different", clock=lambda: self.now[0])
        with self.assertRaises(ApprovalError):
            other.verify(tok, "x.do", {})


class VaultTest(unittest.TestCase):
    def test_roundtrip_tamper_wrong_key(self):
        blob = encrypt(b"refresh-token-value", "k" * 32)
        self.assertNotIn("refresh-token-value", blob)
        self.assertEqual(decrypt(blob, "k" * 32), b"refresh-token-value")
        with self.assertRaises(VaultError):
            decrypt(blob, "z" * 32)
        raw = bytearray(__import__("base64").urlsafe_b64decode(blob))
        raw[20] ^= 1
        with self.assertRaises(VaultError):
            decrypt(__import__("base64").urlsafe_b64encode(bytes(raw)).decode(), "k" * 32)
        self.assertNotEqual(encrypt(b"x", "k" * 32), encrypt(b"x", "k" * 32))  # random nonce

    def test_file_store_encrypted_0600_and_requires_key(self):
        d = tempfile.mkdtemp()
        v = TokenVault(os.path.join(d, "t.json"), key="key-from-env-123456")
        v.put("google", {"access_token": "AT-plain", "refresh_token": "RT-plain"})
        from pathlib import Path
        text = Path(d, "t.json").read_text()
        self.assertNotIn("AT-plain", text)
        self.assertNotIn("RT-plain", text)
        self.assertEqual(oct(os.stat(os.path.join(d, "t.json")).st_mode & 0o777), "0o600")
        self.assertEqual(v.get("google")["refresh_token"], "RT-plain")
        with self.assertRaises(NotConfigured):
            TokenVault(os.path.join(d, "u.json"), key="").put("g", {"a": 1})
        self.assertTrue(v.delete("google"))
        self.assertIsNone(v.get("google"))


class RegistryWiringTest(unittest.TestCase):
    GATED = ["stripe_payment_execute", "gmail_send", "gcal_create", "slack_post", "sms_send"]
    FREE = ["integrations_status", "stripe_payment_prepare", "google_oauth_start", "gmail_list",
            "gmail_read", "gmail_draft", "gcal_list", "image_generate", "media_understand"]

    def test_registered_with_gates(self):
        from agent.memory import Memory
        from agent.sandbox import Sandbox
        from agent.tools.context import Context
        from agent.tools.registry import ToolRegistry
        reg = ToolRegistry(Context(memory=Memory(":memory:"), sandbox=Sandbox(),
                                   workspace=tempfile.mkdtemp()))
        for n in self.GATED:
            self.assertTrue(reg.get(n)["needs_approval"], n)
        for n in self.FREE:
            self.assertFalse(reg.get(n)["needs_approval"], n)
        self.assertTrue(reg.get("send_email")["needs_approval"])  # builtins not overridden

    def test_agent_denies_by_default_and_unattended(self):
        from agent.core import Agent
        from agent.memory import Memory
        from tests.test_integrations_fakes import NoLLM
        a = Agent(llm=NoLLM(), memory=Memory(":memory:"), workspace=tempfile.mkdtemp())
        out = a._invoke("sms_send", {"to": "+254700000001", "body": "hi"})
        self.assertIn("DENIED", out)
        b = Agent(llm=NoLLM(), memory=Memory(":memory:"), workspace=tempfile.mkdtemp(),
                  approve=lambda n, a: True, unattended=True)
        self.assertIn("DENIED_NO_APPROVER", b._invoke("slack_post", {"channel": "C1", "text": "x"}))


if __name__ == "__main__":
    unittest.main()
