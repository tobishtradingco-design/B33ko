"""Gateway HMAC parity: hark-open/deploy/gateway_hmac.py (Python verifier) and
cloudflare-worker-gateway/src/hmac.ts (Worker signer) must produce identical signatures.
The cross-language half runs hmac.ts under node (type stripping); skipped when node or
the gateway source is absent. Offline: random secrets, no network."""
try:
    from . import _hark_test_env  # noqa: F401
except ImportError:
    import _hark_test_env  # noqa: F401
import json
import os
import secrets
import shutil
import subprocess
import unittest

from agent.web import gateway_hmac

HERE = os.path.dirname(os.path.abspath(__file__))
HMAC_TS = os.path.normpath(os.path.join(HERE, "..", "..", "cloudflare-worker-gateway", "src",
                                        "hmac.ts"))
NODE = shutil.which("node")

NODE_SCRIPT = r"""
const [file, input] = process.argv.slice(-2);
const m = await import(file);
const cases = JSON.parse(input);
const out = [];
for (const c of cases) {
  const headers = await m.signRequest(c.secret, c.method, c.path, c.body, c.ts);
  const verified = await m.verifyRequest(c.secret, new Headers(c.verify_headers || headers),
    c.method, c.path, c.body, c.ts + 1);
  out.push({ headers, verified });
}
console.log(JSON.stringify(out));
"""


def run_node(cases):
    cmd = [NODE, "--experimental-strip-types", "--no-warnings", "--input-type=module",
           "-e", NODE_SCRIPT, "--", "file://" + HMAC_TS, json.dumps(cases)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        if "bad option" in p.stderr or "ERR_UNKNOWN_FILE_EXTENSION" in p.stderr:
            raise unittest.SkipTest("this node cannot strip TypeScript types (needs >= 22.6)")
        raise AssertionError("node failed running hmac.ts: " + p.stderr[-500:])
    return json.loads(p.stdout.strip().splitlines()[-1])


class PythonVerifierTest(unittest.TestCase):
    def test_roundtrip_and_rejections(self):
        g = gateway_hmac()
        s = secrets.token_hex(16)
        body = b'{"update_id":1}'
        h = g.sign(s, "post", "/api/telegram/update?x=1", body, now=1_700_000_000)
        ok = lambda **kw: g.verify_request(**{"secret": s, "headers": h, "method": "POST",  # noqa: E731
                                              "path_and_query": "/api/telegram/update?x=1",
                                              "body": body, "now": 1_700_000_010, **kw})
        self.assertTrue(ok())
        self.assertFalse(ok(secret=""))
        self.assertFalse(ok(secret="other"))
        self.assertFalse(ok(body=body + b" "))
        self.assertFalse(ok(path_and_query="/api/telegram/update"))
        self.assertFalse(ok(method="GET"))
        self.assertFalse(ok(now=1_700_000_000 + 301))
        self.assertFalse(ok(headers={"X-Hark-Timestamp": h["X-Hark-Timestamp"],
                                     "X-Hark-Signature": "v2=" + h["X-Hark-Signature"][3:]}))
        self.assertFalse(ok(headers={}))

    def test_canonical_string_shape(self):
        c = gateway_hmac().canonical_string(5, "post", "/p?q=1", b"")
        self.assertEqual(c.split("\n")[:4], ["v1", "5", "POST", "/p?q=1"])
        self.assertEqual(c.split("\n")[4],
                         "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")


@unittest.skipIf(not NODE, "node not installed")
@unittest.skipIf(not os.path.exists(HMAC_TS), "cloudflare-worker-gateway/src/hmac.ts absent")
class CrossLanguageTest(unittest.TestCase):
    def test_signatures_match_both_ways(self):
        g = gateway_hmac()
        cases = []
        for body in ('{"update_id":7,"message":{"text":"hi"}}', "", "caf\u00e9 \u2603"):
            cases.append({"secret": secrets.token_hex(20), "method": "POST",
                          "path": "/api/telegram/update", "body": body, "ts": 1_700_000_123})
        cases.append({"secret": "s" + secrets.token_hex(4), "method": "get",
                      "path": "/api/status?verbose=1&a=b", "body": "", "ts": 1_800_000_000})
        # Python-signed headers handed to the Worker verifier
        py = [g.sign(c["secret"], c["method"], c["path"], c["body"].encode(), now=c["ts"])
              for c in cases]
        node_sign = run_node(cases)
        node_verify = run_node([{**c, "verify_headers": h} for c, h in zip(cases, py)])
        for c, p, n, v in zip(cases, py, node_sign, node_verify):
            self.assertEqual(p, n["headers"], c)          # identical signature
            self.assertTrue(n["verified"])                 # worker verifies its own
            self.assertTrue(v["verified"])                 # worker verifies Python's
            self.assertTrue(g.verify_request(c["secret"], n["headers"], c["method"], c["path"],
                                             c["body"].encode(), now=c["ts"] + 1))

    def test_worker_rejects_tampered_python_signature(self):
        g = gateway_hmac()
        c = {"secret": secrets.token_hex(8), "method": "POST", "path": "/api/telegram/update",
             "body": "{}", "ts": 1_700_000_000}
        h = g.sign(c["secret"], "POST", c["path"], b"{}", now=c["ts"])
        h["X-Hark-Signature"] = h["X-Hark-Signature"][:-1] + (
            "0" if h["X-Hark-Signature"][-1] != "0" else "1")
        self.assertFalse(run_node([{**c, "verify_headers": h}])[0]["verified"])


if __name__ == "__main__":
    unittest.main()
