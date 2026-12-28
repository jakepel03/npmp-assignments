"""Two interpretations of the same validated tree: ideal logic and Antimony."""
from copy import deepcopy
from pathlib import Path

from .simulation import ALPHABET, CODES, reachability
from .genome import EXTERNAL, INTERMEDIATES, LEAVES, OUTPUTS, RAILS, MODELS, validate


def _logical(node, values):
    # Evaluates an expression tree using current ideal Boolean values
    op, x, *rest = node
    if op == "ACTIVATE":
        return values[x]
    if op == "REPRESS":
        return not values[x]
    a = _logical(x, values)
    b = _logical(rest[0], values)
    return a and b if op == "AND" else a or b


def boolean_step(genome):
    """Compile the ideal transition function. Never consult the manual transition logic."""
    validate(genome)
    genes = deepcopy(genome["genes"])

    def step(code, symbol):
        # Calculates the next state for a given current state and input
        if len(code) != 3 or set(code) - set("01") or symbol not in tuple(ALPHABET):
            raise ValueError("Expected a three-bit state and one of -, A, B")
        values = {"A": symbol == "A", "B": symbol == "B"}
        for rail, bit in zip(("A", "B", "Done"), code):
            values["q" + rail] = bit == "1"
            values["qc" + rail] = bit == "0"
        for name in INTERMEDIATES:
            # Evaluate the trees of X1 and X2 based on the current values
            if name in genes:
                values[name] = _logical(genes[name], values)
        # Next state is returned (dA, dB, dDone)
        return "".join(str(int(_logical(genes[name], values))) for name in OUTPUTS)

    return step


def boolean_checks(genome):
    step = boolean_step(genome)
    # Reachability() evaluates all eight possible state codes with each
    # of the three possible inputs (returns 24 dictionaries describing each transition)
    edges = list(reachability(step))
    reachable = {}
    for start in sorted({edge["code"] for edge in edges}):
        # calculate dictionary which describes reachability from every possible state
        rows = reachability(step, start)
        reachable[start] = sorted({row["code"] for row in rows if row["reachable"]})
    valid = [e for e in edges if e["state"] != "invalid"]
    # if all transitions are correct, matches should be 15
    matches = sum(e["matches"] for e in valid)
    return dict(edges=edges, reachable=reachable, matches=matches,
                passed=(matches == 15 and all(e["stays_valid"] for e in valid)
                        and set(reachable["000"]) == set(CODES.values())))


def _expression(node, complement=False):
    """Translate a tree recursively. For OR, multiply the complements of its children."""
    op, x, *rest = node
    if op in LEAVES:
        positive = op == "ACTIVATE"
        k = "K_activation" if positive else "K_repression"
        if x in EXTERNAL:
            k = "K_input"
        elif x in RAILS:
            k = "qHalf*" + k
        func = "activate" if positive != complement else "repress"
        return f"{func}({x},{k})"

    # AND is a product. For OR, multiply inactive fractions and complement once.
    # This preserves repeated leaves and never substitutes an intermediate's tree.
    is_or = op == "OR"
    product = _expression(x, is_or) + "*" + _expression(rest[0], is_or)
    return f"(1-{product})" if is_or != complement else product


def antimony_source(genome, template=MODELS / "manual_detector.ant"):
    """Replace only the manual regulatory block of the fixed DFF detector."""
    validate(genome)
    # The whole template model is stored into a string called text
    text = Path(template).read_text(encoding="utf-8")
    begin = "  // Manual next-state logic."
    end = "  // State decoder."
    if text.count(begin) != 1 or text.count(end) != 1 or text.index(begin) >= text.index(end):
        raise ValueError("Cannot identify a unique regulatory block in the DFF template")
    genes = genome["genes"]
    lines = ["  // Generated regulatory functions. Each active gene has its own ODE.",
             "  // X1 and X2, when present, are scaled concentrations. Time is in seconds."]
    for name in ("gateTime", "drive", "K_input", "K_activation", "K_repression"):
        lines.append(f"  {name} = {genome['parameters'][name]};")
    # Keep the template's ordering of initial values and derivatives for replay.
    for name in OUTPUTS + INTERMEDIATES:
        if name in genes:
            lines.append(f"  {name} = 0;")
    for name in ("dA", "dB", "X1", "X2", "dDone"):
        if name in genes:
            lines.append(f"  {name}' = (drive*{_expression(genes[name])} - {name})/gateTime;")
    return text[:text.index(begin)] + "\n".join(lines) + "\n\n" + text[text.index(end):]
