"""Structured agent task contracts (blueprint section 4).

Agents communicate through contracts, not open conversation. A result must carry
evidence, model identity, execution history, confidence and unresolved issues, and
may not be accepted by the agent role that produced it.
"""
import json
import time
import uuid

STATUSES = ("pending", "running", "submitted", "accepted", "rejected", "cancelled", "failed")
TRANSITIONS = {
    "pending": {"running", "cancelled"},
    "running": {"submitted", "failed", "cancelled"},
    "submitted": {"accepted", "rejected"},
    "failed": {"pending"},
}
RESULT_FIELDS = ("evidence", "model", "history", "confidence", "unresolved")


class ContractError(ValueError):
    pass


def new_contract(agent_role, objective, project="b33ko-ai-lab", inputs=None,
                 budget_limit=0.0, execution_environment="local_or_cloud",
                 requires_approval=True, deliverables=()):
    if not objective or not str(objective).strip():
        raise ContractError("objective is required")
    if float(budget_limit) < 0:
        raise ContractError("budget_limit must be >= 0")
    if execution_environment not in ("local", "cloud", "local_or_cloud"):
        raise ContractError("execution_environment must be local, cloud or local_or_cloud")
    return {
        "task_id": uuid.uuid4().hex,
        "project": project,
        "agent_role": agent_role,
        "objective": str(objective).strip(),
        "inputs": list(inputs or []),
        "constraints": {"budget_limit": float(budget_limit),
                        "execution_environment": execution_environment,
                        "requires_approval": bool(requires_approval)},
        "deliverables": list(deliverables),
        "status": "pending",
    }


class TaskBoard:
    """Durable, traceable task records in agent_runs. Survives restarts."""

    def __init__(self, store, roles=None):
        self.s = store
        self.roles = roles

    def create(self, contract, actor="system"):
        if self.roles is not None and contract["agent_role"] not in self.roles:
            raise ContractError(f"unknown agent role: {contract['agent_role']}")
        now = time.time()
        self.s.execute("INSERT INTO agent_runs(task_id, agent_role, contract, status, created,"
                       " updated) VALUES(?,?,?,?,?,?)",
                       (contract["task_id"], contract["agent_role"], json.dumps(contract),
                        contract["status"], now, now))
        self.s.audit(actor, "task.create", {"task_id": contract["task_id"],
                                            "role": contract["agent_role"]})
        return contract["task_id"]

    def get(self, task_id):
        r = self.s.rows("SELECT * FROM agent_runs WHERE task_id=?", (task_id,))
        if not r:
            return None
        r = r[0]
        r["contract"] = json.loads(r["contract"])
        r["result"] = json.loads(r["result"])
        return r

    def list(self, status=None):
        q = "SELECT task_id FROM agent_runs" + (" WHERE status=?" if status else "")
        return [self.get(r["task_id"]) for r in
                self.s.rows(q + " ORDER BY created", (status,) if status else ())]

    def _move(self, task_id, new, actor, result=None):
        t = self.get(task_id)
        if not t:
            raise ContractError("no such task")
        if new not in TRANSITIONS.get(t["status"], set()):
            raise ContractError(f"cannot move {t['status']} -> {new}")
        sets, params = "status=?, updated=?", [new, time.time()]
        if result is not None:
            sets += ", result=?"
            params.append(json.dumps(result))
        self.s.execute(f"UPDATE agent_runs SET {sets} WHERE task_id=?", (*params, task_id))
        self.s.audit(actor, f"task.{new}", {"task_id": task_id})

    def start(self, task_id, actor):
        self._move(task_id, "running", actor)

    def fail(self, task_id, actor, reason):
        self._move(task_id, "failed", actor, {"error": str(reason)[:2000]})

    def retry(self, task_id, actor):
        self._move(task_id, "pending", actor)

    def cancel(self, task_id, actor):
        self._move(task_id, "cancelled", actor)

    def submit(self, task_id, actor, result):
        missing = [f for f in RESULT_FIELDS if f not in result]
        if missing:
            raise ContractError(f"result missing fields: {missing}")
        c = float(result["confidence"])
        if not 0 <= c <= 1:
            raise ContractError("confidence must be between 0 and 1")
        if not result["evidence"]:
            raise ContractError("result needs evidence")
        self._move(task_id, "submitted", actor, dict(result, submitted_by=actor))

    def review(self, task_id, reviewer_role, accept, note=""):
        """Independent review. The producing role can never accept its own work."""
        t = self.get(task_id)
        if not t:
            raise ContractError("no such task")
        if reviewer_role in (t["agent_role"], t["result"].get("submitted_by")):
            self.s.audit(reviewer_role, "task.self_review_blocked", {"task_id": task_id})
            raise ContractError("an agent may not review its own work")
        res = dict(t["result"], review={"by": reviewer_role, "accept": bool(accept),
                                        "note": note})
        self._move(task_id, "accepted" if accept else "rejected", reviewer_role, res)
