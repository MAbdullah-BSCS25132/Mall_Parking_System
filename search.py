"""
search.py  -  Member 2
=======================
The SEARCH part of the project. It uses the map from lot.py.

  BFS  -> bfs_free_slots(): which free slots can a car reach at all?
  UCS  -> ucs_costs():      real driving cost from the gate to EVERY cell
          rank_slots():     sort the slots, best first (drive + walk)
  A*   -> find_route():     the actual route for ONE car to ONE goal
                            (BFS and UCS can also be chosen here, for comparison)

Search problem in AI words:
  - State:     the cell the car is in
  - Start:     the entry gate (or the slot, when the car leaves)
  - Actions:   move to a neighbour cell allowed by lot.neighbors()
  - Goal test: the car is in the goal cell
  - Path cost: number of cells driven (every step costs 1)

At the bottom there are:
  - TESTS that must pass (check_reachable and "A* cost == UCS cost")
  - EXPERIMENT functions for comparisons 2, 3 and 8 of the project manual
Run "python search.py" to run all of them.
"""

import heapq
import math
import random
import time
from collections import deque

from lot import Lot, ENTRY


# ===========================================================================
# Heuristics for A*  (a heuristic = a GUESS of the remaining distance)
# ===========================================================================
def manhattan(cell, goal):
    """|row difference| + |column difference|. Never more than the real cost."""
    return abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])


def euclidean(cell, goal):
    """Straight-line distance. Also never more than the real cost (but a weaker guess)."""
    return math.sqrt((cell[0] - goal[0]) ** 2 + (cell[1] - goal[1]) ** 2)


def zero(cell, goal):
    """Always guess 0. This turns A* into UCS (no guidance at all)."""
    return 0


HEURISTICS = {"manhattan": manhattan, "euclidean": euclidean, "zero": zero}


# ===========================================================================
# BFS: list every free slot the car can reach
# ===========================================================================
def bfs_free_slots(lot, start=ENTRY, car_type=None):
    """
    Breadth-First Search from `start`.
    Visits cells 1 step away, then 2 steps away, and so on.
    Every free slot that the car may use (car_type) is added to the list.
    BFS ignores cost - it answers "what is available?", not "what is best?".
    """
    allowed = set(lot.free_slots(car_type))    # free slots of an allowed type
    found = []
    visited = {start}
    queue = deque([start])                      # FIFO queue = BFS

    while queue:
        cell = queue.popleft()                  # oldest cell first
        if cell in allowed:
            found.append(cell)
        for next_cell, _cost in lot.neighbors(cell):
            if next_cell not in visited:
                visited.add(next_cell)
                queue.append(next_cell)
    return found


# ===========================================================================
# UCS: driving cost from the start to every cell
# ===========================================================================
def ucs_costs(lot, start=ENTRY):
    """
    Uniform Cost Search from `start` over the WHOLE lot.
    Always expands the cell with the lowest total cost so far.
    Returns a dictionary: cell -> cheapest driving cost from start.
    """
    costs = {start: 0}
    frontier = [(0, start)]            # priority queue of (cost so far, cell)
    done = set()

    while frontier:
        cost, cell = heapq.heappop(frontier)   # cheapest cell first
        if cell in done:
            continue                           # already handled with a lower cost
        done.add(cell)
        for next_cell, step_cost in lot.neighbors(cell):
            new_cost = cost + step_cost
            if next_cell not in costs or new_cost < costs[next_cell]:
                costs[next_cell] = new_cost
                heapq.heappush(frontier, (new_cost, next_cell))
    return costs


def rank_slots(lot, car_type, walk_weight=1.0):
    """
    Rank the free slots this car may use, BEST FIRST.
        score = driving cost (from UCS) + walk_weight * walking distance to the mall

    walk_weight = 0   -> only driving matters ("drive only")
    walk_weight = 1.0 -> driving and walking matter equally

    Preferred slot types come first: an EV car gets EV slots first, then standard;
    an accessible car gets accessible slots first, then standard.
    Returns a list like [((row, col), score), ...].
    """
    drive = ucs_costs(lot, lot.entry)
    ranked = []
    for slot in lot.free_slots(car_type):
        if slot not in drive:            # cannot be reached, skip it
            continue
        score = drive[slot] + walk_weight * lot.walk_distance(slot)
        ranked.append((slot, score))

    def sort_key(item):
        slot, score = item
        not_preferred = lot.slots[slot]["type"] != car_type   # False (0) sorts first
        return (not_preferred, score, slot)

    ranked.sort(key=sort_key)
    return ranked


