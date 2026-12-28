"""Build the starting population and vary copies of its genomes."""
from copy import deepcopy
import math

from .genome import (BOUNDS, INTERMEDIATES, LEAVES, MAX_DEPTH, OUTPUTS, load,
                     identities, sources, validate)

# Allowed two-input logical operations
BINARY = ("AND", "OR")
# Standard deviation used for parameter mutation in logarithmic space
SIGMA = .10
# Maximum attempts to produce valid offspring during crossover
RETRIES = 12
# Available genetic algorithm experiment modes
MODES = ("seeded", "unseeded", "parameter-only", "topology-only")


def _leaf(rng, signals):
    """Generate a random leaf"""
    return [rng.choice(LEAVES), rng.choice(signals)]


def _tree(rng, signals, depth):
    """Generate a random expression tree"""
    if depth == 0 or rng.random() < .4:
        # We create a leaf if we have either reached the maximum permitted depth
        # or the randomly generated number is below 0.4 (40% chance we terminate
        # a branch early)
        return _leaf(rng, signals)
    return [rng.choice(BINARY), _tree(rng, signals, depth - 1), _tree(rng, signals, depth - 1)]


def random_genome(rng, depth=MAX_DEPTH):
    """Generate a random genome"""
    if not 0 <= depth <= MAX_DEPTH:
        raise ValueError("Invalid tree depth")
    
    mask = [rng.randrange(2) for _ in INTERMEDIATES]
    # active genes
    names = [name for name, bit in zip(INTERMEDIATES, mask) if bit] + list(OUTPUTS)
    # We use logarithmic sampling because it samples parameter values uniformly
    genome = {
        "gene_mask": mask,
        "genes": {g: _tree(rng, sources(mask, g), depth) for g in names},
        "parameters": {k: math.exp(rng.uniform(math.log(lo), math.log(hi)))
                       for k, (lo, hi) in BOUNDS.items()},
    }
    
    validate(genome)
    return genome


def _walk(node, path=()):
    """Yield the location and mutable list for each subtree, including leaves."""
    yield path, node
    if node[0] in BINARY:
        for i in (1, 2):
            yield from _walk(node[i], path + (i,))


def _sites(genes):
    for name in sorted(genes):
        for path, node in _walk(genes[name]):
            yield name, path, node


def _flip_gene(child, enable, rng):
    """Enables or disables one of the optional intermediate regulatory
    genes, X1 or X2"""
    
    mask, genes = child["gene_mask"], child["genes"]
    # Select the index of a gene to change
    i = rng.choice([j for j, bit in enumerate(mask) if bit != enable])
    name = INTERMEDIATES[i]
    # Change the mask
    mask[i] = int(enable)
    if enable:
        # When adding a gene, we must generate a new random expression tree 
        # for it
        genes[name] = _tree(rng, sources(mask, name), MAX_DEPTH)
    else:
        del genes[name]
        # After we delete a gene, we have to check other genes that depend on it
        # and change that dependency on another gene
        for target, _, node in _sites(genes):
            if node[0] in LEAVES and node[1] == name:
                node[1] = rng.choice(sources(mask, target))


def mutate(parent, rng, kind=None, *, sigma=SIGMA, mode="seeded"):
    """Change one parameter, input, operator, subtree or intermediate gene."""
    validate(parent)
    
    if not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("Mutation sigma must be positive and finite")
    
    child = deepcopy(parent)
    mask, genes = child["gene_mask"], child["genes"]
    # Identify possible mutation locations
    sites = list(_sites(genes))

    # Based on the operation we identify leaves and branches
    leaves = [s for s in sites if s[2][0] in LEAVES]
    branches = [s for s in sites if s[2][0] in BINARY]
    # Leaves which can be expanded (which still have depth available)
    expandable = [s for s in leaves if len(s[1]) < MAX_DEPTH]

    # 9 possible mutation types
    available = ["parameter", "leaf", "sign", "replace"]
    if branches:
        available.extend(["operator", "simplify"])
    if expandable:
        available.append("expand")
    if 0 in mask:
        available.append("enable")
    if 1 in mask:
        available.append("disable")

    # Experiment restrictions
    if mode == "parameter-only":
        available = ["parameter"]
    elif mode == "topology-only":
        available.remove("parameter")
    elif mode not in MODES:
        raise ValueError(f"Unknown experiment mode {mode}")

    # Randomly select the mutation if kind is None
    if kind is None:
        kind = rng.choice(available)
    if kind not in available:
        raise ValueError(f"Mutation {kind} is unavailable for this parent")

    if kind in ("enable", "disable"):
        _flip_gene(child, kind == "enable", rng)
    elif kind == "parameter":
        # First randomly select one of the five continuous parameters
        key = rng.choice(list(BOUNDS))
        lo, hi = BOUNDS[key]
        old = child["parameters"][key]
        # Clip in log space before exponentiation, including very large proposals.
        proposal = math.log(old) + rng.gauss(0, sigma)
        child["parameters"][key] = min(hi, max(lo, math.exp(min(proposal, math.log(hi)))))
    else:
        # Topology modifications
        options = {"leaf": leaves, "sign": leaves, "operator": branches,
                   "simplify": branches, "expand": expandable, "replace": sites}

        # Randomly select the mutation location
        gene, path, node = rng.choice(options[kind])
        # Valid regulatory signals for the gene
        signals = sources(mask, gene)
        
        if kind == "operator":
            node[0] = "AND" if node[0] == "OR" else "OR"
        elif kind == "leaf":
            node[1] = rng.choice([s for s in signals if s != node[1]])
        elif kind == "sign":
            node[0] = "ACTIVATE" if node[0] == "REPRESS" else "REPRESS"
        elif kind == "replace":
            # Replaces the entire subtree with a randomly generated one
            node[:] = _tree(rng, signals, MAX_DEPTH - len(path))
        elif kind == "expand":
            # Replaces a leaf with a new logical gate containing two children
            parts = [node.copy(), _leaf(rng, signals)]
            rng.shuffle(parts)
            node[:] = [rng.choice(BINARY), *parts]
        else:
            # Simplifies by replacing the entire branch with a randomly selected child
            node[:] = rng.choice(node[1:])
    
    validate(child)
    return child


