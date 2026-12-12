"""Run Base LM / Reflexion / LATS on HumanEval, MBPP or HotPotQA with a local Ollama model.

  python run.py --method all --start 100 --n-problems 30 --k 4 --n 3 --tag hard
  python run.py --dataset mbpp --method reflexion,lats --n-problems 30 --k 4 --n 3 --tag mbpp_all
                --filter-tests --error-reflection --weighted-reward
  python run.py --dataset hotpotqa --method all --n-problems 30 --k 4 --n 3 --tag hotpot

Rows go to results/runs/<tag>_<method>.jsonl; reruns skip finished problems.
HotPotQA: base = ReAct, tests = answer checks, score = exact match; --no-checks = paper LATS.
"""
import argparse
import json
import os
import re
import time
import traceback

from lats.llm import LLM, usage
from lats import humaneval, mbpp
from lats.humaneval import get_internal_tests
from lats.executor import check_official
from lats.baselines import run_base, run_reflexion
from lats.search import run_lats
from lats.filtering import filter_tests
from lats import hotpotqa
from lats.answer_checks import get_checks, filter_checks
from lats.qa_baselines import run_react, run_reflexion_qa
from lats.qa_search import run_lats_qa

METHODS = {"base": run_base, "reflexion": run_reflexion, "lats": run_lats}
QA_METHODS = {"base": run_react, "reflexion": run_reflexion_qa, "lats": run_lats_qa}
DATASETS = {"humaneval": (humaneval.load_problems, "HumanEval"), "mbpp": (mbpp.load_problems, "MBPP"),
            "hotpotqa": (hotpotqa.load_problems, "HotPotQA")}
# Defaults that differ by task (an explicit command-line value always wins)
DEFAULTS = {"code": {"model": "qwen2.5-coder:1.5b", "max_depth": 8, "temperature": 0.8, "n_tests": 6},
            "hotpotqa": {"model": "qwen2.5:3b", "max_depth": 5, "temperature": 0.7, "n_tests": 4}}
ROOT = os.path.dirname(os.path.abspath(__file__))


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="humaneval", choices=list(DATASETS))
    ap.add_argument("--method", default="lats",
                    help="base, reflexion, lats, all, or a comma list such as reflexion,lats")
    ap.add_argument("--model", default=None, help="default qwen2.5-coder:1.5b (HotPotQA: qwen2.5:3b)")
    ap.add_argument("--n-problems", type=int, default=30)
    ap.add_argument("--start", type=int, default=0, help="index of the first problem")
    ap.add_argument("--ids", default="", help="specific problems, e.g. 106,109 (MBPP: task ids)")
    ap.add_argument("--k", type=int, default=8, help="iterations (paper: 8)")
    ap.add_argument("--n", type=int, default=5, help="children per expansion (paper: 5)")
    ap.add_argument("--w", type=float, default=1.0, help="UCT exploration weight")
    ap.add_argument("--max-depth", type=int, default=None, help="default 8 (HotPotQA: 5 steps)")
    ap.add_argument("--temperature", type=float, default=None,
                    help="expansion sampling temperature, default 0.8 (HotPotQA: 0.7)")
    ap.add_argument("--test-source", default="both", choices=["llm", "docstring", "both"])
    ap.add_argument("--n-tests", type=int, default=None,
                    help="model-written tests per problem, default 6 (HotPotQA: answer checks, default 4)")
    ap.add_argument("--filter-tests", action="store_true",
                    help="improvement: drop internal tests that contradict the docstring "
                         "or that every sampled solution fails")
    ap.add_argument("--filter-samples", type=int, default=3,
                    help="solutions sampled for the consensus rule")
    ap.add_argument("--error-reflection", action="store_true",
                    help="improvement 1: categorised error analysis in the reflection prompt")
    ap.add_argument("--weighted-reward", action="store_true",
                    help="improvement 3: provided tests weigh more than model-written ones")
    ap.add_argument("--doc-weight", type=float, default=3.0,
                    help="weight of a provided test (model-written tests weigh 1)")
    ap.add_argument("--lam", type=float, default=0.5,
                    help="HotPotQA LATS value: lam * LM + (1 - lam) * self-consistency")
    ap.add_argument("--mu", type=float, default=0.5,
                    help="HotPotQA LATS: share of an answer node's value that comes from the checks")
    ap.add_argument("--no-checks", action="store_true",
                    help="HotPotQA: no answer checks (LATS exactly as in the paper)")
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--tag", default="default")
    ap.add_argument("--save-trees", action="store_true", help="save LATS trees for plot_tree.py")
    cfg = ap.parse_args()
    cfg.methods = list(METHODS) if cfg.method == "all" else [m.strip() for m in cfg.method.split(",")]
    bad = [m for m in cfg.methods if m not in METHODS]
    if bad:
        ap.error(f"unknown method(s) {bad}; choose from {list(METHODS)} or all")
    cfg.qa = cfg.dataset == "hotpotqa"
    for key, value in DEFAULTS["hotpotqa" if cfg.qa else "code"].items():
        if getattr(cfg, key) is None:
            setattr(cfg, key, value)
    if cfg.no_checks and not cfg.qa:
        ap.error("--no-checks is for --dataset hotpotqa")
    if cfg.no_checks and (cfg.filter_tests or cfg.weighted_reward):
        ap.error("--filter-tests and --weighted-reward need answer checks; drop --no-checks")
    return cfg


