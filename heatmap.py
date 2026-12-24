"""
heatmap.py  -  counts where the action is (Member 1's file in the task division, done by Member 4)
===================================================================================================
A Heatmap watches a running Simulation, one tick at a time, and keeps two counters:

    traffic   how many ticks a moving or waiting car stood on each cell   (shows busy and jammed lanes)
    slots     how many ticks each parking slot was occupied               (shows which slots are popular,
                                                                              compared with the other slots)

The GUI paints these numbers over the lot. Use it like this:

    heat = Heatmap(sim.lot)
    sim.step(); heat.update(sim)          # after every tick
    heat.value("traffic", cell)           # 0.0 (never) ... 1.0 (the busiest cell)
"""


class Heatmap:
    def __init__(self, lot):
        self.lot = lot
        self.traffic = {}          # cell -> ticks with a car on it
        self.slot_busy = {}        # slot -> ticks occupied
        self.ticks = 0

    def update(self, sim):
        """Call once after every sim.step()."""
        self.ticks += 1
        for car in sim.cars:
            if car.pos is not None and car.state != "parked":
                self.traffic[car.pos] = self.traffic.get(car.pos, 0) + 1
        for slot, info in self.lot.slots.items():
            if info["state"] == "occupied":
                self.slot_busy[slot] = self.slot_busy.get(slot, 0) + 1

    def value(self, mode, cell):
        """0.0 ... 1.0 for the cell. mode is "traffic" or "slots"."""
        if mode == "slots":                                    # relative: least used slot = 0, most used = 1
            counts = [self.slot_busy.get(slot, 0) for slot in self.lot.slots]
            low, high = min(counts), max(counts)
            return (self.slot_busy.get(cell, 0) - low) / (high - low) if high > low else 0.0
        if not self.traffic:
            return 0.0
        return (self.traffic.get(cell, 0) / max(self.traffic.values())) ** 0.5     # sqrt: small values stay visible