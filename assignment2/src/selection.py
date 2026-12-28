"""Tournament selection with replacement, elitism and independent variation."""
from copy import deepcopy

from .operators import crossover, mutate

# Number of best candidates transferred directly
ELITES = 2
# Number of candidates competing during parent selection
TOURNAMENT_SIZE = 3
# Probability of crossover per parent pair
CROSSOVER_PROBABILITY = .8
# Probability of mutation per offspring
MUTATION_PROBABILITY = .2


def tournament(scores, rng):
    """Return the index of the highest-ranked of three random draws."""
    indices = [rng.randrange(len(scores)) for _ in range(TOURNAMENT_SIZE)]
    return max(indices, key=lambda i: scores[i].rank)


def next_population(population, scores, rng, mode):
    # Shuffle before sorting so equal scores get equal chances at elite positions.
    
    # List of all candidate indices
    order = list(range(len(population)))
    # Shuffling randomizes the ordering of candidates with identical fitness rankings
    rng.shuffle(order)
    
    order.sort(key=lambda i: scores[i].rank, reverse=True)
    children = [deepcopy(population[i]) for i in order[:ELITES]]

    while len(children) < len(population):
        first = population[tournament(scores, rng)]
        second = population[tournament(scores, rng)]
        
        if rng.random() < CROSSOVER_PROBABILITY:
            # 80% probability to apply crossover
            pair = crossover(first, second, rng, mode=mode)
        else:
            pair = (deepcopy(first), deepcopy(second))

        for child in pair:
            if rng.random() < MUTATION_PROBABILITY:
                child = mutate(child, rng, mode=mode)
            children.append(child)
            if len(children) == len(population):
                break
    
    return children
