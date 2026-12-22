"""Static checks on docker-compose.yml and Dockerfile (no docker needed)."""
import pathlib, re, unittest
try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = pathlib.Path(__file__).resolve().parents[1]

@unittest.skipIf(yaml is None, "PyYAML not installed")
class ComposeTests(unittest.TestCase):
    def setUp(self):
        self.svc = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    def test_profiles(self):
        self.assertFalse(self.svc["hark"].get("profiles"))
        for name, s in self.svc.items():
            if name != "hark":
                self.assertTrue(s.get("profiles"), name)
    def test_healthchecks(self):
        for name, s in self.svc.items():
            self.assertTrue(s.get("healthcheck"), name)
    def test_loopback_ports(self):
        for name, s in self.svc.items():
            for p in s.get("ports") or []:
                self.assertTrue(str(p).startswith("127.0.0.1:"), (name, p))
    def test_hark_hardening(self):
        for name in ("hark", "hark-scheduler"):
            s = self.svc[name]
            self.assertTrue(s.get("read_only"), name)
            self.assertNotEqual(s.get("user"), "root")
    def test_dockerfile_non_root(self):
        users = re.findall(r"^USER\s+(\S+)", (ROOT / "Dockerfile").read_text(), re.M)
        self.assertTrue(users and users[-1] != "root")

if __name__ == "__main__":
    unittest.main()
