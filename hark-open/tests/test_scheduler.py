try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import unittest
from agent.scheduler import Scheduler


class SchedulerTest(unittest.TestCase):
    def test_tick_runs_due_only(self):
        ran = []
        s = Scheduler()
        s.add("a", 10, lambda: ran.append("a"))
        s.add("b", 1000, lambda: ran.append("b"))
        import time
        now = time.time()
        for j in s.jobs:
            j[3] = now - 1 if j[0] == "a" else now + 999
        s.tick(now)
        self.assertEqual(ran, ["a"])

    def test_tick_continues_after_error(self):
        ran = []
        s = Scheduler()

        def boom():
            raise RuntimeError("x")
        s.add("boom", 1, boom)
        s.add("ok", 1, lambda: ran.append("ok"))
        import time
        now = time.time()
        for j in s.jobs:
            j[3] = now - 1
        s.tick(now)  # must not raise
        self.assertEqual(ran, ["ok"])


if __name__ == "__main__":
    unittest.main()
