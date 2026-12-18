"""
metrics.py  -  Member 4
========================
COUNTERS AND NUMBERS. The simulation calls the record_... functions while it
runs. At the end summary() turns the counters into the numbers we report
(conflicts per 100 cars, average time to park, ...).
"""


class Metrics:
    def __init__(self, total_slots):
        self.total_slots = total_slots

        # cars
        self.arrived = 0
        self.parked = 0
        self.left = 0
        self.turned_away = 0

        # conflicts: a car found its slot taken, or lost it to a rogue driver
        self.conflicts = 0
        self.rogue_switches = 0          # rogue drivers who parked somewhere else
        self.wasted_steps = 0            # cells driven towards a slot that was then lost

        # distances and times (summed over parked cars)
        self.time_to_park_sum = 0        # ticks from arrival at the gate until parked
        self.drive_sum = 0               # cells driven from the gate to the slot
        self.walk_sum = 0                # walking distance from slot to the mall doors
        self.blocked_ticks = 0           # ticks cars waited behind other cars

        # gate queue
        self.max_queue = 0
        self.queue_sum = 0
        self.ticks = 0

        # routing (search.py)
        self.route_calls = 0
        self.route_nodes = 0
        self.route_time = 0.0

        # slot allocation (csp.py / greedy / ga)
        self.alloc_windows = 0
        self.alloc_cars = 0
        self.alloc_nodes = 0
        self.alloc_time = 0.0

        # logs for graphs
        self.occupancy_log = []          # (tick, occupancy %, queue length), every 10 ticks
        self.cell_usage = {}             # (row, col) -> how many car-ticks (for the heatmap)

    # ----- called by the simulation ---------------------------------------
    def record_route(self, result):
        self.route_calls += 1
        self.route_nodes += result["nodes"]
        self.route_time += result["time"]

    def record_allocation(self, n_cars, nodes, seconds):
        self.alloc_windows += 1
        self.alloc_cars += n_cars
        self.alloc_nodes += nodes
        self.alloc_time += seconds

    def record_park(self, car, tick, walk_distance):
        self.parked += 1
        self.time_to_park_sum += tick - car.arrive_tick
        self.drive_sum += car.drive_steps
        self.walk_sum += walk_distance
        self.blocked_ticks += car.blocked_ticks

    def record_tick(self, tick, parked_now, queue_len, cells_in_use):
        self.ticks += 1
        self.queue_sum += queue_len
        self.max_queue = max(self.max_queue, queue_len)
        for cell in cells_in_use:
            self.cell_usage[cell] = self.cell_usage.get(cell, 0) + 1
        if tick % 10 == 0:
            self.occupancy_log.append((tick, 100.0 * parked_now / self.total_slots, queue_len))

    # ----- numbers for the dashboard and the experiments --------------------
    def avg_time_to_park(self):
        return self.time_to_park_sum / self.parked if self.parked else 0.0

    def summary(self):
        arrived = max(1, self.arrived)
        parked = max(1, self.parked)
        return {
            "cars_arrived": self.arrived,
            "cars_parked": self.parked,
            "turned_away": self.turned_away,
            "conflicts": self.conflicts,
            "conflicts_per_100": 100.0 * self.conflicts / arrived,
            "reassignments": self.conflicts,       # every conflict forces one reassignment
            "rogue_switches": self.rogue_switches,
            "wasted_distance": self.wasted_steps,
            "avg_time_to_park": self.time_to_park_sum / parked,
            "avg_drive_distance": self.drive_sum / parked,
            "avg_walk_distance": self.walk_sum / parked,
            "total_drive_distance": self.drive_sum,
            "avg_blocked_ticks": self.blocked_ticks / parked,
            "max_queue": self.max_queue,
            "avg_queue": self.queue_sum / max(1, self.ticks),
            "avg_occupancy": (sum(o for _t, o, _q in self.occupancy_log) / len(self.occupancy_log)
                              if self.occupancy_log else 0.0),
            "route_calls": self.route_calls,
            "avg_route_nodes": self.route_nodes / max(1, self.route_calls),
            "route_time": self.route_time,
            "alloc_windows": self.alloc_windows,
            "avg_alloc_nodes": self.alloc_nodes / max(1, self.alloc_windows),
            "alloc_time": self.alloc_time,
        }