def crossover(first, second, rng, *, mode="seeded"):
    """Exchange only those parts of the genome that the experiment can evolve."""
    
    validate(first)
    validate(second)
    
    if mode not in MODES:
        raise ValueError(f"Unknown experiment mode {mode}")

    # Determine which components can be exchanged
    mask_genes = () if mode == "parameter-only" else INTERMEDIATES
    parameters = () if mode == "topology-only" else BOUNDS
    
    for _ in range(RETRIES):
        # We allow up to twelve attempts to produce valid offspring
        a, b = deepcopy(first), deepcopy(second)
        
        for i, gene in enumerate(mask_genes):
            # Each intermediate gene has a 50% chance of having its mask bit exchanged
            # between the two offspring
            if rng.getrandbits(1):
                a["gene_mask"][i], b["gene_mask"][i] = b["gene_mask"][i], a["gene_mask"][i]
                # Transfer the gene's tree with its presence bit when only one has it.
                if gene in a["genes"] and gene not in b["genes"]:
                    b["genes"][gene] = a["genes"].pop(gene)
                elif gene in b["genes"] and gene not in a["genes"]:
                    a["genes"][gene] = b["genes"].pop(gene)
        
        for key in parameters:
            if rng.getrandbits(1):
                x, y = a["parameters"], b["parameters"]
                x[key], y[key] = y[key], x[key]
        
        if mode != "parameter-only":
            # Find common regulatory genes
            common = sorted(a["genes"].keys() & b["genes"].keys())
            # Choose one randomly
            gene = rng.choice(common)
            # Select a subtree from each parent
            _, left = rng.choice(list(_walk(a["genes"][gene])))
            _, right = rng.choice(list(_walk(b["genes"][gene])))
            # Exchange the two subtrees
            left[:], right[:] = right[:], left[:]
        
        try:
            validate(a)
            validate(b)
        except ValueError:
            continue
        
        return a, b
    
    return deepcopy(first), deepcopy(second)


def initial_population(rng, *, mode="seeded"):
    """Constructs the initial population of 100 candidate genomes"""
    
    if mode not in MODES:
        raise ValueError(f"Unknown experiment mode {mode}")

    # We initially generate 85 random genomes
    population = [random_genome(rng) for _ in range(70)]
    population.extend(random_genome(rng, depth=1) for _ in range(15))

    # For the unseeded experiments, we generate another 15 random genomes
    if mode == "unseeded":
        population.extend(random_genome(rng) for _ in range(15))
        return population

    reference = load()
    if mode == "parameter-only":
        # We replace the regulatory structures of every random candidate with 
        # the manual structure while preserving the randomly generated parameters
        population = [dict(deepcopy(reference), parameters=g["parameters"]) for g in population]
    elif mode == "topology-only":
        # We preserve the randomly generated regulatory structure and replace
        # their parameters with the manual parameter values
        for genome in population:
            genome["parameters"] = reference["parameters"].copy()
    
    population.append(reference)
    seen = {identities(g)[1] for g in population}
    # Reject duplicate variants, with a bound on retries.
    for _ in range(500):
        # Mutate the manual model to get at least 14 more candidates
        if len(population) == 100:
            return population
        variant = mutate(reference, rng, mode=mode)
        key = identities(variant)[1]
        if key not in seen:
            population.append(variant)
            seen.add(key)
    raise RuntimeError("Could not generate 14 distinct reference variants")
