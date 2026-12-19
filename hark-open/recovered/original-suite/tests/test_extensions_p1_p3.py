import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent.core import Agent
from agent.jobs import JobStore
from agent.llm_chain import FallbackLLM
from agent.long_input import summarize_long_text
from agent.memory import Memory
from agent.projects import ProjectStore
from agent.sandbox import Sandbox
from agent.scheduler import JobRunner
from agent.telegram_bot import TelegramGateway
from agent.tools.builtin import build_tools
from agent.tools.context import Context
from agent.vector_memory import VectorMemory
from agent.channels_p3 import ChannelAdapter
from agent.google_oauth import GoogleWorkspaceOAuthAdapter
from agent.storage_p3 import publish_site, ObjectStoreAdapter


def say(t):
    return NS(content=t, tool_calls=None)


class Scripted:
    def __init__(self, reply="ok", fail=False, name="mock"):
        self.reply = reply
        self.fail = fail
        self.model = name

    def chat(self, messages, tools=None, model=None):
        if self.fail:
            raise TimeoutError(f"{self.model} timed out")
        return say(self.reply)


class _GhHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        payload = json.dumps({"full_name": "octocat/hello-world", "default_branch": "main"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class ExtensionsTests(unittest.TestCase):
    def test_persistent_projects_across_restarts(self):
        db = os.path.join(tempfile.mkdtemp(), "proj.sqlite")
        p1 = ProjectStore(db)
        p1.set_active("cli", "roadmap")
        p1.append_message("roadmap", "user", "remember milestone A")
        p1.append_message("roadmap", "assistant", "noted milestone A")
        p2 = ProjectStore(db)
        self.assertEqual(p2.get_active("cli"), "roadmap")
        msgs = p2.messages("roadmap")
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["content"], "remember milestone A")

    def test_job_runner_executes_and_denies_unattended_irreversible(self):
        store = JobStore(":memory:")
        ws = tempfile.mkdtemp()

        def agent_factory():
            class _StepLLM:
                model = "runner-llm"

                def __init__(self):
                    self.calls = 0

                def chat(self, messages, tools=None, model=None):
                    self.calls += 1
                    if self.calls == 1:
                        return NS(
                            content="",
                            tool_calls=[
                                NS(
                                    id="tc1",
                                    function=NS(
                                        name="send_email",
                                        arguments=json.dumps({"to": "a@b.c", "subject": "s", "body": "b"}),
                                    ),
                                )
                            ],
                        )
                    return say("completed with email denied in unattended runner")

            return Agent(
                approve=lambda n, a: False,
                llm=_StepLLM(),
                memory=Memory(":memory:"),
                workspace=ws,
                auto_fetch=False,
                jobs=store,
                interactive_approval=False,
            )

        ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=ws, jobs=store, interactive_approval=False)
        tmap = {t["name"]: t["handler"] for t in build_tools(ctx)}
        qmsg = tmap["queue_add"]("send summary email", "")
        cmsg = tmap["cron_add"]("hourly health check", "hourly")
        self.assertIn("queued", qmsg.lower())
        self.assertIn("scheduled", cmsg.lower())

        runner = JobRunner(store, agent_factory)
        executed = runner.run_once()
        self.assertGreaterEqual(len(executed), 1)
        self.assertEqual(executed[0]["status"], "done")
        self.assertIn("denied", executed[0]["output"].lower())

    def test_long_input_2000_chunking_and_cut_disclosure(self):
        long_doc = "A" * 5200
        res = summarize_long_text(long_doc, llm=None, chunk_size=2000, max_chunks=2, label="paste")
        self.assertTrue(res["truncated"])
        self.assertEqual(res["chunks_total"], 3)
        self.assertIn("CUT DISCLOSED", res["text"])

    def test_provider_fallback_chain_reports_responder(self):
        fb = FallbackLLM(
            providers=["primary", "backup"],
            factory=lambda name: Scripted(reply=f"from-{name}", fail=(name == "primary"), name=name),
        )
        msg = fb.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(msg.content, "from-backup")
        self.assertEqual(fb.last_provider, "backup")

    def test_skydive_unconfigured_error_and_github_read(self):
        old_sky = os.environ.pop("SKYDIVE_URL", None)
        try:
            ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
            tmap = {t["name"]: t["handler"] for t in build_tools(ctx)}
            err = tmap["skydive_inspect"]("node-1")
            self.assertIn("not configured", err.lower())
        finally:
            if old_sky is not None:
                os.environ["SKYDIVE_URL"] = old_sky

        srv = HTTPServer(("127.0.0.1", 0), _GhHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            ctx = Context(memory=Memory(":memory:"), sandbox=Sandbox(), workspace=tempfile.mkdtemp())
            tmap = {t["name"]: t["handler"] for t in build_tools(ctx)}
            self.assertIn("owner/name", tmap["github_read"]("invalidrepo"))
        finally:
            srv.shutdown()
            srv.server_close()

    def test_telegram_inline_callback_topic_and_media(self):
        sent = []

        class _MockGW(TelegramGateway):
            def api(self, method, **params):
                sent.append((method, params))
                return {"ok": True}

        gw = _MockGW(token="fake-token", allowed={100})
        gw.handle({"chat": {"id": 100, "type": "supergroup"}, "from": {"id": 100}, "message_thread_id": 42, "text": "/project ops-topic"})
        self.assertEqual(gw.active_topics[(100, 42)], "ops-topic")
        gw.handle({"chat": {"id": 100, "type": "supergroup"}, "from": {"id": 100}, "message_thread_id": 42, "voice": {"duration": 5}})
        self.assertTrue(any("not supported" in p.get("text", "").lower() for _, p in sent))

    def test_p3_vector_memory_channels_oauth_storage(self):
        vm = VectorMemory(":memory:")
        vm.remember("Deploy checklist uses SQLite and localhost bind")
        self.assertTrue(len(vm.recall("SQLite")) >= 1)

        ch = ChannelAdapter("slack", allowed_ids={"u1"}, approve=lambda a, p: False)
        out_denied = ch.send_outbound("u1", "#ops", "hello")
        self.assertFalse(out_denied["ok"])

        go = GoogleWorkspaceOAuthAdapter()
        self.assertFalse(go.sync_calendar()["ok"])

        ws = Path(tempfile.mkdtemp())
        (ws / "index.html").write_text("<h1>Hi</h1>")
        os.environ["HARK_ENABLE_PUBLISH"] = "1"
        try:
            pub = publish_site(ws, "index.html", target_dir=str(ws / "out"))
            self.assertTrue(pub["ok"])
        finally:
            os.environ.pop("HARK_ENABLE_PUBLISH", None)

        obj = ObjectStoreAdapter(root_dir=tempfile.mkdtemp())
        meta = obj.put_bytes("large_log", b"line\n" * 100)
        self.assertEqual(obj.get_bytes(meta["path"]), b"line\n" * 100)


if __name__ == "__main__":
    unittest.main()
