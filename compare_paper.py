"""Compare our scores with the LATS paper: HumanEval (Table 4) or MBPP (Table 5).

  python compare_paper.py --tag hard
  python compare_paper.py --tag mbpp --n-problems 30
Writes results/paper_comparison_<tag>.md and .png.
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
METHODS = ["base", "reflexion", "lats"]
LABEL = {"base": "Base LM", "reflexion": "Reflexion", "lats": "LATS"}

# Paper pass@1. GPT-3.5 has no Base LM row; its CoT score is used and marked *.
PAPER = {
    "HumanEval": {
        "Paper: GPT-3.5": {"base": 46.9, "reflexion": 68.1, "lats": 83.8},
        "Paper: GPT-4": {"base": 80.1, "reflexion": 91.0, "lats": 92.7},
    },
    "MBPP": {
        "Paper: GPT-3.5": {"base": 54.9, "reflexion": 70.0, "lats": 81.1},
    },
}
SOURCE = {"HumanEval": "Table 4, 164 problems, k = 8, n = 5", "MBPP": "Table 5"}

SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]
INK, INK_2, GRID, SURFACE = "#1f1f1e", "#5f5e58", "#e4e3dd", "#fcfcfb"


def load_ours(tag, n_problems=None):
    runs = {}
    for m in METHODS:
        path = os.path.join(ROOT, "results", "runs", f"{tag}_{m}.jsonl")
        if not os.path.exists(path):
            raise SystemExit(f"Missing {path}. Run:  python run.py --method all ... --tag {tag}")
        runs[m] = {r["task_id"]: r for r in map(json.loads, open(path, encoding="utf-8")) if r}
    common = sorted(set.intersection(*(set(r) for r in runs.values())))
    if n_problems:                     # the first N problems in run order (= dataset order)
        common = [t for t in runs["base"] if t in set(common)][:n_problems]
    if not common:
        raise SystemExit("The three runs share no finished problems yet.")
    scores = {m: 100 * sum(runs[m][t]["passed"] for t in common) / len(common) for m in METHODS}
    solved = {m: sum(runs[m][t]["passed"] for t in common) for m in METHODS}
    tokens = {m: sum(runs[m][t].get("total_tokens", 0) for t in common) / len(common) for m in METHODS}
    cfg = runs["lats"][common[0]].get("config", {})
    budget = f"k = {cfg.get('k', '?')}, n = {cfg.get('n', '?')}"
    dataset = common[0].split("/")[0]
    return scores, solved, tokens, len(common), runs["base"][common[0]].get("model", ""), budget, dataset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="paper")
    ap.add_argument("--n-problems", type=int, default=None,
                    help="only the first N problems of the run (e.g. 30, to match other runs)")
    a = ap.parse_args()
    ours, solved, tokens, n, model, budget, dataset = load_ours(a.tag, a.n_problems)
    ours_name = f"Ours: {model or 'local model'}"
    paper = PAPER[dataset]
    table = {ours_name: ours, **paper}
    cot = paper["Paper: GPT-3.5"]["base"]

    lines = [f"{dataset} pass@1 (%). Ours: {n} problems, run tag '{a.tag}'.", "",
             "| | " + " | ".join(LABEL[m] for m in METHODS) + " | Reflexion gain | LATS gain |",
             "|---|" + "---|" * (len(METHODS) + 2)]
    for name, s in table.items():
        cells = [f"{s[m]:.1f}" + ("*" if name == "Paper: GPT-3.5" and m == "base" else "") for m in METHODS]
        lines.append(f"| {name} | " + " | ".join(cells) +
                     f" | {s['reflexion'] - s['base']:+.1f} | {s['lats'] - s['base']:+.1f} |")
    lines += ["", f"Ours solved: " + ", ".join(f"{LABEL[m]} {solved[m]}/{n}" for m in METHODS),
              "Ours tokens/problem: " + ", ".join(f"{LABEL[m]} {tokens[m]:,.0f}" for m in METHODS),
              f"* GPT-3.5 has no Base LM row in the paper; CoT ({cot}) is its simplest baseline."]
    md = "\n".join(lines)
    print(md)
    out = os.path.join(ROOT, "results", f"paper_comparison_{a.tag}")
    with open(out + ".md", "w", encoding="utf-8") as f:
        f.write(md + "\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(pip install matplotlib for the chart)")
        return
    chart(table, n, budget, dataset, out + ".png", plt)


def chart(table, n, budget, dataset, out, plt):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), facecolor=SURFACE,
                             gridspec_kw={"width_ratios": [3, 2]})
    names = list(table)
    width = 0.8 / len(names)

    panels = [
        (axes[0], METHODS, lambda s, m: s[m], f"Accuracy: pass@1 on {dataset} (%)", (0, 100)),
        (axes[1], ["reflexion", "lats"], lambda s, m: s[m] - s["base"],
         "Gain over the base method (percentage points)", None),
    ]
    for ax, methods, value, title, ylim in panels:
        ax.set_facecolor(SURFACE)
        for j, name in enumerate(names):
            xs = [i - 0.4 + width * (j + 0.5) for i in range(len(methods))]
            vals = [value(table[name], m) for m in methods]
            bars = ax.bar(xs, vals, width=width, color=SERIES[j], edgecolor=SURFACE,
                          linewidth=2, label=name, zorder=3)
            for b, v, m in zip(bars, vals, methods):
                star = "*" if (name == "Paper: GPT-3.5" and m == "base" and ylim) else ""
                txt = f"{v:.0f}{star}" if ylim else f"{v:+.0f}"
                ax.annotate(txt, (b.get_x() + b.get_width() / 2, max(v, 0)), xytext=(0, 3),
                            textcoords="offset points", ha="center", fontsize=9, color=INK)
        ax.set_xticks(range(len(methods)))
        ax.set_xticklabels([LABEL[m] for m in methods], color=INK, fontsize=10)
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
        ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
        ax.axhline(0, color=GRID, linewidth=1, zorder=2)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        if ylim:
            ax.set_ylim(*ylim)
        else:
            hi = max(value(table[nm], m) for nm in names for m in methods)
            lo = min(0, min(value(table[nm], m) for nm in names for m in methods))
            ax.set_ylim(lo - 2, hi * 1.15 + 1)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="upper left", fontsize=9.5, ncol=3,
               bbox_to_anchor=(0.01, 0.995))
    fig.text(0.01, 0.01, f"Ours: {n} {dataset} problems, {budget}.  "
             f"Paper: Zhou et al. 2024, {SOURCE[dataset]}.  "
             "* GPT-3.5 base = CoT (paper reports no plain base row).",
             fontsize=8, color=INK_2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.93))
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    print(f"chart -> {out}")


if __name__ == "__main__":
    main()
