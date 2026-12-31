"""Model gateway: one controlled interface over the existing providers.

complete() selects candidates from the registry, tries them in order with failover,
and records tokens, latency, cost and outcome for every attempt. Prompts are stored
only as a SHA-256 hash unless INTELLIGENCE_LOG_PROMPTS=1.
"""
import hashlib
import os
import time

from ..providers import classify_error, make_llm


class NoModelAvailable(RuntimeError):
    pass


def estimate_tokens(text):
    return max(1, len(text or "") // 4)


class Gateway:
    def __init__(self, store, registry, factory=None, unhealthy_after=3):
        self.s = store
        self.r = registry
        self.factory = factory or (lambda m: make_llm(m["provider"], m["model"]))
        self.unhealthy_after = unhealthy_after
        self._fails = {}

    def _record(self, m, task_kind, tin, tout, ms, outcome, prompt):
        cost = tin / 1000 * m["cost_in_per_1k"] + tout / 1000 * m["cost_out_per_1k"]
        keep = os.getenv("INTELLIGENCE_LOG_PROMPTS", "0") == "1"
        self.s.execute(
            "INSERT INTO resource_usage(model_id, task_kind, tokens_in, tokens_out, latency_ms,"
            " cost, outcome, prompt_hash, prompt_text, created) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (m["id"], task_kind, tin, tout, ms, cost, outcome,
             hashlib.sha256(prompt.encode()).hexdigest(), prompt[:4000] if keep else None,
             time.time()))
        return cost

    def complete(self, task_kind, messages, private=False, max_cost_per_1k=None,
                 actor="gateway"):
        prompt = "\n".join(str(m.get("content", "")) for m in messages)
        tin = estimate_tokens(prompt)
        cands = self.r.select(task_kind, need_tokens=tin, private=private,
                              max_cost_per_1k=max_cost_per_1k)
        if not cands:
            raise NoModelAvailable(f"no registered model fits task '{task_kind}'")
        attempts = []
        for m in cands:
            t0 = time.time()
            try:
                res = self.factory(m).chat(messages)
            except Exception as e:  # noqa: BLE001 - classified and recorded
                kind = classify_error(e)
                ms = int((time.time() - t0) * 1000)
                self._record(m, task_kind, tin, 0, ms, f"error:{kind}", prompt)
                attempts.append({"model": m["id"], "error": kind})
                n = self._fails[m["id"]] = self._fails.get(m["id"], 0) + 1
                if n >= self.unhealthy_after:
                    self.r.set_health(m["id"], False)
                    self.s.audit(actor, "model.unhealthy", {"id": m["id"], "after": n})
                continue
            ms = int((time.time() - t0) * 1000)
            text = getattr(res, "content", "") or ""
            tout = estimate_tokens(text)
            cost = self._record(m, task_kind, tin, tout, ms, "ok", prompt)
            self._fails[m["id"]] = 0
            return {"content": text, "model": m["id"], "latency_ms": ms, "tokens_in": tin,
                    "tokens_out": tout, "cost": cost, "attempts": attempts}
        raise NoModelAvailable(f"all candidates failed: {attempts}")

    def usage_summary(self):
        return self.s.rows(
            "SELECT model_id, COUNT(*) calls, SUM(outcome='ok') ok, SUM(tokens_in) tokens_in,"
            " SUM(tokens_out) tokens_out, ROUND(SUM(cost), 6) cost,"
            " CAST(AVG(latency_ms) AS INTEGER) avg_latency_ms"
            " FROM resource_usage GROUP BY model_id ORDER BY model_id")

    def compare(self):
        """Per-model performance comparison: success rate, latency, cost, eval score."""
        out = []
        for u in self.usage_summary():
            u["success_rate"] = round((u["ok"] or 0) / u["calls"], 3) if u["calls"] else 0
            u["eval_score"] = self.r.score(u["model_id"])
            out.append(u)
        return out
