# Smart Mall Parking System

AI course project: a simulation of a busy mall car park in which cars arrive at random, an algorithm
gives each car a slot, and the cars drive there through one-way and two-way lanes. We compare several
algorithms with numbers, and everything can be run and watched from one Pygame window.

## Group members

| Name | Roll no. | Part of the project |
|---|---|---|
| Muhammad Abdullah | BSCS25132 | GUI, heatmap, simulation, experiments |
| Ammara Ashraf | BSCS25113 | Lot and search (BFS, UCS, A*) |
| Hamayly Naveed | BSCS25012 | CSP and Genetic Algorithm |
| Muhammad Masoom | BSCS25142 | Arrivals, metrics and tests |

## How to run

Python 3.10 or newer is needed.

```
pip install -r requirements.txt
python app.py
```

Run all commands from the project folder. The experiments save their files in the folder `results` there,
and the GUI looks for them in the same place.

`app.py` opens the project: title screen, then a menu, then the simulation.

| Screen | What you do |
|---|---|
| Menu | Choose the slot allocator, route finder, CSP mode, A* heuristic, traffic, rogue drivers and lot size, then press RUN. |
| Simulation | Watch the lot. Buttons: Stop / Menu, Pause, Rush Hour, traffic rate, Heat. Go back to the menu at any time, change the algorithm and run again. |
| Experiments | Run the 9 comparisons on 3, 10 or 30 seeds with a progress bar, and look at the charts. |

Keys in the simulation: **Space** pause, **Up / Down** speed (1 to 160 ticks per second), **R** rush hour
(60 cars at the gate), **H** heatmap (off, car traffic, slot usage), **Esc** back to the menu.

Colours: green slot = free, yellow = reserved for a car on its way, red = occupied. Blue car = going to a slot,
orange car = lost its slot and waits for a new one, black car = leaving.

Command line (no window needed):

```
python main.py --compare                       # none vs greedy vs CSP on the same traffic
python main.py --allocator greedy --rate 0.22  # one run, text output
python main.py --gui --allocator none          # open the window directly with chosen settings
python main.py --burst-at 1000 --burst 40      # a rush-hour burst of 40 cars at tick 1000
python experiments.py                          # all comparisons, 30 seeds, saves results/*.csv (10-12 min)
python experiments.py --seeds 3 --only 2 4     # quick test of selected comparisons
python graphs.py                               # makes results/graphs/*.png from the CSV files
python test_simulation.py                      # the simulation tests
```

## What the system does

Cars arrive at the entry gate (IN) following a Poisson process (rates 0.07, 0.16, 0.22 and 0.35 cars per tick).
Some are EV cars (7 %) or accessible cars (5 %) and need a matching slot. Every few ticks the waiting cars form a
batch and an allocator assigns slots. The car then drives through the lot, parks, stays for a while, walks to the
mall doors, and leaves through the exit (OUT).

Real-life problems are part of the model: two cars can want the same slot (a **conflict**), rogue drivers
(5 % by default) ignore their assignment and grab another slot, so the victim has to be re-assigned, and when the
lanes are crowded the gate holds cars back and finally turns them away.

## Algorithms

| Job | Algorithm | File |
|---|---|---|
| Find a route | BFS, UCS, A* (Manhattan, Euclidean and zero heuristic) | `search.py` |
| Give slots to a batch of cars | CSP: backtracking, + MRV, + MRV and forward checking | `csp.py` |
| Give slots to a batch of cars (stretch goal) | Genetic Algorithm | `ga.py` |
| Baseline 1: "no system" | every driver picks the nearest free slot alone | `csp.py` |
| Baseline 2: greedy | cars served one by one, no clash check | `csp.py` |

Other parts of the model: Poisson arrivals and the drive + walk slot score.

## Project files

