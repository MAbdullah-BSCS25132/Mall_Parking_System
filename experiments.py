"""
experiments.py  -  runs the project's comparisons on many seeds (Member 4)
===========================================================================
CHUNK 1 of 3:  the framework + comparisons 2, 3, 4 and 8 + the correctness checks.

    python experiments.py                  run everything in this chunk, 30 seeds
    python experiments.py --seeds 5        a quick test run with 5 seeds
    python experiments.py --only 2 4       only comparisons 2 and 4

Every comparison is run once per seed (seed 1, 2, ... 30). The same seed gives the same routes /
cars to every method, so the methods are compared fairly. We report the average over the seeds
and the standard deviation (std). Results are also saved as CSV files in the folder "results".

Next chunks:  comparisons 1, 5, 6, 7 (full simulation runs) and the Genetic Algorithm comparison,
then the graphs.
"""

import argparse
import csv
import os
import statistics

from search import compare_routers, compare_heuristics, compare_ranking, \
    test_astar_equals_ucs, test_check_reachable
from csp import compare_solvers, test_never_double_booked, test_modes_same_validity

RESULTS_DIR = "results"

# number -> (title, function that takes a seed and returns a nested dictionary of numbers)
COMPARISONS = {
    2: ("BFS vs UCS vs A* for routing", compare_routers),
    3: ("A* heuristics: Manhattan vs Euclidean vs zero", compare_heuristics),
    4: ("CSP solvers: backtracking vs MRV vs MRV + forward checking", compare_solvers),
    8: ("Slot ranking: drive only vs drive + walk", compare_ranking),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def flatten(result, path=()):
    """{"bfs": {"nodes": 5}}  ->  {("bfs", "nodes"): 5}.  Only numbers (and True/False) are kept."""
    flat = {}
    for key, value in result.items():
        if isinstance(value, dict):
            flat.update(flatten(value, path + (key,)))
        elif key == "time":                                  # seconds -> milliseconds
            flat[path + ("time_ms",)] = float(value) * 1000
        elif isinstance(value, (int, float, bool)):
            flat[path + (key,)] = float(value)
    return flat


def run_comparison(function, seeds):
    """Call function(seed) for every seed. Returns a list of rows: (setting, metric, mean, std)."""
    per_seed = [flatten(function(seed)) for seed in seeds]
    rows = []
    for key in per_seed[0]:
        values = [run[key] for run in per_seed]
        std = statistics.stdev(values) if len(values) > 1 else 0.0
        setting = " / ".join(str(part) for part in key[:-1])
        rows.append((setting, key[-1], statistics.mean(values), std))
    return rows


def print_rows(rows):
    last = None
    for setting, metric, mean, std in rows:
        if setting != last:
            print(f"  {setting}")
            last = setting
        print(f"      {metric:10s} {mean:12.4f}  (std {std:.4f})")


def save_csv(number, rows, n_seeds):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    path = os.path.join(RESULTS_DIR, f"comparison_{number}.csv")
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["setting", "metric", "mean", "std", "seeds"])
        for setting, metric, mean, std in rows:
            writer.writerow([setting, metric, f"{mean:.6f}", f"{std:.6f}", n_seeds])
    return path


def run_checks():
    """The correctness checks that the project plan asks us to report as passing tests."""
    print("=== Correctness checks ===")
    test_check_reachable()
    test_astar_equals_ucs()
    test_never_double_booked()
    test_modes_same_validity()
    print()


# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Run the comparisons on many seeds.")
    parser.add_argument("--seeds", type=int, default=30, help="number of seeds (default 30)")
    parser.add_argument("--only", type=int, nargs="*", help="comparison numbers to run, e.g. --only 2 4")
    parser.add_argument("--no-checks", action="store_true", help="skip the correctness checks")
    args = parser.parse_args()

    if not args.no_checks:
        run_checks()
    seeds = list(range(1, args.seeds + 1))
    for number, (title, function) in COMPARISONS.items():
        if args.only and number not in args.only:
            continue
        print(f"=== Comparison {number}: {title}   ({len(seeds)} seeds) ===")
        rows = run_comparison(function, seeds)
        print_rows(rows)
        print(f"  saved: {save_csv(number, rows, len(seeds))}\n")


if __name__ == "__main__":
    main()