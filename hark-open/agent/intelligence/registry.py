"""Model catalogue and capability-based selection.

Routing weighs capability match, evaluation score, health, locality (privacy), context
window and cost. Parameter count is never a factor.
"""
import json
import os
import time

CAPABILITIES = ("chat", "coding", "reasoning", "math", "data", "vision", "speech",
                "research", "evaluation", "embedding", "rerank", "multimodal")

# Blueprint section 3 routing table: task kind -> required capability.
TASK_CAPABILITY = {
    "software_engineering": "coding",
    "math_research": "math",
    "dataset_cleaning": "data",
    "image_understanding": "vision",
    "audio_transcription": "speech",
    "general_research": "research",
    "final_verification": "evaluation",
    "chat": "chat",
}

KINDS = ("external", "local", "fine_tuned", "adapter", "distilled", "continued_pretrained",
         "new_architecture", "pretrained")


class RegistryError(ValueError):
    pass


class ModelRegistry:
    def __init__(self, store):
        self.s = store

    def register(self, model_id, provider, model, capabilities=("chat",), kind="external",
                 context_window=8192, cost_in_per_1k=0.0, cost_out_per_1k=0.0,
                 locality="cloud", license="", manifest=None, actor="system"):
        caps = list(capabilities)
        bad = [c for c in caps if c not in CAPABILITIES]
        if bad:
            raise RegistryError(f"unknown capabilities: {bad}")
        if kind not in KINDS:
            raise RegistryError(f"unknown kind: {kind}")
        if locality not in ("local", "cloud"):
            raise RegistryError("locality must be local or cloud")
        self.s.execute(
            "INSERT INTO models(id, provider, model, kind, capabilities, context_window,"
            " cost_in_per_1k, cost_out_per_1k, locality, license, manifest, created)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (model_id, provider, model, kind, json.dumps(caps), int(context_window),
             float(cost_in_per_1k), float(cost_out_per_1k), locality, license,
             json.dumps(manifest or {}), time.time()))
        self.s.audit(actor, "model.register", {"id": model_id, "provider": provider})
        return self.get(model_id)

    def get(self, model_id):
        r = self.s.rows("SELECT * FROM models WHERE id=?", (model_id,))
        if not r:
            return None
        r = r[0]
        r["capabilities"] = json.loads(r["capabilities"])
        r["manifest"] = json.loads(r["manifest"])
        return r

    def list(self):
        return [self.get(r["id"]) for r in self.s.rows("SELECT id FROM models ORDER BY id")]

    def set_health(self, model_id, healthy):
        self.s.execute("UPDATE models SET healthy=? WHERE id=?", (1 if healthy else 0, model_id))

    def set_status(self, model_id, status):
        self.s.execute("UPDATE models SET status=? WHERE id=?", (status, model_id))

    def score(self, model_id):
        r = self.s.rows("SELECT AVG(score) a FROM evaluations WHERE model_id=?", (model_id,))
        return r[0]["a"] if r and r[0]["a"] is not None else None

    def select(self, task_kind, need_tokens=0, private=False, max_cost_per_1k=None,
               exclude=()):
        """Return candidate models best first. Empty list means nothing fits."""
        cap = TASK_CAPABILITY.get(task_kind, task_kind)
        out = []
        for m in self.list():
            if m["id"] in exclude or not m["healthy"] or m["status"] in ("rejected", "retired"):
                continue
            if cap not in m["capabilities"]:
                continue
            if private and m["locality"] != "local":
                continue
            if need_tokens and m["context_window"] < need_tokens:
                continue
            cost = m["cost_in_per_1k"] + m["cost_out_per_1k"]
            if max_cost_per_1k is not None and cost > max_cost_per_1k:
                continue
            ev = self.score(m["id"])
            out.append(((-(ev if ev is not None else 0.5), cost, -m["context_window"],
                         m["id"]), m))
        out.sort(key=lambda t: t[0])
        return [m for _, m in out]


def seed_from_env(registry, actor="system"):
    """Register the providers this host already has configured. No network call.

    Capabilities are conservative defaults; they are labels for routing, not claims of
    measured performance. Evaluations change ranking later.
    """
    from ..providers import DEFAULT_MODELS, provider_configured
    added = []
    plan = {
        "ollama": ("local", ("chat", "coding", "reasoning", "research", "data")),
        "groq": ("cloud", ("chat", "coding", "reasoning", "research")),
        "gemini": ("cloud", ("chat", "reasoning", "research", "math", "evaluation")),
        "cloudflare": ("cloud", ("chat", "research")),
    }
    for prov, (loc, caps) in plan.items():
        if prov != "ollama" and not provider_configured(prov):
            continue
        mid = f"{prov}:{DEFAULT_MODELS[prov]()}"
        if registry.get(mid):
            continue
        registry.register(mid, prov, DEFAULT_MODELS[prov](), caps, locality=loc, actor=actor)
        added.append(mid)
    # OpenRouter free-model slugs change often, so it is seeded only when the host names one.
    orm = os.getenv("OPENROUTER_MODEL", "").strip()
    if orm and provider_configured("openrouter") and not registry.get(f"openrouter:{orm}"):
        registry.register(f"openrouter:{orm}", "openrouter", orm,
                          ("chat", "reasoning", "research"), actor=actor)
        added.append(f"openrouter:{orm}")
    return added
