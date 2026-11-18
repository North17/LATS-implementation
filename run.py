"""Run Base LM / Reflexion / LATS on HumanEval with a local Ollama model.

  python run.py --method all --start 100 --n-problems 30 --k 4 --n 3 --tag hard

Per problem: get the cached internal tests, run the method, grade its answer on the
hidden tests. Rows go to results/<tag>_<method>.jsonl; reruns skip finished problems.
"""
import argparse
import json
import os
import re
import time
import traceback

from lats.llm import LLM, usage
from lats.humaneval import load_problems, get_internal_tests
from lats.executor import check_official
from lats.baselines import run_base, run_reflexion
from lats.search import run_lats

METHODS = {"base": run_base, "reflexion": run_reflexion, "lats": run_lats}
ROOT = os.path.dirname(os.path.abspath(__file__))


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="lats", choices=list(METHODS) + ["all"])
    ap.add_argument("--model", default="qwen2.5-coder:1.5b")
    ap.add_argument("--n-problems", type=int, default=30)
    ap.add_argument("--start", type=int, default=0, help="index of the first problem")
    ap.add_argument("--ids", default="", help="specific problems, e.g. 106,109")
    ap.add_argument("--k", type=int, default=8, help="iterations (paper: 8)")
    ap.add_argument("--n", type=int, default=5, help="children per expansion (paper: 5)")
    ap.add_argument("--w", type=float, default=1.0, help="UCT exploration weight")
    ap.add_argument("--max-depth", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=0.8, help="expansion sampling temperature")
    ap.add_argument("--test-source", default="both", choices=["llm", "docstring", "both"])
    ap.add_argument("--n-tests", type=int, default=6, help="model-written tests per problem")
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--tag", default="default")
    ap.add_argument("--save-trees", action="store_true", help="save LATS trees for plot_tree.py")
    return ap.parse_args()


def pick_problems(cfg):
    if cfg.ids:
        want = [t.strip() if "/" in t else f"HumanEval/{t.strip()}" for t in cfg.ids.split(",")]
        allp = {p["task_id"]: p for p in load_problems()}
        return [allp[t] for t in want]
    return load_problems(cfg.n_problems, cfg.start)


def main():
    cfg = parse_args()
    llm = LLM(cfg.model, num_ctx=cfg.num_ctx)
    problems = pick_problems(cfg)
    methods = list(METHODS) if cfg.method == "all" else [cfg.method]

    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "cache"), exist_ok=True)
    safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", cfg.model)
    cache_path = os.path.join(ROOT, "cache", f"tests_{safe_model}.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}

    for method in methods:
        out_path = os.path.join(ROOT, "results", f"{cfg.tag}_{method}.jsonl")
        done = set()
        if os.path.exists(out_path):
            with open(out_path, encoding="utf-8") as f:
                done = {json.loads(l)["task_id"] for l in f if l.strip()}
        print(f"\n=== {method} | model={cfg.model} | {len(problems)} problems "
              f"({len(done)} already done) -> {out_path}")
        solved = total = 0

        for i, prob in enumerate(problems):
            if prob["task_id"] in done:
                continue
            try:
                tests = get_internal_tests(llm, prob, cfg.n_tests, cfg.test_source, cache)
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump(cache, f, indent=1)

                usage.reset()                  # cost excludes test generation (shared)
                t0 = time.time()
                res = METHODS[method](llm, prob, tests, cfg)
                tree = res.pop("tree", None)
                passed = check_official(res["code"], prob["test"], prob["entry_point"])
                trace = res.pop("trace", None)
                if trace:                      # hidden-test result after each iteration
                    graded = {}
                    for c in trace:
                        if c not in graded:
                            graded[c] = check_official(c, prob["test"], prob["entry_point"])
                    trace += [trace[-1]] * (cfg.k + 1 - len(trace))   # early stop: answer stays
                    res["passed_by_iter"] = [graded[c] for c in trace]

                row = {"task_id": prob["task_id"], "method": method, "model": cfg.model,
                       "passed": passed, "n_internal_tests": len(tests),
                       "seconds": round(time.time() - t0, 1), **res, **usage.snapshot(),
                       "config": {k: getattr(cfg, k) for k in ("k", "n", "w", "test_source", "n_tests")}}
                with open(out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                if tree is not None and cfg.save_trees:
                    tdir = os.path.join(ROOT, "results", "trees", cfg.tag)
                    os.makedirs(tdir, exist_ok=True)
                    with open(os.path.join(tdir, prob["task_id"].replace("/", "_") + ".json"),
                              "w", encoding="utf-8") as f:
                        json.dump(tree, f, indent=1)

                total += 1
                solved += passed
                print(f"[{i+1:3d}/{len(problems)}] {prob['task_id']:<14} "
                      f"{'PASS' if passed else 'fail'}  internal={res['internal_ratio']:.2f} "
                      f"nodes={res['nodes']:<3} tokens={row['total_tokens']:<6} {row['seconds']}s "
                      f"| running pass@1 {solved}/{total}")
            except KeyboardInterrupt:
                raise
            except Exception as e:
                with open(os.path.join(ROOT, "results", "errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"=== {cfg.tag}/{method} {prob['task_id']}\n{traceback.format_exc()}\n")
                print(f"[{i+1:3d}/{len(problems)}] {prob['task_id']:<14} ERROR {type(e).__name__}: "
                      f"{str(e)[:120]} (see results/errors.log; rerun to retry)")

    print("\nDone. Summarise with:  python summarize.py")


if __name__ == "__main__":
    main()
