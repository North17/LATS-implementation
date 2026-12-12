"""How good are the HotPotQA answer checks, and did filtering drop the right ones?

A check is "wrong" if the gold answer (never seen by the agent) fails it.
  python analyse_checks.py [--n-problems 30 --model qwen2.5:3b]
Writes results/check_analysis.md.
"""
import argparse
import json
import os
import re

from lats import hotpotqa
from lats.answer_checks import passes, trusted_checks

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--n-problems", type=int, default=30)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--n-tests", type=int, default=4, help="--n-tests used in the runs")
    ap.add_argument("--samples", type=int, default=3, help="--filter-samples used in the runs")
    a = ap.parse_args()

    safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", a.model)
    cache = json.load(open(os.path.join(ROOT, "cache", f"tests_{safe_model}.json"), encoding="utf-8"))
    probs = hotpotqa.load_problems(a.n_problems, a.start)

    n_q = n_trusted_q = 0
    trusted_all, trusted_wrong = 0, []
    written_all, written_wrong = 0, 0
    dropped, have_filter = [], False
    for p in probs:
        checks = cache.get(f"{p['task_id']}|checks|{a.n_tests}")
        if checks is None:
            continue
        n_q += 1
        gold = p["answer"]
        trusted = trusted_checks(p["question"])
        n_trusted_q += bool(trusted)
        for c in checks:
            wrong = not passes(c, gold)
            if c in trusted:
                trusted_all += 1
                if wrong:
                    trusted_wrong.append((p, c))
            else:
                written_all += 1
                written_wrong += wrong
        entry = cache.get(f"{p['task_id']}|both|{a.n_tests}|filtered{a.samples}")
        if entry is not None:
            have_filter = True
            for d in entry["dropped"]:
                dropped.append((p, d["test"], d["reason"], not passes(d["test"], gold)))
    if not n_q:
        raise SystemExit("No cached checks for these questions. Run run.py --dataset hotpotqa first.")

    pct = lambda k, n: f"{100 * k / n:.0f}%" if n else "-"
    out = [f"# HotPotQA answer checks: {n_q} questions, {a.model}", "",
           "A check is wrong if the gold answer fails it (the agent never sees the gold answer).", "",
           "| | Checks | Wrong |", "|---|---|---|",
           f"| Trusted (from the question) | {trusted_all} | {len(trusted_wrong)} ({pct(len(trusted_wrong), trusted_all)}) |",
           f"| Model-written | {written_all} | {written_wrong} ({pct(written_wrong, written_all)}) |", "",
           f"Questions with at least one trusted check: {n_trusted_q}/{n_q}.", ""]
    for p, c in trusted_wrong:
        out.append(f"- Trusted check failed by the gold answer: {p['task_id']} `{c}` (gold: {p['answer']!r})")
    if have_filter:
        truly = sum(w for *_, w in dropped)
        out += ["", "## Improvement 2: check filtering", "",
                f"Dropped {len(dropped)} checks, {truly} truly wrong ({pct(truly, len(dropped))}). "
                f"Wrong model-written checks left: {written_wrong - truly} of {written_wrong}.", "",
                "| Reason | Dropped | Truly wrong |", "|---|---|---|"]
        for reason in sorted({r for _, _, r, _ in dropped}):
            ds = [w for _, _, r, w in dropped if r == reason]
            out.append(f"| {reason} | {len(ds)} | {sum(ds)} |")
        out += ["", "| Question | Check | Reason | Truly wrong | Gold |", "|---|---|---|---|---|"]
        for p, c, r, w in dropped:
            out.append(f"| {p['task_id']} | `{c}` | {r} | {'yes' if w else 'no'} | {p['answer']} |")
    else:
        out += ["", "(No filtered checks cached yet: run with --filter-tests to analyse improvement 2.)"]

    md = "\n".join(out) + "\n"
    print(md)
    with open(os.path.join(ROOT, "results", "check_analysis.md"), "w", encoding="utf-8") as f:
        f.write(md)


if __name__ == "__main__":
    main()
