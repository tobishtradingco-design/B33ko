"""Stdlib proactivity engine + persistent JobStore background runner."""
import threading
import time
import traceback


class Scheduler:
    def __init__(self):
        self.jobs = []  # [name, seconds, func, next_run]
        self._stop = threading.Event()
        self._thread = None

    def add(self, name, seconds, func, run_immediately=False):
        nxt = time.time() + (0 if run_immediately else seconds)
        self.jobs.append([name, seconds, func, nxt])

    def tick(self, now=None):
        """Run due jobs once. Exposed separately so it can be tested without threads."""
        now = now or time.time()
        for job in self.jobs:
            if now >= job[3]:
                job[3] = now + job[1]
                try:
                    job[2]()
                except Exception:
                    traceback.print_exc()

    def start(self):
        if self._thread:
            return

        def loop():
            while not self._stop.wait(1.0):
                self.tick()

        self._thread = threading.Thread(target=loop, daemon=True, name="hark-scheduler")
        self._thread.start()

    def stop(self):
        self._stop.set()


class JobRunner:
    """Executes due jobs from JobStore with default-deny on unattended irreversible tools."""

    def __init__(self, job_store, agent_factory, notify=None, poll_interval=0.5):
        self.jobs = job_store
        self.agent_factory = agent_factory
        self.notify = notify
        self.poll_interval = float(poll_interval or 0.5)
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()

    def run_once(self, now=None):
        ts = float(now if now is not None else time.time())
        due = self.jobs.due_jobs(ts)
        executed = []
        for j in due:
            with self._lock:
                jid = j["id"]
                cur = self.jobs.get(jid)
                if not cur or cur["status"] not in ("queued", "recorded"):
                    continue
                self.jobs.set_status(jid, "running")
                try:
                    # Unattended background run: no interactive approval callback -> irreversible tools denied
                    ag = self.agent_factory()
                    ag.approve = lambda name, args: False
                    reply = ag.run(f"Execute scheduled/queued task: {j['task']}")
                    self.jobs.record_run(jid, "done", reply, interval_sec=j["interval_sec"], now=ts)
                    executed.append({"id": jid, "status": "done", "output": reply})
                    if self.notify:
                        self.notify(jid, "done", reply)
                except Exception as exc:
                    err = f"ERROR: {type(exc).__name__}: {exc}"
                    self.jobs.record_run(jid, "failed", err, interval_sec=j["interval_sec"], now=ts)
                    executed.append({"id": jid, "status": "failed", "output": err})
                    if self.notify:
                        self.notify(jid, "failed", err)
        return executed

    def start(self):
        if self._thread:
            return

        def _loop():
            while not self._stop.wait(self.poll_interval):
                self.run_once()

        self._thread = threading.Thread(target=_loop, daemon=True, name="hark-job-runner")
        self._thread.start()

    def stop(self):
        self._stop.set()


def proactive_check(agent, notify):
    """Ask the agent whether anything needs attention; notify only when it does."""
    from .prompts import PROACTIVE_PROMPT

    reply = (agent.run(PROACTIVE_PROMPT) or "").strip()
    if reply and reply.upper() != "NOTHING":
        notify(reply)
