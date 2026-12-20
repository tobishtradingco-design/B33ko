"""G3: standing scheduler with SQLite-persisted jobs and run history.

`python hark.py --scheduler` runs it as a loop; `python hark.py --tick` runs one pass.
On start it recovers:
  - in-flight jobs left 'running' by a process that died (lease expired, or takeover on
    a single-instance start): their open run is closed as 'interrupted' and the job is
    made due now;
  - missed runs (next_run in the past, e.g. the machine was off): the job runs once on
    the next tick (coalesced, not once per missed slot) and the run row records how many
    slots were missed.
Job kinds:
  task       payload {"task": "..."}: Agent.run unattended (approval-gated work fails
             closed with DENIED_NO_APPROVER, same as agent.job_runner)
  job_queue  drains the existing JobStore queue (queue_add / cron_add / /api/jobs)
  proactive  agent.scheduler.proactive_check
  callable   payload {"name": key}: a function registered with register_callable()
DB: SCHEDULER_DB, else scheduler.sqlite next to MEMORY_DB, else :memory:.
Nothing here has run as a resident service on a real host; tests simulate restarts by
reopening the same SQLite file.
"""
import json
import logging
import os
import sqlite3
import threading
import time
import uuid

DENIED_NO_APPROVER = "DENIED_NO_APPROVER"
log = logging.getLogger("hark.scheduler")
KINDS = ("task", "job_queue", "proactive", "callable")


def scheduler_db_path(memory=None):
    env = os.getenv("SCHEDULER_DB")
    if env:
        return env
    db = getattr(memory, "db_path", None) or os.getenv("MEMORY_DB", "./data/memory.sqlite")
    if db == ":memory:":
        return ":memory:"
    return os.path.join(os.path.dirname(os.path.abspath(db)), "scheduler.sqlite")


