"""Rewards from the internal tests; improvement 3 (--weighted-reward) weights them.

reward = sum(w_i * passed_i) / sum(w_i), with w = --doc-weight (3) for provided tests and 1
for model-written ones. Passing every test still scores 1.0.
"""
from .answer_checks import passes, trusted_checks
from .executor import run_tests
from .humaneval import docstring_tests


def evaluate(code, tests, problem, cfg):
    """run_tests(), with "ratio" replaced by the weighted reward when cfg.weighted_reward."""
    r = run_tests(code, tests)
    if getattr(cfg, "weighted_reward", False) and tests:
        provided = set(docstring_tests(problem))
        weights = [cfg.doc_weight if t in provided else 1.0 for t in tests]
        passed = set(r["passed"])
        r["ratio"] = sum(w for t, w in zip(tests, weights) if t in passed) / sum(weights)
    return r


def check_score(answer, checks, problem, cfg):
    """HotPotQA version over answer checks (trusted checks weigh --doc-weight).
    None if there are no checks."""
    if not checks:
        return None
    trusted = set(trusted_checks(problem["question"])) if getattr(cfg, "weighted_reward", False) else set()
    weights = [cfg.doc_weight if c in trusted else 1.0 for c in checks]
    return sum(w for c, w in zip(checks, weights) if passes(c, answer)) / sum(weights)
