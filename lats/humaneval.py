"""HumanEval loading, code extraction and internal test generation."""
import ast
import gzip
import json
import os
import re

from . import prompts as P

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "HumanEval.jsonl.gz")


def load_problems(n=None, start=0):
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        probs = [json.loads(line) for line in f]
    probs = probs[start:]
    return probs[:n] if n else probs


_BLOCK = re.compile(r"```(?:python|py|Python)?\s*\n(.*?)```", re.S)


def extract_code(text, problem):
    """Turn a model reply into runnable code.

    The original prompt is prepended (imports, helpers); the model's own definition of the
    entry point comes later in the file and overrides the stub.
    """
    entry = problem["entry_point"]
    blocks = _BLOCK.findall(text)
    if not blocks and "```" in text:                 # unterminated block
        blocks = [text.split("```", 1)[1].split("\n", 1)[-1]]
    if not blocks:
        blocks = [text]
    with_def = [b for b in blocks if re.search(rf"def\s+{re.escape(entry)}\s*\(", b)]
    code = max(with_def or blocks, key=len).strip("\n")

    if not re.search(rf"def\s+{re.escape(entry)}\s*\(", code):
        # Only a function body was returned: indent it under the prompt's signature.
        body = "\n".join(("    " + l if l.strip() and not l.startswith("    ") else l)
                         for l in code.splitlines())
        return problem["prompt"] + body + "\n"
    return problem["prompt"] + "\n    pass\n\n" + code + "\n"


def solution_only(code, problem):
    """Strip the prepended prompt (keeps prompts short)."""
    stub = problem["prompt"] + "\n    pass\n\n"
    return code[len(stub):] if code.startswith(stub) else code


# ------------------------------------------------------------------ tests ----
def _valid_asserts(text, entry):
    tests = []
    for line in text.splitlines():
        line = line.strip().strip("`")
        if not line.startswith("assert") or entry not in line:
            continue
        line = line.split("  #")[0].strip()
        try:
            ast.parse(line)
        except Exception:
            continue
        if line not in tests:
            tests.append(line)
    return tests


def docstring_tests(problem):
    """Turn the docstring's examples (`>>> f(x)` / `f(x) == y` / `f(x) ➞ y`) into asserts."""
    entry = problem["entry_point"]
    lines = problem["prompt"].splitlines()
    tests = []
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith(">>>") and entry in s and i + 1 < len(lines):
            expected = lines[i + 1].strip()
            if expected and not expected.startswith(">>>"):
                t = f"assert {s[3:].strip()} == {expected}"
                try:
                    ast.parse(t)
                    tests.append(t)
                except Exception:
                    pass
    for m in re.finditer(rf"({re.escape(entry)}\(.*?\))\s*(?:==|➞|=>|->)\s*([^\n]+)", problem["prompt"]):
        t = f"assert {m.group(1)} == {m.group(2).strip().rstrip('.')}"
        try:
            ast.parse(t)
            if t not in tests:
                tests.append(t)
        except Exception:
            pass
    return tests


def get_internal_tests(llm, problem, n_tests=6, source="both", cache=None):
    """Visible tests that give the agent feedback during search.

    source: "llm" (the paper: model-written tests), "docstring", or "both".
    Cached, so every method sees exactly the same tests.
    """
    key = f"{problem['task_id']}|{source}|{n_tests}"
    if cache is not None and key in cache:
        return cache[key]
    doc = docstring_tests(problem) if source in ("docstring", "both") else []
    gen = []
    if source in ("llm", "both") or not doc:
        reply = llm.chat([
            {"role": "system", "content": P.TESTGEN_SYSTEM},
            {"role": "user", "content": P.testgen_user(problem["prompt"], n_tests)},
        ], temperature=0.0, max_tokens=512)
        gen = [t for t in _valid_asserts(reply, problem["entry_point"]) if t not in doc][:n_tests]
    tests = doc + gen
    if cache is not None:
        cache[key] = tests
    return tests
