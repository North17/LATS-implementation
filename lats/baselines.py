"""Baselines from the paper: Base LM (one attempt) and Reflexion (Shinn et al., 2023)."""
from .actions import generate_initial, self_reflect, improve
from .executor import run_tests


def run_base(llm, problem, tests, cfg):
    code = generate_initial(llm, problem)
    r = run_tests(code, tests)        # reported only; base never uses the tests
    return {"code": code, "internal_ratio": r["ratio"], "iterations": 0, "nodes": 1}


def run_reflexion(llm, problem, tests, cfg):
    """generate -> test -> reflect -> regenerate, up to k times; returns the best attempt."""
    code = generate_initial(llm, problem)
    r = run_tests(code, tests)
    best = (r["ratio"], code)
    trace = [code]                     # best answer so far after each iteration
    memory = []
    it = 0
    for it in range(1, cfg.k + 1):
        if r["ratio"] == 1.0:
            break
        reflection = self_reflect(llm, problem, code, r["feedback"])
        code = improve(llm, problem, code, r["feedback"], reflection, "\n".join(memory[-2:]))
        memory.append(reflection)
        r = run_tests(code, tests)
        if r["ratio"] >= best[0]:
            best = (r["ratio"], code)
        trace.append(best[1])
    return {"code": best[1], "internal_ratio": best[0], "iterations": it, "nodes": it + 1,
            "trace": trace}
