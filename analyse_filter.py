"""How well did test filtering work? A test is "wrong" if the reference solution fails it.

  python analyse_filter.py --written hard --filtered hard_filtered
  python analyse_filter.py --written mbpp --filtered mbpp_filtered --n-problems 30
Writes results/filter_analysis[_<filtered tag>].md.
"""
import argparse
import json
import os

from lats.executor import run_tests
from lats import humaneval, mbpp

ROOT = os.path.dirname(os.path.abspath(__file__))
METHODS = ["base", "reflexion", "lats"]
LABEL = {"base": "Base LM", "reflexion": "Reflexion", "lats": "LATS"}


def load_run(tag, method):
    path = os.path.join(ROOT, "results", "runs", f"{tag}_{method}.jsonl")
    if not os.path.exists(path):
        return {}
    return {r["task_id"]: r for r in map(json.loads, open(path, encoding="utf-8")) if r}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--written", default="hard", help="run tag with tests as written")
    ap.add_argument("--filtered", default="hard_filtered", help="run tag with --filter-tests")
    ap.add_argument("--model", default="qwen2.5-coder:1.5b")
    ap.add_argument("--key", default="both|6", help="test source | n-tests used in the runs")
    ap.add_argument("--samples", type=int, default=3, help="--filter-samples used in the runs")
    ap.add_argument("--n-problems", type=int, default=None,
                    help="only the first N problems in run order (e.g. 30 for MBPP)")
    args = ap.parse_args()

    written = {m: load_run(args.written, m) for m in METHODS}
    filtered = {m: load_run(args.filtered, m) for m in METHODS}
    ids = [t for t in written["base"] if t in filtered["base"]][:args.n_problems or None]
    ids = sorted(ids)
    if not ids:
        print("No problems in common between the two runs.")
        return
    load = mbpp.load_problems if ids[0].startswith("MBPP/") else humaneval.load_problems
    problems = {p["task_id"]: p for p in load()}
    cache = json.load(open(os.path.join(ROOT, "cache", f"tests_{args.model.replace(':', '_')}.json"),
                           encoding="utf-8"))

    # 1. Test quality: which tests does the reference solution fail?
    n_tests = n_wrong = n_wrong_left = 0
    dropped_rows = []
    for tid in ids:
        p = problems[tid]
        reference = p["prompt"] + p["canonical_solution"]
        before = cache[f"{tid}|{args.key}"]
        entry = cache[f"{tid}|{args.key}|filtered{args.samples}"]
        ok = set(run_tests(reference, before)["passed"])
        n_tests += len(before)
        n_wrong += sum(t not in ok for t in before)
        n_wrong_left += sum(t not in ok for t in entry["tests"])
        for d in entry["dropped"]:
            dropped_rows.append((tid, d["test"], d["test"] not in ok))
    n_drop = len(dropped_rows)
    n_drop_wrong = sum(w for _, _, w in dropped_rows)

    # 2. Correct first attempts that the internal tests call broken
    correct = [t for t in ids if written["base"][t]["passed"]]
    flagged_before = sum(written["base"][t]["internal_ratio"] < 1 for t in correct)
    flagged_after = sum(filtered["base"][t]["internal_ratio"] < 1 for t in correct)

    # 3. Results per method
    table = []
    for m in METHODS:
        if not (written[m] and filtered[m]):
            continue
        w = sum(written[m][t]["passed"] for t in ids)
        f = sum(filtered[m][t]["passed"] for t in ids)
        fixed = [t for t in ids if filtered[m][t]["passed"] and not written[m][t]["passed"]]
        broken = [t for t in ids if written[m][t]["passed"] and not filtered[m][t]["passed"]]
        charge = m != "base"
        tok = lambda run: sum(run[t]["total_tokens"] + (run[t].get("filter_tokens", 0) if charge else 0)
                              for t in ids) / len(ids)
        table.append((m, w, f, fixed, broken, tok(written[m]), tok(filtered[m])))

    n = len(ids)
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "n/a"
    out = [f"# Test filtering: analysis ({n} problems, runs '{args.written}' vs '{args.filtered}')", "",
           "## Results", "",
           "| Method | Tests as written | Filtered tests | Fixed | Broken | Tokens/problem (written → filtered) |",
           "|---|---|---|---|---|---|"]
    for m, w, f, fixed, broken, tw, tf in table:
        out.append(f"| {LABEL[m]} | {w}/{n} ({100*w/n:.1f}%) | {f}/{n} ({100*f/n:.1f}%) | "
                   f"{len(fixed)} | {len(broken)} | {tw:,.0f} → {tf:,.0f} |")
    out += ["", "Fixed / Broken: problems solved only with filtering / only without it.",
            "Filtered token figures include the filter's own cost (not charged to Base LM, "
            "which never uses the internal tests).", ""]
    for m, w, f, fixed, broken, tw, tf in table:
        if fixed or broken:
            out.append(f"- {LABEL[m]}: fixed {', '.join(fixed) or 'none'}; broken {', '.join(broken) or 'none'}")
    out += ["", "## Test quality (checked against the reference solution)", "",
            f"- Internal tests before filtering: {n_tests}, of which {n_wrong} wrong ({pct(n_wrong, n_tests)}).",
            f"- Dropped by the filter: {n_drop}, of which {n_drop_wrong} wrong ({pct(n_drop_wrong, n_drop)}) "
            f"and {n_drop - n_drop_wrong} correct.",
            f"- Wrong tests left after filtering: {n_wrong_left} (was {n_wrong}).",
            f"- Correct first attempts (Base LM) that failed at least one internal test: "
            f"{flagged_before} of {len(correct)} before filtering, {flagged_after} after.",
            "", "## Dropped tests", "", "| Problem | Test | Really wrong? |", "|---|---|---|"]
    for tid, test, wrong in dropped_rows:
        out.append(f"| {tid} | `{test.replace('|', chr(92) + '|')}` | {'yes' if wrong else '**no**'} |")
    md = "\n".join(out) + "\n"
    print(md)
    name = "filter_analysis.md" if args.filtered == "hard_filtered" else f"filter_analysis_{args.filtered}.md"
    with open(os.path.join(ROOT, "results", name), "w", encoding="utf-8") as f:
        f.write(md)


if __name__ == "__main__":
    main()
