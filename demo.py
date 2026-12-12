"""Run LATS on one problem and print every step of the search.

  python demo.py --id 106 [--k 4 --n 3] [--save] [--error-reflection]
  python demo.py --dataset mbpp --id 11
  python demo.py --dataset hotpotqa --id 3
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
from lats import mbpp, hotpotqa
from lats.answer_checks import get_checks, trusted_checks
from lats.qa_search import run_lats_qa

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="humaneval", choices=["humaneval", "mbpp", "hotpotqa"])
    ap.add_argument("--id", default="106", help="problem number (MBPP: task id, e.g. 11)")
    ap.add_argument("--model", default=None, help="default qwen2.5-coder:1.5b (HotPotQA: qwen2.5:3b)")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--save", action="store_true", help="save the tree for plot_tree.py")
    ap.add_argument("--error-reflection", action="store_true", help="improvement 1")
    ap.add_argument("--weighted-reward", action="store_true", help="improvement 3")
    a = ap.parse_args()
    if a.dataset == "hotpotqa":
        return demo_hotpotqa(a)
    a.model = a.model or "qwen2.5-coder:1.5b"
    cfg = SimpleNamespace(k=a.k, n=a.n, w=1.0, max_depth=8, temperature=0.8,
                          error_reflection=a.error_reflection, weighted_reward=a.weighted_reward,
                          doc_weight=3.0)

    load, prefix = {"humaneval": (load_problems, "HumanEval"),
                    "mbpp": (mbpp.load_problems, "MBPP")}[a.dataset]
    task_id = a.id if "/" in a.id else f"{prefix}/{a.id}"
    prob = {p["task_id"]: p for p in load()}[task_id]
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
    print(f"\nHidden tests: {'PASS' if passed else 'FAIL'}  |  "
          f"{res['nodes']} programs, {usage.calls} LLM calls, "
          f"{usage.prompt_tokens + usage.completion_tokens} tokens")

    if a.save:
        tdir = os.path.join(ROOT, "results", "trees", "demo")
        os.makedirs(tdir, exist_ok=True)
        path = os.path.join(tdir, task_id.replace("/", "_") + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res["tree"], f, indent=1)
        print(f"tree -> {path}   (python plot_tree.py {path})")


def demo_hotpotqa(a):
    model = a.model or "qwen2.5:3b"
    cfg = SimpleNamespace(k=a.k, n=a.n, w=1.0, max_depth=5, temperature=0.7, lam=0.5, mu=0.5,
                          error_reflection=a.error_reflection, weighted_reward=a.weighted_reward,
                          doc_weight=3.0)
    task_id = a.id if "/" in a.id else f"HotPotQA/{a.id}"
    prob = {p["task_id"]: p for p in hotpotqa.load_problems()}[task_id]
    llm = LLM(model)
    cache_path = os.path.join(ROOT, "cache", f"tests_{re.sub(r'[^A-Za-z0-9_.-]', '_', model)}.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    checks = get_checks(llm, prob, 4, cache)
    trusted = trusted_checks(prob["question"])

    print(f"=== {task_id} | {model} | k={a.k}, n={a.n}")
    print(prob["question"])
    print(f"\nAnswer checks ({len(checks)}):")
    for c in checks:
        print(f"  {c}{'   (trusted: from the question)' if c in trusted else ''}")

    usage.reset()
    res = run_lats_qa(llm, prob, checks, cfg, log=print)
    hotpotqa.save_wiki_cache()
    ok = hotpotqa.exact_match(res["answer"], prob["answer"])
    print(f"\nAnswer: {res['answer']!r}   gold: {prob['answer']!r}   {'CORRECT' if ok else 'wrong'}")
    print(f"{res['iterations']} trajectories, {res['nodes']} nodes, {usage.calls} LLM calls, "
          f"{usage.prompt_tokens + usage.completion_tokens} tokens")
    if a.save:
        tdir = os.path.join(ROOT, "results", "trees", "demo")
        os.makedirs(tdir, exist_ok=True)
        path = os.path.join(tdir, task_id.replace("/", "_") + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res["tree"], f, indent=1)
        print(f"tree -> {path}")


if __name__ == "__main__":
    main()
