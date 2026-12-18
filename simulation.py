"""
simulation.py  -  Member 4
===========================
THE TICK LOOP. This file connects everything:

    arrivals.py  (new cars)  ->  gate queue  ->  slot allocation (csp.py)
    ->  routing (search.py)  ->  cars drive on the map (lot.py)  ->  park / leave

The GUI (gui.py) and the experiments only use this class:

    sim = Simulation(config)
    sim.step()                 # advance one tick
    sim.set_rate(0.35)         # live arrival-rate control
    sim.rush_hour(30)          # 30 cars arrive at the gate right now
    sim.lot                    # the Lot (slot colours: free / reserved / occupied)
    sim.cars                   # active cars: .pos .state .slot .type
    sim.stats                  # dashboard numbers (dict)
    sim.metrics.summary()      # all numbers for the experiments

Allocators (config["allocator"]):
    "none"    no system: every driver goes for the nearest free slot he can see.
              Slots are NOT reserved, so many drivers pick the same slot.
    "greedy"  the gate system gives every waiting car ITS OWN best slot, one by one,
              without checking the others in the same batch (clashes possible).
    "csp"     all waiting cars are solved together, no slot is given twice.
    "ga"      Genetic Algorithm (stretch goal).

A CONFLICT is counted when a car finds its slot taken (it arrives and a car is
already parked there) or loses its slot to a rogue driver. The car then goes
back into the next allocation window and is given a new slot.
"""

import random
import time

from lot import Lot, ELIGIBLE
from search import find_route, ucs_costs
from csp import assign_csp, assign_greedy, CSP_MODES
from arrivals import ArrivalProcess, DAY_SCHEDULE, DAY_LENGTH, rate_from_schedule
from metrics import Metrics

ALLOCATORS = ("none", "greedy", "csp", "ga")
ROUTERS = ("bfs", "ucs", "astar")
HEURISTICS = ("manhattan", "euclidean", "zero")

DEFAULT_CONFIG = {
    "allocator": "csp",         # "none" | "greedy" | "csp" | "ga"
    "router": "astar",          # "bfs" | "ucs" | "astar"
    "csp_mode": "mrv_fc",       # "bt" | "mrv" | "mrv_fc"
    "heuristic": "manhattan",   # "manhattan" | "euclidean" | "zero"  (A* only)
    "seed": 1,
    "rate": 0.16,               # cars per tick
    "schedule": None,           # None = constant rate, "day" = quiet/normal/busy/rush
    "rogue_prob": 0.05,         # share of drivers who ignore their slot
    "slot_cols": 20,            # 10 / 20 / 40  ->  80 / 160 / 320 slots
    "walk_weight": 1.0,         # slot score = drive cost + walk_weight * walking distance
    "window": 5,                # allocation window: every 5 ticks
    "patience": 300,            # ticks a car waits at the gate before it is turned away
    "lost_patience": 30,        # ticks a car with a lost slot waits inside before it gives up
    "max_lane_load": 0.4,       # gate closes while more than 40% of the lane cells hold a car
                                # (without this limit a rush hour can jam all lanes for ever)
    "optimize": False,          # csp: keep searching for a cheaper plan (slower)
}


