import random
import time


def assign_none(domains, rng):

    assignment = {car: None for car in domains}
    taken = set()

    conflicts = 0
    waiting = list(domains)

    while waiting:

        wants = {}

        for car in waiting:
            for slot, cost in domains[car]:
                if slot not in taken:
                    wants.setdefault(slot, []).append((cost, rng.random(), car))
                    break

        waiting = []

        for slot, drivers in wants.items():

            drivers.sort()

            winner = drivers[0][2]
            assignment[winner] = slot
            taken.add(slot)

            for _cost, _tie, loser in drivers[1:]:
                conflicts += 1
                waiting.append(loser)


    return assignment, conflicts


def assign_greedy(domains):

    assignment = {}

    for car, options in domains.items():

        if options:
            assignment[car] = options[0][0]
        else:
            assignment[car] = None


    return assignment


def count_clashes(assignment):

    seen = set()
    clashes = 0

    for slot in assignment.values():

        if slot is None:
            continue

        if slot in seen:
            clashes += 1

        seen.add(slot)


    return clashes


def total_cost(assignment, domains):

    total = 0

    for car, slot in assignment.items():

        for option_slot, cost in domains[car]:

            if option_slot == slot:
                total += cost
                break


    return total


def assign_csp(domains, mrv=True, forward_checking=True, optimize=False, max_nodes=20000):

    t0 = time.perf_counter()

    assignment = {car: None for car in domains}
    cars = [car for car in domains if domains[car]]

    doms = {car: list(domains[car]) for car in cars}

    every_slot = {slot for car in cars for slot, _cost in doms[car]}

    nodes = 0
    solution = None

    if len(every_slot) >= len(cars):
        solution, nodes = _backtracking_search(doms, mrv, forward_checking, optimize, max_nodes, allow_wait=False)

    if solution is None:
        solution, more_nodes = _backtracking_search(doms, mrv, forward_checking, False, max_nodes, allow_wait=True)
        nodes += more_nodes

    assignment.update(solution)
    complete = all(slot is not None for slot in assignment.values())

    return assignment, {"nodes": nodes, "time": time.perf_counter() - t0, "complete": complete}


def _backtracking_search(domains, mrv, forward_checking, optimize, max_nodes, allow_wait):

    cars = list(domains)
    best = {"assignment": None, "cost": float("inf")}
    counter = {"nodes": 0}

    def choose_car(assignment, current_domains):

        unassigned = [car for car in cars if car not in assignment]

        if not mrv:
            return unassigned[0]

        used = set(assignment.values())

        return min(unassigned, key=lambda car: sum(1 for slot, _cost in current_domains[car] if slot not in used))

    def backtrack(assignment, cost_so_far, current_domains):

        counter["nodes"] += 1

        if counter["nodes"] > max_nodes:
            return True

        if optimize and cost_so_far >= best["cost"]:
            return False

        if len(assignment) == len(cars):
            best["assignment"] = dict(assignment)
            best["cost"] = cost_so_far
            return not optimize

        car = choose_car(assignment, current_domains)
        used = set(assignment.values())
        options = [(slot, cost) for slot, cost in current_domains[car] if slot not in used]

        if allow_wait:
            options.append((None, 0))

        for slot, cost in options:
            assignment[car] = slot
            next_domains = current_domains
            dead_end = False

            if forward_checking and slot is not None:
                next_domains = {}

                for other in cars:
                    if other in assignment:
                        next_domains[other] = current_domains[other]
                    else:
                        next_domains[other] = [(s, c) for s, c in current_domains[other] if s != slot]

                        if not next_domains[other] and not allow_wait:
                            dead_end = True

            if not dead_end:
                if backtrack(assignment, cost_so_far + cost, next_domains):
                    return True

            del assignment[car]

        return False

    backtrack({}, 0, domains)

    return best["assignment"], counter["nodes"]


