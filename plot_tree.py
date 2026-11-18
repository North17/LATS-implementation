"""Draw a saved LATS search tree.

  python plot_tree.py results/trees/<tag>/HumanEval_106.json [--out tree.png]

Circle = a program, coloured and labelled by its internal pass rate; N = visits.
The orange ring marks the program LATS returned.
"""
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

INK, INK_2, EDGE, SURFACE, PICK = "#1f1f1e", "#5f5e58", "#c3c2b7", "#fcfcfb", "#eb6834"
BLUES = LinearSegmentedColormap.from_list(
    "blue_seq", ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"])


def layout(node, depth=0, nxt=[0], pos=None):
    """Tidy layout: leaves get consecutive x; parents sit over their children."""
    pos = {} if pos is None else pos
    if not node["children"]:
        pos[node["id"]] = (nxt[0], -depth)
        nxt[0] += 1
    else:
        for c in node["children"]:
            layout(c, depth + 1, nxt, pos)
        xs = [pos[c["id"]][0] for c in node["children"]]
        pos[node["id"]] = ((min(xs) + max(xs)) / 2, -depth)
    return pos


def walk(node):
    yield node
    for c in node["children"]:
        yield from walk(c)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tree")
    ap.add_argument("--out")
    ap.add_argument("--title")
    a = ap.parse_args()
    root = json.load(open(a.tree, encoding="utf-8"))
    pos = layout(root, nxt=[0])
    nodes = list(walk(root))
    best = max(nodes, key=lambda n: (n["reward"], -n["depth"], n["value"]))
    width = max(p[0] for p in pos.values()) + 1
    depth = -min(p[1] for p in pos.values()) + 1

    fig, ax = plt.subplots(figsize=(max(6, 0.9 * width + 2), 1.5 * depth + 1.4), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for n in nodes:
        for c in n["children"]:
            (x0, y0), (x1, y1) = pos[n["id"]], pos[c["id"]]
            ax.plot([x0, x1], [y0, y1], color=EDGE, linewidth=1.5, zorder=1)
    for n in nodes:
        x, y = pos[n["id"]]
        r = n["reward"]
        ax.scatter([x], [y], s=900, color=BLUES(r), edgecolor=SURFACE, linewidth=2, zorder=3)
        if n is best:
            ax.scatter([x], [y], s=1350, facecolor="none", edgecolor=PICK, linewidth=3, zorder=4)
            ax.annotate("returned", (x, y), xytext=(0, 24), textcoords="offset points",
                        ha="center", fontsize=9, color=INK)
        ax.text(x, y, f"{r:.2f}", ha="center", va="center", fontsize=8.5,
                color="white" if r > 0.55 else INK, zorder=5)
        ax.text(x + 0.24, y - 0.16, f"N={n['visits']}", ha="left", va="center", fontsize=7, color=INK_2, zorder=5)
    ax.text(-0.6, 0, "root = first attempt", ha="right", va="center", fontsize=8.5, color=INK_2)
    for d in range(depth):
        ax.text(width - 0.2, -d, f"depth {d}", ha="left", va="center", fontsize=8, color=INK_2)

    sm = plt.cm.ScalarMappable(cmap=BLUES, norm=plt.Normalize(0, 1))
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label("fraction of internal tests passed", color=INK_2, fontsize=9)
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=INK_2, labelsize=8, length=0)

    name = os.path.basename(a.tree)[:-5].replace("_", "/")
    ax.set_title(a.title or f"LATS search tree: {name} ({len(nodes)} programs)",
                 loc="left", fontsize=11, color=INK)
    ax.set_xlim(-2.6, width + 0.8)
    ax.set_ylim(-depth + 0.4, 0.8)
    ax.axis("off")
    fig.tight_layout()
    out = a.out or a.tree[:-5] + ".png"
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    print(f"tree -> {out}")


if __name__ == "__main__":
    main()
