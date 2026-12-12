"""MBPP (sanitized) as HumanEval-shaped problems.

prompt = the reference's `def` line + a docstring with the description and one example (the
first of the three tests, also used as a trusted test); test = all three asserts (hidden).
The test split (257 problems) comes in a fixed shuffled order, so --n-problems 30 is a
reproducible random sample.
"""
import ast
import gzip
import json
import os
import random

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "mbpp_sanitized.json.gz")
TEST_SPLIT = range(11, 511)
SEED = 0


def _entry_point(code, first_test):
    """Name of the reference function that the first test calls."""
    defined = {n.name for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)}
    for node in ast.walk(ast.parse(first_test)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in defined:
            return node.func.id
    raise ValueError("no reference function is called by the first test")


def _signature(code, entry):
    for node in ast.parse(code).body:
        if isinstance(node, ast.FunctionDef) and node.name == entry:
            return f"def {entry}({ast.unparse(node.args)}):"


def convert(row):
    code, tests = row["code"], row["test_list"]
    entry = _entry_point(code, tests[0])
    imports = "".join(line + "\n" for line in row["test_imports"])
    prompt = (f'{imports}\n\n{_signature(code, entry)}\n'
              f'    """{row["prompt"].strip()}\n\n'
              f'    Example:\n    {tests[0]}\n    """\n')
    # Save the solution first: MBPP/56's own function is named `check`.
    check = (imports + f"\n\n_solution = {entry}\n\n\ndef check(candidate):\n"
             + f"    {entry} = _solution\n"
             + "".join(f"    {t}\n" for t in tests))
    return {"task_id": f"MBPP/{row['task_id']}", "prompt": prompt, "entry_point": entry,
            "examples": [tests[0]], "test": check,
            # prompt + canonical_solution runs as a program (used by analyse_filter.py)
            "canonical_solution": "    pass\n\n" + code + "\n"}


def load_problems(n=None, start=0):
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        rows = [r for r in json.load(f) if r["task_id"] in TEST_SPLIT]
    rows.sort(key=lambda r: r["task_id"])
    random.Random(SEED).shuffle(rows)
    probs = [convert(r) for r in rows][start:]
    return probs[:n] if n else probs