def pick_problems(cfg):
    load, prefix = DATASETS[cfg.dataset]
    if cfg.ids:
        want = [t.strip() if "/" in t else f"{prefix}/{t.strip()}" for t in cfg.ids.split(",")]
        allp = {p["task_id"]: p for p in load()}
        return [allp[t] for t in want]
    return load(cfg.n_problems, cfg.start)


def filtered(llm, prob, tests, cfg, cache):
    """Filtered internal tests, cached like the tests themselves so every method shares them.
    Returns (tests, number dropped, tokens the filter spent)."""
    key = f"{prob['task_id']}|{cfg.test_source}|{cfg.n_tests}|filtered{cfg.filter_samples}"
    if key not in cache:
        usage.reset()
        filter_fn = filter_checks if cfg.qa else filter_tests
        kept, dropped = filter_fn(llm, prob, tests, m=cfg.filter_samples)
        cache[key] = {"tests": kept, "dropped": dropped, "prep": usage.snapshot()}
        if dropped:
            with open(os.path.join(ROOT, "results", "dropped_tests.tsv"), "a", encoding="utf-8") as f:
                for d in dropped:
                    f.write(f"{prob['task_id']}\t{d['reason']}\t{d['test']}\n")
    entry = cache[key]
    return entry["tests"], len(entry["dropped"]), entry["prep"]["total_tokens"]


def move_old_results(old, new):
    """Runs started before 29 Nov wrote to results/; merge such a file into results/runs/."""
    if not os.path.exists(old):
        return
    have = set()
    if os.path.exists(new):
        have = {json.loads(l)["task_id"] for l in open(new, encoding="utf-8") if l.strip()}
    rows = [l for l in open(old, encoding="utf-8") if l.strip() and json.loads(l)["task_id"] not in have]
    with open(new, "a", encoding="utf-8") as f:
        f.writelines(l if l.endswith("\n") else l + "\n" for l in rows)
    os.remove(old)
    print(f"moved {len(rows)} finished rows from {old} to {new}")


def main():
    cfg = parse_args()
    llm = LLM(cfg.model, num_ctx=cfg.num_ctx)
    problems = pick_problems(cfg)
    methods = cfg.methods
    method_fns = QA_METHODS if cfg.qa else METHODS

    os.makedirs(os.path.join(ROOT, "results", "runs"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "cache"), exist_ok=True)
    safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", cfg.model)
    cache_path = os.path.join(ROOT, "cache", f"tests_{safe_model}.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    cache_size = len(cache)            # entries are only ever added, never changed

    for method in methods:
        out_path = os.path.join(ROOT, "results", "runs", f"{cfg.tag}_{method}.jsonl")
        move_old_results(os.path.join(ROOT, "results", f"{cfg.tag}_{method}.jsonl"), out_path)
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
                if cfg.qa:
                    tests = [] if cfg.no_checks else get_checks(llm, prob, cfg.n_tests, cache)
                else:
                    tests = get_internal_tests(llm, prob, cfg.n_tests, cfg.test_source, cache)
                n_dropped = filter_tokens = 0
                if cfg.filter_tests:
                    tests, n_dropped, filter_tokens = filtered(llm, prob, tests, cfg, cache)
                if len(cache) != cache_size:  # write only when new tests were made
                    with open(cache_path, "w", encoding="utf-8") as f:
                        json.dump(cache, f, indent=1)
                    cache_size = len(cache)

                usage.reset()                  # cost excludes test generation (shared)
                t0 = time.time()
                wiki0 = hotpotqa.calls["wiki"]
                res = method_fns[method](llm, prob, tests, cfg)
                tree = res.pop("tree", None)
                if cfg.qa:                     # oracle setting: exact match of the checked answer
                    passed = hotpotqa.exact_match(res["answer"], prob["answer"])
                    res.update(gold=prob["answer"], question=prob["question"],
                               wiki_calls=hotpotqa.calls["wiki"] - wiki0)
                else:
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
                       "n_dropped_tests": n_dropped, "filter_tokens": filter_tokens,
                       "seconds": round(time.time() - t0, 1), **res, **usage.snapshot(),
                       "config": {k: getattr(cfg, k) for k in ("dataset", "k", "n", "w", "test_source", "n_tests",
                                                                "filter_tests", "error_reflection",
                                                                "weighted_reward", "doc_weight")}}
                if cfg.qa:
                    row["config"].update({k: getattr(cfg, k) for k in ("max_depth", "temperature", "lam", "mu",
                                                                       "no_checks", "filter_samples")})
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
            finally:
                if cfg.qa:
                    hotpotqa.save_wiki_cache()     # pages fetched so far, so reruns read the same text

    print("\nDone. Summarise with:  python summarize.py")


if __name__ == "__main__":
    main()
