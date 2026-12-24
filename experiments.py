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
import sys
import time

from search import compare_routers, compare_heuristics, compare_ranking, \
    test_astar_equals_ucs, test_check_reachable
from csp import compare_solvers, test_never_double_booked, test_modes_same_validity
from simulation import Simulation
from ga import compare_ga

RESULTS_DIR = "results"

# number -> (title, function that takes a seed and returns a nested dictionary of numbers)
COMPARISONS = {
    2: ("BFS vs UCS vs A* for routing", compare_routers),
    3: ("A* heuristics: Manhattan vs Euclidean vs zero", compare_heuristics),
    4: ("CSP solvers: backtracking vs MRV vs MRV + forward checking", compare_solvers),
    8: ("Slot ranking: drive only vs drive + walk", compare_ranking),
}

# ---------------------------------------------------------------------------
# Comparisons that run the whole simulation
# ---------------------------------------------------------------------------
def simulate(seed, ticks, **config):
    """Run one full simulation. Returns Metrics.summary() plus the runtime of the run."""
    start = time.perf_counter()
    sim = Simulation(dict(config, seed=seed))
    sim.run(ticks)
    summary = sim.metrics.summary()
    summary["run_s"] = time.perf_counter() - start
    summary["alloc_ms_per_window"] = 1000 * summary["alloc_time"] / max(1, summary["alloc_windows"])
    return summary


def pick(summary, names):
    return {name: summary[name] for name in names}


def comparison_1(seed):
    """No system vs greedy vs CSP: same traffic (rate 0.22, 3000 ticks)."""
    names = ["conflicts_per_100", "wasted_distance", "avg_time_to_park", "total_drive_distance"]
    return {allocator: pick(simulate(seed, 3000, allocator=allocator, rate=0.22), names)
            for allocator in ("none", "greedy", "csp")}


def comparison_5(seed):
    """Arrival rates 0.07, 0.16, 0.22 and a 0.35 rush hour, 5000 ticks each, CSP."""
    names = ["avg_time_to_park", "conflicts_per_100", "turned_away", "max_queue", "avg_occupancy"]
    settings = [("rate 0.07 (quiet)", 0.07), ("rate 0.16 (normal)", 0.16),
                ("rate 0.22 (busy)", 0.22), ("rate 0.35 (rush hour)", 0.35)]
    return {label: pick(simulate(seed, 5000, allocator="csp", rate=rate), names)
            for label, rate in settings}


def comparison_6(seed):
    """Rogue drivers at 0 %, 5 % and 15 % (CSP, rate 0.22, 3000 ticks)."""
    names = ["reassignments", "wasted_distance", "conflicts_per_100"]
    return {f"rogue {int(p * 100)} %": pick(simulate(seed, 3000, allocator="csp", rate=0.22, rogue_prob=p), names)
            for p in (0.0, 0.05, 0.15)}


def comparison_7(seed):
    """Lots of 80, 160 and 320 slots (CSP, 5000 ticks). The arrival rate grows with the lot,
    so every lot gets the same traffic per slot (0.08, 0.16 and 0.32 cars per tick)."""
    names = ["alloc_ms_per_window", "avg_alloc_nodes", "run_s"]
    sizes = [("80 slots", 10, 0.08), ("160 slots", 20, 0.16), ("320 slots", 40, 0.32)]
    return {label: pick(simulate(seed, 5000, allocator="csp", rate=rate, slot_cols=cols), names)
            for label, cols, rate in sizes}


COMPARISONS[1] = ("No system vs greedy vs CSP (full simulation)", comparison_1)
COMPARISONS[5] = ("Arrival rates, 5000 ticks each", comparison_5)
COMPARISONS[6] = ("Rogue drivers 0 %, 5 %, 15 %", comparison_6)
COMPARISONS[7] = ("Lot sizes 80, 160, 320 slots", comparison_7)
COMPARISONS[9] = ("Stretch: greedy vs CSP vs Genetic Algorithm (10, 20, 50 cars at once)", compare_ga)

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


def run_comparison(function, seeds, on_seed=None):
    """Call function(seed) for every seed. Returns a list of rows: (setting, metric, mean, std).
    on_seed(done, total) is called after every seed (the GUI uses it for its progress bar)."""
    per_seed = []
    for i, seed in enumerate(seeds, 1):
        per_seed.append(flatten(function(seed)))
        if on_seed:
            on_seed(i, len(seeds))
        else:
            print(f"\r  seed {i}/{len(seeds)} done", end="", file=sys.stderr, flush=True)
    if not on_seed:
        print("\r" + " " * 30 + "\r", end="", file=sys.stderr, flush=True)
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
    for number in sorted(COMPARISONS):
        title, function = COMPARISONS[number]
        
        if args.only and number not in args.only:
            continue
        print(f"=== Comparison {number}: {title}   ({len(seeds)} seeds) ===")
        rows = run_comparison(function, seeds)
        print_rows(rows)
        print(f"  saved: {save_csv(number, rows, len(seeds))}\n")


if __name__ == "__main__":
    main()