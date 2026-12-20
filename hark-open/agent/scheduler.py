"""Stdlib proactivity engine: interval jobs in a background thread."""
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


def proactive_check(agent, notify):
    from .prompts import PROACTIVE_PROMPT
    reply = (agent.run(PROACTIVE_PROMPT) or "").strip()
    if reply and reply.upper() != "NOTHING":
        notify(reply)


# Persistent, restart-recovering scheduler (G3). Kept in its own module; re-exported here.
from .standing_scheduler import StandingScheduler  # noqa: E402,F401