| File | Content |
|---|---|
| `app.py` | Title screen, menu and experiments screen (start here) |
| `gui.py` | The Pygame lot view, dashboard, control buttons, heatmap drawing |
| `heatmap.py` | Counts where cars drive and which slots are used |
| `lot.py` | The 14 x 23 lot (160 slots), lanes, gates, slot types |
| `search.py` | BFS, UCS, A*, slot ranking, comparisons 2, 3 and 8 |
| `csp.py` | Slot assignment (none, greedy, CSP), comparisons 1 (batch) and 4 |
| `ga.py` | Genetic Algorithm and its comparison |
| `arrivals.py` | Random cars (Poisson arrivals, car types, stay times) |
| `simulation.py` | The tick loop: gate, allocation, movement, conflicts, rogue drivers |
| `metrics.py` | Counters and the summary numbers |
| `experiments.py` | The comparisons on many seeds, CSV output |
| `graphs.py` | PNG charts from the CSV files |
| `main.py` | Command line interface |
| `test_simulation.py` | Tests (no two cars in one cell, no slot given twice, same seed = same run, no gridlock ...) |
| `requirements.txt` | The packages to install |
| `results/` | CSV files and `results/graphs/` charts made by the experiments |

## Experiments

Every comparison runs on 30 seeds. All methods get exactly the same traffic for a given seed. The numbers below are
averages over the 30 seeds; the CSV files also hold the standard deviations.

**1. No system vs greedy vs CSP** (3000 ticks, rate 0.22)

| Method | Conflicts per 100 cars | Wasted distance | Avg time to park (ticks) |
|---|---|---|---|
| No system | 296 | 33,695 | 77 |
| Greedy | 93 | 14,039 | 57 |
| CSP | 4.0 | 321 | 56 |

Conflicts per 100 cars can be above 100 for "no system": a driver whose chosen slot is taken picks another one,
and this can happen several times for the same car, and every time counts as one conflict.

**2 and 3. Routing** (average over 30 sets of 50 routes): A* expands about 75 nodes, BFS and UCS about 167, and all
three find the same route cost (24.6). With the heuristics: Manhattan 75 nodes, Euclidean 85, zero 167.
BFS and UCS expand the same nodes because every step costs 1 in this lot.

**4. CSP solvers** (60 waiting cars): backtracking needs about 17,400 nodes and solves only 17 % of the batches inside
its node limit. MRV needs about 62 nodes and solves 100 %. Forward checking does not save more nodes than MRV on our
batches (62 vs 62) and is a little slower.

**5. Arrival rates** (CSP, 5000 ticks): average time to park grows from 17 ticks (rate 0.07) to 252 ticks (rate 0.35
rush hour), and at the rush hour about 500 cars are turned away.

**6. Rogue drivers:** conflicts per 100 cars are 0 (0 % rogue), 4.0 (5 %) and 11.8 (15 %).

**7. Lot size:** allocation time per window is 0.014 ms (80 slots), 0.016 ms (160) and 0.022 ms (320); the arrival rate
grows with the lot so each lot gets the same traffic per slot.

**8. Slot ranking:** "drive only" and "drive + walk" give almost the same distances (walk 9.72 vs 9.68).

**9. Genetic Algorithm (stretch):** with 10, 20 and 50 cars arriving together, CSP and the GA both reach 0 clashes.
The GA is not better: its route cost is slightly higher for 50 cars (1404 vs 1352) and it is about 3 to 5 times
slower than the CSP.

Correctness checks (they pass): A* cost equals UCS cost on every tested route, and the CSP never gives one slot to
two cars (1000 random batches, all 3 modes).

## Limits (honest notes)

- Cars on a two-way lane pass each other in separate lanes. They do not block and re-route around a stopped car
  (congestion-aware A* is not built).
- Forward checking gave no extra node saving over MRV on our test batches.
- Time is counted in ticks (1 tick = 1 cell of driving), not in real seconds.

## Use of AI tools

AI tools are allowed in this course. We used an AI assistant (Claude) to help write and test the code, and to explain
the algorithms and Pygame. The group lead integrated the parts, ran the experiments, and checked the results.
Every member can explain the algorithms they own.