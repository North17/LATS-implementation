"""Results table and chart from results/runs/*.jsonl.

  python summarize.py --prefix hard [--labels "hard=As written,hard_filtered=Filtered"] [--all-rows]
Writes results/summary[_<prefix>].md and .png. Tokens include the filter's cost (not Base LM's).
"""
import argparse
import glob
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
METHOD_ORDER = ["base", "reflexion", "lats"]
METHOD_LABEL = {"base": "Base LM", "reflexion": "Reflexion", "lats": "LATS"}

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#8a5cd1"]
INK, INK_2, GRID, SURFACE = "#1f1f1e", "#5f5e58", "#e4e3dd", "#fcfcfb"


def split_name(name):
    for m in METHOD_ORDER:
        if name.endswith("_" + m):
            return name[: -len(m) - 1], m
    return name, "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="", help="only runs whose tag starts with this")
    ap.add_argument("--labels", default="",
                    help='display names, e.g. "hard=1.5B,hard7b=7B"')
    ap.add_argument("--all-rows", action="store_true")
    args = ap.parse_args()
    labels = dict(kv.split("=", 1) for kv in args.labels.split(",") if "=" in kv)

    runs = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "results", "runs", "*.jsonl"))):
        name = os.path.basename(path)[:-6]
        if args.prefix and not name.startswith(args.prefix):
            continue
        rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        if rows:
            runs[name] = {r["task_id"]: r for r in rows}
    if not runs:
        print("No matching results. Run run.py first (or check --prefix).")
        return

    common = set.intersection(*(set(r) for r in runs.values()))
    table = []
    for name, rows in runs.items():
        tag, method = split_name(name)
        ids = sorted(rows) if args.all_rows else sorted(common)
        rs = [rows[i] for i in ids]
        if not rs:
            continue
        m = lambda key: sum(r.get(key, 0) for r in rs) / len(rs)
        filter_cost = m("filter_tokens") if method != "base" else 0.0
        table.append({
            "run": name, "tag": tag, "method": method, "model": rs[0].get("model", ""),
            "dataset": rs[0]["task_id"].split("/")[0],
            "problems": len(rs), "solved": sum(r["passed"] for r in rs),
            "pass@1": 100 * sum(r["passed"] for r in rs) / len(rs),
            "internal_all_pass": 100 * sum(r["internal_ratio"] == 1.0 for r in rs) / len(rs),
            "avg_tokens": m("total_tokens") + filter_cost,
            "avg_llm_calls": m("calls"), "avg_nodes": m("nodes"), "avg_seconds": m("seconds"),
        })
    order = lambda t: (t["tag"], METHOD_ORDER.index(t["method"]) if t["method"] in METHOD_ORDER else 9)
    table.sort(key=order)

    hdr = ["run", "problems", "solved", "pass@1", "internal_all_pass", "avg_tokens",
           "avg_llm_calls", "avg_nodes", "avg_seconds"]
    lines = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for t in table:
        lines.append("| " + " | ".join(
            f"{t[h]:.1f}" if isinstance(t[h], float) else str(t[h]) for h in hdr) + " |")
    md = "\n".join(lines)
    print(md)
    if not args.all_rows:
        print(f"\n(compared on the {len(common)} problems finished by every run)")
        if not common:
            print("Tip: these runs cover different problems; use --prefix to pick comparable runs.")
    suffix = f"_{args.prefix}" if args.prefix else ""
    with open(os.path.join(ROOT, "results", f"summary{suffix}.md"), "w", encoding="utf-8") as f:
        f.write(md + "\n")

    if not table:
        return
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(pip install matplotlib for charts)")
        return
    chart(table, labels, os.path.join(ROOT, "results", f"summary{suffix}.png"), plt)


def chart(table, labels, out, plt):
    tags = list(dict.fromkeys(t["tag"] for t in table))[: len(SERIES)]
    methods = [m for m in METHOD_ORDER if any(t["method"] == m for t in table)]
    lookup = {(t["tag"], t["method"]): t for t in table}

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2})
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), facecolor=SURFACE)
    width = 0.8 / len(tags)
    panels = [("pass@1", "Accuracy: pass@1 on hidden tests (%)", lambda v: f"{v:.0f}%"),
              ("avg_tokens", "Cost: tokens per problem",
               lambda v: f"{v / 1000:.1f}k" if v >= 1000 else f"{v:.0f}")]
    for ax, (key, title, fmt) in zip(axes, panels):
        ax.set_facecolor(SURFACE)
        for j, tag in enumerate(tags):
            xs, vals = [], []
            for i, m in enumerate(methods):
                if (tag, m) in lookup:
                    xs.append(i - 0.4 + width * (j + 0.5))
                    vals.append(lookup[(tag, m)][key])
            bars = ax.bar(xs, vals, width=width, color=SERIES[j], edgecolor=SURFACE,
                          linewidth=2, label=labels.get(tag, tag), zorder=3)
            for b, v in zip(bars, vals):
                ax.annotate(fmt(v), (b.get_x() + b.get_width() / 2, b.get_height()),
                            xytext=(0, 3), textcoords="offset points", ha="center",
                            fontsize=9, color=INK)
        ax.set_xticks(range(len(methods)))
        qa = table[0]["dataset"] == "HotPotQA"
        names = {**METHOD_LABEL, "base": "ReAct"} if qa else METHOD_LABEL
        ax.set_xticklabels([names.get(m, m) for m in methods], color=INK, fontsize=10)
        if qa and key == "pass@1":
            title = "Accuracy: exact match (%)"
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
        ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(0, 100 if key == "pass@1" else max(t[key] for t in table) * 1.15)
    if len(tags) > 1:
        axes[0].legend(frameon=False, loc="upper left", fontsize=9)
    model = table[0]["model"]
    fig.text(0.01, 0.01, f"{table[0]['dataset']}, {table[0]['problems']} problems" + (f", {model}" if model else ""),
             fontsize=8.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    print(f"chart -> {out}")


if __name__ == "__main__":
    main()
