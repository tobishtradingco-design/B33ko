try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import time
import unittest

from tests.test_toolkit_common import FakeTransport, Response, agent_for, env, handlers, make_ctx


def fake_embed_handler(method, url, headers, body):
    """Deterministic 3-d embeddings keyed on words, OpenAI response shape."""
    req = json.loads(body)
    vecs = []
    for t in req["input"]:
        t = t.lower()
        vecs.append([float("bee" in t or "honey" in t), float("car" in t), 0.1])
    return Response(200, {}, json.dumps({"data": [{"index": i, "embedding": v}
                                                  for i, v in enumerate(vecs)]}).encode())


class EmbeddingsAndVectorTest(unittest.TestCase):
    def test_local_provider_offline(self):
        ctx = make_ctx()
        f, _ = handlers(ctx)
        with env(HARK_EMBED_PROVIDER="local"):
            self.assertEqual(json.loads(f["embed_text"](text="hi"))["provider"], "local")
            for k, t in [("d1", "the bee likes honey"), ("d2", "fast red car engine"),
                         ("d3", "bee hive honey comb")]:
                f["vector_upsert"](doc_key=k, text=t)
            hits = json.loads(f["vector_search"](query="honey bee", k=2))
        self.assertEqual({h["doc_key"] for h in hits}, {"d1", "d3"})
        self.assertGreater(hits[0]["score"], 0)

    def test_openai_compatible_provider_and_sqlite_cosine(self):
        t = FakeTransport(handler=fake_embed_handler)
        ctx = make_ctx(transport=t)
        f, _ = handlers(ctx)
        with env(HARK_EMBED_PROVIDER="openai", HARK_EMBED_API_KEY="k",
                 HARK_EMBED_BASE_URL="https://emb.example/v1"):
            f["vector_upsert"](doc_key="a", text="Bee", namespace="ns", meta='{"src": 1}')
            f["vector_upsert"](doc_key="b", text="Car", namespace="ns")
            f["vector_upsert"](doc_key="a", text="Honey bee", namespace="ns", meta='{"src": 1}')  # upsert replaces
            hits = json.loads(f["vector_search"](query="bee", namespace="ns", k=5))
            self.assertEqual(hits[0]["doc_key"], "a")
            self.assertEqual(hits[0]["text"], "Honey bee")
            self.assertEqual(hits[0]["meta"], {"src": 1})
            self.assertAlmostEqual(hits[0]["score"], 1.0, places=5)
            self.assertAlmostEqual(hits[1]["score"], 0.01 / 1.01, places=5)
            self.assertEqual(len(hits), 2)
            self.assertEqual(json.loads(f["vector_delete"](doc_key="b", namespace="ns")),
                             {"deleted": 1})
        self.assertEqual(t.calls[0]["url"], "https://emb.example/v1/embeddings")
        self.assertEqual(t.calls[0]["headers"]["Authorization"], "Bearer k")
        rows = ctx.memory.conn.execute("SELECT COUNT(*) FROM vectors").fetchone()[0]
        self.assertEqual(rows, 1)

    def test_provider_not_configured_and_http_error(self):
        from agent.toolkit.ai import OpenAICompatibleEmbeddings
        with env(HARK_EMBED_API_KEY=None, OPENAI_API_KEY=None):
            with self.assertRaises(Exception) as cm:
                OpenAICompatibleEmbeddings(transport=FakeTransport()).embed(["x"])
            self.assertIn("not configured", str(cm.exception))
        p = OpenAICompatibleEmbeddings(api_key="k", transport=FakeTransport(
            [(401, {"error": {"message": "bad key"}})]))
        with self.assertRaises(RuntimeError):
            p.embed(["x"])

    def test_cosine(self):
        from agent.toolkit.ai import cosine
        self.assertAlmostEqual(cosine([1, 0], [1, 0]), 1.0)
        self.assertEqual(cosine([1, 0], [0, 1]), 0.0)
        self.assertEqual(cosine([0, 0], [1, 1]), 0.0)
        self.assertEqual(cosine([1], [1, 2]), 0.0)


class TTSTest(unittest.TestCase):
    def test_tts_writes_audio(self):
        t = FakeTransport([Response(200, {"content-type": "audio/mpeg"}, b"ID3fakeaudio")])
        ctx = make_ctx(transport=t)
        f, _ = handlers(ctx)
        with env(HARK_TTS_API_KEY="k"):
            res = json.loads(f["tts_speak"](text="hello", path="out/hi.mp3", voice="", fmt="mp3"))
        self.assertEqual((ctx.workspace / "out/hi.mp3").read_bytes(), b"ID3fakeaudio")
        self.assertEqual(res["bytes"], 12)
        body = json.loads(t.calls[0]["body"])
        self.assertEqual(body["input"], "hello")
        self.assertTrue(t.calls[0]["url"].endswith("/audio/speech"))

    def test_tts_not_configured(self):
        f, _ = handlers(make_ctx(transport=FakeTransport()))
        with env(HARK_TTS_API_KEY=None, OPENAI_API_KEY=None):
            self.assertIn("not configured", f["tts_speak"](text="hi", path="", voice="", fmt="mp3"))
        with env(HARK_TTS_API_KEY="k"):
            self.assertIn("format", f["tts_speak"](text="hi", path="", voice="", fmt="exe"))


