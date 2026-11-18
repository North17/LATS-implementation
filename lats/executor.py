"""Runs generated code against assert tests in a separate Python process.

This is the environment: an action is a full program, the observation is which tests pass.
Note: model-written code runs on your machine (subprocess + timeout, not a sandbox),
as in standard HumanEval evaluation.
"""
import json
import subprocess
import sys

# Child process: reads {"code", "tests"} from stdin, prints per-test results as JSON.
_RUNNER = r'''
import ast, json, sys, io, contextlib
payload = json.loads(sys.stdin.read())
ns = {}
out = {"compile_error": None, "results": []}
try:
    with contextlib.redirect_stdout(io.StringIO()):
        exec(payload["code"], ns)
except BaseException as e:
    out["compile_error"] = f"{type(e).__name__}: {e}"
    print(json.dumps(out)); sys.exit(0)

def _short(x, n=200):
    s = repr(x)
    return s if len(s) <= n else s[:n] + "..."

for t in payload["tests"]:
    res = {"test": t, "passed": False, "output": None}
    try:
        node = ast.parse(t).body[0]
        with contextlib.redirect_stdout(io.StringIO()):
            if (isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare)
                    and len(node.test.ops) == 1 and isinstance(node.test.ops[0], ast.Eq)):
                left = eval(compile(ast.Expression(node.test.left), "<t>", "eval"), ns)
                right = eval(compile(ast.Expression(node.test.comparators[0]), "<t>", "eval"), ns)
                res["passed"] = bool(left == right)
                res["output"] = _short(left)
            else:
                exec(t, ns)
                res["passed"] = True
    except AssertionError:
        res["output"] = "AssertionError"
    except BaseException as e:
        res["output"] = f"{type(e).__name__}: {e}"[:200]
    out["results"].append(res)
print(json.dumps(out))
'''


def _run(code, tests, timeout):
    try:
        proc = subprocess.run([sys.executable, "-c", _RUNNER],
                              input=json.dumps({"code": code, "tests": tests}),
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except Exception:
        return {"compile_error": (proc.stderr or "no output")[-300:], "results": []}


def run_tests(code, tests, timeout=6.0):
    """Returns {"passed", "failed", "ratio", "feedback"}; feedback is the text shown to the model."""
    if not tests:
        return {"passed": [], "failed": [], "ratio": 0.0, "feedback": "No tests."}
    out = _run(code, tests, timeout)
    if out is None:
        # Something hung: rerun one test at a time to find which.
        results = []
        for t in tests:
            o = _run(code, [t], timeout / 2)
            if o is None:
                results.append({"test": t, "passed": False, "output": "Timeout"})
            elif o["compile_error"]:
                results.append({"test": t, "passed": False, "output": o["compile_error"]})
            else:
                results.extend(o["results"])
        out = {"compile_error": None, "results": results}

    if out["compile_error"]:
        passed, failed = [], [(t, out["compile_error"]) for t in tests]
    else:
        passed = [r["test"] for r in out["results"] if r["passed"]]
        failed = [(r["test"], r["output"]) for r in out["results"] if not r["passed"]]

    feedback = ("Tested passed:\n" + "\n".join(passed) + "\n\nTests failed:\n"
                + "\n".join(f"{t}  # output: {o}" for t, o in failed))
    return {"passed": passed, "failed": failed, "ratio": len(passed) / len(tests), "feedback": feedback}


def check_official(code, test_code, entry_point, timeout=10.0):
    """Grade a program on HumanEval's hidden tests -> bool."""
    program = code + "\n\n" + test_code + f"\n\ncheck({entry_point})\n"
    try:
        proc = subprocess.run([sys.executable, "-c", program],
                              capture_output=True, text=True, timeout=timeout)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        return False
