"""
main.py  -  Member 4
=====================
START HERE.  Run the simulation from the command line (no GUI needed).

    python main.py                      # a demo run with the default settings
    python main.py --compare            # no system vs greedy vs CSP on the SAME traffic
    python main.py --allocator greedy --router ucs --ticks 2000 --rate 0.22
    python main.py --burst-at 1000 --burst 40      # a rush-hour burst of 40 cars at tick 1000
    python main.py --gui                # the Pygame window (once Member 1's gui.py is added)

All options:  python main.py --help
"""

import argparse

from simulation import Simulation, ALLOCATORS, ROUTERS, HEURISTICS
from csp import CSP_MODES


def parse_args():
    p = argparse.ArgumentParser(description="Smart Mall Parking simulation")
    p.add_argument("--allocator", choices=ALLOCATORS, default="csp")
    p.add_argument("--router", choices=ROUTERS, default="astar")
    p.add_argument("--csp-mode", choices=tuple(CSP_MODES), default="mrv_fc",
                   help="bt = backtracking, mrv, mrv_fc = MRV + forward checking")
    p.add_argument("--heuristic", choices=HEURISTICS, default="manhattan")
    p.add_argument("--ticks", type=int, default=3000)
    p.add_argument("--rate", type=float, default=0.16, help="cars per tick")
    p.add_argument("--day", action="store_true", help="rate changes: quiet, normal, busy, rush")
    p.add_argument("--rogue", type=float, default=0.05, help="share of rogue drivers (0.05 = 5%%)")
    p.add_argument("--slot-cols", type=int, choices=(10, 20, 40), default=20,
                   help="10 / 20 / 40 slot columns = 80 / 160 / 320 slots")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--burst", type=int, default=0, help="size of a rush-hour burst")
    p.add_argument("--burst-at", type=int, default=1000, help="tick of the burst")
    p.add_argument("--compare", action="store_true", help="compare none / greedy / csp")
    p.add_argument("--gui", action="store_true", help="open the Pygame window")
    return p.parse_args()


def make_config(args, allocator=None):
    return {
        "allocator": allocator or args.allocator,
        "router": args.router,
        "csp_mode": args.csp_mode,
        "heuristic": args.heuristic,
        "rate": args.rate,
        "schedule": "day" if args.day else None,
        "rogue_prob": args.rogue,
        "slot_cols": args.slot_cols,
        "seed": args.seed,
    }


def run_one(config, ticks, burst=0, burst_at=0, show=True):
    sim = Simulation(config)
    for _ in range(ticks):
        if burst and sim.tick == burst_at:
            sim.rush_hour(burst)
            if show:
                print(f"  >>> RUSH HOUR: {burst} cars arrive at tick {sim.tick}")
        sim.step()
        if show and sim.tick % 500 == 0:
            s = sim.stats
            print(f"  tick {s['tick']:5d}  occupancy {s['occupancy']:5.1f}%  queue {s['queue_len']:3d}  "
                  f"driving {s['driving']:3d}  conflicts {s['conflicts']:4d}  "
                  f"avg time to park {s['avg_time_to_park']:6.1f}  turned away {s['turned_away']:3d}")
    return sim


def print_summary(sim):
    s = sim.metrics.summary()
    print("\n  --- summary ---")
    print(f"  cars arrived / parked / turned away : {s['cars_arrived']} / {s['cars_parked']} / {s['turned_away']}")
    print(f"  conflicts (per 100 cars)            : {s['conflicts']} ({s['conflicts_per_100']:.1f})")
    print(f"  rogue drivers                       : {s['rogue_switches']}")
    print(f"  wasted distance (cells)             : {s['wasted_distance']}")
    print(f"  avg time to park (ticks)            : {s['avg_time_to_park']:.1f}")
    print(f"  avg driving / walking distance      : {s['avg_drive_distance']:.1f} / {s['avg_walk_distance']:.1f}")
    print(f"  max / avg gate queue                : {s['max_queue']} / {s['avg_queue']:.1f}")
    print(f"  A*/UCS/BFS: avg nodes per route     : {s['avg_route_nodes']:.1f}  ({s['route_calls']} routes)")
    if s["alloc_windows"]:
        print(f"  allocation: windows, avg nodes      : {s['alloc_windows']}, {s['avg_alloc_nodes']:.1f}")


def compare(args):
    """Same seed = same cars. Only the allocation method changes."""
    print(f"Comparing allocators: {args.ticks} ticks, rate {args.rate}, seed {args.seed}, "
          f"rogue {args.rogue:.0%}\n")
    header = f"{'allocator':10s} {'arrived':>8s} {'parked':>7s} {'conflicts':>10s} {'per 100':>8s} " \
             f"{'wasted':>7s} {'time to park':>13s} {'turned away':>12s}"
    print(header)
    print("-" * len(header))
    for allocator in ("none", "greedy", "csp"):
        sim = run_one(make_config(args, allocator), args.ticks, args.burst, args.burst_at, show=False)
        s = sim.metrics.summary()
        print(f"{allocator:10s} {s['cars_arrived']:8d} {s['cars_parked']:7d} {s['conflicts']:10d} "
              f"{s['conflicts_per_100']:8.1f} {s['wasted_distance']:7d} {s['avg_time_to_park']:13.1f} "
              f"{s['turned_away']:12d}")


def main():
    args = parse_args()
    if args.gui:
        try:
            from gui import run_gui
        except ImportError:
            print("gui.py not found yet. It is Member 1's file: add it to this folder and run again.")
            return
        run_gui(make_config(args))
        return
    if args.compare:
        compare(args)
        return

    print(f"Smart Mall Parking: allocator={args.allocator}, router={args.router}, "
          f"csp_mode={args.csp_mode}, rate={args.rate}, ticks={args.ticks}, seed={args.seed}")
    sim = run_one(make_config(args), args.ticks, args.burst, args.burst_at)
    print_summary(sim)
    print("\n  Lot at the end ('@' car, '.' free, 'r' reserved, '#' occupied):\n")
    print(sim.to_text())


if __name__ == "__main__":
    main()