def make_random_domains(n_cars, rng, extra_slots=None, min_size=2, max_size=5):

    if extra_slots is None:
        extra_slots = max(2, n_cars // 10)

    pool = [("slot", i) for i in range(max(1, n_cars + extra_slots))]
    rng.shuffle(pool)

    domains = {}

    for car in range(n_cars):

        size = min(rng.randint(min_size, max_size), len(pool))
        options = set(rng.sample(pool, size))

        if car < len(pool):
            options.add(pool[car])

        domains[car] = sorted(((slot, rng.randint(1, 30)) for slot in sorted(options)), key=lambda option: option[1])

    return domains


def make_lot_domains(n_cars, rng, slot_cols=20, occupancy=0.5, top_k=10):

    from lot import Lot
    from search import rank_slots

    lot = Lot(slot_cols)

    for slot in list(lot.slots):
        if rng.random() < occupancy:
            lot.set_state(slot, "occupied")

    ranking = {t: rank_slots(lot, t) for t in ("standard", "ev", "accessible")}

    domains = {}

    for car in range(n_cars):
        car_type = rng.choices(["standard", "ev", "accessible"], [88, 7, 5])[0]
        domains[car] = ranking[car_type][:top_k]

    return domains


def is_valid(assignment, domains):

    if count_clashes(assignment) > 0:
        return False

    for car, slot in assignment.items():
        if slot is not None and slot not in [s for s, _c in domains[car]]:
            return False

    return True


CSP_MODES = {"bt": (False, False), "mrv": (True, False), "mrv_fc": (True, True)}


def test_never_double_booked(n_batches=1000, seed=0):

    rng = random.Random(seed)

    for _ in range(n_batches):
        n_cars = rng.randint(1, 12)

        if rng.random() < 0.5:
            domains = make_random_domains(n_cars, rng)
        else:
            domains = make_random_domains(n_cars, rng, extra_slots=-(n_cars // 3))

        for mrv, fc in CSP_MODES.values():
            assignment, _stats = assign_csp(domains, mrv, fc)
            assert is_valid(assignment, domains)

    print(f"PASS  assign_csp never gave one slot to two cars ({n_batches} random batches, 3 modes)")


def test_modes_same_validity(n_batches=300, seed=1):

    rng = random.Random(seed)

    for _ in range(n_batches):
        domains = make_random_domains(rng.randint(1, 15), rng)

        results = [assign_csp(domains, mrv, fc, max_nodes=10**6)[1]["complete"] for mrv, fc in CSP_MODES.values()]

        assert results == [True, True, True], results

    print(f"PASS  all three CSP modes found a full valid answer ({n_batches} solvable batches)")


def test_worked_example():

    s1, s2, s3 = (1, 1), (1, 2), (1, 3)

    domains = {"A": [(s1, 10), (s2, 14), (s3, 20)],
               "B": [(s1, 11), (s2, 12), (s3, 18)],
               "C": [(s1, 10), (s2, 25), (s3, 30)]}

    assignment, _ = assign_csp(domains, optimize=True)

    assert total_cost(assignment, domains) == 42, assignment
    assert assignment == {"A": s2, "B": s3, "C": s1}

    print("PASS  worked example from the manual: A-S2, B-S3, C-S1, total cost 42")


def compare_allocators(seed=1, n_cars=20, occupancy=0.5, slot_cols=20):

    rng = random.Random(seed)
    domains = make_lot_domains(n_cars, rng, slot_cols, occupancy)

    none_assignment, none_conflicts = assign_none(domains, random.Random(seed))
    greedy_assignment = assign_greedy(domains)
    csp_assignment, csp_stats = assign_csp(domains)

    return {
        "none": {"conflicts": none_conflicts, "total_cost": total_cost(none_assignment, domains)},
        "greedy": {"conflicts": count_clashes(greedy_assignment), "total_cost": total_cost(greedy_assignment, domains)},
        "csp": {"conflicts": count_clashes(csp_assignment), "total_cost": total_cost(csp_assignment, domains), "nodes": csp_stats["nodes"]},
    }


def compare_solvers(seed=1, sizes=(10, 30, 60)):

    results = {}

    for n_cars in sizes:
        domains = make_random_domains(n_cars, random.Random(seed * 1000 + n_cars))
        results[n_cars] = {}

        for mode, (mrv, fc) in CSP_MODES.items():
            _assignment, stats = assign_csp(domains, mrv, fc)
            results[n_cars][mode] = stats

    return results


if __name__ == "__main__":

    print("=== Tests ===")

    test_worked_example()
    test_never_double_booked()
    test_modes_same_validity()

    print("\n--- Comparison 1: none vs greedy vs CSP (20 cars, half-full lot) ---")

    for name, r in compare_allocators().items():
        print(f"  {name:6s} conflicts={r['conflicts']:3d}  total cost={r['total_cost']:.1f}")

    print("\n--- Comparison 4: backtracking vs MRV vs MRV+FC ---")

    for n_cars, modes in compare_solvers().items():
        for mode, s in modes.items():
            print(f"  {n_cars:2d} cars  {mode:7s} nodes={s['nodes']:6d}  "
                  f"time={s['time'] * 1000:8.2f} ms  complete={s['complete']}")
