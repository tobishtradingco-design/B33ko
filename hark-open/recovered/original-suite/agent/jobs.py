"""Job records & execution run log store (SQLite)."""
import os
import sqlite3
import threading
import time

STATUSES = ("recorded", "queued", "running", "done", "failed", "cancelled")


class JobStore:
    def __init__(self, db_path=None):
        self.db_path = db_path or os.getenv("JOBS_DB", "./data/jobs.sqlite")
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)),
 exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self.conn.execute(
                 """CREATE TABLE IF NOT EXISTS jobs(
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     task TEXT NOT NULL,
                     schedule TEXT NOT NULL DEFAULT '',
                     status TEXT NOT NULL DEFAULT 'recorded',
                     created REAL NOT NULL,
                     next_run REAL NOT NULL DEFAULT 0,
                     interval_sec INTEGER NOT NULL DEFAULT 0,
                    last_result TEXT NOT NULL DEFAULT '',
                    last_run REAL NOT NULL DEFAULT 0
                )"""
            )
            self.conn.execute(
                """CREATE TABLE IF NOT EXISTS job_runs(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER NOT NULL,
                    started REAL NOT NULL,
                    finished REAL NOT NULL,
                    status TEXT NOT NULL,
                    output TEXT NOT NULL
                )"""
            )
            self.conn.commit()

    @staticmethod
    def _parse_interval(schedule: str) -> int:
        s = (schedule or "").strip().lower()
        if not s:
            return 0
        if s.startswith("every ") and s.endswith("s"):
            try:
                return max(1, int(float(s[6:-1].strip())))
            except ValueError:
                return 60
        if s in ("hourly", "every 1h", "every hour"):
            return 3600
        if s in ("daily", "every 24h", "every day"):
            return 86400
        if s.startswith("every ") and s.endswith("m"):
            try:
                return max(1, int(float(s[6:-1].strip()) * 60))
            except ValueError:
                return 60
        return 0

    def add(self, task, schedule="", status="recorded", run_immediately=True):
        task = " ".join(str(task or "").split())
        schedule = " ".join(str(schedule or "").split())
        if not task or len(task) > 500 or len(schedule) > 100:
            raise ValueError("task required (max 500 chars); schedule max 100 chars")
        if status not in STATUSES:
            raise ValueError("invalid job status")
        interval_sec = self._parse_interval(schedule)
        now = time.time()
        next_run = now if run_immediately else (now + (interval_sec or 60))
        with self._lock:
            cur = self.conn.execute(
                """INSERT INTO jobs(task, schedule, status, created, next_run,
interval_sec)
                   VALUES(?,?,?,?,?,?)""",
                (task, schedule, status, now, next_run, interval_sec),
            )
            self.conn.commit()
            return cur.lastrowid

    def get(self, job_id):
        with self._lock:
            r = self.conn.execute(
                """SELECT id, task, schedule, status, created, next_run, interval_sec, last_result, last_run
                   FROM jobs WHERE id=?""",
                (int(job_id),),
            ).fetchone()
        if not r:
            return None
        return {
            "id": r[0],
            "task": r[1],
            "schedule": r[2],
            "status": r[3],
            "created": r[4],
            "next_run": r[5],
            "interval_sec": r[6],
            "last_result": r[7],
            "last_run": r[8],
        }

    def list(self, limit=100):
        with self._lock:
            rows = self.conn.execute(
                """SELECT id, task, schedule, status, created, next_run, interval_sec, last_result, last_run
                   FROM jobs ORDER BY id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [
            {
                "id": r[0],
                "task": r[1],
                "schedule": r[2],
                "status": r[3],
                "created": r[4],
                "next_run": r[5],
                "interval_sec": r[6],
                "last_result": r[7],
                "last_run": r[8],
            }
            for r in rows
        ]
    def due_jobs(self, now=None):
        ts = float(now if now is not None else time.time())
        with self._lock:
            rows = self.conn.execute(
                """SELECT id, task, schedule, status, interval_sec
                   FROM jobs
                   WHERE status IN ('queued', 'recorded') AND next_run <= ?
                   ORDER BY id ASC""",
                (ts,),
            ).fetchall()
        return [{"id": r[0], "task": r[1], "schedule": r[2], "status": r[3], "interval_sec": r[4]} for r in rows]

    def set_status(self, job_id, status):
        if status not in STATUSES:
            raise ValueError("status must be one of " + ", ".join(STATUSES))
        with self._lock:
            cur = self.conn.execute("UPDATE jobs SET status=? WHERE id=?", (status, int(job_id)))
            self.conn.commit()
            return cur.rowcount == 1

    def record_run(self, job_id, status, output, interval_sec=0, now=None):
        ts = float(now if now is not None else time.time())
        text = str(output or "")[:4000]
        with self._lock:
            self.conn.execute(
                "INSERT INTO job_runs(job_id, started, finished, status, output) VALUES(?,?,?,?,?)",
                (int(job_id), ts, ts, status, text),
            )
            if interval_sec and interval_sec > 0:
                self.conn.execute(
                    "UPDATE jobs SET status='queued', last_result=?, last_run=?, next_run=? WHERE id=?",
                    (text, ts, ts + interval_sec, int(job_id)),
                )
            else:
                self.conn.execute(
                    "UPDATE jobs SET status=?, last_result=?, last_run=? WHERE id=?",
                    (status, text, ts, int(job_id)),
                )
            self.conn.commit()

    def runs(self, job_id=None, limit=50):
        with self._lock:
            if job_id is not None:
                rows = self.conn.execute(
                    """SELECT id, job_id, started, finished, status, output
                        FROM job_runs WHERE job_id=? ORDER BY id DESC LIMIT ?""",
                     (int(job_id), limit),
                 ).fetchall()
            else:
                rows = self.conn.execute(
                     """SELECT id, job_id, started, finished, status, output
                        FROM job_runs ORDER BY id DESC LIMIT ?""",
                     (limit,),
                 ).fetchall()
        return [
             {
                 "id": r[0],
                 "job_id": r[1],
                 "started": r[2],
                 "finished": r[3],
                 "status": r[4],
                 "output": r[5],
             }
             for r in rows
         ]

    def delete(self, job_id):
        with self._lock:
            cur = self.conn.execute("DELETE FROM jobs WHERE id=?",
 (int(job_id),))
            self.conn.commit()
            return cur.rowcount == 1

    def counts(self):
        with self._lock:
            rows = self.conn.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall()
        return {s: n for s, n in rows}
