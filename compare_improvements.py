"""Compare each improvement, alone and combined, with the baseline runs.

  python compare_improvements.py [--base hard | mbpp | hotpot]

Tags: <base> (paper), <base>_errref (1), <base>_filtered (2), <base>_weighted (3), <base>_all
(all three), <base>_paper (HotPotQA: LATS without answer checks). Missing runs are skipped and
only problems every run finished are compared. Tokens include the filter's cost.
Writes results/improvements_<base>.md and .png.
"""
import argparse
import json
import os
from collections import Counter

from lats.diagnose import QA_CATEGORIES

ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIGS = [("", "Baseline (paper)"), ("_errref", "1. Error-specific reflection"),
           ("_filtered", "2. Test filtering"), ("_weighted", "3. Weighted tests"),
           ("_all", "All three"), ("_paper", "Paper, no answer checks")]
QA_LABELS = {"": "Baseline (paper + answer checks)", "_filtered": "2. Check filtering",
             "_weighted": "3. Weighted checks"}
METHODS = [("reflexion", "Reflexion"), ("lats", "LATS")]
COLORS = {"reflexion": "#eb6834", "lats": "#2a78d6"}
TICK = {"": "Baseline\n(paper)", "_errref": "1. Error\nreflection", "_filtered": "2. Test\nfiltering",
        "_weighted": "3. Weighted\ntests", "_all": "All\nthree", "_paper": "Paper,\nno checks"}
QA_TICK = {"": "Baseline\n(+ checks)", "_filtered": "2. Check\nfiltering", "_weighted": "3. Weighted\nchecks"}
INK, INK_2, GRID, SURFACE = "#1f1f1e", "#5f5e58", "#e4e3dd", "#fcfcfb"


def load(tag, method):
    path = os.path.join(ROOT, "results", "runs", f"{tag}_{method}.jsonl")
    if not os.path.exists(path):
        return None
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return {r["task_id"]: r for r in rows} or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="hard", help="tag of the baseline run")
    a = ap.parse_args()

    runs = {}                          # (suffix, method) -> rows
    for suffix, _ in CONFIGS:
        for m, _ in METHODS:
            rows = load(a.base + suffix, m)
            if rows:
                runs[(suffix, m)] = rows
    if not any(s == "" for s, _ in runs):
        raise SystemExit(f"No baseline runs '{a.base}_reflexion/lats' in results/.")
    ids = sorted(set.intersection(*(set(r) for r in runs.values())))
    if not ids:
        raise SystemExit("These runs share no finished problems yet.")
    n = len(ids)
    dataset = ids[0].split("/")[0]
    qa = dataset == "HotPotQA"
    configs = [(s, QA_LABELS.get(s, label) if qa else label) for s, label in CONFIGS
               if any((s, m) in runs for m, _ in METHODS)]
    score = "EM" if qa else "pass@1"
    base_lm = load(a.base, "base")
    base_lm_score = (100 * sum(base_lm[t]["passed"] for t in ids) / n
                     if base_lm and all(t in base_lm for t in ids) else None)

    stats = {}
    for (s, m), rows in runs.items():
        solved = {t for t in ids if rows[t]["passed"]}
        tokens = sum(rows[t]["total_tokens"] + rows[t].get("filter_tokens", 0) for t in ids) / n
        stats[(s, m)] = {"solved": solved, "pass": 100 * len(solved) / n, "tokens": tokens}

    out = [f"# Improvements vs baseline: {dataset}, {n} problems (baseline tag '{a.base}')", ""]
    if base_lm_score is not None:
        out += [f"{'ReAct (one trajectory)' if qa else 'Base LM (single attempt, no tests)'}: "
                f"{base_lm_score:.1f}%", ""]
    for m, mlabel in METHODS:
        if ("", m) not in stats:
            continue
        b = stats[("", m)]
        out += [f"## {mlabel}", "",
                f"| Configuration | {score} | Change | Fixed | Broken | Tokens / problem | Token change |",
                "|---|---|---|---|---|---|---|"]
        for s, label in configs:
            if (s, m) not in stats:
                continue
            st = stats[(s, m)]
            if s == "":
                out.append(f"| {label} | {len(st['solved'])}/{n} ({st['pass']:.1f}%) | | | | "
                           f"{st['tokens']:,.0f} | |")
                continue
            fixed = sorted(st["solved"] - b["solved"])
            broken = sorted(b["solved"] - st["solved"])
            out.append(f"| {label} | {len(st['solved'])}/{n} ({st['pass']:.1f}%) | "
                       f"{st['pass'] - b['pass']:+.1f} | {len(fixed)} | {len(broken)} | "
                       f"{st['tokens']:,.0f} | {100 * (st['tokens'] / b['tokens'] - 1):+.0f}% |")
        out.append("")
        for s, label in configs:
            if s and (s, m) in stats:
                fixed = sorted(stats[(s, m)]["solved"] - b["solved"])
                broken = sorted(b["solved"] - stats[(s, m)]["solved"])
                if fixed or broken:
                    out.append(f"- {label}: fixed {', '.join(fixed) or 'none'}; "
                               f"broken {', '.join(broken) or 'none'}")
        out.append("")

    # Failure categories seen when reflecting
    cat_rows = []
    for (s, m), rows in runs.items():
        c = Counter()
        have = False
        for t in ids:
            if "error_categories" in rows[t]:
                have = True
                c.update(rows[t]["error_categories"])
        if have:
            label = dict(configs)[s]
            cat_rows.append((f"{label}, {dict(METHODS)[m]}", c))
    if cat_rows and qa:
        cats = [k for k in QA_CATEGORIES if any(c[k] for _, c in cat_rows)]
        out += ["## Why trajectories failed (failures seen at reflection time)", "",
                "| Run | " + " | ".join(cats) + " |", "|---|" + "---|" * len(cats)]
        for name, c in cat_rows:
            total = sum(c.values()) or 1
            out.append(f"| {name} | " + " | ".join(
                f"{c[k]} ({100 * c[k] / total:.0f}%)" for k in cats) + " |")
    elif cat_rows:
        cats = ["logical", "runtime", "syntax", "timeout", "edge case"]
        out += ["## Why programs failed (failures seen at reflection time)", "",
                "| Run | " + " | ".join(cats) + " |", "|---|" + "---|" * len(cats)]
        for name, c in cat_rows:
            total = sum(c[k] for k in cats[:4]) or 1
            out.append(f"| {name} | " + " | ".join(
                f"{c[k]} ({100 * c[k] / total:.0f}%)" for k in cats) + " |")
        out += ["", "Edge case is a tag on top of the other categories (its % is of all failures)."]
    out += ["", f"Fixed / Broken: problems solved only with / only without the change. "
            f"With {n} problems, one problem = {100 / n:.1f} points: treat small differences as noise."]

    md = "\n".join(out) + "\n"
    print(md)
    path = os.path.join(ROOT, "results", f"improvements_{a.base}")
    with open(path + ".md", "w", encoding="utf-8") as f:
        f.write(md)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(pip install matplotlib for the chart)")
        return
    chart(stats, configs, n, dataset, base_lm_score, path + ".png", plt, qa)


