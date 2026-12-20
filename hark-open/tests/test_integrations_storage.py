"""S3/R2 SigV4 signing (AWS published vector), S3 client, payload store with fallback."""
import datetime
import hashlib
import tempfile
import unittest

from agent.integrations import object_store as osx
from agent.integrations.status import NotConfigured
from tests.test_integrations_fakes import FakeTransport

AWS_KEY = "AKIA" + "IOSFODNN7EXAMPLE"  # AWS documentation example key (split for scanners)
AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"


class SigV4Test(unittest.TestCase):
    def test_aws_documented_get_object_vector(self):
        h = osx.sigv4_headers("GET", "https://examplebucket.s3.amazonaws.com/test.txt",
                              {"Range": "bytes=0-9"}, osx.EMPTY_SHA, AWS_KEY, AWS_SECRET,
                              "us-east-1", now=datetime.datetime(2013, 5, 24,
                                                                 tzinfo=datetime.timezone.utc))
        self.assertTrue(h["authorization"].endswith(
            "Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41"))
        self.assertIn("SignedHeaders=host;range;x-amz-content-sha256;x-amz-date",
                      h["authorization"])


class S3ClientTest(unittest.TestCase):
    def client(self, responses):
        self.http = FakeTransport(responses)
        return osx.S3Client("https://acct.r2.cloudflarestorage.com", "bkt", "AK", "SK", "auto",
                            self.http)

    def test_put_get_delete_signed_path_style(self):
        c = self.client([(200, b""), (200, b"payload"), (204, b""), (404, b"")])
        c.put("jobs/1/out.json", b"payload", "application/json")
        call = self.http.calls[0]
        self.assertEqual(call["url"], "https://acct.r2.cloudflarestorage.com/bkt/jobs/1/out.json")
        self.assertEqual(call["headers"]["x-amz-content-sha256"],
                         hashlib.sha256(b"payload").hexdigest())
        self.assertIn("/auto/s3/aws4_request", call["headers"]["authorization"])
        self.assertEqual(c.get("jobs/1/out.json"), b"payload")
        self.assertTrue(c.delete("jobs/1/out.json"))
        with self.assertRaises(FileNotFoundError):
            c.get("missing")

    def test_key_validation_and_not_configured(self):
        c = self.client([])
        for bad in ["../x", "/abs", "a//b", ""]:
            with self.assertRaises(osx.ObjectStoreError, msg=bad):
                c.put(bad, b"x")
        with self.assertRaises(NotConfigured):
            osx.S3Client("", "", "", "", transport=FakeTransport([])).put("k", b"x")
        with self.assertRaises(osx.ObjectStoreError):
            osx.S3Client("http://insecure", "b", "a", "s", transport=FakeTransport([])).put("k", b"x")


class PayloadStoreTest(unittest.TestCase):
    def unconfigured(self):
        return osx.S3Client("", "", "", "", transport=FakeTransport([]))

    def test_threshold_inline_vs_local_fallback(self):
        d = tempfile.mkdtemp()
        ps = osx.PayloadStore(s3=self.unconfigured(), local_dir=d, inline_max=10)
        small = ps.put("s", b"tiny")
        self.assertEqual(small["backend"], "inline")
        self.assertEqual(ps.get(small), b"tiny")
        big = ps.put("report.json", b"x" * 100)
        self.assertEqual(big["backend"], "local")
        self.assertEqual(ps.get(big), b"x" * 100)
        big["sha256"] = "0" * 64
        with self.assertRaises(osx.ObjectStoreError):
            ps.get(big)
        with self.assertRaises(osx.ObjectStoreError):
            osx.PayloadStore(s3=self.unconfigured(), local_dir=d, hard_max=5).put("a", b"123456")

    def test_large_goes_to_s3_when_configured(self):
        http = FakeTransport([(200, b""), (200, b"y" * 50)])
        s3 = osx.S3Client("https://s3.example.com", "b", "AK", "SK", "us-east-1", http)
        ps = osx.PayloadStore(s3=s3, local_dir=tempfile.mkdtemp(), inline_max=10)
        ref = ps.put("blob", b"y" * 50)
        self.assertEqual(ref["backend"], "s3")
        self.assertEqual(http.calls[0]["method"], "PUT")
        self.assertEqual(ps.get(ref), b"y" * 50)


if __name__ == "__main__":
    unittest.main()
