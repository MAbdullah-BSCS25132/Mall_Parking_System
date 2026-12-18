"""
arrivals.py  -  Member 4
=========================
WHO ARRIVES AND WHEN.

This file has two things:
  1. Car            - one car with all its properties (type, stay time, ...)
  2. ArrivalProcess - creates new cars at random times (a Poisson process)

Poisson process in simple words:
  Cars do not come at fixed times. The gap between two cars is a random number
  whose AVERAGE is 1 / rate ticks (rate = cars per tick). We draw the gap from an
  exponential distribution (random.expovariate does exactly that).

Fixed seed:
  The random generator is created with a seed. The same seed gives the same cars
  at the same times, so we can compare algorithms on IDENTICAL traffic.
  (The cars are drawn ONLY here, never in the allocator, so changing the
  algorithm never changes the traffic.)
"""

import random

# ---------------------------------------------------------------------------
# Constants from the project plan
# ---------------------------------------------------------------------------
CAR_TYPES = ["standard", "ev", "accessible"]
CAR_TYPE_WEIGHTS = [88, 7, 5]          # percent: 88% standard, 7% EV, 5% accessible
STAY_MIN = 200                         # a car stays parked for 200 .. 1200 ticks
STAY_MAX = 1200

# Arrival rates (cars per tick) used in the plan
RATES = {"quiet": 0.07, "normal": 0.16, "busy": 0.22, "rush": 0.35}

# Optional "day": the rate changes by itself as time passes.
# List of (start_tick, rate). After DAY_LENGTH ticks the day starts again.
DAY_SCHEDULE = [(0, 0.07), (1000, 0.16), (2000, 0.22), (3000, 0.35), (4000, 0.16)]
DAY_LENGTH = 5000


def rate_from_schedule(schedule, tick, day_length=DAY_LENGTH):
    """Return the arrival rate that the schedule gives for this tick."""
    t = tick % day_length
    rate = schedule[0][1]
    for start, r in schedule:
        if t >= start:
            rate = r
    return rate


class Car:
    """
    One car. The simulation changes these fields while the car lives.

    state is one of:
      "queue"     waiting at the gate, no slot yet
      "assigned"  has a slot, still outside, waiting for the entry cell to be free
      "driving"   inside the lot, driving to its slot
      "lost"      inside the lot, its slot was taken, waiting for a new slot
      "parked"    standing in its slot
      "leaving"   driving to the exit gate
      "gone"      left the lot            "turned_away"  gave up and left
    """

    def __init__(self, car_id, car_type, stay, ignores_slot, arrive_tick):
        self.id = car_id
        self.type = car_type              # "standard" | "ev" | "accessible"
        self.stay = stay                  # how many ticks it stays parked
        self.ignores_slot = ignores_slot  # rogue driver? (parks somewhere else)
        self.arrive_tick = arrive_tick

        self.state = "queue"
        self.pos = None                   # (row, col) inside the lot, None = outside
        self.slot = None                  # slot id it is heading to / parked in
        self.path = None                  # list of cells to drive along
        self.idx = 0                      # position inside self.path

        self.wait_start = arrive_tick     # when it (re)joined the gate queue
        self.lost_since = None            # when it lost its slot inside the lot
        self.park_tick = None
        self.leave_tick = None

        self.drive_steps = 0              # cells driven on the way to a slot
        self.steps_on_target = 0          # cells driven since the last assignment
        self.blocked_ticks = 0            # ticks spent waiting behind another car
        self.conflicts = 0                # how many times it lost a slot

    def __repr__(self):
        return f"Car({self.id}, {self.type}, {self.state}, pos={self.pos}, slot={self.slot})"


class ArrivalProcess:
    """Creates cars at random times (Poisson process) with a fixed seed."""

    def __init__(self, seed, rate, rogue_prob=0.05):
        self.rng = random.Random(seed)
        self.rate = rate
        self.rogue_prob = rogue_prob
        self.next_id = 0
        self.next_time = None             # time of the next arrival (float)

    def _gap(self):
        """Random gap to the next car. Average gap = 1 / rate ticks."""
        if self.rate <= 0:
            return float("inf")
        return self.rng.expovariate(self.rate)

    def set_rate(self, rate, tick):
        """Change the rate. A new gap is drawn from the new rate (fine for a Poisson process)."""
        self.rate = rate
        self.next_time = tick + self._gap()

    def make_car(self, tick):
        """Create one car with random properties."""
        car_type = self.rng.choices(CAR_TYPES, CAR_TYPE_WEIGHTS)[0]
        stay = self.rng.randint(STAY_MIN, STAY_MAX)
        rogue = self.rng.random() < self.rogue_prob
        car = Car(self.next_id, car_type, stay, rogue, tick)
        self.next_id += 1
        return car

    def arrivals(self, tick):
        """List of the cars that arrive in this tick (can be 0, 1 or more)."""
        if self.next_time is None:
            self.next_time = tick + self._gap()
        cars = []
        while self.next_time <= tick:
            cars.append(self.make_car(tick))
            self.next_time += self._gap()
        return cars