# ===========================================================================
# Routes: BFS, UCS or A* from one start cell to one goal cell
# ===========================================================================
def find_route(lot, start, goal, method="astar", heuristic="manhattan", blocked=()):
    """
    Find a route for ONE car from `start` to `goal`.

    method    : "bfs", "ucs" or "astar"
    heuristic : "manhattan", "euclidean" or "zero"   (only used by A*)
    blocked   : cells to avoid, e.g. lane cells where cars are stuck

    Returns a dictionary (same format for every method):
        {"path": [cells from start to goal], "cost": int,
         "nodes": cells expanded, "time": seconds}
    If there is no route: path is [] and cost is None.
    """
    t0 = time.perf_counter()
    blocked = set(blocked) - {start, goal}     # never block our own start or goal

    if method == "bfs":
        path, cost, nodes = _bfs_route(lot, start, goal, blocked)
    elif method == "ucs":
        path, cost, nodes = _best_first_route(lot, start, goal, blocked, zero)
    elif method == "astar":
        if heuristic not in HEURISTICS:
            raise ValueError(f"unknown heuristic {heuristic!r}")
        path, cost, nodes = _best_first_route(lot, start, goal, blocked, HEURISTICS[heuristic])
    else:
        raise ValueError(f"unknown method {method!r}")

    return {"path": path, "cost": cost, "nodes": nodes,
            "time": time.perf_counter() - t0}


def _make_path(came_from, goal):
    """Walk back from the goal to the start using came_from, then reverse it."""
    path = [goal]
    while came_from[path[-1]] is not None:
        path.append(came_from[path[-1]])
    path.reverse()
    return path


def _bfs_route(lot, start, goal, blocked):
    """BFS route. Every step costs 1, so the BFS route is also a shortest route."""
    came_from = {start: None}          # cell -> the cell we came from
    queue = deque([start])
    nodes = 0
    while queue:
        cell = queue.popleft()
        nodes += 1                     # one more cell expanded
        if cell == goal:
            path = _make_path(came_from, goal)
            return path, len(path) - 1, nodes
        for next_cell, _cost in lot.neighbors(cell):
            if next_cell not in came_from and next_cell not in blocked:
                came_from[next_cell] = cell
                queue.append(next_cell)
    return [], None, nodes             # no route


def _best_first_route(lot, start, goal, blocked, h):
    """
    A* search:  always expand the cell with the lowest  f = g + h
        g = real cost so far, h = heuristic guess of the cost still to go.
    With h = zero this is exactly UCS.
    """
    g = {start: 0}                     # best known cost to each cell
    came_from = {start: None}
    counter = 0                        # tie-breaker so the heap never compares cells
    frontier = [(h(start, goal), counter, start)]
    expanded = set()
    nodes = 0

    while frontier:
        _f, _, cell = heapq.heappop(frontier)
        if cell in expanded:
            continue                   # an older, worse copy of this cell
        expanded.add(cell)
        nodes += 1
        if cell == goal:
            return _make_path(came_from, goal), g[goal], nodes
        for next_cell, step_cost in lot.neighbors(cell):
            if next_cell in blocked:
                continue
            new_g = g[cell] + step_cost
            if next_cell not in g or new_g < g[next_cell]:
                g[next_cell] = new_g
                came_from[next_cell] = cell
                counter += 1
                heapq.heappush(frontier, (new_g + h(next_cell, goal), counter, next_cell))
    return [], None, nodes             # no route


# ===========================================================================
# TESTS  (report these as passing tests)
# ===========================================================================
def test_check_reachable():
    """Every slot reachable from the entry, exit reachable from every slot (all lot sizes)."""
    for slot_cols in (10, 20, 40):
        assert Lot(slot_cols).check_reachable(), f"Lot({slot_cols}) is NOT reachable"
    print("PASS  check_reachable() is True for lots of 80, 160 and 320 slots")


def test_astar_equals_ucs(n_routes=300, seed=0):
    """A* (all 3 heuristics) and BFS must give the SAME route cost as UCS, on every route."""
    rng = random.Random(seed)
    lot = Lot()
    slots = list(lot.slots)
    lanes = [cell for cell in _all_cells(lot) if lot.is_lane(cell)]
    for i in range(n_routes):
        # half the routes go entry -> slot, half go slot -> exit
        if i % 2 == 0:
            start, goal = lot.entry, rng.choice(slots)
        else:
            start, goal = rng.choice(slots), lot.exit
        # every third route also has a few blocked lane cells
        blocked = set(rng.sample(lanes, 5)) if i % 3 == 0 else set()

        ucs = find_route(lot, start, goal, "ucs", blocked=blocked)
        for method, heuristic in [("astar", "manhattan"), ("astar", "euclidean"),
                                  ("astar", "zero"), ("bfs", "manhattan")]:
            other = find_route(lot, start, goal, method, heuristic, blocked)
            assert other["cost"] == ucs["cost"], (start, goal, method, heuristic)
            if other["path"]:
                assert other["path"][0] == start and other["path"][-1] == goal
    print(f"PASS  A* cost == UCS cost (and BFS cost) on all {n_routes} tested routes")


