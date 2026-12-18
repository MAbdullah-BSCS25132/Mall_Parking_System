"""
test_simulation.py  -  Member 4
================================
Tests for the simulation. Run:   python test_simulation.py
Every line that starts with PASS is a test that passed (report these in the viva).
"""

import itertools

from simulation import Simulation, ALLOCATORS, ROUTERS
from arrivals import ArrivalProcess


def test_invariants_every_tick():
    """Every allocator and router: no two cars in one cell, no slot used twice, every tick."""
    for allocator, router in itertools.product(("none", "greedy", "csp"), ROUTERS):
        sim = Simulation({"allocator": allocator, "router": router, "rate": 0.25,
                          "rogue_prob": 0.15, "seed": 3})
        for _ in range(1500):
            sim.step()
            sim.check_invariants()
        assert sim.metrics.parked > 50, (allocator, router, sim.metrics.parked)
    print("PASS  invariants hold every tick (3 allocators x 3 routers, 1500 ticks, 15% rogue drivers)")


def test_ga_allocator_runs():
    sim = Simulation({"allocator": "ga", "rate": 0.2, "seed": 2})
    for _ in range(300):
        sim.step()
        sim.check_invariants()
    print("PASS  Genetic Algorithm allocator runs without breaking the rules")


def test_csp_never_clashes_without_rogues():
    """CSP + no rogue drivers: not a single conflict, because no slot is ever given twice."""
    for mode in ("bt", "mrv", "mrv_fc"):
        sim = Simulation({"allocator": "csp", "csp_mode": mode, "rogue_prob": 0.0,
                          "rate": 0.35, "seed": 5})
        sim.run(2000)
        assert sim.metrics.conflicts == 0, (mode, sim.metrics.conflicts)
    print("PASS  CSP gives 0 conflicts when nobody ignores the system (3 modes, rush-hour rate)")


def test_none_and_greedy_have_conflicts():
    results = {}
    for allocator in ("none", "greedy", "csp"):
        sim = Simulation({"allocator": allocator, "rate": 0.22, "rogue_prob": 0.0, "seed": 4})
        sim.run(2000)
        results[allocator] = sim.metrics.conflicts
    assert results["none"] > 0 and results["greedy"] > 0, results
    assert results["csp"] < results["greedy"] and results["csp"] < results["none"], results
    print(f"PASS  conflicts: none={results['none']}, greedy={results['greedy']}, csp={results['csp']}")


def test_same_seed_same_result():
    a = Simulation({"seed": 7, "rate": 0.2}); a.run(1500)
    b = Simulation({"seed": 7, "rate": 0.2}); b.run(1500)
    assert a.metrics.summary() == {**b.metrics.summary(), "route_time": a.metrics.summary()["route_time"],
                                   "alloc_time": a.metrics.summary()["alloc_time"]}
    print("PASS  the same seed gives exactly the same run")


def test_same_traffic_for_every_allocator():
    """The cars that arrive do not depend on the algorithm: fair comparisons."""
    arrived = []
    for allocator in ("none", "greedy", "csp"):
        sim = Simulation({"allocator": allocator, "seed": 9, "rate": 0.2})
        sim.run(1000)
        arrived.append(sim.metrics.arrived)
    assert len(set(arrived)) == 1, arrived
    print(f"PASS  identical traffic for none / greedy / csp ({arrived[0]} cars in 1000 ticks)")


def test_arrival_rate():
    """Poisson arrivals: the average number of cars per tick is about the rate."""
    process = ArrivalProcess(seed=1, rate=0.16)
    n = sum(len(process.arrivals(t)) for t in range(20000))
    assert abs(n / 20000 - 0.16) < 0.01, n / 20000
    print(f"PASS  arrival rate: {n / 20000:.3f} cars per tick for rate 0.16")


def test_lot_sizes():
    for slot_cols, n_slots in ((10, 80), (20, 160), (40, 320)):
        sim = Simulation({"slot_cols": slot_cols, "rate": 0.2, "seed": 1})
        assert len(sim.lot.slots) == n_slots
        for _ in range(800):
            sim.step()
        sim.check_invariants()
        assert sim.metrics.parked > 20
    print("PASS  lots of 80, 160 and 320 slots work")


def test_rush_hour_and_rate_control():
    sim = Simulation({"seed": 1, "rate": 0.07})
    sim.run(300)
    before = sim.metrics.arrived
    sim.rush_hour(60)
    assert sim.metrics.arrived == before + 60
    sim.set_rate(0.35)
    sim.run(500)
    sim.check_invariants()
    assert sim.rate == 0.35
    print("PASS  rush_hour(60) and set_rate() work while running")


def test_day_schedule():
    sim = Simulation({"schedule": "day", "seed": 1})
    rates = set()
    for _ in range(5000):
        sim.step()
        rates.add(sim.rate)
    assert rates == {0.07, 0.16, 0.22, 0.35}, rates
    print("PASS  the 'day' schedule goes through quiet, normal, busy and rush hour")


def test_rogue_drivers_cause_reassignments():
    sim = Simulation({"allocator": "csp", "rogue_prob": 0.15, "rate": 0.22, "seed": 6})
    sim.run(3000)
    assert sim.metrics.rogue_switches > 0
    assert sim.metrics.conflicts > 0
    print(f"PASS  rogue drivers: {sim.metrics.rogue_switches} switches caused "
          f"{sim.metrics.conflicts} reassignments, nothing broke")


def test_no_gridlock_with_bursts():
    """Rush-hour bursts must never jam the lot for ever (every allocator, several seeds)."""
    for allocator in ("none", "greedy", "csp"):
        for seed in range(1, 5):
            sim = Simulation({"allocator": allocator, "rate": 0.35, "rogue_prob": 0.15, "seed": seed})
            for _ in range(3000):
                if sim.tick in (800, 2000):
                    sim.rush_hour(60)
                sim.step()
            sim.check_invariants()
            assert sim.tick - sim.last_progress_tick < 30, (allocator, seed)
            assert sim.metrics.left > 300, (allocator, seed, sim.metrics.left)
    print("PASS  no gridlock after rush-hour bursts (3 allocators x 4 seeds, 15% rogue drivers)")


def test_no_stuck_cars_long_run():
    """After a long busy run, cars still park and leave (no gridlock)."""
    sim = Simulation({"rate": 0.35, "rogue_prob": 0.15, "seed": 2})
    sim.run(5000)
    sim.check_invariants()
    assert sim.metrics.left > 100, sim.metrics.left
    print(f"PASS  no gridlock in 5000 rush-hour ticks ({sim.metrics.left} cars left the lot)")


if __name__ == "__main__":
    test_invariants_every_tick()
    test_ga_allocator_runs()
    test_csp_never_clashes_without_rogues()
    test_none_and_greedy_have_conflicts()
    test_same_seed_same_result()
    test_same_traffic_for_every_allocator()
    test_arrival_rate()
    test_lot_sizes()
    test_rush_hour_and_rate_control()
    test_day_schedule()
    test_rogue_drivers_cause_reassignments()
    test_no_gridlock_with_bursts()
    test_no_stuck_cars_long_run()
    print("\nALL TESTS PASSED")
