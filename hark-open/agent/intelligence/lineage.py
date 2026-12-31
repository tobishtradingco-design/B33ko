"""Model manifests, lineage and the promotion gate (blueprint sections 5, 7, 12).

A model is promoted only when: it has a valid manifest with license and provenance,
it was evaluated on at least MIN_DIMENSIONS dimensions by evaluators other than its
producer, it meets or beats the baseline on each, an Independent Auditor passed it,
and a human authorized the level-4 release through the Governor.
"""
import json
import time

from .governance import RELEASE, GovernanceError

ORIGINS = ("external", "fine_tuned", "adapter", "distilled", "continued_pretrained",
           "new_architecture", "pretrained")
STATUSES = ("experimental", "candidate", "production", "rejected", "retired")
DIMENSIONS = ("intelligence", "reasoning", "coding", "math", "factual", "instruction",
              "context", "speed", "memory", "training_cost", "safety", "robustness")
MIN_DIMENSIONS = 3


class LineageError(ValueError):
    pass


def validate_manifest(man):
    m = (man or {}).get("model") or {}
    errs = []
    for k in ("id", "version", "family", "status", "origin", "license"):
        if not m.get(k):
            errs.append(f"model.{k} missing")
    if m.get("status") and m["status"] not in STATUSES:
        errs.append("model.status invalid")
    o = m.get("origin") or {}
    if o and o.get("type") not in ORIGINS:
        errs.append("model.origin.type invalid")
    if o.get("type") not in (None, "external", "new_architecture", "pretrained") \
            and not o.get("parent_model"):
        errs.append("derived models need origin.parent_model")
    if o.get("type") in ("fine_tuned", "adapter", "distilled", "continued_pretrained"):
        t = m.get("training") or {}
        if not t.get("dataset_versions"):
            errs.append("training.dataset_versions missing")
        if not t.get("training_code_commit"):
            errs.append("training.training_code_commit missing")
    if errs:
        raise LineageError("; ".join(errs))
    return m


class Lineage:
    def __init__(self, store, registry, governor):
        self.s, self.r, self.g = store, registry, governor

    def register_derivative(self, manifest, provider, model_name, capabilities,
                            locality="local", actor="system"):
        m = validate_manifest(manifest)
        mid = f"{m['id']}@{m['version']}"
        parent = m["origin"].get("parent_model")
        if parent and not self.r.get(parent):
            raise LineageError(f"parent {parent} is not registered")
        if parent and self.r.get(parent)["license"] and \
                self.r.get(parent)["license"] != m["license"]:
            raise LineageError("derivative must keep the parent's license")
        self.r.register(mid, provider, model_name, capabilities,
                        kind=m["origin"]["type"], locality=locality, license=m["license"],
                        manifest=manifest, actor=actor)
        self.r.set_status(mid, "experimental")
        if parent:
            self.s.execute("INSERT INTO model_lineage(child_id, parent_id, method, created)"
                           " VALUES(?,?,?,?)", (mid, parent,
                                                (m.get("training") or {}).get("method",
                                                                              m["origin"]["type"]),
                                                time.time()))
        return mid

    def generation(self, model_id):
        """Depth in the lineage tree; 0 for a root model."""
        g, cur, seen = 0, model_id, set()
        while True:
            p = self.s.rows("SELECT parent_id FROM model_lineage WHERE child_id=?", (cur,))
            if not p or cur in seen:
                return g
            seen.add(cur)
            cur, g = p[0]["parent_id"], g + 1

    def tree(self, model_id):
        kids = self.s.rows("SELECT child_id, method FROM model_lineage WHERE parent_id=?",
                           (model_id,))
        return {"id": model_id, "children": [dict(self.tree(k["child_id"]), method=k["method"])
                                             for k in kids]}

    def record_eval(self, model_id, suite, dimension, score, baseline, evaluator, evidence):
        if dimension not in DIMENSIONS:
            raise LineageError(f"unknown dimension {dimension}")
        if not evidence:
            raise LineageError("evaluation needs evidence")
        producer = (self.r.get(model_id) or {}).get("manifest", {}).get("model", {}).get(
            "produced_by")
        if producer and evaluator == producer:
            raise LineageError("a model's producer cannot evaluate it")
        self.s.execute("INSERT INTO evaluations(model_id, suite, dimension, score, baseline,"
                       " evaluator, evidence, created) VALUES(?,?,?,?,?,?,?,?)",
                       (model_id, suite, dimension, float(score),
                        None if baseline is None else float(baseline), evaluator,
                        evidence, time.time()))

    def promotion_gaps(self, model_id):
        m = self.r.get(model_id)
        if not m:
            return ["model not registered"]
        gaps = []
        evs = self.s.rows("SELECT * FROM evaluations WHERE model_id=?", (model_id,))
        dims = {e["dimension"] for e in evs}
        if len(dims) < MIN_DIMENSIONS:
            gaps.append(f"needs {MIN_DIMENSIONS} evaluated dimensions, has {len(dims)}")
        worse = sorted({e["dimension"] for e in evs
                        if e["baseline"] is not None and e["score"] < e["baseline"]})
        if worse:
            gaps.append(f"below baseline on: {', '.join(worse)}")
        if not any(e["evaluator"] == "independent_auditor" for e in evs):
            gaps.append("no Independent Auditor sign-off")
        if m["status"] in ("rejected", "retired"):
            gaps.append(f"status is {m['status']}")
        return gaps

    def request_promotion(self, model_id, actor):
        gaps = self.promotion_gaps(model_id)
        if gaps:
            self.s.audit(actor, "model.promotion_blocked", {"id": model_id, "gaps": gaps})
            raise LineageError("promotion blocked: " + "; ".join(gaps))
        self.r.set_status(model_id, "candidate")
        return self.g.request(actor, "model.promote", RELEASE, model_id)

    def promote(self, model_id, approval_id):
        if not self.g.is_approved(approval_id):
            raise GovernanceError("promotion needs an approved level-4 request")
        r = self.s.rows("SELECT subject, action FROM approval_requests WHERE id=?",
                        (approval_id,))[0]
        if r["subject"] != model_id or r["action"] != "model.promote":
            raise GovernanceError("approval is for a different action or model")
        if self.promotion_gaps(model_id):
            raise LineageError("promotion gaps reappeared")
        self.r.set_status(model_id, "production")
        self.s.audit("governor", "model.promoted", {"id": model_id, "approval": approval_id})

    def reject(self, model_id, actor, reason):
        """Failed candidates are kept and marked, never deleted or hidden."""
        self.r.set_status(model_id, "rejected")
        self.s.execute("INSERT INTO knowledge_records(store, record, created) VALUES(?,?,?)",
                       ("model", json.dumps({"model": model_id, "rejected": reason}), time.time()))
        self.s.audit(actor, "model.rejected", {"id": model_id, "reason": reason})