def _all_cells(lot):
    return [(r, c) for r in range(lot.rows) for c in range(lot.cols)]


# ===========================================================================
# EXPERIMENTS  (Member 4 calls these with 30 different seeds)
# ===========================================================================
def _random_routes(lot, n_routes, rng):
    """Half the routes go entry -> random slot, half go random slot -> exit."""
    slots = list(lot.slots)
    routes = []
    for i in range(n_routes):
        if i % 2 == 0:
            routes.append((lot.entry, rng.choice(slots)))
        else:
            routes.append((rng.choice(slots), lot.exit))
    return routes


def _average_over_routes(lot, routes, method, heuristic):
    """Run one search setting on all routes and return the averages."""
    nodes = runtime = cost = 0
    for start, goal in routes:
        result = find_route(lot, start, goal, method, heuristic)
        nodes += result["nodes"]
        runtime += result["time"]
        cost += result["cost"]
    n = len(routes)
    return {"nodes": nodes / n, "time": runtime / n, "cost": cost / n}


def compare_routers(seed=1, slot_cols=20, n_routes=50):
    """
    Comparison 2: BFS vs UCS vs A* (Manhattan) on the SAME routes.
    Returns {"bfs": {...}, "ucs": {...}, "astar": {...}},
    each with the average nodes expanded, runtime (seconds) and route cost.
    """
    lot = Lot(slot_cols)
    routes = _random_routes(lot, n_routes, random.Random(seed))
    return {method: _average_over_routes(lot, routes, method, "manhattan")
            for method in ("bfs", "ucs", "astar")}


def compare_heuristics(seed=1, slot_cols=20, n_routes=50):
    """
    Comparison 3: A* with Manhattan vs Euclidean vs zero heuristic.
    Returns {"manhattan": {...}, "euclidean": {...}, "zero": {...}}.
    """
    lot = Lot(slot_cols)
    routes = _random_routes(lot, n_routes, random.Random(seed))
    return {h: _average_over_routes(lot, routes, "astar", h)
            for h in ("manhattan", "euclidean", "zero")}


def compare_ranking(seed=1, slot_cols=20, n_cars=80, walk_weight=1.0):
    """
    Comparison 8: slot ranking "drive only" (walk_weight = 0) vs "drive + walk".
    n_cars cars arrive one after another; each takes its best ranked slot.
    Returns the average driving distance and average walking distance for both.
    """
    results = {}
    for name, weight in (("drive_only", 0.0), ("drive_walk", walk_weight)):
        lot = Lot(slot_cols)
        rng = random.Random(seed)            # same seed -> same cars for both settings
        drive_cost = ucs_costs(lot, lot.entry)
        total_drive = total_walk = parked = 0
        for _ in range(n_cars):
            car_type = rng.choices(["standard", "ev", "accessible"], [88, 7, 5])[0]
            ranked = rank_slots(lot, car_type, weight)
            if not ranked:
                continue                     # lot full for this car type
            slot = ranked[0][0]
            lot.set_state(slot, "occupied")
            total_drive += drive_cost[slot]
            total_walk += lot.walk_distance(slot)
            parked += 1
        results[name] = {"avg_drive": total_drive / parked,
                         "avg_walk": total_walk / parked,
                         "parked": parked}
    return results


# Run "python search.py" to run the tests and a small demo of each experiment.
if __name__ == "__main__":
    print("=== Tests ===")
    test_check_reachable()
    test_astar_equals_ucs()

    lot = Lot()
    print("\n=== Small demo ===")
    print("Reachable free slots for an EV car (BFS):", len(bfs_free_slots(lot, car_type="ev")))
    print("Best 3 slots for a standard car:", rank_slots(lot, "standard")[:3])
    print("Best 3 slots for an EV car:     ", rank_slots(lot, "ev")[:3])
    route = find_route(lot, lot.entry, (5, 10))
    print("A* route entry -> (5, 10): cost", route["cost"], "nodes", route["nodes"])
    print("   path:", route["path"])

    print("\n=== Comparison 2: BFS vs UCS vs A* ===")
    for name, r in compare_routers().items():
        print(f"  {name:6s} nodes={r['nodes']:7.1f}  cost={r['cost']:5.1f}  time={r['time'] * 1000:.3f} ms")
    print("\n=== Comparison 3: A* heuristics ===")
    for name, r in compare_heuristics().items():
        print(f"  {name:9s} nodes={r['nodes']:7.1f}  cost={r['cost']:5.1f}  time={r['time'] * 1000:.3f} ms")
    print("\n=== Comparison 8: drive only vs drive + walk ===")
    for name, r in compare_ranking().items():
        print(f"  {name:10s} avg drive={r['avg_drive']:5.2f}  avg walk={r['avg_walk']:5.2f}  parked={r['parked']}")
