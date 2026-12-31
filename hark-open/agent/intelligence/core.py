"""IntelligenceCore: wires the store, registry, gateway, tasks, governance, lineage
and knowledge into one object, and gives the status payload for the API."""
from .contracts import TaskBoard
from .gateway import Gateway
from .governance import Governor, LEVEL_NAMES
from .knowledge import Knowledge
from .lineage import Lineage
from .registry import ModelRegistry, seed_from_env
from .roles import ROLES
from .store import Store


class IntelligenceCore:
    def __init__(self, path=None, factory=None, seed=True, experiment_budget=None):
        self.store = Store(path)
        self.registry = ModelRegistry(self.store)
        self.gateway = Gateway(self.store, self.registry, factory=factory)
        self.tasks = TaskBoard(self.store, roles=ROLES)
        self.governor = Governor(self.store, ROLES, experiment_budget)
        self.lineage = Lineage(self.store, self.registry, self.governor)
        self.knowledge = Knowledge(self.store)
        if seed:
            seed_from_env(self.registry)

    def run_task(self, task_id, actor_role, task_kind, messages, private=False):
        """Run one pending task through governance and the gateway, record the result.

        Model calls are level 1 (observe) but still bound by the spend limit. The task's budget is checked before the call.
        """
        t = self.tasks.get(task_id)
        budget = t["contract"]["constraints"]["budget_limit"]
        decision = self.governor.check(actor_role, "model.call", cost=budget, subject=task_id)
        if decision != "allow":
            return {"status": "awaiting_approval", "approval_id": decision}
        self.tasks.start(task_id, actor_role)
        try:
            out = self.gateway.complete(task_kind, messages, private=private, actor=actor_role)
        except Exception as e:  # noqa: BLE001
            self.tasks.fail(task_id, actor_role, e)
            return {"status": "failed", "error": str(e)}
        if out["cost"] > budget > 0:
            self.tasks.fail(task_id, actor_role, f"cost {out['cost']} over budget {budget}")
            return {"status": "failed", "error": "over budget"}
        self.tasks.submit(task_id, actor_role, {
            "evidence": [{"type": "model_output", "chars": len(out["content"])}],
            "model": out["model"], "history": out["attempts"] + [{"model": out["model"],
                                                                  "ok": True}],
            "confidence": 0.5, "unresolved": ["needs independent review"],
            "content": out["content"]})
        return {"status": "submitted", **out}

    def status(self):
        models = self.registry.list()
        return {
            "enabled": True,
            "schema_version": self.store.schema_version(),
            "models": [{"id": m["id"], "provider": m["provider"], "kind": m["kind"],
                        "locality": m["locality"], "status": m["status"],
                        "healthy": bool(m["healthy"]), "capabilities": m["capabilities"]}
                       for m in models],
            "roles": len(ROLES),
            "autonomy_levels": LEVEL_NAMES,
            "tasks": {s: len(self.tasks.list(s)) for s in
                      ("pending", "running", "submitted", "accepted", "rejected", "failed")},
            "pending_approvals": len(self.governor.pending()),
            "usage": self.gateway.compare(),
            "note": "Configured providers only; a listed model has not been called until "
                    "usage shows calls.",
        }
