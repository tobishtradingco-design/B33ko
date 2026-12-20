"""ProjectStore (recovered agent/projects.py) wired into CLI, web and Telegram:
projects and the active project persist across restart; memory.py keeps working."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

from agent.core import Agent
from agent.memory import Memory
from agent.mock_llm import MockLLM
from agent.project_bridge import ProjectBridge, normalize, store_path_for
from agent.projects import ProjectStore


class BridgeTest(unittest.TestCase):
    def test_restart_persistence_and_mirror(self):
        d = tempfile.mkdtemp()
        mem_path = os.path.join(d, "memory.sqlite")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PROJECTS_DB", None)
            b1 = ProjectBridge(Memory(mem_path))
            self.assertEqual(b1.store.db_path, os.path.join(d, "projects.sqlite"))
            name = b1.open("Bee Garden!", scope="cli")
            b1.add(name, "user", "plant lavender")
            b1.add(name, "assistant", "noted")
            del b1
            b2 = ProjectBridge(Memory(mem_path))  # restart
            self.assertEqual(b2.active("cli"), "bee-garden")
            self.assertEqual(b2.history("bee-garden"),
                             [{"role": "user", "content": "plant lavender"},
                              {"role": "assistant", "content": "noted"}])
            # memory.py mirror still works
            self.assertEqual(len(b2.memory.project_messages("bee-garden")), 2)
            self.assertEqual(b2.list()[0]["source"], "project_store")

    def test_normalize_and_paths(self):
        self.assertEqual(normalize("  My Proj/../x "), "my-projx")
        self.assertEqual(normalize(""), "default")
        self.assertEqual(store_path_for(Memory(":memory:")), os.environ["PROJECTS_DB"])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PROJECTS_DB", None)
            self.assertEqual(store_path_for(Memory(":memory:")), ":memory:")

    def test_recent_returns_latest(self):
        b = ProjectBridge(Memory(":memory:"), store=ProjectStore(":memory:"))
        for i in range(30):
            b.add("p", "user", f"m{i}")
        self.assertEqual([m["content"] for m in b.recent("p", 3)], ["m27", "m28", "m29"])


class CliTest(unittest.TestCase):
    def test_cli_resumes_project_after_restart(self):
        d = tempfile.mkdtemp()
        env = {"PROJECTS_DB": os.path.join(d, "p.sqlite")}
        import main as legacy
        with mock.patch.dict(os.environ, env):
            mem = Memory(os.path.join(d, "m.sqlite"))
            out = []
            a1 = Agent(llm=MockLLM(), memory=mem)
            proj = legacy.run_cli(agent=a1, out=out.append,
                                  lines=["/project hive", "hello bees", "/quit"])
            self.assertEqual(proj, "hive")
            out2 = []
            a2 = Agent(llm=MockLLM(), memory=Memory(os.path.join(d, "m.sqlite")))
            proj2 = legacy.run_cli(agent=a2, out=out2.append, lines=["second turn"])
            self.assertEqual(proj2, "hive")  # restart resumed the active project
            self.assertIn("project 'hive'", "\n".join(out2))
            self.assertEqual(a2.history[0]["content"], "hello bees")  # thread restored
            self.assertEqual(len(ProjectBridge(a2.memory).recent("hive")), 4)


class WebTest(unittest.TestCase):
    def test_chat_persists_and_resumes_across_backend_restart(self):
        from agent.web import Backend, make_handler
        d = tempfile.mkdtemp()
        env = {"PROJECTS_DB": os.path.join(d, "p.sqlite"), "LLM_PROVIDER": "mock",
               "HARK_API_TOKEN": "tok"}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("LLM_FALLBACK", None)

            def chat(backend, msg):
                srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(backend))
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{srv.server_address[1]}/api/chat",
                        data=json.dumps({"message": msg, "project": "web-proj"}).encode(),
                        headers={"Authorization": "Bearer tok",
                                 "Content-Type": "application/json"}, method="POST")
                    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    with op.open(req, timeout=10) as r:
                        return json.loads(r.read())
                finally:
                    srv.shutdown()
                    srv.server_close()

            r1 = chat(Backend(memory=Memory(os.path.join(d, "m.sqlite")),
                              catalog_path="/nonexistent"), "first")
            self.assertIn("MOCK", r1["reply"])
            self.assertTrue(r1["provider"].startswith("mock:"))
            b2 = Backend(memory=Memory(os.path.join(d, "m.sqlite")), catalog_path="/nonexistent")
            chat(b2, "second")
            msgs = b2.projects.recent("web-proj", 10)
            self.assertEqual([m["content"] for m in msgs if m["role"] == "user"],
                             ["first", "second"])
            self.assertEqual(b2.projects.active("web"), "web-proj")


class TelegramTest(unittest.TestCase):
    def test_active_project_restored_after_gateway_restart(self):
        from agent.telegram_bot import TelegramGateway
        d = tempfile.mkdtemp()
        env = {"PROJECTS_DB": os.path.join(d, "p.sqlite"),
               "MEMORY_DB": os.path.join(d, "m.sqlite"), "LLM_PROVIDER": "mock"}

        class GW(TelegramGateway):
            def __init__(self):
                super().__init__(token="x", allowed="5")
                self.sent = []

            def api(self, method, **params):
                self.sent.append(params)
                return {"ok": True}

        with mock.patch.dict(os.environ, env):
            os.environ.pop("LLM_FALLBACK", None)
            g1 = GW()
            g1.handle_message({"chat": {"id": 5}, "from": {"id": 5}, "message_id": 1,
                               "text": "/project apiary"})
            g1.handle_message({"chat": {"id": 5}, "from": {"id": 5}, "message_id": 2,
                               "text": "count the hives"})
            g2 = GW()  # restart: fresh process state
            g2.handle_message({"chat": {"id": 5}, "from": {"id": 5}, "message_id": 3,
                               "text": "and again"})
            self.assertEqual(g2.projects[5], "apiary")
            users = [m["content"] for m in g2._bridge.recent("apiary", 10) if m["role"] == "user"]
            self.assertEqual(users, ["count the hives", "and again"])
            self.assertIn("MOCK", g2.sent[-1]["text"])


if __name__ == "__main__":
    unittest.main()
