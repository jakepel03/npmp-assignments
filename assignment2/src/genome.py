"""One tree per gene. For example, ["ACTIVATE", "A"] is a single leaf.
The root is at depth zero. Each enabled intermediate adds its own ODE.
"""
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
REFERENCE = MODELS / "manual_detector.json"

# Mandatory regulatory genes
OUTPUTS = ("dA", "dB", "dDone")
# Optinal regulatory genes
INTERMEDIATES = ("X1", "X2")
EXTERNAL = {"A", "B"}
# Memory outputs and their complementary signals
RAILS = {"qA", "qcA", "qB", "qcB", "qDone", "qcDone"}
# Regulatory operations allowed at the leaves of a tree
LEAVES = ("ACTIVATE", "REPRESS")

MAX_DEPTH = 3
MAX_NODES = 15
# Search bounds. Low drive values can leave D below the switching threshold.
# Chosen around the manual parameters.
BOUNDS = {"drive": (2.4, 3.75), "gateTime": (80, 125), "K_input": (0.4, 0.625),
          "K_activation": (0.8, 1.25), "K_repression": (0.8, 1.25)}


def sources(mask, target):
    """Defines which molecules are permitted to regulate each gene when the genetic
    algorithm constructs a circuit. For an example if target is dB then we have
    External inputs, memory outpus, X1 and X2 as the genes who can regulate it."""
    earlier = []
    for bit, name in zip(mask, INTERMEDIATES):
        if target == name:
            break
        if bit:
            earlier.append(name)
    return sorted(EXTERNAL | RAILS) + earlier


def _require_keys(obj, expected, label):
    # The supplied object must be a python dictionary and
    # its keys must exactly match the expected keys
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError(f"{label} must contain exactly {sorted(expected)}")


def _tree(node, legal, gene, depth, signals):
    if depth > MAX_DEPTH:
        raise ValueError(f"{gene} exceeds depth {MAX_DEPTH}")
    if not isinstance(node, list) or not node:
        raise ValueError(f"{gene} expected a nonempty expression list")
    # First element identifies the operation
    op = node[0]
    # Leaf node
    if op in LEAVES:
        if len(node) != 2 or not isinstance(node[1], str) or node[1] not in legal:
            raise ValueError(f"{gene} illegal leaf {node!r}")
        # node[1] influences gene with operation op
        signals[gene, node[1]].append(op)
        return 1, depth
    # Branch
    if op not in ("AND", "OR") or len(node) != 3:
        raise ValueError(f"{gene} expected binary AND/OR or a signed leaf")
    left, dl = _tree(node[1], legal, gene, depth + 1, signals)
    right, dr = _tree(node[2], legal, gene, depth + 1, signals)
    return 1 + left + right, max(dl, dr)


def validate(genome):
    """Raise ValueError on an invalid genome and return its structural statistics."""
    _require_keys(genome, ("gene_mask", "genes", "parameters"), "genome")
    
    mask = genome["gene_mask"]
    
    if (not isinstance(mask, list) or len(mask) != 2
            or any(type(bit) is not int or bit not in (0, 1) for bit in mask)):
        raise ValueError("gene_mask requires two integer bits")
    
    genes, params = genome["genes"], genome["parameters"]
    active = tuple(name for name, bit in zip(INTERMEDIATES, mask) if bit)
    _require_keys(genes, active + OUTPUTS, "genes")
    _require_keys(params, BOUNDS, "parameters")
    
    for key, (lo, hi) in BOUNDS.items():
        value = params[key]
        if type(value) not in (float, int) or not lo <= value <= hi or not math.isfinite(value):
            raise ValueError(f"{key} must be finite and in [{lo}, {hi}]")

    # Only earlier intermediates are visible. This also excludes self-loops,
    # disabled genes, direct clock access and feedback from output genes.
    signals = defaultdict(list)
    nodes = depth = 0
    for name in active + OUTPUTS:
        count, height = _tree(genes[name], sources(mask, name), name, 0, signals)
        if count > MAX_NODES:
            raise ValueError(f"{name} exceeds {MAX_NODES} nodes")
        nodes += count
        depth = max(depth, height)
    
    connections = sum(len(signs) for signs in signals.values())
    warnings = []
    for (target, source), signs in signals.items():
        if len(signs) > 1:
            kind = "both signs" if len(set(signs)) > 1 else "repeated signal"
            warnings.append(f"{source} -> {target} ({kind})")
    # Structural statistics with complexity penalty (additional intermediate genes, regulatory connections
    # expression tree complexity)
    return dict(intermediates=len(active), genes=len(genes), connections=connections,
                distinct_connections=len(signals), nodes=nodes, depth=depth, warnings=warnings,
                penalty=(len(active)/2 + connections/40 + nodes/75)/3)


def _unique(pairs):
    # Checks for duplicate JSON keys
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = value
    return result


def load(path=REFERENCE):
    # Reads a JSON genome file, validates its contents and returns it as a python dictionary
    genome = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)
    validate(genome)
    return genome


def serialize(genome):
    # Converts a valid python dictionary into JSON
    validate(genome)
    return json.dumps(genome, sort_keys=True, indent=2, allow_nan=False) + "\n"


def digest(obj):
    # Generates identifiers using a hash function (two identical genomes produce the same value)
    encoded = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return sha256(encoded.encode()).hexdigest()


def _ordered(node):
    if node[0] in LEAVES:
        return node.copy()
    # Only swap siblings. Keep duplicates, nesting and both signs intact.
    return [node[0], *sorted((_ordered(node[1]), _ordered(node[2])))]


def identities(genome):
    """Separate commutative tree identity from full parameter identity."""
    validate(genome)
    structure = {k: _ordered(v) for k, v in genome["genes"].items()}
    topology = digest([genome["gene_mask"], structure])
    params = {k: float(v).hex() for k, v in genome["parameters"].items()}
    return topology, digest([topology, params])
