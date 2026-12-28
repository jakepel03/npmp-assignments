"""Run one experiment with python -m src.genetic_algorithm --mode seeded --seed 21002."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
import json
from pathlib import Path
import random
from statistics import mean
from time import perf_counter

from .fitness import score
from .genome import ROOT, identities, serialize
from .operators import MODES, initial_population
from .outputs import plot, save
from .selection import next_population
from .translate import antimony_source


def evaluate_population(population, cache, evaluate, pool):
    """Simulate each new genome once. If a genome reappers later with the same
    identification, it is already cached."""
    keys = [identities(g)[1] for g in population]
    missing = {}
    
    for key, genome in zip(keys, population):
        if key not in cache:
            missing.setdefault(key, genome)
    
    results = pool.map(evaluate, missing.values())
    cache.update(zip(missing, results, strict=True))
    
    return [cache[key] for key in keys]


def run(folder, mode, seed, fitness, panel_size, limit, patience, workers):
    
    folder.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    rng = random.Random(seed)
    
    population = initial_population(rng, mode=mode)
    evaluate = partial(score, fitness=fitness, panel_size=panel_size)
    cache = {}
    history = []
    best = None

    # Simulation workers never draw random parents. Selection uses only the main RNG.
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for generation in range(limit):
            
            scores = evaluate_population(population, cache, evaluate, pool)
            leader = max(range(len(scores)), key=lambda i: scores[i].rank)
            # Score of the best candidate in the current generation
            current = scores[leader]
            
            if best is None or current.rank > best.rank:
                best = current
                winner = population[leader]
                last_change = generation

            history.append(dict(
                generation=generation, best_index=leader,
                correct=current.correct, robust=current.robust, penalty=current.penalty,
                mean_correct=mean(s.correct for s in scores),
                max_correct=max(s.correct for s in scores),
                fully_correct=sum(s.correct == 15 for s in scores),
                screened=sum(s.robust is not None for s in scores),
                tied_for_first=sum(s.rank == current.rank for s in scores),
                distinct_trees=len({identities(g)[0] for g in population}),
                prepared_states=current.prepared_states, correct_bits=current.correct_bits,
                partial=current.partial if fitness == "v1" else None,
            ))

            save(folder / "generations.csv", history)
            (folder / f"leader_{generation}.json").write_text(serialize(population[leader]), encoding="utf-8")
            screen = "skipped" if current.robust is None else f"{current.robust}/{panel_size}"
            print(f"Generation {generation} | {current.correct}/15 | robustness {screen} "
                  f"| {len(cache)} distinct genomes", flush=True)

            if generation - last_change >= patience or generation + 1 == limit:
                # Early stopping if we have 15 consecutive generations without an
                # improvement
                break
            
            population = next_population(population, scores, rng, mode)

    # Fitness is a tuple, so show its components on the same timeline.
    plot(folder / "progress.png", f"Search progress for {mode}, seed {seed}", "Generation",
        range(len(history)), {
            "Correct": [r["correct"] / 15 for r in history],
            "Robust": [r["robust"] / panel_size if r["robust"] is not None else None for r in history],
            "Penalty": [r["penalty"] for r in history],
            "Distinct trees": [r["distinct_trees"] / len(population) for r in history],
            "Partial score": [r["partial"] for r in history],
        }
    )
    
    (folder / "best.json").write_text(serialize(winner), encoding="utf-8")
    (folder / "best.ant").write_text(antimony_source(winner), encoding="utf-8")
    
    report = dict(mode=mode, seed=seed, panel_size=panel_size, limit=limit, patience=patience,
                  generations=len(history), winner_generation=last_change, **asdict(best),
                  simulations=sum(15 + (panel_size if s.robust is not None else 0) for s in cache.values()),
                  solver_errors_total=sum(s.solver_errors for s in cache.values()),
                  seconds=round(perf_counter() - start, 2))
    
    (folder / "run.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    
    print(f"Winner saved in {folder}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, default="seeded")
    parser.add_argument("--seed", type=int, default=21002)
    parser.add_argument("--fitness", choices=("original", "v1"), default="original")
    parser.add_argument("--panel-size", type=int, choices=(20, 100), default=20)
    parser.add_argument("--limit", type=int, default=100, help="Populations including generation zero")
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    
    if min(args.limit, args.patience, args.workers) < 1:
        parser.error("Limit, patience and workers must be positive")
    
    name = f"{args.mode}_{args.seed}_{args.fitness}_{args.panel_size}"
    
    run(args.out or ROOT / "runs" / name, args.mode, args.seed, args.fitness,
        args.panel_size, args.limit, args.patience, args.workers)
