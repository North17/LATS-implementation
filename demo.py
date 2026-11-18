"""Run LATS on one HumanEval problem and print every step of the search.

  python demo.py --id 106 [--k 4 --n 3] [--save]

Sampling is at temperature 0.8, so each run can grow a different tree.
"""
import argparse
import json
import os
import re
from types import SimpleNamespace

from lats.llm import LLM, usage
from lats.humaneval import load_problems, get_internal_tests, solution_only
from lats.executor import check_official
from lats.search import run_lats

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="106")
    ap.add_argument("--model", default="qwen2.5-coder:1.5b")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--save", action="store_true", help="save the tree for plot_tree.py")
    a = ap.parse_args()
    cfg = SimpleNamespace(k=a.k, n=a.n, w=1.0, max_depth=8, temperature=0.8)

    task_id = a.id if "/" in a.id else f"HumanEval/{a.id}"
    prob = {p["task_id"]: p for p in load_problems()}[task_id]
    llm = LLM(a.model)

    cache_path = os.path.join(ROOT, "cache", f"tests_{re.sub(r'[^A-Za-z0-9_.-]', '_', a.model)}.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    tests = get_internal_tests(llm, prob, 6, "both", cache)

    print(f"=== {task_id}: {prob['entry_point']} | {a.model} | k={a.k}, n={a.n}")
    print(prob["prompt"].strip())
    print(f"\nInternal tests the agent can see ({len(tests)}):")
    for t in tests:
        print("  " + t)
    print()

    usage.reset()
    res = run_lats(llm, prob, tests, cfg, log=print)
    passed = check_official(res["code"], prob["test"], prob["entry_point"])

    print("\nReturned program:\n" + solution_only(res["code"], prob).strip())
    print(f"\nHidden HumanEval tests: {'PASS' if passed else 'FAIL'}  |  "
          f"{res['nodes']} programs, {usage.calls} LLM calls, "
          f"{usage.prompt_tokens + usage.completion_tokens} tokens")

    if a.save:
        tdir = os.path.join(ROOT, "results", "trees", "demo")
        os.makedirs(tdir, exist_ok=True)
        path = os.path.join(tdir, task_id.replace("/", "_") + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res["tree"], f, indent=1)
        print(f"tree -> {path}   (python plot_tree.py {path})")


if __name__ == "__main__":
    main()
