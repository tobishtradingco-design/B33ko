"""Model comparison arena: blind, position-randomized pairwise judging."""
import random
import re
from .llm import LLM


class Arena:
    def __init__(self, judge=None, rng=None):
        self.judge = judge or LLM()
        self.rng = rng or random.Random()

    def compare(self, prompt, model_a, model_b):
        runner = LLM()
        out = {
            model_a: runner.chat([{"role": "user", "content": prompt}], model=model_a).content or "",
            model_b: runner.chat([{"role": "user", "content": prompt}], model=model_b).content or "",
        }
        order = [model_a, model_b]
        self.rng.shuffle(order)
        first, second = order
        verdict = (
            self.judge.chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "You are a blind judge. Compare responses A and B to the prompt. "
                            "Reply exactly: WINNER: A or B, then one sentence of reasoning."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Prompt: {prompt}\n\nResponse A:\n{out[first]}\n\nResponse B:\n{out[second]}",
                    },
                ]
            ).content
            or ""
        )
        m = re.search(r"WINNER:\s*([AB])", verdict, re.I)
        winner = None
        if m:
            winner = first if m.group(1).upper() == "A" else second
        return {"outputs": out, "winner": winner, "verdict": verdict}