def chart(stats, configs, n, dataset, base_lm_score, out, plt, qa=False):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2})
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), facecolor=SURFACE)
    methods = [(m, lab) for m, lab in METHODS if any((s, m) in stats for s, _ in configs)]
    width = 0.8 / len(methods)
    panels = [("pass", "Accuracy: exact match (%)" if qa else "Accuracy: pass@1 on hidden tests (%)",
               lambda v: f"{v:.0f}%"),
              ("tokens", "Cost: tokens per problem", lambda v: f"{v / 1000:.1f}k")]
    for ax, (key, title, fmt) in zip(axes, panels):
        ax.set_facecolor(SURFACE)
        for j, (m, lab) in enumerate(methods):
            xs, vals = [], []
            for i, (s, _) in enumerate(configs):
                if (s, m) in stats:
                    xs.append(i - 0.4 + width * (j + 0.5))
                    vals.append(stats[(s, m)][key])
            bars = ax.bar(xs, vals, width=width, color=COLORS[m], edgecolor=SURFACE,
                          linewidth=2, label=lab, zorder=3)
            for b, v in zip(bars, vals):
                ax.annotate(fmt(v), (b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 3),
                            textcoords="offset points", ha="center", fontsize=8.5, color=INK, zorder=6,
                            bbox=dict(boxstyle="square,pad=0.1", fc=SURFACE, ec="none"))
        if key == "pass" and base_lm_score is not None:
            ax.axhline(base_lm_score, color=INK_2, linewidth=1, linestyle=(0, (4, 3)), zorder=4)
            ax.annotate(f"{'ReAct' if qa else 'Base LM'} {base_lm_score:.0f}%", (len(configs) - 0.5, base_lm_score),
                        xytext=(2, 0), textcoords="offset points", ha="left", va="center",
                        fontsize=8.5, color=INK_2, annotation_clip=False)
        ax.axvspan(-0.5, 0.5, color=GRID, alpha=0.45, zorder=0)       # baseline group
        ax.set_xticks(range(len(configs)))
        ax.set_xticklabels([(QA_TICK.get(s) if qa else None) or TICK[s] for s, _ in configs], color=INK, fontsize=9.5)
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
        ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(axis="y", length=0)
        hi = max(st[key] for st in stats.values())
        if key == "pass":
            ax.set_ylim(0, 112)
            ax.set_yticks(range(0, 101, 20))
        else:
            ax.set_ylim(0, hi * 1.18)
        ax.set_xlim(-0.5, len(configs) - 0.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="upper right", fontsize=9.5, ncol=2,
               bbox_to_anchor=(0.995, 0.995))
    shaded = "baseline (paper + answer checks)" if qa else "baseline (paper)"
    fig.text(0.01, 0.01, f"{dataset}, {n} problems. Shaded: {shaded}. Tokens include the "
             "filter's cost.", fontsize=8.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.04, 0.97, 0.93))
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    print(f"chart -> {out}")


if __name__ == "__main__":
    main()
