"""One simulator and one independent state table for all three models."""
from itertools import product

import antimony
import numpy as np
import roadrunner

# Default duration of one input slot in seconds
SLOT = 6000
# Default interval between recorded simulation samples
STEP = 20
ALPHABET = "-AB"
# Columns correspond to silence, A, B. The last two states are absorbing.
TABLE = {
    "S1": ("S1", "S2", "S3"),
    "S2": ("S2", "S2", "S4"),
    "S3": ("S3", "S5", "S3"),
    "S4": ("S4", "S4", "S4"),
    "S5": ("S5", "S5", "S5"),
}
# CODES pairs state names with their corresponding binary codes
CODES = dict(zip(TABLE, ("000", "100", "010", "101", "011")))
# For preparing the circuit
HISTORY = dict(zip(TABLE, ("--", "A-", "B-", "AB", "BA")))
CELLS = {"firstA": "A", "firstB": "B", "complete": "Done"}

# Generates the names of all parameters that we perturb during kinetic
# robustness testing (for each flip flop we have four production rates,
# two degradation rate constants and seven concentration thresholds)
# + 3 shared regulatory parameters = 42 parameters
KINETICS = [
    f"{cell}_{key}{n}" for cell in CELLS
    for key, count in (("alpha", 4), ("delta", 2), ("Kd", 7))
    for n in range(1, count + 1)
] + ["drive", "gateTime", "qHalf"]


def reference(state, word):
    """Expected state after each input, independent of the model being tested."""
    for symbol in word:
        state = TABLE[state][ALPHABET.index(symbol)]
        yield state


def reachability(step, start="000"):
    """Explore the ideal three-bit machine until no new code is reachable."""
    
    # codes contain all eight state codes
    codes = ["".join(bits) for bits in product("01", repeat=3)]
    # calculates transitions for silence, A and B
    edges = {(code, s): step(code, s) for code in codes for s in ALPHABET}

    # find all reachable states by applying every possible input to every seen state
    seen = {start}
    while True:
        expanded = seen | {edges[c, s] for c in seen for s in ALPHABET}
        if expanded == seen:
            break
        seen = expanded

    # states is just a reversed CODES ("000": "S1")
    # dest is calculated from the candidate genome
    # expected is the ground truth
    states = {code: state for state, code in CODES.items()}
    for (code, symbol), dest in edges.items():
        state = states.get(code)
        expected = CODES[next(reference(state, symbol))] if state else ""
        # dictionary describes each transition
        yield dict(code=code, state=state or "invalid", symbol=symbol, next_code=dest,
                   reachable=code in seen, expected_code=expected,
                   matches=(dest == expected) if state else "", stays_valid=dest in states)


def inputs(word, period=SLOT, offset=0, amplitude=1, width=1800):
    """A pulse begins one sixth of a slot after its boundary."""
    if not 1 <= len(word) <= 5 or not 0 < width < period or amplitude < 0:
        raise ValueError("Invalid input schedule")
    # We set A2 and B2 to 0 since in the original model we set those values
    params = {"width": width, "A2": 0, "B2": 0}
    for i, symbol in enumerate(word, 1):
        start = (i - 1) * period + period / 6 + offset
        if start <= 0 or symbol not in ALPHABET:
            raise ValueError("Invalid start or symbol")
        params[f"start{i}"] = start
        for letter in "AB":
            params[f"{letter}{i}"] = amplitude if symbol == letter else 0
    return params


def compile_model(source):
    # source is the whole Antimony model as a string
    source = source.rsplit("end", 1)[0]
    
    for i in range(3, 6):
        # generate events for slots 3, 4 and 5 (if inputs are unused the
        # start time is so huge that it is outside our simulation and the values
        # of inpulses are zero by default)
        source += f"""
        start{i} = {1000000*i}; A{i} = 0; B{i} = 0;
        at (time >= start{i}): A = A{i}, B = B{i};
        at (time >= start{i}+width): A = 0, B = 0;
        """
    
    antimony.clearPreviousLoads()
    if antimony.loadAntimonyString(source + "\nend") < 0:
        raise ValueError(antimony.getLastError())

    # we return a RoadRunner object capable of numerically solving the model's 
    # differential equations
    return roadrunner.RoadRunner(antimony.getSBMLString(antimony.getMainModuleName()))


class SolverFailure(Exception):
    """A failed solve gives no usable state measurement."""


