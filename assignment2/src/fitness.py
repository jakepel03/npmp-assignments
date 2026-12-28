"""Evaluate the 15 transitions first. Only promising designs enter the noise screen."""
from dataclasses import dataclass
import random

from .genome import validate
from .simulation import ALPHABET, CODES, KINETICS, TABLE, Detector, trial
from .translate import antimony_source

# Specifies how many correct transitions a candidate must achieve before we perform
# robustness testing
PROMOTE = 12
# Random seed used to generate our robustness test conditions
PANEL_SEED = 21037


def noise_panel(size=20):
    """Generates kinetic perturbations used during fitness evaluation."""
    if size not in (20, 100):
        raise ValueError("Choose 20 or 100 trials")

    # Each block contains 20 tests (we introduced the larger panel after discovering
    # that many parameter-only candidates achieved perfect scores on the original 20
    # tests)
    for block in range(size // 20):
        rng = random.Random(PANEL_SEED + block)
        for noise in (.1, .2):
            for word in ("AB", "BA"):
                for _ in range(5):
                    # we independently draw a random multipler for each of the 
                    # 42 kinetic parameters
                    factors = {k: rng.uniform(1 - noise, 1 + noise) for k in KINETICS}
                    yield word, factors


@dataclass(frozen=True)
class Score:
    # data structure containing all the measurements for one candidate
    
    # correct transitions (max 15)
    correct: int
    # successful robustness trials
    robust: int | None
    # structural complexity penalty
    penalty: float
    # number of successfully prepared states
    prepared_states: int
    # number of matching memory bits
    correct_bits: int
    # number of numerical simulation failures
    solver_errors: int
    # fitness function version
    fitness: str = "original"

    @property
    def partial(self):
        # Introduced in fitness function V1
        # Weights of 4/9, 3/9 and 2/9 for transitions, matching bits and prepared states.
        return (4 * self.correct + self.correct_bits + 6 * self.prepared_states) / 135

    @property
    def rank(self):
        """Python compares tuples left to right. Higher is better."""
        # Complexity only breaks ties between fully correct detectors.
        if self.correct == 15:
            return (15, self.robust, -self.penalty)
        if self.fitness == "v1":
            if self.correct < PROMOTE:
                # Below 12 correct transitions, candidates are ranked
                # entirely by partial credit
                return (0, self.partial, 0)
            return (self.correct, self.partial, self.robust)
        # The original fitness prioritizes complete transitions
        return (self.correct, self.robust if self.robust is not None else -1, 0)


def score(genome, *, fitness="original", panel_size=20):
    """Prepare each starting state from scratch before checking each input."""
    detector = Detector(antimony_source(genome))

    # Initializing the counters
    correct = matches = errors = 0
    prepared = set()
    
    for state in TABLE:
        for symbol in ALPHABET:
            result = trial(detector, symbol, state)
            
            if result["failure"] == "solver":
                errors += 1
                continue
            if result["failure"] == "preparation":
                continue
            # state was successfully prepared and the simulation produced
            # usable results
            prepared.add(state)
            correct += result["passed"]
            target = CODES[result["expected"]]
            # bit wise we check how close the returned state was to the target state
            # contributes to the partial credit calculation
            matches += sum(a == b for a, b in zip(result["bits"], target))

    # Robustness testing
    robust = None
    if correct >= PROMOTE:
        robust = 0
        for word, factors in noise_panel(panel_size):
            result = trial(detector, word, test="kinetic", factors=factors)
            robust += result["passed"]
            # numerical solver failure is counted as a failed robustness trial
            errors += result["failure"] == "solver"

    return Score(correct, robust, validate(genome)["penalty"], len(prepared), matches, errors, fitness)