class EventBusTest(unittest.TestCase):
    def test_publish_subscribe_history_and_wildcards(self):
        from agent.toolkit.automation import EventBus
        bus = EventBus(keep=3)
        got = []
        unsub = bus.subscribe("order.*", got.append)
        bus.subscribe("order.paid", lambda e: 1 / 0)  # failing handler is isolated
        r = bus.publish("order.paid", {"id": 1})
        self.assertEqual(r["delivered"], 1)
        self.assertEqual(r["errors"], 1)
        bus.publish("user.new", {})
        unsub()
        bus.publish("order.shipped", {})
        self.assertEqual([e["topic"] for e in got], ["order.paid"])
        self.assertEqual(len(bus.history()), 3)
        self.assertEqual([e["topic"] for e in bus.history("order.*")],
                         ["order.paid", "order.shipped"])

    def test_tools(self):
        from agent.toolkit.automation import EventBus
        ctx = make_ctx()
        ctx.event_bus = EventBus()
        f, _ = handlers(ctx)
        f["event_publish"](topic="t.one", payload='{"a": 1}')
        h = json.loads(f["event_history"](topic="t.*"))
        self.assertEqual(h[0]["payload"], {"a": 1})


class WebhookTest(unittest.TestCase):
    def test_sign_verify(self):
        from agent.toolkit.automation import SIG_HEADER, TS_HEADER, sign, verify
        h = sign("s3cret", b'{"x":1}', ts=1000)
        self.assertTrue(verify("s3cret", b'{"x":1}', h, now=1100))
        self.assertFalse(verify("s3cret", b'{"x":2}', h, now=1100))
        self.assertFalse(verify("other", b'{"x":1}', h, now=1100))
        self.assertFalse(verify("s3cret", b'{"x":1}', h, now=2000))  # replay window
        self.assertFalse(verify("s3cret", b'{"x":1}', {TS_HEADER: "1000"}, now=1000))
        self.assertTrue(h[SIG_HEADER].startswith("sha256="))

    def test_inbound_registry_publishes_verified(self):
        from agent.toolkit.automation import EventBus, WebhookRegistry, sign
        ctx = make_ctx()
        ctx.event_bus = EventBus()
        f, _ = handlers(ctx)
        reg = json.loads(f["webhook_register_inbound"](name="github", topic=""))
        self.assertEqual(reg["topic"], "webhook.github")
        self.assertNotIn("secret", f["webhook_list_inbound"]())
        self.assertIn("ERROR", f["webhook_register_inbound"](name="Bad Name!", topic=""))
        wr = WebhookRegistry(ctx)
        body = b'{"action": "push"}'
        code, _ = wr.handle("github", body, sign("wrong", body))
        self.assertEqual(code, 401)
        self.assertEqual(wr.handle("nope", body, {})[0], 404)
        code, out = wr.handle("github", body, sign(reg["secret"], body))
        self.assertEqual(code, 200)
        self.assertEqual(ctx.event_bus.history("webhook.github")[0]["payload"], {"action": "push"})
        self.assertEqual(json.loads(f["webhook_list_inbound"]())[0]["hits"], 1)
        self.assertEqual(json.loads(f["webhook_remove_inbound"](name="github")), {"removed": 1})

    def test_outbound_is_gated_and_signed(self):
        from agent.toolkit.automation import verify
        t = FakeTransport([(200, {"ok": True})])
        ctx = make_ctx(transport=t)
        f, _ = handlers(ctx)
        args = {"url": "https://hooks.example.com/in", "payload": '{"n": 1}'}
        with env(HARK_WEBHOOK_SECRET=None):
            self.assertIn("not configured", f["webhook_send"](**args))
        with env(HARK_WEBHOOK_SECRET="whsec"):
            self.assertIn("DENIED", f["webhook_send"](**args))
            self.assertIn("https", f["webhook_send"](url="http://x.example", payload="{}"))
            self.assertEqual(t.calls, [])
            self.assertIn("DENIED", agent_for(ctx, approve=lambda n, a: False)
                          ._invoke("webhook_send", args))
            self.assertEqual(t.calls, [])
            out = json.loads(agent_for(ctx)._invoke("webhook_send", args))
        self.assertEqual(out, {"status": 200, "ok": True})
        c = t.calls[0]
        self.assertEqual(c["body"], b'{"n":1}')
        self.assertTrue(verify("whsec", c["body"], c["headers"], now=time.time()))

    def test_outbound_ssrf_guard_without_injected_transport(self):
        from agent.toolkit.automation import send_webhook
        for url in ("https://127.0.0.1/x", "https://localhost/x", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                send_webhook(url, {}, "s")


if __name__ == "__main__":
    unittest.main()
