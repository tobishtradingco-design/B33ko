"""Model comparison arena: blind, position-randomized pairwise judging.

Contestants are "provider:model" specs (or a bare model for the default provider) and
are built through agent.providers.make_llm, so --provider mock runs offline.
compare() judges one pair; compare_many() runs every pair and aggregates wins."""
import itertools
import os
import random
import re
import time


def _make(spec):
    from .providers import make_llm
    spec = str(spec)
    if ":" in spec and not spec.startswith("@"):
        prov, _, model = spec.partition(":")
        return make_llm(prov, model)
    return make_llm(os.getenv("LLM_PROVIDER", "ollama"), spec)


class Arena:
    def __init__(self, judge=None, rng=None, runner_factory=None):
        if judge is None:
            from .providers import default_llm
            judge = default_llm()
        self.judge = judge
        self.rng = rng or random.Random()
        self.runner_factory = runner_factory or _make

    def _answer(self, spec, prompt):
        t0 = time.time()
        try:
            llm = self.runner_factory(spec)
            text = llm.chat([{"role": "user", "content": prompt}]).content or ""
            return {"ok": True, "text": text, "provider": getattr(llm, "last_provider", None),
                    "latency_ms": int((time.time() - t0) * 1000)}
        except Exception as e:
            return {"ok": False, "text": "", "error": f"{type(e).__name__}: {e}"[:300],
                    "latency_ms": int((time.time() - t0) * 1000)}

    def compare(self, prompt, model_a, model_b, answers=None):
        answers = answers or {}
        runs = {m: answers.get(m) or self._answer(m, prompt) for m in (model_a, model_b)}
        out = {m: runs[m]["text"] for m in runs}
        failed = [m for m in runs if not runs[m]["ok"]]
        if failed:
            alive = [m for m in runs if runs[m]["ok"]]
            winner = alive[0] if len(alive) == 1 else None
            return {"outputs": out, "winner": winner, "runs": runs,
                    "verdict": f"no judging: contestant(s) failed: {', '.join(failed)}"}
        order = [model_a, model_b]
        self.rng.shuffle(order)
        first, second = order
        verdict = self.judge.chat([
            {"role": "system", "content":
                "You are a blind judge. Compare responses A and B to the prompt. "
                "Reply exactly: WINNER: A or B, then one sentence of reasoning."},
            {"role": "user", "content": f"Prompt: {prompt}\n\nResponse A:\n{out[first]}\n\nResponse B:\n{out[second]}"},
        ]).content or ""
        m = re.search(r"WINNER:\s*([AB])", verdict, re.I)
        winner = None
        if m:
            winner = first if m.group(1).upper() == "A" else second
        return {"outputs": out, "winner": winner, "verdict": verdict, "runs": runs,
                "order": order}

    def compare_many(self, prompt, models):
        """Round-robin: each contestant answers once, every pair is judged blind,
        wins are tallied. Returns ranking (most wins first) and every match."""
        models = list(dict.fromkeys(models))
        if len(models) < 2:
            raise ValueError("need at least two contestants")
        answers = {m: self._answer(m, prompt) for m in models}
        wins = {m: 0 for m in models}
        matches = []
        for a, b in itertools.combinations(models, 2):
            r = self.compare(prompt, a, b, answers=answers)
            if r["winner"]:
                wins[r["winner"]] += 1
            matches.append({"a": a, "b": b, "winner": r["winner"], "verdict": r["verdict"]})
        ranking = sorted(models, key=lambda m: (-wins[m], models.index(m)))
        return {"ranking": ranking, "wins": wins, "matches": matches,
                "answers": {m: answers[m] for m in models}}
