"""Baselines from the paper: Base LM (one attempt) and Reflexion (Shinn et al., 2023)."""
from collections import Counter

from .actions import generate_initial, self_reflect, improve
from .diagnose import categorize, tally, analysis_text
from .reward import evaluate


def run_base(llm, problem, tests, cfg):
    code = generate_initial(llm, problem)
    r = evaluate(code, tests, problem, cfg)   # reported only; base never uses the tests
    return {"code": code, "internal_ratio": r["ratio"], "iterations": 0, "nodes": 1}


def run_reflexion(llm, problem, tests, cfg):
    """generate -> test -> reflect -> regenerate, up to k times; returns the best attempt.
    Uses the same improvements as LATS: error_reflection (1) and weighted_reward (3)."""
    error_reflection = getattr(cfg, "error_reflection", False)
    categories = Counter()
    code = generate_initial(llm, problem)
    r = evaluate(code, tests, problem, cfg)
    best = (r["ratio"], code)
    trace = [code]                     # best answer so far after each iteration
    memory = []
    it = 0
    for it in range(1, cfg.k + 1):
        if r["ratio"] == 1.0:
            break
        items = categorize(r["failed"], problem["entry_point"])
        tally(categories, items)
        analysis = analysis_text(items) if error_reflection else ""
        reflection = self_reflect(llm, problem, code, r["feedback"], analysis)
        code = improve(llm, problem, code, r["feedback"], reflection, "\n".join(memory[-2:]))
        memory.append(reflection)
        r = evaluate(code, tests, problem, cfg)
        if r["ratio"] >= best[0]:
            best = (r["ratio"], code)
        trace.append(best[1])
    return {"code": best[1], "internal_ratio": best[0], "iterations": it, "nodes": it + 1,
            "trace": trace, "error_categories": dict(categories)}
