"""G3: standing scheduler persists jobs + run history in SQLite and recovers due, missed
and in-flight jobs after a restart (simulated by reopening the same DB file)."""
try:
    from . import _hark_test_env  # noqa: F401  (X7: temp data dirs)
except ImportError:
    import _hark_test_env  # noqa: F401
import os
import tempfile
import unittest

from agent.core import Agent
from agent.jobs import JobStore
from agent.memory import Memory
from agent.mock_llm import MockLLM
from agent.standing_scheduler import StandingScheduler, scheduler_db_path


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


class SchedTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = os.path.join(self.dir, "sched.sqlite")
        self.clock = Clock()
        self.count = {"n": 0}

    def make(self, owner, **kw):
        s = StandingScheduler(self.db, owner=owner, clock=self.clock, **kw)
        s.register_callable("count", self._count)
        return s

    def _count(self):
        self.count["n"] += 1
        return f"ran {self.count['n']}"

    def test_due_job_runs_and_reschedules(self):
        s = self.make("a")
        s.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t)
        self.assertEqual(s.tick(), [("c", "ok")])
        self.assertEqual(s.tick(), [])  # not due again yet
        self.clock.t += 60
        self.assertEqual(s.tick(), [("c", "ok")])
        self.assertEqual(self.count["n"], 2)
        runs = s.runs("c")
        self.assertEqual([r["status"] for r in runs], ["ok", "ok"])
        self.assertEqual(s.job("c")["next_run"], self.clock.t + 60)

    def test_jobs_and_history_survive_restart(self):
        s1 = self.make("a")
        s1.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t)
        s1.tick()
        nxt = s1.job("c")["next_run"]
        s1.close()
        s2 = self.make("b")
        s2.add_job("c", 60, kind="callable", payload={"name": "count"})  # re-register on start
        self.assertEqual(s2.job("c")["next_run"], nxt)  # not reset by re-registration
        self.assertEqual(len(s2.runs("c")), 1)

    def test_inflight_job_recovered_after_crash(self):
        s1 = self.make("dead-proc", lease_seconds=600)
        s1.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t)
        job = s1.job("c")
        self.assertIsNotNone(s1._claim(job, self.clock.t))  # claimed, then the process "dies"
        s1.close()
        s2 = self.make("new-proc")
        self.assertEqual(s2.tick(), [])  # still leased by the dead owner
        self.assertEqual(s2.recover(takeover=False)["interrupted"], [])  # lease not expired
        rec = s2.recover(takeover=True)  # single-instance start reclaims it
        self.assertEqual(rec["interrupted"], ["c"])
        self.assertEqual(s2.tick(), [("c", "ok")])
        statuses = [r["status"] for r in reversed(s2.runs("c"))]
        self.assertEqual(statuses, ["interrupted", "ok"])
        self.assertIn("dead-proc", s2.runs("c")[1]["detail"])

    def test_expired_lease_recovered_without_takeover(self):
        s1 = self.make("dead", lease_seconds=30)
        s1.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t)
        s1._claim(s1.job("c"), self.clock.t)
        s1.close()
        self.clock.t += 31
        s2 = self.make("new")
        self.assertEqual(s2.recover()["interrupted"], ["c"])
        self.assertEqual(s2.tick(), [("c", "ok")])

    def test_missed_runs_coalesced(self):
        s1 = self.make("a")
        s1.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t + 60)
        s1.close()
        self.clock.t += 60 + 600  # machine was off for 10 slots
        s2 = self.make("b")
        self.assertEqual(s2.recover()["missed"], ["c"])
        self.assertEqual(s2.tick(), [("c", "ok")])
        self.assertEqual(self.count["n"], 1)  # once, not ten times
        self.assertIn("missed 10 slot(s)", s2.runs("c")[0]["detail"])
        self.assertEqual(s2.job("c")["next_run"], self.clock.t + 60)

    def test_error_recorded_and_job_kept(self):
        s = self.make("a")
        s.register_callable("boom", lambda: 1 / 0)
        s.add_job("b", 30, kind="callable", payload={"name": "boom"}, first_run=self.clock.t)
        self.assertEqual(s.tick(), [("b", "error")])
        j = s.job("b")
        self.assertEqual(j["status"], "idle")
        self.assertIn("ZeroDivisionError", j["last_error"])
        self.assertEqual(s.runs("b")[0]["status"], "error")

    def test_task_job_through_mock_agent_and_unattended_deny(self):
        mem = Memory(":memory:")
        s = self.make("a", agent_factory=lambda: Agent(llm=MockLLM(), memory=mem))
        s.add_job("t", 60, kind="task", payload={"task": "daily digest"}, first_run=self.clock.t)
        self.assertEqual(s.tick(), [("t", "ok")])
        self.assertIn("MOCK", s.job("t")["last_result"])

        class Denier:
            unattended = False

            def run(self, task):
                return "DENIED_NO_APPROVER: no approver in nested/unattended runs."
        s.agent_factory = Denier
        s.add_job("t2", 60, kind="task", payload={"task": "send email"}, first_run=self.clock.t)
        self.assertEqual(s.tick(), [("t2", "waiting_approval")])

    def test_job_queue_kind_drains_jobstore(self):
        mem = Memory(os.path.join(self.dir, "m.sqlite"))
        jid = JobStore(mem).add("task", {"task": "queued work"})
        s = self.make("a", memory=mem,
                      agent_factory=lambda: Agent(llm=MockLLM(), memory=mem))
        s.add_job("job-queue", 30, kind="job_queue", first_run=self.clock.t)
        self.assertEqual(s.tick(), [("job-queue", "ok")])
        self.assertEqual(JobStore(mem).get(jid)["status"], "done")

    def test_run_forever_recovers_then_ticks(self):
        s1 = self.make("dead")
        s1.add_job("c", 60, kind="callable", payload={"name": "count"}, first_run=self.clock.t)
        s1._claim(s1.job("c"), self.clock.t)
        s1.close()
        notes = []
        s2 = self.make("new", notify=notes.append)
        self.assertEqual(s2.run_forever(poll_seconds=0, max_ticks=2), 2)
        self.assertEqual(self.count["n"], 1)
        self.assertTrue(any("recovered" in n for n in notes))

    def test_bad_kind_and_db_path(self):
        s = self.make("a")
        with self.assertRaises(ValueError):
            s.add_job("x", 5, kind="nope")
        self.assertEqual(scheduler_db_path(Memory(":memory:")), os.environ["SCHEDULER_DB"])


if __name__ == "__main__":
    unittest.main()
