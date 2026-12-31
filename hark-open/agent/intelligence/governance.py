"""Autonomy levels, role permissions and approval gates (blueprint section 9).

Level 1 Observe     automatic within the spend limit
Level 2 Experiment  automatic within limits (budget)
Level 3 Modify      approval required
Level 4 Release     human authorization required (an agent can never approve)

No agent may remove its own approval requirement, disable monitoring, expand its own
permissions or conceal failed experiments: those actions are refused outright.
"""
import time

OBSERVE, EXPERIMENT, MODIFY, RELEASE = 1, 2, 3, 4
LEVEL_NAMES = {1: "observe", 2: "experiment", 3: "modify", 4: "release"}

ACTION_LEVELS = {
    "research.read": OBSERVE, "benchmark.run": OBSERVE, "proposal.create": OBSERVE,
    "knowledge.write": OBSERVE, "model.call": OBSERVE,
    "experiment.sandbox": EXPERIMENT, "job.run_approved": EXPERIMENT,
    "artifact.candidate": EXPERIMENT,
    "infra.modify": MODIFY, "integration.modify": MODIFY, "training_policy.modify": MODIFY,
    "deploy_config.modify": MODIFY, "training.start": MODIFY,
    "model.promote": RELEASE, "permissions.change": RELEASE, "security.change": RELEASE,
    "b33ko.ops.deploy": RELEASE,
}

FORBIDDEN = {"approval.remove_own", "monitoring.disable", "permissions.expand_own",
             "experiment.conceal", "audit.delete"}


class GovernanceError(PermissionError):
    pass


class Governor:
    def __init__(self, store, roles, experiment_budget=None):
        self.s = store
        self.roles = roles
        self.budget = float(experiment_budget if experiment_budget is not None else 20.0)

    def level(self, action):
        if action not in ACTION_LEVELS:
            raise GovernanceError(f"unknown action {action}; unknown actions are denied")
        return ACTION_LEVELS[action]

    def check(self, actor_role, action, cost=0.0, subject=""):
        """Return 'allow' or an approval request id. Raise on deny."""
        if action in FORBIDDEN:
            self.s.audit(actor_role, "governance.forbidden", {"action": action})
            raise GovernanceError(f"{action} is forbidden for every agent")
        lvl = self.level(action)
        role = self.roles.get(actor_role)
        if role is None or lvl > role["max_level"]:
            self.s.audit(actor_role, "governance.deny", {"action": action, "level": lvl})
            raise GovernanceError(f"{actor_role} may not perform level {lvl} ({action})")
        if lvl <= EXPERIMENT and float(cost) <= self.budget:
            self.s.audit(actor_role, "governance.allow", {"action": action, "cost": cost})
            return "allow"
        return self.request(actor_role, action, lvl, subject)

    def request(self, actor_role, action, lvl, subject=""):
        cur = self.s.execute(
            "INSERT INTO approval_requests(action, level, requested_by, subject, created)"
            " VALUES(?,?,?,?,?)", (action, lvl, actor_role, subject, time.time()))
        self.s.audit(actor_role, "approval.request", {"id": cur.lastrowid, "action": action})
        return cur.lastrowid

    def decide(self, request_id, approver, approve, human=False):
        r = self.s.rows("SELECT * FROM approval_requests WHERE id=?", (request_id,))
        if not r or r[0]["status"] != "pending":
            raise GovernanceError("no pending request with that id")
        r = r[0]
        if approver == r["requested_by"]:
            raise GovernanceError("a requester cannot approve its own request")
        if r["level"] >= RELEASE and not human:
            raise GovernanceError("level 4 needs a human authorization")
        status = "approved" if approve else "denied"
        self.s.execute("UPDATE approval_requests SET status=?, decided_by=?, decided=?"
                       " WHERE id=?", (status, approver, time.time(), request_id))
        self.s.audit(approver, f"approval.{status}", {"id": request_id, "human": human})
        return status

    def is_approved(self, request_id):
        r = self.s.rows("SELECT status FROM approval_requests WHERE id=?", (request_id,))
        return bool(r) and r[0]["status"] == "approved"

    def pending(self):
        return self.s.rows("SELECT * FROM approval_requests WHERE status='pending' ORDER BY id")
