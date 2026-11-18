"""pass@1 after each iteration for Reflexion and LATS (our version of the paper's Fig. 3).

  python plot_iterations.py --tag iters

Needs a run made with this version of run.py (rows carry "passed_by_iter").
Writes results/iterations_<tag>.md and .png.
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
SERIES = {"reflexion": ("Reflexion", "#eb6834"), "lats": ("LATS", "#2a78d6")}
INK, INK_2, GRID, SURFACE = "#1f1f1e", "#5f5e58", "#e4e3dd", "#fcfcfb"


def load(tag, method):
    path = os.path.join(ROOT, "results", f"{tag}_{method}.jsonl")
    if not os.path.exists(path):
        return {}
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return {r["task_id"]: r for r in rows if "passed_by_iter" in r}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="iters")
    a = ap.parse_args()
    runs = {m: load(a.tag, m) for m in SERIES}
    runs = {m: r for m, r in runs.items() if r}
    if not runs:
        raise SystemExit(f"No per-iteration results for tag '{a.tag}'. Run run.py with this version first.")
    common = sorted(set.intersection(*(set(r) for r in runs.values())))
    k = min(len(runs[m][t]["passed_by_iter"]) for m in runs for t in common) - 1
    n = len(common)

    curves = {m: [100 * sum(runs[m][t]["passed_by_iter"][i] for t in common) / n for i in range(k + 1)]
              for m in runs}
    lines = [f"pass@1 (%) after each iteration, {n} problems, run tag '{a.tag}'", "",
             "| Iteration | " + " | ".join(SERIES[m][0] for m in curves) + " |",
             "|---|" + "---|" * len(curves)]
    for i in range(k + 1):
        lines.append(f"| {i} | " + " | ".join(f"{curves[m][i]:.1f}" for m in curves) + " |")
    md = "\n".join(lines)
    print(md)
    out = os.path.join(ROOT, "results", f"iterations_{a.tag}")
    with open(out + ".md", "w", encoding="utf-8") as f:
        f.write(md + "\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(pip install matplotlib for the chart)")
        return
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2})
    fig, ax = plt.subplots(figsize=(7.5, 4.4), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    xs = list(range(k + 1))
    for m, ys in curves.items():
        label, color = SERIES[m]
        ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=7,
                markeredgecolor=SURFACE, markeredgewidth=2, label=label, zorder=3)
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:.0f}", (x, y), xytext=(0, 9 if m == "lats" else -15),
                        textcoords="offset points", ha="center", fontsize=8.5, color=INK)
    ax.set_xticks(xs)
    ax.set_xlabel("Iterations (k)")
    ax.set_ylabel("pass@1 on hidden tests (%)")
    lo = min(min(v) for v in curves.values())
    hi = max(max(v) for v in curves.values())
    ax.set_ylim(max(0, lo - 10), min(100, hi + 10))
    ax.set_xlim(-0.3, k + 0.3)
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    ax.set_title("Performance over successive iterations (ours)", loc="left", fontsize=11, color=INK)
    model = next(iter(runs.values()))[common[0]].get("model", "")
    fig.text(0.01, 0.01, f"HumanEval, {n} problems, {model}. Iteration 0 = first attempt (Base LM).\n"
             "Paper, Fig. 3 (GPT-3.5): LATS scales better with more iterations than Reflexion.",
             fontsize=8, color=INK_2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(out + ".png", dpi=200, facecolor=SURFACE)
    print(f"chart -> {out}.png")


if __name__ == "__main__":
    main()
