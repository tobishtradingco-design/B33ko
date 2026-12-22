"""G34 hosts against FakeTransport: Vercel /v2/files + /v13/deployments, Cloudflare Pages
Direct Upload (with an injected hasher), the blake3 wrangler fallback, not-configured."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import base64
import hashlib
import json
import os
import unittest

from agent.integrations.status import NotConfigured
from agent.integrations.transport import FakeTransport
from agent.publish import hosts
from agent.publish.hosts import CloudflarePagesHost, PublishError, VercelHost

FILES = [("index.html", b"<h1>hi</h1>"), ("style.css", b"body{}"), ("img/a.svg", b"<svg/>")]
ENV = ("VERCEL_TOKEN", "VERCEL_ORG_ID", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")


class EnvCase(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.pop(k, None) for k in ENV}

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


class VercelTest(EnvCase):
    def test_not_configured_makes_no_call(self):
        http = FakeTransport()
        with self.assertRaises(NotConfigured) as cm:
            VercelHost(transport=http).publish("site", FILES)
        self.assertIn("VERCEL_TOKEN", str(cm.exception))
        self.assertEqual(http.calls, [])
        self.assertEqual(hosts.status_all()["vercel"]["status"], "not configured")

    def test_upload_then_deploy(self):
        os.environ["VERCEL_TOKEN"] = "vt-secret"
        os.environ["VERCEL_ORG_ID"] = "team_abc"
        http = FakeTransport([(200, {})] * 3 + [(200, {"id": "dpl_1", "url": "site-x.vercel.app",
                                                        "readyState": "QUEUED"})])
        out = VercelHost(transport=http).publish("my-site", FILES)
        self.assertEqual(out["url"], "https://site-x.vercel.app")
        self.assertEqual(out["state"], "QUEUED")  # as reported, never "live"
        uploads, deploy = http.calls[:3], http.calls[3]
        for (rel, data), c in zip(FILES, uploads):
            self.assertEqual(c["url"], "https://api.vercel.com/v2/files?teamId=team_abc")
            self.assertEqual(c["headers"]["x-vercel-digest"], hashlib.sha1(data).hexdigest())
            self.assertEqual(c["headers"]["Authorization"], "Bearer vt-secret")
            self.assertEqual(c["body"], data)
        self.assertEqual(deploy["url"], "https://api.vercel.com/v13/deployments?teamId=team_abc")
        body = json.loads(deploy["body"])
        self.assertEqual(body["name"], "my-site")
        self.assertEqual([f["file"] for f in body["files"]], [r for r, _ in FILES])
        self.assertEqual(body["files"][0]["sha"], hashlib.sha1(FILES[0][1]).hexdigest())
        self.assertNotIn("vt-secret", json.dumps(out))

    def test_errors_and_validation(self):
        os.environ["VERCEL_TOKEN"] = "t"
        http = FakeTransport([(403, {"error": {"message": "forbidden"}})])
        with self.assertRaises(PublishError) as cm:
            VercelHost(transport=http).publish("site", FILES)
        self.assertIn("forbidden", str(cm.exception))
        for bad in ("", "Bad_Name", "-x", "a" * 80, "../x"):
            with self.assertRaises(PublishError):
                VercelHost(transport=FakeTransport()).publish(bad, FILES)
        # personal account: no teamId query
        os.environ["VERCEL_ORG_ID"] = "usr_1"
        http = FakeTransport([(200, {})] * 3 + [(200, {"id": "d", "url": "u.vercel.app"})])
        VercelHost(transport=http).publish("site", FILES)
        self.assertEqual(http.calls[0]["url"], "https://api.vercel.com/v2/files")


def fake_hex(b):
    return hashlib.sha256(b).hexdigest()


class CloudflareTest(EnvCase):
    def setUp(self):
        super().setUp()
        os.environ["CLOUDFLARE_API_TOKEN"] = "cf-secret"
        os.environ["CLOUDFLARE_ACCOUNT_ID"] = "acct1"

    def test_hash_format(self):
        h = hosts.pages_hash(b"abc", "index.html", fake_hex)
        self.assertEqual(h, fake_hex(base64.b64encode(b"abc") + b"html")[:32])
        self.assertEqual(hosts.pages_hash(b"abc", "dir.v1/README", fake_hex),
                         fake_hex(base64.b64encode(b"abc"))[:32])

    def test_no_blake3_gives_wrangler_fallback(self):
        orig = hosts.blake3_hasher
        hosts.blake3_hasher = lambda: None
        try:
            http = FakeTransport()
            with self.assertRaises(PublishError) as cm:
                CloudflarePagesHost(transport=http).publish("site", FILES, site_dir="/w/sites/s")
        finally:
            hosts.blake3_hasher = orig
        msg = str(cm.exception)
        self.assertIn("pip install blake3", msg)
        self.assertIn("npx wrangler pages deploy /w/sites/s --project-name site", msg)
        self.assertEqual(http.calls, [])

    def test_direct_upload_flow(self):
        hashes = {"/" + r: hosts.pages_hash(d, r, fake_hex) for r, d in FILES}
        missing = [hashes["/index.html"], hashes["/img/a.svg"]]
        ok = lambda res: (200, {"success": True, "result": res})  # noqa: E731
        http = FakeTransport([ok({"jwt": "JWT1"}), ok(missing), ok(True), ok(True),
                              ok({"id": "dep1", "url": "https://abc.site.pages.dev",
                                  "latest_stage": {"name": "deploy", "status": "active"}})])
        out = CloudflarePagesHost(transport=http, hasher=fake_hex).publish("site", FILES)
        urls = [c["url"] for c in http.calls]
        base = "https://api.cloudflare.com/client/v4"
        self.assertEqual(urls, [f"{base}/accounts/acct1/pages/projects/site/upload-token",
                                f"{base}/pages/assets/check-missing",
                                f"{base}/pages/assets/upload",
                                f"{base}/pages/assets/upsert-hashes",
                                f"{base}/accounts/acct1/pages/projects/site/deployments"])
        self.assertEqual(http.calls[0]["headers"]["Authorization"], "Bearer cf-secret")
        self.assertEqual(http.calls[1]["headers"]["Authorization"], "Bearer JWT1")
        up = json.loads(http.calls[2]["body"])
        self.assertEqual(sorted(i["key"] for i in up), sorted(missing))  # only missing ones
        self.assertTrue(all(i["base64"] for i in up))
        dep = http.calls[4]
        self.assertTrue(dep["headers"]["Content-Type"].startswith("multipart/form-data"))
        self.assertIn(json.dumps(hashes, sort_keys=True).encode(), dep["body"])
        self.assertEqual(out["uploaded"], 2)
        self.assertEqual(out["state"], "deploy:active")
        self.assertNotIn("cf-secret", json.dumps(out))

    def test_api_failure(self):
        http = FakeTransport([(403, {"success": False, "errors": [{"message": "auth"}]})])
        with self.assertRaises(PublishError):
            CloudflarePagesHost(transport=http, hasher=fake_hex).publish("site", FILES)

    def test_make_host(self):
        self.assertIsInstance(hosts.make_host("cloudflare-pages"), CloudflarePagesHost)
        with self.assertRaises(PublishError):
            hosts.make_host("netlify")


if __name__ == "__main__":
    unittest.main()