class Simulation:
    def __init__(self, config=None):
        cfg = dict(DEFAULT_CONFIG)
        cfg.update(config or {})
        self._check_config(cfg)
        self.cfg = cfg

        self.lot = Lot(cfg["slot_cols"])
        self.process = ArrivalProcess(cfg["seed"], cfg["rate"], cfg["rogue_prob"])
        self.rng = random.Random(cfg["seed"] + 1000)      # only used by the GA
        self.metrics = Metrics(len(self.lot.slots))
        self.schedule = DAY_SCHEDULE if cfg["schedule"] == "day" else None

        self.tick = 0
        self.cars = []                 # all active cars (waiting, driving, parked, leaving)
        self.car_by_id = {}
        self.cell_car = {}             # cell -> the car standing there
        self.slot_owner = {}           # slot -> id of the car it is reserved for
        self.uses_reservation = cfg["allocator"] != "none"
        self.lane_cells = sum(1 for r in range(self.lot.rows) for c in range(self.lot.cols)
                              if self.lot.is_lane((r, c)))
        self.last_progress_tick = 0    # last tick in which any car moved (used to detect a jam)
        self._ucs_cache = {}
        self.stats = {}
        self._update_stats()

    @staticmethod
    def _check_config(cfg):
        """Stop early with a clear message if a setting has a wrong value."""
        if cfg["allocator"] not in ALLOCATORS:
            raise ValueError(f"allocator must be one of {ALLOCATORS}")
        if cfg["router"] not in ROUTERS:
            raise ValueError(f"router must be one of {ROUTERS}")
        if cfg["csp_mode"] not in CSP_MODES:
            raise ValueError(f"csp_mode must be one of {tuple(CSP_MODES)}")
        if cfg["heuristic"] not in HEURISTICS:
            raise ValueError(f"heuristic must be one of {HEURISTICS}")
        if cfg["slot_cols"] not in (10, 20, 40):
            raise ValueError("slot_cols must be 10, 20 or 40")
        if cfg["schedule"] not in (None, "day"):
            raise ValueError("schedule must be None or 'day'")

    # ------------------------------------------------------------------
    # Public functions (used by the GUI and the experiments)
    # ------------------------------------------------------------------
    @property
    def rate(self):
        return self.process.rate

    def set_rate(self, rate):
        """Change the arrival rate while the simulation runs (turns off the 'day' schedule)."""
        self.schedule = None
        self.cfg["rate"] = rate
        self.process.set_rate(rate, self.tick)

    def rush_hour(self, n=30):
        """n cars arrive at the gate right now."""
        for _ in range(n):
            self._new_car(self.process.make_car(self.tick))

    def run(self, ticks):
        for _ in range(ticks):
            self.step()

    def step(self):
        """Advance the simulation by one tick."""
        t = self.tick
        if self.schedule:
            rate = rate_from_schedule(self.schedule, t, DAY_LENGTH)
            if rate != self.process.rate:
                self.process.set_rate(rate, t)
        for car in self.process.arrivals(t):               # 1. spawn
            self._new_car(car)
        self._expire_waiting(t)                            # 2. gate queue patience
        self._allocate(t)                                  # 3. allocation window
        self._enter_lot()                                  # 4. cars enter through the gate
        self._start_leaving(t)                             # 5. stay timers
        self._move_cars()                                  # 6. moving, parking, leaving
        self._record(t)                                    # 7. logging
        self.tick += 1

    # ------------------------------------------------------------------
    # Cars
    # ------------------------------------------------------------------
    def _new_car(self, car):
        self.cars.append(car)
        self.car_by_id[car.id] = car
        self.metrics.arrived += 1

    def _remove_car(self, car):
        self.cars.remove(car)
        del self.car_by_id[car.id]

    def _expire_waiting(self, t):
        """Cars that wait too long leave: at the gate (patience) or inside (lost_patience)."""
        for car in list(self.cars):
            if car.state in ("queue", "assigned") and t - car.wait_start > self.cfg["patience"]:
                old = car.slot                       # an assigned car gives its reservation back
                if old is not None and self.slot_owner.get(old) == car.id:
                    del self.slot_owner[old]
                    if self.lot.slots[old]["state"] == "reserved":
                        self.lot.set_state(old, "free")
                car.slot = None
                car.state = "turned_away"
                self._remove_car(car)
                self.metrics.turned_away += 1
            elif car.state == "lost" and t - car.lost_since > self.cfg["lost_patience"]:
                # no slot for this car: it gives up and drives to the exit
                self._give_up(car)

    def _give_up(self, car):
        route = find_route(self.lot, car.pos, self.lot.exit, self.cfg["router"], self.cfg["heuristic"])
        self.metrics.record_route(route)
        car.path, car.idx = route["path"], 0
        car.state = "leaving"
        car.slot = None
        self.metrics.turned_away += 1

    # ------------------------------------------------------------------
    # Slot allocation
    # ------------------------------------------------------------------
    def _waiting_cars(self):
        """Cars that need a slot: waiting at the gate + cars that lost their slot."""
        return sorted((c for c in self.cars if c.state in ("queue", "lost")), key=lambda c: c.id)

    def _rank(self, car, top_k):
        """Free slots this car may use, BEST FIRST: [(slot, score)]. Same rule as search.rank_slots,
        but measured from the car's own position (a car inside the lot starts from there)."""
        lot = self.lot
        start = car.pos if car.pos is not None else lot.entry
        if start not in self._ucs_cache:
            self._ucs_cache[start] = ucs_costs(lot, start)
        drive = self._ucs_cache[start]
        ranked = []
        for slot in lot.free_slots(car.type):
            if slot in drive:
                ranked.append((slot, drive[slot] + self.cfg["walk_weight"] * lot.walk_distance(slot)))
        ranked.sort(key=lambda item: (lot.slots[item[0]]["type"] != car.type, item[1], item[0]))
        return ranked[:top_k]

    def _allocate(self, t):
        waiting = self._waiting_cars()
        if not waiting:
            return
        mode = self.cfg["allocator"]
        self._ucs_cache = {}

        if mode == "none":                       # every driver decides alone, every tick
            for car in waiting:
                ranked = self._rank(car, 1)
                if ranked:
                    self._assign(car, ranked[0][0])
            return

        if t % self.cfg["window"] != 0:          # the other modes work in windows
            return
        top_k = max(10, len(waiting) + 5)
        domains = {}
        for car in waiting:
            ranked = self._rank(car, top_k)
            if ranked:
                domains[car.id] = ranked
        if not domains:
            return

        t0 = time.perf_counter()
        if mode == "greedy":
            assignment, nodes = assign_greedy(domains), 0
        elif mode == "csp":
            mrv, fc = CSP_MODES[self.cfg["csp_mode"]]
            assignment, stats = assign_csp(domains, mrv, fc, optimize=self.cfg["optimize"])
            nodes = stats["nodes"]
        else:                                    # "ga"
            assignment, stats = _load_ga()(domains, self.rng)
            nodes = stats["generations"]
        self.metrics.record_allocation(len(domains), nodes, time.perf_counter() - t0)

        for car_id, slot in assignment.items():
            if slot is not None:
                self._assign(self.car_by_id[car_id], slot)

    def _assign(self, car, slot):
        """Give `slot` to `car`, reserve it (yellow) and find the route with A*/UCS/BFS."""
        start = car.pos if car.pos is not None else self.lot.entry
        route = find_route(self.lot, start, slot, self.cfg["router"], self.cfg["heuristic"])
        self.metrics.record_route(route)
        if not route["path"]:
            return False
        car.slot = slot
        car.path, car.idx = route["path"], 0
        car.steps_on_target = 0
        car.state = "assigned" if car.pos is None else "driving"
        if self.uses_reservation:
            self.slot_owner[slot] = car.id
            self.lot.set_state(slot, "reserved")
        return True

    def _lose_slot(self, car, t):
        """The car's slot is gone (taken by another car). It goes back to the waiting group."""
        self.metrics.conflicts += 1
        self.metrics.wasted_steps += car.steps_on_target
        car.conflicts += 1
        old = car.slot
        if old is not None and self.slot_owner.get(old) == car.id:
            del self.slot_owner[old]
            if self.lot.slots[old]["state"] == "reserved":
                self.lot.set_state(old, "free")
        car.slot = None
        car.path = None
        car.steps_on_target = 0
        if car.pos is None:                      # still outside: back into the gate queue
            car.state = "queue"
            car.wait_start = t
        else:                                    # inside the lot: wait here for a new slot
            car.state = "lost"
            car.lost_since = t

    # ------------------------------------------------------------------
    # Moving
    # ------------------------------------------------------------------
    def _enter_lot(self):
        """One assigned car per tick drives in through the entry gate (if the cell is free)."""
        entry = self.lot.entry
        if entry in self.cell_car:
            return
        lane_load = sum(1 for cell in self.cell_car if not self.lot.is_slot(cell))
        if lane_load >= self.cfg["max_lane_load"] * self.lane_cells:
            return                                  # lanes are crowded: the gate waits
        assigned = [c for c in self.cars if c.state == "assigned"]
        if not assigned:
            return
        car = min(assigned, key=lambda c: c.id)
        car.pos = car.path[0]
        car.state = "driving"
        self.cell_car[car.pos] = car

    def _start_leaving(self, t):
        for car in self.cars:
            if car.state == "parked" and t >= car.leave_tick:
                self.lot.set_state(car.pos, "free")        # the slot turns green again
                route = find_route(self.lot, car.pos, self.lot.exit,
                                   self.cfg["router"], self.cfg["heuristic"])
                self.metrics.record_route(route)
                car.path, car.idx = route["path"], 0
                car.state = "leaving"
                car.slot = None

    def _move_cars(self):
        """
        Move every driving / leaving car one cell, all at the same moment.

        A car moves when the cell in front of it is free OR when the car standing there
        moves away in the same tick. This also lets a full circle of cars rotate (and two
        cars swap places on a two-way side lane), so cars can never block each other for ever.
        """
        movers = sorted((c for c in self.cars if c.state in ("driving", "leaving")),
                        key=lambda c: c.id)

        # Step 1: rogue drivers change their target half way.
        for car in movers:
            if car.state == "driving" and car.ignores_slot and car.slot is not None \
                    and car.idx >= len(car.path) // 2:
                self._rogue_switch(car)

        # Step 2: every car says which cell it wants. A car whose slot is already taken
        # (a car is parked there) loses its slot: that is a conflict.
        wants = {}
        for car in movers:
            if car.state not in ("driving", "leaving"):     # became "lost" in step 1
                continue
            nxt = car.path[car.idx + 1]
            occupant = self.cell_car.get(nxt)
            if car.state == "driving" and nxt == car.slot and occupant is not None \
                    and occupant.state == "parked":
                self._lose_slot(car, self.tick)
                continue
            wants[car.id] = nxt

        # Step 3: decide who can move.
        by_id = {c.id: c for c in movers}
        status, visiting, claimed = {}, set(), set()

        def can_move(car):
            if car.id in status:
                return status[car.id]
            nxt = wants[car.id]
            if nxt in claimed:                  # another car already moves into that cell
                status[car.id] = False
                return False
            occupant = self.cell_car.get(nxt)
            visiting.add(car.id)
            if occupant is None:
                ok = True
            elif occupant.id not in wants:      # parked, waiting or lost: it stays
                ok = False
            elif occupant.id in visiting:       # a circle of cars: all of them move together
                ok = True
            else:
                ok = can_move(by_id[occupant.id])
            visiting.discard(car.id)
            if ok and nxt in claimed:           # a car of a circle took this cell first
                ok = False
            if ok:
                claimed.add(nxt)
            status[car.id] = ok
            return ok

        for car in movers:
            if car.id in wants:
                can_move(car)

        # Step 4: everybody who can move, moves at the same time.
        moving = [c for c in movers if status.get(c.id)]
        for car in moving:
            del self.cell_car[car.pos]
        for car in moving:
            car.pos = wants[car.id]
            self.cell_car[car.pos] = car
            self._count_step(car)
        for car in movers:
            if car.id in wants and not status.get(car.id):
                car.blocked_ticks += 1          # waited one tick behind another car
        for car in moving:
            self._after_move(car)

    def _count_step(self, car):
        self.last_progress_tick = self.tick
        car.idx += 1
        if car.state == "driving":
            car.drive_steps += 1
            car.steps_on_target += 1

    def _after_move(self, car):
        if car.state == "driving" and car.pos == car.slot:
            self._park(car)
        elif car.state == "leaving" and car.pos == self.lot.exit:
            del self.cell_car[car.pos]
            car.state = "gone"
            self._remove_car(car)
            self.metrics.left += 1

    def _park(self, car):
        self.lot.set_state(car.slot, "occupied")           # the slot turns red
        self.slot_owner.pop(car.slot, None)
        car.state = "parked"
        car.park_tick = self.tick
        car.leave_tick = self.tick + car.stay
        car.path = None
        self.metrics.record_park(car, self.tick, self.lot.walk_distance(car.slot))

    # ------------------------------------------------------------------
    # Rogue drivers
    # ------------------------------------------------------------------
    def _rogue_switch(self, car):
        """
        A rogue driver ignores the assigned slot half way and drives to the best-looking
        slot he can SEE (any slot that is not occupied, reserved or not). If that slot was
        reserved for another car, that car is detected and has to be reassigned.
        """
        car.ignores_slot = False                  # a driver does this only once
        lot, old = self.lot, car.slot
        drive = ucs_costs(lot, car.pos)
        best = None
        for slot, info in lot.slots.items():
            if slot == old or info["state"] == "occupied" or slot not in drive:
                continue
            if info["type"] not in ELIGIBLE[car.type]:
                continue
            score = (drive[slot] + self.cfg["walk_weight"] * lot.walk_distance(slot), slot)
            if best is None or score < best:
                best = score
        if best is None:
            return
        new = best[1]
        route = find_route(lot, car.pos, new, self.cfg["router"], self.cfg["heuristic"])
        self.metrics.record_route(route)
        if not route["path"]:
            return

        self.metrics.rogue_switches += 1
        victim = None
        if self.uses_reservation:
            if self.slot_owner.get(old) == car.id:             # his old slot becomes free
                del self.slot_owner[old]
                if lot.slots[old]["state"] == "reserved":
                    lot.set_state(old, "free")
            victim = self.car_by_id.get(self.slot_owner.get(new))
        if victim is not None and victim is not car:
            self._lose_slot(victim, self.tick)                 # detected -> will be reassigned
        if self.uses_reservation:
            self.slot_owner[new] = car.id
            lot.set_state(new, "reserved")
        car.slot = new
        car.path, car.idx = route["path"], 0
        car.steps_on_target = 0

    # ------------------------------------------------------------------
    # Logging and dashboard
    # ------------------------------------------------------------------
    def _record(self, t):
        parked = sum(1 for c in self.cars if c.state == "parked")
        queue_len = sum(1 for c in self.cars if c.state in ("queue", "assigned"))
        self.metrics.record_tick(t, parked, queue_len, list(self.cell_car))
        self._update_stats()

    def _update_stats(self):
        parked = sum(1 for c in self.cars if c.state == "parked")
        self.stats = {
            "tick": self.tick,
            "rate": self.process.rate,
            "occupancy": 100.0 * parked / len(self.lot.slots),      # percent
            "parked": parked,
            "queue_len": sum(1 for c in self.cars if c.state in ("queue", "assigned")),
            "driving": sum(1 for c in self.cars if c.state in ("driving", "lost", "leaving")),
            "conflicts": self.metrics.conflicts,
            "avg_time_to_park": self.metrics.avg_time_to_park(),
            "turned_away": self.metrics.turned_away,
            "cars_arrived": self.metrics.arrived,
        }

    def to_text(self):
        """The lot as text: '@' = car, '.' free slot, 'r' reserved, '#' occupied, '>' '<' lanes."""
        lines = []
        for row in range(self.lot.rows):
            line = ""
            for col in range(self.lot.cols):
                cell = (row, col)
                car = self.cell_car.get(cell)
                if self.lot.is_slot(cell):
                    state = self.lot.slots[cell]["state"]
                    moving = car is not None and car.state != "parked"   # a car driving into / out of the slot
                    line += "@" if moving else {"free": ".", "reserved": "r", "occupied": "#"}[state]
                elif car:
                    line += "@"
                else:
                    kind = self.lot.cell_type(cell)
                    line += {"entry": "I", "exit": "O", "door": "D", "empty": " "}.get(kind, "-")
            lines.append(f"row {row:2d}  {line}")
        return "\n".join(lines)

    def check_invariants(self):
        """Safety checks used by the tests: the simulation must never break these rules."""
        # one car per cell, and cell_car matches the cars
        for cell, car in self.cell_car.items():
            assert car.pos == cell, (cell, car)
        on_grid = [c for c in self.cars if c.pos is not None]
        assert len(on_grid) == len(self.cell_car), "a car is missing from cell_car"
        assert len({c.pos for c in on_grid}) == len(on_grid), "two cars in one cell"
        # parked cars: one per slot, slot is 'occupied', car stands in its slot
        parked = [c for c in self.cars if c.state == "parked"]
        assert len({c.slot for c in parked}) == len(parked), "two cars parked in one slot"
        for c in parked:
            assert c.pos == c.slot and self.lot.slots[c.slot]["state"] == "occupied", c
        occupied = [s for s, info in self.lot.slots.items() if info["state"] == "occupied"]
        assert len(occupied) == len(parked), "occupied slots != parked cars"
        # a car outside the lot has no position
        for c in self.cars:
            if c.state in ("queue", "assigned"):
                assert c.pos is None, c


def _load_ga():
    """The Genetic Algorithm is a stretch goal: import it only when it is chosen."""
    try:
        from ga import assign_ga
    except ImportError:
        from genetic_algorithm import assign_ga
    return assign_ga


