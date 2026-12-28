"""Run from the assignment folder with python -m src.validation."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
from time import perf_counter

from .genome import MODELS, ROOT, load
from .outputs import plot, save
from .simulation import ALPHABET, SLOT, TABLE, Detector, inputs, measured_period, trial
from .translate import antimony_source, boolean_checks

# Clock speed test constants
SPEEDS = (.25, .5, .75, 1, 1.25, 1.5, 2, 3, 4)
# Input pulse variation constants
SWEEPS = {
    "amplitude": [i / 20 for i in range(31)],
    "width": [60, 120, 300, 600, 900, 1200, 1800, 2400, 3000],
    "offset": range(0, 6001, 100),
}
VALIDATION_SEED = 31037
# From 0 to 30% perturbation
NOISE_LEVELS = (0, .05, .1, .2, .3)


def functional_tests(detector, samples):
    """For each state, generate sequences of length 1,2,3 and simulate
    the model on all possible sequences. For each state also perform a retention
    test. This adds up to 200 trial records per model."""
    for state in TABLE:
        for length in (1, 2, 3):
            for symbols in product(ALPHABET, repeat=length):
                yield trial(detector, "".join(symbols), state, samples=samples)
        yield trial(detector, "", state, test="retention", samples=samples)


def stress_tests(detector, periods):

    # Vary three properties of the input pulses
    for test, values in SWEEPS.items():
        for value in values:
            for word in ("AB", "BA"):
                result = trial(detector, word, test=test, **{test: value})
                yield dict(result, value=value)

    # Change the clock speed (18 trials per model)
    if not detector.dna:
        for speed, period in periods.items():
            for word in ("AB", "BA"):
                result = trial(detector, word, test="clock", speed=speed,
                               period=period, width=.3 * period)
                yield dict(result, value=speed)

    # Kinetic variations
    rng = random.Random(VALIDATION_SEED)
    for noise in NOISE_LEVELS:
        for word in ("AB", "BA"):
            for repeat in range(100 if noise else 1):
                # One trial per input order at zero noise, otherwise 100 trials per
                factors = {k: rng.uniform(1 - noise, 1 + noise) for k in detector.keys}
                result = trial(detector, word, test="kinetic", factors=factors)
                yield dict(result, value=noise, repeat=repeat + 1)


def summarize(name, rows, samples):
    groups = {
        "transitions": [r for r in rows if r["test"] == "functional" and len(r["word"]) == 1],
        "sequences": [r for r in rows if r["test"] == "functional"],
        "slot checks": [s for s in samples if s["test"] == "functional"],
        "retention": [r for r in rows if r["test"] == "retention"],
        "retention samples": [s for s in samples if s["test"] == "retention"],
    }
    
    for r in rows:
        if r["test"] in SWEEPS or r["test"] in ("kinetic", "clock"):
            key = r["test"]
            if key in ("kinetic", "clock"):
                key += f" {r['value']:g}"
            groups.setdefault(key, []).append(r)

    for test, group in groups.items():
        yield dict(model=name, test=test, total=len(group), passed=sum(r["passed"] for r in group),
                   false_positive=sum(r.get("fp", False) for r in group),
                   false_negative=sum(r.get("fn", False) for r in group),
                   invalid=sum(r.get("invalid", False) for r in group),
                   preparation_errors=sum(r.get("failure") == "preparation" for r in group),
                   solver_errors=sum(r.get("failure") == "solver" for r in group))


def validate_model(path, folder, periods, quick):
    
    name = path.stem
    dna = name == "dna_detector"
    source = path.read_text(encoding="utf-8")
    
    if not dna:
        genome = load(path.with_suffix(".json"))
        if name != "manual_detector" and source != antimony_source(genome):
            raise ValueError(f"{path} and its genome disagree")
        check = boolean_checks(genome)
        save(folder / f"{name}_boolean.csv", check["edges"])
        (folder / f"{name}_reachable.json").write_text(json.dumps(check["reachable"], indent=2),
                                                      encoding="utf-8")
        print(name, "Boolean verification:", check["passed"], "reachable:", check["reachable"]["000"])

    detector = Detector(source, dna=dna)
    samples = []
    rows = list(functional_tests(detector, samples))
    
    if not quick:
        rows.extend(stress_tests(detector, periods))
    
    save(folder / f"{name}_trials.csv", rows)
    save(folder / f"{name}_samples.csv", samples)
    
    counts = Counter(r["failure"] for r in rows if not r["passed"])
    print(name, len(rows), "simulations. Failures:", dict(counts), flush=True)
    return list(summarize(name, rows, samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="Only nominal, retention and Boolean tests")
    parser.add_argument("--candidate", type=Path, default=MODELS / "evolved_detector.ant")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    
    start = perf_counter()
    folder = args.out or ROOT / "runs" / ("quick" if args.quick else "validation")
    folder.mkdir(exist_ok=True, parents=True)
    
    manual = MODELS / "manual_detector.ant"
    periods = {}
    
    if not args.quick:
        # Calibrate on the manual clock once, then use the same pulse schedules for both.
        clock = Detector(manual.read_text(encoding="utf-8"))
        
        for speed in SPEEDS:
            trace = clock.simulate(inputs("--"), 5 * SLOT / speed, speed=speed)
            period = measured_period(trace)
            if abs(period * speed / SLOT - 1) > .002:
                # Check if the measured period is within 0.2% of the expected period
                raise ValueError("Unexpected clock period")
            periods[speed] = period
        
        save(folder / "periods.csv", [dict(speed=s, period_s=t) for s, t in periods.items()])

    summary = []
    rates = {}
    for path in (MODELS / "dna_detector.ant", manual, args.candidate):
        rows = validate_model(path, folder, periods, args.quick)
        summary.extend(rows)
        label = path.stem.removesuffix("_detector")
        rates[label] = [r["passed"] / r["total"] for r in rows if r["test"].startswith("kinetic ")]
    
    save(folder / "summary.csv", summary)
    
    if not args.quick:
        plot(folder / "kinetics.png", "AB and BA pass rates under kinetic variation",
             "Maximum parameter change in either direction (%)", [round(n * 100) for n in NOISE_LEVELS], rates)
    
    print(f"{len(periods)} clock calibrations. Total time {perf_counter()-start:.1f} s. Results in {folder}")


if __name__ == "__main__":
    main()
