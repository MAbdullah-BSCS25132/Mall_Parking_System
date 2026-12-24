"""
graphs.py  -  turns the CSV files of experiments.py into PNG charts (Member 4)
==============================================================================
    python graphs.py            charts for every comparison that has a CSV file in "results"
    python graphs.py 1 5        only comparisons 1 and 5

Run  python experiments.py  first.  The PNG files are saved in  results/graphs/ .
Every chart shows the average over the seeds as a bar and the standard deviation as a thin line.
"""

import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")                       # draw into files, no window needed
import matplotlib.pyplot as plt

from experiments import COMPARISONS, RESULTS_DIR

GRAPH_DIR = os.path.join(RESULTS_DIR, "graphs")
COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600"]        # blue, orange, aqua, yellow (in this order)
TEXT, TEXT_DIM, GRID = "#191919", "#666666", "#e6e6e6"

PRETTY = {
    "conflicts_per_100": "conflicts per 100 cars", "wasted_distance": "wasted distance",
    "avg_time_to_park": "avg time to park (ticks)", "total_drive_distance": "total driving distance",
    "time_ms": "runtime (ms)", "nodes": "nodes expanded / visited", "cost": "route cost",
    "complete": "share of runs fully solved", "turned_away": "cars turned away",
    "max_queue": "longest gate queue", "avg_occupancy": "avg occupancy (%)",
    "reassignments": "reassignments", "alloc_ms_per_window": "allocation time per window (ms)",
    "avg_alloc_nodes": "avg nodes per window", "run_s": "runtime of a full run (s)",
    "avg_drive": "avg driving distance", "avg_walk": "avg walking distance", "parked": "cars parked",
    "clashes": "clashes (slot given twice)",
}


def read_csv(number):
    """Returns (metrics, groups, methods, values, n_seeds); values[(metric, group, method)] = (mean, std)."""
    metrics, groups, methods, values, seeds = [], [], [], {}, 0
    with open(os.path.join(RESULTS_DIR, f"comparison_{number}.csv")) as f:
        for row in csv.DictReader(f):
            group, _, method = row["setting"].rpartition(" / ")
            if not method:                                   # a flat setting such as "bfs"
                group, method = "", row["setting"]
            for item, items in ((row["metric"], metrics), (group, groups), (method, methods)):
                if item not in items:
                    items.append(item)
            values[(row["metric"], group, method)] = (float(row["mean"]), float(row["std"]))
            seeds = row["seeds"]
    return metrics, groups, methods, values, seeds


def label(v):
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:.1f}" if abs(v) >= 10 else f"{v:.2f}" if abs(v) >= 0.1 else f"{v:.3f}"


def draw(number):
    title = COMPARISONS[number][0]
    metrics, groups, methods, values, seeds = read_csv(number)
    n_bars = len(groups) * len(methods)
    panel_w = max(3.4, 0.62 * n_bars)
    fig, axes = plt.subplots(1, len(metrics), figsize=(panel_w * len(metrics) + 0.6, 4.6), squeeze=False)
    width = 0.8 / len(methods)

    for ax, metric in zip(axes[0], metrics):
        means = [values[(metric, g, m)][0] for g in groups for m in methods]
        use_log = min(means) > 0 and max(means) / min(means) > 100
        for mi, method in enumerate(methods):
            xs = [gi + (mi - (len(methods) - 1) / 2) * width for gi in range(len(groups))]
            mean = [values[(metric, g, method)][0] for g in groups]
            std = [values[(metric, g, method)][1] for g in groups]
            ax.bar(xs, mean, width * 0.86, color=COLOURS[mi % 4], label=method, zorder=3)
            lower = [min(s, m * 0.95) if use_log else min(s, m) for s, m in zip(std, mean)]
            ax.errorbar(xs, mean, yerr=[lower, std], fmt="none", ecolor=TEXT_DIM, elinewidth=1, capsize=2, zorder=4)
            for x, m, s in zip(xs, mean, std):                 # label sits above the thin std line
                ax.annotate(label(m), (x, m + s), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=7, color=TEXT)
        if use_log:
            ax.set_yscale("log")
        else:
            ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
        ax.set_title(PRETTY.get(metric, metric.replace("_", " ")) + (" (log scale)" if use_log else ""),
                     fontsize=10, color=TEXT, pad=8)
        ax.set_xticks(range(len(groups)))
        ax.set_xticklabels([f"{g} cars" if g.isdigit() else g for g in groups], fontsize=9, color=TEXT)
        if groups == [""]:
            ax.set_xticks([])
        ax.tick_params(axis="y", labelsize=8, colors=TEXT_DIM, length=0)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID)

    handles, names = axes[0][0].get_legend_handles_labels()
    if len(methods) > 1:
        fig.legend(handles, names, loc="lower center", ncol=len(methods), frameon=False, fontsize=9)
    fig.suptitle(f"Comparison {number}: {title}", fontsize=12, color=TEXT, x=0.01, ha="left")
    fig.text(0.01, 0.905, f"average over {seeds} seeds, thin line = standard deviation",
             fontsize=8.5, color=TEXT_DIM, ha="left")
    fig.tight_layout(rect=(0, 0.07, 1, 0.9))
    os.makedirs(GRAPH_DIR, exist_ok=True)
    path = os.path.join(GRAPH_DIR, f"comparison_{number}.png")
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)
    return path


def main():
    wanted = [int(a) for a in sys.argv[1:]]
    for number in sorted(COMPARISONS):
        if wanted and number not in wanted:
            continue
        if not os.path.exists(os.path.join(RESULTS_DIR, f"comparison_{number}.csv")):
            print(f"comparison {number}: no CSV yet (run experiments.py first)")
            continue
        print("saved", draw(number))


if __name__ == "__main__":
    main()