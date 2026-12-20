"""G18: Gemini + Cloudflare Workers AI adapters, ordered fallback, per-provider timeout,
error classification. All HTTP goes to a local fake server; no real service is called."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import socket
import threading
import time
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from agent.llm_chain import FallbackLLM, resolve_chain, call_with_deadline
from agent.providers import (CloudflareLLM, GeminiLLM, ProviderError, classify_error,
                             default_chain, make_llm, provider_configured)
from agent.mock_llm import MockLLM, MOCK_LABEL


class FakeAPI:
    """Local server. routes: path-prefix -> (status, json_body, delay_seconds)."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                ln = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(ln) or b"{}")
                outer.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()},
                                       "body": body})
                for prefix, (status, obj, delay) in outer.routes.items():
                    if self.path.startswith(prefix):
                        if delay:
                            time.sleep(delay)
                        data = json.dumps(obj).encode()
                        try:
                            self.send_response(status)
                            self.send_header("Content-Type", "application/json")
                            self.send_header("Content-Length", str(len(data)))
                            self.end_headers()
                            self.wfile.write(data)
                        except (BrokenPipeError, ConnectionResetError):
                            pass
                        return
                self.send_response(404)
                self.end_headers()

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


GEM_OK = {"candidates": [{"content": {"parts": [{"text": "gemini says hi"}]}}]}
CF_OK = {"success": True, "result": {"response": "cloudflare says hi"}}
MSGS = [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"}, {"role": "user", "content": "again"}]


class GeminiAdapterTest(unittest.TestCase):
    def test_request_shape_and_reply(self):
        api = FakeAPI({"/v1beta/models/": (200, GEM_OK, 0)})
        self.addCleanup(api.close)
        llm = GeminiLLM(model="gem-test", api_key="k-123", base_url=api.base + "/v1beta")
        msg = llm.chat(MSGS)
        self.assertEqual(msg.content, "gemini says hi")
        self.assertEqual(msg.tool_calls, [])
        self.assertEqual(llm.last_provider, "gemini:gem-test")
        req = api.requests[0]
        self.assertEqual(req["path"], "/v1beta/models/gem-test:generateContent")
        self.assertEqual(req["headers"].get("x-goog-api-key"), "k-123")
        self.assertNotIn("k-123", req["path"])  # key never in the URL
        self.assertEqual(req["body"]["systemInstruction"]["parts"][0]["text"], "be brief")
        self.assertEqual([c["role"] for c in req["body"]["contents"]], ["user", "model", "user"])

    def test_missing_key_is_config_error(self):
        with self.assertRaises(ProviderError) as cm:
            GeminiLLM(api_key="").chat(MSGS)
        self.assertEqual(cm.exception.kind, "config")

    def test_auth_error_classified(self):
        api = FakeAPI({"/": (403, {"error": "denied"}, 0)})
        self.addCleanup(api.close)
        with self.assertRaises(ProviderError) as cm:
            GeminiLLM(api_key="bad", base_url=api.base).chat(MSGS)
        self.assertEqual(cm.exception.kind, "auth")
        self.assertEqual(cm.exception.status, 403)


class CloudflareAdapterTest(unittest.TestCase):
    def test_request_shape_and_reply(self):
        api = FakeAPI({"/client/v4/accounts/acc1/ai/run/": (200, CF_OK, 0)})
        self.addCleanup(api.close)
        llm = CloudflareLLM(model="@cf/meta/test", account_id="acc1", api_token="tok",
                            base_url=api.base + "/client/v4")
        self.assertEqual(llm.chat(MSGS).content, "cloudflare says hi")
        req = api.requests[0]
        self.assertEqual(req["path"], "/client/v4/accounts/acc1/ai/run/@cf/meta/test")
        self.assertEqual(req["headers"].get("authorization"), "Bearer tok")
        self.assertEqual(req["body"]["messages"][0], {"role": "system", "content": "be brief"})

    def test_success_false_and_missing_env(self):
        api = FakeAPI({"/": (200, {"success": False, "errors": ["bad model"]}, 0)})
        self.addCleanup(api.close)
        with self.assertRaises(ProviderError) as cm:
            CloudflareLLM(account_id="a", api_token="t", base_url=api.base).chat(MSGS)
        self.assertEqual(cm.exception.kind, "bad_request")
        with self.assertRaises(ProviderError) as cm:
            CloudflareLLM(account_id="", api_token="").chat(MSGS)
        self.assertEqual(cm.exception.kind, "config")


class ClassifyTest(unittest.TestCase):
    def test_kinds(self):
        def http(code):
            return urllib.error.HTTPError("u", code, "x", {}, None)
        self.assertEqual(classify_error(http(401)), "auth")
        self.assertEqual(classify_error(http(429)), "rate_limit")
        self.assertEqual(classify_error(http(503)), "server")
        self.assertEqual(classify_error(http(400)), "bad_request")
        self.assertEqual(classify_error(socket.timeout("t")), "timeout")
        self.assertEqual(classify_error(urllib.error.URLError(ConnectionRefusedError())), "network")
        self.assertEqual(classify_error(ProviderError("x", "config")), "config")

        class APITimeoutError(Exception):
            pass

        class RateLimitError(Exception):
            status_code = 429
        self.assertEqual(classify_error(APITimeoutError("slow")), "timeout")
        self.assertEqual(classify_error(RateLimitError("x")), "rate_limit")
        self.assertEqual(classify_error(RuntimeError("down")), "unknown")


ENV_KEYS = ("GEMINI_API_KEY", "GEMINI_BASE_URL", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN",
            "CLOUDFLARE_AI_BASE_URL", "GROQ_API_KEY", "LLM_FALLBACK", "HARK_TIMEOUT_GEMINI",
            "HARK_TIMEOUT_CLOUDFLARE")


class ChainTest(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.pop(k, None) for k in ENV_KEYS}

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v

    def test_unset_providers_are_skipped_not_called(self):
        self.assertFalse(provider_configured("gemini"))
        self.assertFalse(provider_configured("cloudflare"))
        called = []
        fb = FallbackLLM(chain=[("gemini", "g"), ("cloudflare", "c"), ("mock", "m")],
                         factory=lambda p, m: called.append(p) or make_llm(p, m),
                         sleep=lambda s: None)
        msg = fb.chat([{"role": "user", "content": "x"}])
        self.assertIn(MOCK_LABEL, msg.content)
        self.assertEqual(called, ["mock"])
        self.assertEqual([a.get("kind") for a in fb.attempts[:2]], ["config", "config"])
        self.assertEqual(fb.last_provider, "mock:m")

    def test_ordered_fallback_gemini_500_then_cloudflare(self):
        api = FakeAPI({"/gem/": (500, {"error": "boom"}, 0),
                       "/cf/": (200, CF_OK, 0)})
        self.addCleanup(api.close)
        os.environ.update({"GEMINI_API_KEY": "g", "GEMINI_BASE_URL": api.base + "/gem",
                           "CLOUDFLARE_ACCOUNT_ID": "a", "CLOUDFLARE_API_TOKEN": "t",
                           "CLOUDFLARE_AI_BASE_URL": api.base + "/cf"})
        sleeps = []
        fb = FallbackLLM(chain=[("gemini", "gm"), ("cloudflare", "@cf/x")], sleep=sleeps.append)
        self.assertEqual(fb.chat(MSGS).content, "cloudflare says hi")
        self.assertEqual(fb.attempts[0]["kind"], "server")
        self.assertTrue(fb.attempts[1]["ok"])
        self.assertEqual(fb.last_provider, "cloudflare:@cf/x")
        self.assertEqual(len(sleeps), 1)  # backoff after a retryable error only
        self.assertEqual([r["path"].split("/")[1] for r in api.requests], ["gem", "cf"])

    def test_auth_error_no_backoff(self):
        api = FakeAPI({"/gem/": (401, {}, 0), "/cf/": (200, CF_OK, 0)})
        self.addCleanup(api.close)
        os.environ.update({"GEMINI_API_KEY": "g", "GEMINI_BASE_URL": api.base + "/gem",
                           "CLOUDFLARE_ACCOUNT_ID": "a", "CLOUDFLARE_API_TOKEN": "t",
                           "CLOUDFLARE_AI_BASE_URL": api.base + "/cf"})
        sleeps = []
        fb = FallbackLLM(chain=[("gemini", "gm"), ("cloudflare", "c")], sleep=sleeps.append)
        fb.chat(MSGS)
        self.assertEqual(fb.attempts[0]["kind"], "auth")
        self.assertEqual(sleeps, [])

    def test_per_provider_timeout(self):
        api = FakeAPI({"/gem/": (200, GEM_OK, 3), "/cf/": (200, CF_OK, 0)})
        self.addCleanup(api.close)
        os.environ.update({"GEMINI_API_KEY": "g", "GEMINI_BASE_URL": api.base + "/gem",
                           "CLOUDFLARE_ACCOUNT_ID": "a", "CLOUDFLARE_API_TOKEN": "t",
                           "CLOUDFLARE_AI_BASE_URL": api.base + "/cf",
                           "HARK_TIMEOUT_GEMINI": "0.5", "HARK_TIMEOUT_CLOUDFLARE": "5"})
        fb = FallbackLLM(chain=[("gemini", "gm"), ("cloudflare", "c")], sleep=lambda s: None)
        t0 = time.time()
        self.assertEqual(fb.chat(MSGS).content, "cloudflare says hi")
        self.assertLess(time.time() - t0, 2.5)
        self.assertEqual(fb.attempts[0]["kind"], "timeout")

    def test_hard_deadline_on_any_client(self):
        class Slow:
            def chat(self, *a, **k):
                time.sleep(2)
        fb = FallbackLLM(chain=[("slowprov", "m"), ("mock", "m")], timeouts={"slowprov": 0.2},
                         factory=lambda p, m: Slow() if p == "slowprov" else MockLLM(m),
                         sleep=lambda s: None)
        self.assertIn(MOCK_LABEL, fb.chat([{"role": "user", "content": "x"}]).content)
        self.assertEqual(fb.attempts[0]["kind"], "timeout")
        with self.assertRaises(ProviderError):
            call_with_deadline(lambda: time.sleep(1), 0.1, "p")

    def test_all_unconfigured_message(self):
        fb = FallbackLLM(chain=[("gemini", "g"), ("cloudflare", "c")], sleep=lambda s: None)
        with self.assertRaises(Exception) as cm:
            fb.chat(MSGS)
        self.assertIn("no provider was configured", str(cm.exception))

    def test_auto_chain_order(self):
        os.environ["LLM_FALLBACK"] = "auto"
        self.assertEqual([p for p, _ in resolve_chain()], ["ollama", "groq", "gemini", "cloudflare"])
        self.assertEqual([p for p, _ in default_chain()], ["ollama", "groq", "gemini", "cloudflare"])

    def test_make_llm_routes(self):
        self.assertIsInstance(make_llm("mock"), MockLLM)
        self.assertIsInstance(make_llm("gemini"), GeminiLLM)
        self.assertIsInstance(make_llm("cloudflare"), CloudflareLLM)
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "mock"}):
            self.assertIsInstance(make_llm(), MockLLM)


class MockProviderTest(unittest.TestCase):
    def test_deterministic_and_labelled(self):
        a = MockLLM().chat([{"role": "user", "content": "same input"}]).content
        b = MockLLM().chat([{"role": "user", "content": "same input"}]).content
        self.assertEqual(a, b)
        self.assertTrue(a.startswith(MOCK_LABEL))
        self.assertNotIn("live", a.lower())
        self.assertNotEqual(a, MockLLM().chat([{"role": "user", "content": "other"}]).content)


if __name__ == "__main__":
    unittest.main()
