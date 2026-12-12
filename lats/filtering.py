"""Improvement 2: drop model-written tests that are probably wrong.

Docstring examples are never dropped. A model-written test is dropped if it contradicts a
docstring example (same call, different answer), or if none of m sampled solutions passes it
while one of them passes >= 60% of the other tests. If nothing would be left, all are kept.
"""
import ast

from .actions import generate_initial
from .executor import run_tests
from .humaneval import docstring_tests


def _split(test):
    """'assert f(x) == y' -> ('f(x)', 'y'), normalised with ast; None if not that shape."""
    try:
        node = ast.parse(test).body[0]
        cmp = node.test
        if isinstance(cmp, ast.Compare) and isinstance(cmp.ops[0], ast.Eq):
            return ast.unparse(cmp.left), ast.unparse(cmp.comparators[0])
    except Exception:
        pass
    return None


def filter_tests(llm, problem, tests, m=3, temperature=0.8):
    """Returns (kept_tests, dropped) where dropped = [{"test", "reason"}, ...]."""
    doc = set(docstring_tests(problem))
    doc_answers = {}
    for t in doc:
        s = _split(t)
        if s:
            doc_answers[s[0]] = s[1]

    # Rule 1: contradiction with a docstring example
    kept, dropped = [], []
    for t in tests:
        s = _split(t)
        if t not in doc and s and s[0] in doc_answers and s[1] != doc_answers[s[0]]:
            dropped.append({"test": t, "reason": "contradicts docstring example"})
        else:
            kept.append(t)

    # Rule 2: consensus over m sampled solutions
    samples = [generate_initial(llm, problem, temperature=temperature) for _ in range(m)]
    passed_sets = [set(run_tests(code, kept)["passed"]) for code in samples]
    final = []
    for t in kept:
        if t in doc:
            final.append(t)
            continue
        others = [x for x in kept if x != t]
        nobody_passes = not any(t in ps for ps in passed_sets)
        strong_sample = bool(others) and any(
            sum(x in ps for x in others) / len(others) >= 0.6 for ps in passed_sets)
        if nobody_passes and strong_sample:
            dropped.append({"test": t, "reason": f"failed by all {m} samples"})
        else:
            final.append(t)

    if not final:                      # never leave a problem without tests
        return tests, []
    return final, dropped