class StandingScheduler:
    def __init__(self, db_path=None, memory=None, agent_factory=None, notify=None,
                 owner=None, lease_seconds=600, clock=None):
        self.db_path = db_path or scheduler_db_path(memory)
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self.memory = memory
        self.agent_factory = agent_factory
        self.notify = notify or (lambda msg: None)
        self.owner = owner or f"pid{os.getpid()}-{uuid.uuid4().hex[:8]}"
        self.lease_seconds = lease_seconds
        self.clock = clock or time.time
        self.callables = {}
        self._stop = threading.Event()
        self._init()

    def _init(self):
        with self._lock:
            self.conn.execute("""CREATE TABLE IF NOT EXISTS sched_jobs(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
                kind TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}',
                every_seconds INTEGER NOT NULL, next_run REAL NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'idle',
                lease_owner TEXT DEFAULT '', lease_until REAL DEFAULT 0,
                last_run REAL DEFAULT 0, last_result TEXT DEFAULT '',
                last_error TEXT DEFAULT '', created REAL NOT NULL)""")
            self.conn.execute("""CREATE TABLE IF NOT EXISTS sched_runs(
                id INTEGER PRIMARY KEY AUTOINCREMENT, job_id INTEGER NOT NULL,
                scheduled_for REAL, started REAL NOT NULL, finished REAL,
                status TEXT NOT NULL, owner TEXT DEFAULT '', detail TEXT DEFAULT '')""")
            self.conn.commit()

    # ---- job definitions ----
    def add_job(self, name, every_seconds, kind="task", payload=None, first_run=None,
                enabled=True):
        """Create or update a job by name. Keeps next_run of an existing job unless
        first_run is given, so re-registering on every start does not reset it."""
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        every = max(1, int(every_seconds))
        now = self.clock()
        nxt = now + every if first_run is None else float(first_run)
        with self._lock:
            row = self.conn.execute("SELECT id FROM sched_jobs WHERE name=?", (name,)).fetchone()
            if row:
                q = "UPDATE sched_jobs SET kind=?, payload=?, every_seconds=?, enabled=?"
                args = [kind, json.dumps(payload or {}), every, int(enabled)]
                if first_run is not None:
                    q += ", next_run=?"
                    args.append(nxt)
                self.conn.execute(q + " WHERE id=?", args + [row["id"]])
                jid = row["id"]
            else:
                jid = self.conn.execute(
                    "INSERT INTO sched_jobs(name, kind, payload, every_seconds, next_run,"
                    " enabled, created) VALUES(?,?,?,?,?,?,?)",
                    (name, kind, json.dumps(payload or {}), every, nxt, int(enabled),
                     now)).lastrowid
            self.conn.commit()
        return jid

    def set_enabled(self, name, enabled):
        with self._lock:
            self.conn.execute("UPDATE sched_jobs SET enabled=? WHERE name=?",
                              (int(enabled), name))
            self.conn.commit()

    def register_callable(self, name, fn):
        self.callables[name] = fn

    def jobs(self):
        with self._lock:
            return [dict(r) for r in self.conn.execute("SELECT * FROM sched_jobs ORDER BY id")]

    def job(self, name):
        with self._lock:
            r = self.conn.execute("SELECT * FROM sched_jobs WHERE name=?", (name,)).fetchone()
        return dict(r) if r else None

    def runs(self, job_name=None, limit=100):
        q = ("SELECT r.*, j.name AS job_name FROM sched_runs r JOIN sched_jobs j"
             " ON j.id=r.job_id")
        args = []
        if job_name:
            q += " WHERE j.name=?"
            args.append(job_name)
        q += " ORDER BY r.id DESC LIMIT ?"
        args.append(int(limit))
        with self._lock:
            return [dict(r) for r in self.conn.execute(q, args)]

    # ---- recovery ----
    def recover(self, takeover=False):
        """Close runs left open by a dead process and make those jobs due now.
        takeover=True (single-instance start) reclaims every 'running' job not owned by
        this process; otherwise only jobs whose lease has expired."""
        now = self.clock()
        recovered = []
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM sched_jobs WHERE status='running' AND lease_owner!=?",
                (self.owner,)).fetchall()
            for r in rows:
                if not takeover and (r["lease_until"] or 0) > now:
                    continue
                self.conn.execute(
                    "UPDATE sched_runs SET status='interrupted', finished=?, detail=?"
                    " WHERE job_id=? AND status='running'",
                    (now, f"process {r['lease_owner']} stopped before finishing; "
                          f"recovered by {self.owner}", r["id"]))
                self.conn.execute(
                    "UPDATE sched_jobs SET status='idle', lease_owner='', lease_until=0,"
                    " next_run=?, last_error=? WHERE id=?",
                    (now, "interrupted: re-queued after restart", r["id"]))
                recovered.append(r["name"])
            self.conn.commit()
        missed = [j["name"] for j in self.jobs()
                  if j["enabled"] and j["status"] == "idle" and j["next_run"] < now - 1
                  and j["name"] not in recovered]
        return {"interrupted": recovered, "missed": missed}

    # ---- execution ----
    def _claim(self, job, now):
        with self._lock:
            cur = self.conn.execute(
                "UPDATE sched_jobs SET status='running', lease_owner=?, lease_until=?"
                " WHERE id=? AND status='idle'",
                (self.owner, now + self.lease_seconds, job["id"]))
            if cur.rowcount != 1:
                self.conn.commit()
                return None
            missed = 0
            if job["next_run"] < now:
                missed = int((now - job["next_run"]) // job["every_seconds"])
            rid = self.conn.execute(
                "INSERT INTO sched_runs(job_id, scheduled_for, started, status, owner, detail)"
                " VALUES(?,?,?,?,?,?)",
                (job["id"], job["next_run"], now, "running", self.owner,
                 f"missed {missed} slot(s); coalesced into this run" if missed else "")).lastrowid
            self.conn.commit()
        return rid

    def _execute(self, job):
        payload = json.loads(job["payload"] or "{}")
        kind = job["kind"]
        if kind == "callable":
            fn = self.callables.get(payload.get("name", job["name"]))
            if fn is None:
                raise RuntimeError(f"no callable registered for {payload.get('name', job['name'])}")
            return str(fn())
        if kind == "job_queue":
            from .job_runner import JobRunner
            if self.memory is None:
                raise RuntimeError("job_queue needs memory")
            done = JobRunner(self.memory, agent_factory=self.agent_factory,
                             notify=self.notify).run_due(int(payload.get("max_jobs", 5)))
            return json.dumps(done)
        if self.agent_factory is None:
            raise RuntimeError("no agent factory configured")
        agent = self.agent_factory()
        agent.unattended = True
        if kind == "proactive":
            from .scheduler import proactive_check
            box = []
            proactive_check(agent, box.append)
            return box[0] if box else "NOTHING"
        out = (agent.run(payload.get("task", "")) or "")[:4000]
        if "DENIED" in out:
            return f"{DENIED_NO_APPROVER}: job needed approval with no approver present"
        return out

    def _finish(self, job, rid, status, detail, now):
        every = job["every_seconds"]
        nxt = job["next_run"] + every
        if nxt <= now:  # skip past missed slots instead of replaying each one
            nxt = now + every
        with self._lock:
            prev = self.conn.execute("SELECT detail FROM sched_runs WHERE id=?",
                                     (rid,)).fetchone()
            prefix = (prev["detail"] + " | ") if prev and prev["detail"] else ""
            self.conn.execute(
                "UPDATE sched_runs SET status=?, finished=?, detail=? WHERE id=?",
                (status, self.clock(), (prefix + str(detail))[:4000], rid))
            self.conn.execute(
                "UPDATE sched_jobs SET status='idle', lease_owner='', lease_until=0,"
                " next_run=?, last_run=?, last_result=?, last_error=? WHERE id=?",
                (nxt, now, str(detail)[:2000] if status == "ok" else job["last_result"],
                 "" if status == "ok" else str(detail)[:2000], job["id"]))
            self.conn.commit()

    def tick(self, now=None):
        now = self.clock() if now is None else now
        with self._lock:
            due = [dict(r) for r in self.conn.execute(
                "SELECT * FROM sched_jobs WHERE enabled=1 AND status='idle' AND next_run<=?"
                " ORDER BY next_run, id", (now,))]
        results = []
        for job in due:
            rid = self._claim(job, now)
            if rid is None:
                continue
            try:
                out = self._execute(job)
                status = "waiting_approval" if str(out).startswith(DENIED_NO_APPROVER) else "ok"
                self._finish(job, rid, status, out, now)
                results.append((job["name"], status))
                self.notify(f"scheduled '{job['name']}' {status}: {str(out)[:200]}")
            except Exception as e:
                log.debug("scheduled job %s failed", job["name"], exc_info=True)
                self._finish(job, rid, "error", f"{type(e).__name__}: {e}", now)
                results.append((job["name"], "error"))
        return results

    def run_forever(self, poll_seconds=1.0, max_ticks=None, takeover=True):
        rec = self.recover(takeover=takeover)
        if rec["interrupted"] or rec["missed"]:
            self.notify(f"scheduler recovered: {rec}")
        n = 0
        while not self._stop.is_set():
            self.tick()
            n += 1
            if max_ticks is not None and n >= max_ticks:
                break
            self._stop.wait(poll_seconds)
        return n

    def stop(self):
        self._stop.set()

    def close(self):
        with self._lock:
            self.conn.close()