class Detector:
    def __init__(self, source, *, dna=False):
        self.dna = dna
        self.model = compile_model(source)
        # limits the maximum step taken by the numerical solver
        self.model.integrator.maximum_time_step = STEP
        # which parameters we vary during robustness testing
        self.keys = ["k"] if dna else KINETICS
        # store original values of the parameters we perturb
        self.nominal = {k: float(self.model[k]) for k in self.keys}
        # variables we want RoadRunner to record during simulation
        self.columns = ["time", "A", "B", *TABLE, "detected"]
        if not dna:
            self.columns += "clk dataA dataB dataDone qA qB qDone qcA qcB qcDone".split()

    def simulate(self, pulses, stop, *, initial="S1", speed=1, factors=None):
        """Reset before every trial. Apply noise relative to this model's own parameters."""
        model = self.model
        model.resetAll()
        params = self.nominal.copy()
        
        for key, factor in (factors or {}).items():
            params[key] *= factor
        for key, value in (pulses | params).items():
            model[key] = value

        if self.dna:
            for state in TABLE:
                model[state] = float(state == initial)
        else:
            if initial != "S1":
                raise ValueError("Prepare flip-flops from S1 using a history")
            model["useRing"] = 1
            model["ringSpeed"] = speed
            for cell, rail in CELLS.items():
                model[cell + "_ac"] = params[cell + "_alpha2"] / params[cell + "_delta1"]
                model["qc" + rail] = params[cell + "_Kd7"]

        try:
            values = np.asarray(
                model.simulate(
                    0, 
                    stop, 
                    round(stop / STEP) + 1, 
                    self.columns
                )
            ).copy()
        except RuntimeError as err:
            raise SolverFailure(str(err)) from err

        # Check if all values are finite and simulation reached the requested end time
        if not np.isfinite(values).all() or abs(values[-1, 0] - stop) > .001:
            raise SolverFailure("Nonfinite or incomplete trajectory")
        # RoadRunner returns a two-dimensional array with one row per time point
        # and one column per recorder variable
        return dict(zip(self.columns, values.T))


def evaluate(trace, i, expected):
    """Require one correct decoder, the correct memory bits and the correct AB flag."""
    active = [s for s in TABLE if trace[s][i] > .5]
    # if multiple states exceed the threshold or none do, we set ambiguous
    decoded = active[0] if len(active) == 1 else "ambiguous"
    
    # for the dna model, bits remains an empty string
    bits = ""
    if "qA" in trace:
        # concentrations above 50 nM are logical 1
        bits = "".join(str(int(trace[q][i] > 50)) for q in ("qA", "qB", "qDone"))
    
    detected = bool(trace["detected"][i] > .5)
    state_ok = decoded == expected and (not bits or bits == CODES[expected])
    
    return dict(expected=expected, decoded=decoded, bits=bits, state_ok=state_ok,
                invalid=bool(bits) and bits not in CODES.values(),
                fp=detected and expected != "S4", fn=not detected and expected == "S4",
                passed=state_ok and detected == (expected == "S4"))


def measured_period(trace):
    """Interpolate rising crossings of the slave's high clock threshold."""
    clk, t = trace["clk"], trace["time"]
    # i are indices where we have rising clock edges
    i = np.flatnonzero((clk[:-1] < 14.6698) & (clk[1:] >= 14.6698))
    if len(i) < 2:
        raise SolverFailure("Fewer than two rising clock edges")
   
   # interpolated time of rising clock edges
    edges = t[i] + (14.6698 - clk[i]) * (t[i + 1] - t[i]) / (clk[i + 1] - clk[i])

    # we return the average period
    return float(np.mean(np.diff(edges)))


def trial(detector, word, state="S1", *, test="functional", period=SLOT, speed=1,
          factors=None, samples=None, **pulse):
    """Run one word. Functional trials must pass every slot, retention every sample."""
    check_history = test in ("functional", "retention")
    prefix = HISTORY[state] if check_history and not detector.dna else ""
    
    if test == "retention":
        word = "-" * 10
        # The simulator holds the inputs at zero after the last scheduled event.
        schedule = prefix or "--"
    else:
        schedule = prefix + word

    # Stress tests read AB or BA after an extra idle slot.
    slots = len(prefix) + len(word) if check_history else 3
    stop = 24000 if test == "offset" else slots * period
    # inital result dictionary
    row = dict(test=test, initial=state, word=word, passed=False, failure="")
    
    try:
        trace = detector.simulate(inputs(schedule, period, **pulse), stop,
                                  initial="S1" if prefix else state, speed=speed, factors=factors)
    except SolverFailure as error:
        return dict(row, failure="solver", error=str(error))

    # sample index at which the preparation finishes
    start = len(prefix) * SLOT // STEP

    # Check if preparation failed
    if check_history and not evaluate(trace, start, state)["passed"]:
        return dict(row, failure="preparation")
    
    if test == "retention":
        # every recorded sample from the end of preparation until the simulation
        # finishes must be in the same state
        checks = ((i, state) for i in range(start, len(trace["time"])))
    elif test == "functional":
        # we check the state at the end of each input slot
        checks = ((start + n * SLOT // STEP, s) for n, s in enumerate(reference(state, word), 1))
    else:
        # stress tests (we evaluate only the final sample)
        checks = [(-1, list(reference(state, word))[-1])]

    first_failure = None
    for i, expected in checks:
        result = evaluate(trace, i, expected)
        
        # Optionally record individual samples
        if samples is not None and check_history:
            elapsed = trace["time"][i] - trace["time"][start]
            samples.append(dict(test=test, initial=state, word=word, elapsed_s=elapsed, **result))
        
        if not result["passed"] and first_failure is None:
            first_failure = result

    # Sequence can fail even if the final state is correct
    row.update(first_failure or result)
    
    if first_failure:
        if row["invalid"]:
            row["failure"] = "invalid bits"
        elif row["state_ok"]:
            row["failure"] = "reporter"
        elif detector.dna or row["bits"] == CODES[row["expected"]]:
            row["failure"] = "decoder"
        else:
            row["failure"] = "memory"
    
    return row
