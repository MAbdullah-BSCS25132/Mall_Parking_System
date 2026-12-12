import random
import time

from csp import assign_csp, assign_greedy, count_clashes, total_cost, make_lot_domains


CLASH_PENALTY = 1000


def assign_ga(domains, rng, pop_size=60, generations=300, mutation_rate=0.05):

    t0 = time.perf_counter()

    assignment = {car: None for car in domains}
    cars = [car for car in domains if domains[car]]

    if not cars:
        return assignment, {"time": 0.0, "cost": 0, "clashes": 0, "generations": 0}

    def random_chromosome():
        return [rng.randrange(len(domains[car])) for car in cars]

    def fitness(chromosome):

        cost = 0
        used = set()
        clashes = 0

        for car, gene in zip(cars, chromosome):
            slot, slot_cost = domains[car][gene]
            cost += slot_cost

            if slot in used:
                clashes += 1

            used.add(slot)

        return cost + CLASH_PENALTY * clashes


    def tournament(scored):

        contestants = rng.sample(scored, min(3, len(scored)))

        return min(contestants, key=lambda pair: pair[0])[1]


    def crossover(parent1, parent2):

        if len(parent1) < 2:
            return parent1[:]

        cut = rng.randrange(1, len(parent1))

        return parent1[:cut] + parent2[cut:]


    def mutate(chromosome):

        for i, car in enumerate(cars):
            if rng.random() < mutation_rate:
                chromosome[i] = rng.randrange(len(domains[car]))

        return chromosome

    population = [random_chromosome() for _ in range(pop_size - 1)] + [[0] * len(cars)]

    for _generation in range(generations):

        scored = sorted(((fitness(ch), ch) for ch in population), key=lambda pair: pair[0])
        new_population = [scored[0][1], scored[1][1]] if len(scored) > 1 else [scored[0][1]]

        while len(new_population) < pop_size:
            child = crossover(tournament(scored), tournament(scored))
            new_population.append(mutate(child))

        population = new_population

    best = min(population, key=fitness)

    for car, gene in zip(cars, best):
        assignment[car] = domains[car][gene][0]

    return assignment, {"time": time.perf_counter() - t0,
                        "cost": total_cost(assignment, domains),
                        "clashes": count_clashes(assignment),
                        "generations": generations}


def compare_ga(seed=1, sizes=(10, 20, 50), occupancy=0.3, top_k=60):

    results = {}

    for n_cars in sizes:

        domains = make_lot_domains(n_cars, random.Random(seed * 1000 + n_cars), occupancy=occupancy, top_k=top_k)

        t0 = time.perf_counter()
        greedy = assign_greedy(domains)
        greedy_time = time.perf_counter() - t0

        csp, csp_stats = assign_csp(domains, optimize=True)
        ga, ga_stats = assign_ga(domains, random.Random(seed))

        results[n_cars] = {
            "greedy": {"cost": total_cost(greedy, domains), "clashes": count_clashes(greedy), "parked": _parked(greedy), "time": greedy_time},
            "csp": {"cost": total_cost(csp, domains), "clashes": count_clashes(csp), "parked": _parked(csp), "time": csp_stats["time"]},
            "ga": {"cost": ga_stats["cost"], "clashes": ga_stats["clashes"], "parked": _parked(ga), "time": ga_stats["time"]},
        }

    return results


def _parked(assignment):

    return sum(1 for slot in assignment.values() if slot is not None)


if __name__ == "__main__":

    print("=== Stretch: greedy vs CSP vs Genetic Algorithm ===")

    for n_cars, methods in compare_ga().items():

        for name, r in methods.items():

            print(f"  {n_cars:2d} cars  {name:6s} total cost={r['cost']:7.1f}  " f"clashes={r['clashes']:2d}  parked={r['parked']:2d}  time={r['time'] * 1000:8.2f} ms")
