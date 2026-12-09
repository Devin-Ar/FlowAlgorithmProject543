#!/usr/bin/env python3
"""Sandwich Forge, a standalone generator for maximum-flow experiments.

Python 3.10+. The standard library is the entire runtime dependency.
Output is a headerless tail<TAB>head<TAB>capacity edge list with terminals s and t.
See Graph_Generator_Guide.md for the graph models and experimental protocol.
"""

import argparse
from array import array
from collections import deque
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import secrets
import shlex
import statistics
import sys


VERSION = "1.1.0"
# Keep seeded topology and capacity choices stable across display-only changes.
RNG_SCHEMA_VERSION = "1.0.0"
FAMILIES = ("digraph", "mesh", "bipartite", "fixed-degree")
STYLES = ("sandwich", "cowsay", "fortress", "plain")
MAX_VERTICES = 4096
MAX_CAPACITY = 1_000_000_000
MAX_MATRIX_CELLS = 4_194_304
MAX_ARCS = 1_000_000


@dataclass(frozen=True)
class Settings:
    """Hold one completely resolved graph-generation configuration.

    Size uses total vertices for digraphs and fixed-degree graphs, or
    a dimension pair for meshes and bipartite graphs. Density is a
    probability or None. Degree is populated for fixed-degree graphs.
    A None terminal capacity uses the ordinary capacity model. The
    seed and resolved values are sufficient to reconstruct the TSV.
    """

    family: str
    size: int | tuple[int, int]
    store: str
    density: float | None
    degree: int | None
    weights: str | float
    min_cap: int
    max_cap: int
    terminal_cap: int | None
    terminals: str
    ensure_path: bool
    edge_order: str
    include_isolates: bool
    style: str | None
    seed: int


@dataclass(frozen=True)
class Layout:
    """Map the selected graph model to consecutive numeric vertex IDs.

    `count` includes both terminals. `source` and `sink` are their
    indices. A mesh shape stores (rows, columns), and a bipartite
    shape stores (left size, right size). Other models leave shape empty.
    """

    count: int
    source: int
    sink: int
    shape: tuple[int, int] | None = None

    def labels(self):
        """Return the TSV labels indexed by numeric vertex ID.

        Use s and t at the terminal indices and v followed by the original
        index for every other vertex. The order follows the numeric IDs.
        """
        names = [f"v{i}" for i in range(self.count)]
        names[self.source], names[self.sink] = "s", "t"
        return names


class AdjacencyList:
    """Store outgoing generator arcs in sparse per-vertex rows.

    Entries are (head, capacity) pairs. The topology generator supplies
    at most one arc per ordered pair. Storage is O(V + E), and the
    iterator sorts each row to match matrix output.
    """

    def __init__(self, count):
        """Create one empty outgoing row per vertex.

        Valid vertex indices range from 0 through count - 1. A vertex
        with no arcs still has an empty row.
        """
        self.rows = [[] for _ in range(count)]

    def add(self, tail, head, capacity):
        """Append a distinct positive-capacity arc to the tail's outgoing row.

        Callers supply valid vertex indices and unique ordered pairs.
        This method stores the arc and leaves sorting to edges.
        """
        self.rows[tail].append((head, capacity))

    def edges(self):
        """Yield (tail, head, capacity) triples in numeric row and head order.

        Sorting a copy of each row makes serialization independent of
        insertion order and leaves the stored rows intact.
        """
        for tail, row in enumerate(self.rows):
            for head, capacity in sorted(row):
                yield tail, head, capacity


class AdjacencyMatrix:
    """Store generator arcs in dense rows of unsigned integer capacities.

    The zero value represents an empty cell, since ordinary generated
    arcs have positive capacities. Each arc is addressed by
    rows[tail][head]. Storage is O(V squared), including absent arcs.
    """

    def __init__(self, count):
        """Allocate a count-by-count zero matrix.

        Every row is a separate array, so setting one cell cannot change
        another row. The resolved CLI settings enforce the matrix-size limit.
        """
        self.rows = [array("L", [0]) * count for _ in range(count)]

    def add(self, tail, head, capacity):
        """Set the capacity for the given ordered pair.

        The generator calls this once per arc with valid indices and a
        positive capacity. A zero cell remains reserved for an absent arc.
        """
        self.rows[tail][head] = capacity

    def edges(self):
        """Scan rows in numeric order and yield each nonzero cell as an arc.

        The iterator emits the same canonical order as AdjacencyList and
        examines every matrix cell, including absent arcs.
        """
        for tail, row in enumerate(self.rows):
            for head, capacity in enumerate(row):
                if capacity:
                    yield tail, head, capacity


def integer(raw, lo, hi, label):
    """Convert a raw CLI argument to an integer within inclusive bounds.

    Return the parsed number for a resolved argument. Raise ValueError
    naming the option if parsing fails or the result falls outside lo
    through hi. The caller resolves the random token before validation.
    """
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{label} needs a whole number or 'random'") from None
    if not lo <= value <= hi:
        raise ValueError(f"{label} must be between {lo:,} and {hi:,}")
    return value


def fraction(raw, label, allow_percent=False):
    """Convert a ratio to a finite float in [0, 1].

    When allow_percent is true, strings with a % suffix are divided
    by 100. Reject malformed values, nonfinite values, and out-of-range
    values with an option-specific ValueError.
    """
    if allow_percent and isinstance(raw, str) and raw.endswith("%"):
        raw = raw[:-1]
        scale = 100
    else:
        scale = 1
    try:
        value = float(raw) / scale
    except ValueError:
        raise ValueError(f"{label} needs a number between 0 and 1 or 'random'") from None
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{label} must be between 0 and 1")
    return value


def game_stream(seed, purpose):
    """Create a reproducible RNG for a particular generation purpose.

    The RNG schema version, seed, and purpose string form the seed. Separate
    streams decouple option rolls, topology, terminal placement, path
    planting, and row ordering. Repeat calls restart that purpose's
    stream, so callers keep the result while taking multiple draws.
    """
    return random.Random(f"sandwich-forge/{RNG_SCHEMA_VERSION}/{seed}/{purpose}")


def resolve_size(raw, family, dice):
    """Interpret the requested size in the selected family's units.

    Return an integer vertex count for digraph or fixed-degree layouts.
    Return (rows, columns) for mesh or (left, right) for bipartite.
    A single dimension duplicates in two-part models. With a random
    request, draw within family-specific ranges using the supplied RNG.
    """
    if raw == "random":
        if family == "mesh":
            return dice.randint(3, 10), dice.randint(3, 10)
        if family == "bipartite":
            return dice.randint(4, 24), dice.randint(4, 24)
        return dice.randint(8, 128)
    if not raw:
        raw = {"mesh": "5x5", "bipartite": "8x8"}.get(family, "24")
    if family in ("mesh", "bipartite"):
        if not re.fullmatch(r"[0-9]+(?:[xX][0-9]+)?", raw):
            raise ValueError("--size must be N or AxB for mesh and bipartite graphs")
        parts = raw.lower().split("x")
        minimum = 2 if family == "mesh" else 1
        dimensions = tuple(integer(x, minimum, MAX_VERTICES, "--size dimension") for x in parts)
        return dimensions if len(dimensions) == 2 else dimensions * 2
    return integer(raw, 2, MAX_VERTICES, "--size")


def make_layout(family, size, terminals, seed):
    """Translate a resolved size to vertex count and positions of s and t.

    A mesh has rows times columns vertices. A bipartite network adds
    two terminals to the partition sizes. Use the first and last
    vertices by default. In a mesh with random placement, sample two
    distinct cells. Reject counts above the vertex limit.
    """
    if family == "mesh":
        rows, cols = size
        n = rows * cols
    elif family == "bipartite":
        left, right = size
        n = left + right + 2
    else:
        n = size
    if n > MAX_VERTICES:
        raise ValueError(f"graph has {n:,} vertices; the limit is {MAX_VERTICES:,}")
    if family == "mesh" and terminals == "random":
        source, sink = game_stream(seed, "terminal-position").sample(range(n), 2)
    else:
        source, sink = 0, n - 1
    return Layout(n, source, sink, size if isinstance(size, tuple) else None)


def choose_family(args, seed):
    """Select an explicit, inferred, or randomly chosen graph family.

    An explicit family takes precedence. Without a random request,
    degree selects fixed-degree and rectangular size or terminal
    placement selects mesh. Before a random draw, filter incompatible
    families using explicitly provided options. Raise ValueError if
    the compatible set is empty.
    """
    if args.family and args.family != "random":
        return args.family
    if args.family is None and not args.random_all:
        if args.degree is not None:
            return "fixed-degree"
        if args.terminals is not None or (args.size and "x" in args.size.lower()):
            return "mesh"
        return "digraph"
    choices = list(FAMILIES)
    if args.degree is not None:
        choices = [f for f in choices if f == "fixed-degree"]
    if args.terminals is not None:
        choices = [f for f in choices if f == "mesh"]
    if args.size and args.size != "random":
        parts = args.size.lower().split("x")
        if len(parts) > 1:
            choices = [f for f in choices if f in ("mesh", "bipartite")]
        compatible = []
        for family in choices:
            try:
                size = resolve_size(args.size, family, game_stream(seed, "size"))
                layout = make_layout(family, size, "opposite", seed)
            except ValueError:
                continue
            if args.store != "matrix" or layout.count**2 <= MAX_MATRIX_CELLS:
                compatible.append(family)
        choices = compatible
    if not choices:
        raise ValueError("no graph family fits the requested size, degree, terminal placement, and store")
    return game_stream(seed, "family").choice(choices)


def resolve(args):
    """Validate CLI arguments and return immutable Settings plus Layout.

    Resolve the seed, family, size, storage, and generation options
    before constructing any arcs. Explicit values override random-all
    and defaults. Validate graph-model restrictions, matrix size,
    capacity bounds, and whether fixed degree can support a planted
    path. A validation failure raises ValueError.
    """
    seed = (secrets.randbits(64) if args.seed in (None, "random")
            else integer(args.seed, 0, 2**64 - 1, "--seed"))
    family = choose_family(args, seed)

    def option(attribute, default, roll):
        """Choose one option's explicit value, seeded random roll, or default.

        A literal random always requests a roll. An omitted option rolls
        only under random-all. Every option uses a separately named stream
        so drawing one option cannot move another option's draws.
        """
        raw = getattr(args, attribute)
        if raw == "random" or (raw is None and args.random_all):
            return roll(game_stream(seed, "option/" + attribute))
        return default if raw is None else raw

    size = resolve_size(option("size", None, lambda _: "random"),
                        family, game_stream(seed, "size"))
    if args.terminals is not None and family != "mesh":
        raise ValueError("--terminals applies to mesh graphs")
    # For mesh, the explicit word "random" means random positions rather than a coin flip.
    terminals = args.terminals
    if terminals is None:
        terminals = (option("terminals", "opposite", lambda r: r.choice(("opposite", "random")))
                     if family == "mesh" else "opposite")
    layout = make_layout(family, size, terminals, seed)

    store = option("store", "list", lambda r: r.choice(("list", "matrix")))
    if store == "matrix" and layout.count**2 > MAX_MATRIX_CELLS:
        if args.store == "matrix":
            raise ValueError("matrix storage supports up to 2,048 vertices; use --store list")
        store = "list"  # A random backend only draws from options that fit this graph.

    if args.degree is not None and family != "fixed-degree":
        raise ValueError("--degree applies to fixed-degree graphs")
    if args.degree is not None and args.density is not None:
        raise ValueError("choose --degree or --density for fixed-degree graphs")
    density = None
    degree = None
    if family == "fixed-degree":
        # s has n-1 options, but each intermediate vertex has n-2.
        max_degree = max(1, layout.count - 2)
        if args.density is not None:
            density = fraction(option("density", None, lambda r: r.uniform(0.05, 0.5)), "--density", True)
            degree = int(density * max_degree + 0.5)
        else:
            degree = integer(option("degree", min(4, max_degree),
                                    lambda r: r.randint(1, min(max_degree, 12))),
                             0, max_degree, "--degree")
    else:
        default_density = {"digraph": 0.2, "mesh": 1.0, "bipartite": 0.35}[family]
        density = fraction(option("density", default_density, lambda r: r.uniform(0.05, 0.9)),
                           "--density", True)

    default_max = 1 if family == "bipartite" else 32
    # Resolve explicit bounds first so drawing one bound honors the other.
    user_min = (integer(args.min_cap, 1, MAX_CAPACITY, "--min-cap")
                if args.min_cap not in (None, "random") else None)
    user_max = (integer(args.max_cap, 1, MAX_CAPACITY, "--max-cap")
                if args.max_cap not in (None, "random") else None)
    bound = user_min or 1
    max_cap = integer(option("max_cap", user_max or max(default_max, bound),
                             lambda r: r.randint(bound, min(MAX_CAPACITY, max(4096, bound * 2)))),
                      1, MAX_CAPACITY, "--max-cap")
    min_cap = integer(option("min_cap", user_min or 1,
                             lambda r: r.randint(1, min(32, max_cap))),
                      1, max_cap, "--min-cap")
    weights = option("weights", "uniform", lambda r: round(r.random(), 3))
    if weights != "uniform":
        weights = fraction(weights, "--weights")
    terminal_cap = option("terminal_cap", "same", lambda r: r.randint(min_cap, max_cap))
    terminal_cap = None if terminal_cap == "same" else integer(terminal_cap, 1, MAX_CAPACITY, "--terminal-cap")

    ensure = option("ensure_path", "no", lambda r: r.choice(("yes", "no")) if degree != 0 else "no") == "yes"
    if ensure and degree == 0:
        raise ValueError("a fixed degree of zero cannot support --ensure-path yes")

    return Settings(
        family=family, size=size, store=store, density=density, degree=degree,
        weights=weights, min_cap=min_cap, max_cap=max_cap, terminal_cap=terminal_cap,
        terminals=terminals, ensure_path=ensure,
        edge_order=option("edge_order", "sorted", lambda r: r.choice(("sorted", "shuffled"))),
        include_isolates=option("include_isolates", "no", lambda r: r.choice(("yes", "no"))) == "yes",
        style=game_stream(seed, "option/style").choice(STYLES) if args.style == "random" else args.style,
        seed=seed,
    ), layout


def mesh_neighbors(vertex, rows, cols):
    """Yield valid orthogonal neighbors of a row-major cell.

    Decode the flat vertex index into row and column, then test the
    four coordinate offsets against the rectangular boundary. The
    helper yields numeric indices. Terminal restrictions are applied
    separately when constructing candidate arcs.
    """
    row, col = divmod(vertex, cols)
    for dy, dx in ((-1, 0), (0, -1), (0, 1), (1, 0)):
        y, x = row + dy, col + dx
        if 0 <= y < rows and 0 <= x < cols:
            yield y * cols + x


def candidate_arcs(settings, layout):
    """Yield each eligible ordered pair for a Bernoulli graph model.

    Digraph excludes loops, incoming source arcs, and outgoing sink
    arcs. Mesh uses orthogonal neighbors with terminal restrictions.
    Bipartite yields only left-to-right trials. Mandatory terminal
    arcs are added after sampling and excluded from density counts.
    """
    n, s, t = layout.count, layout.source, layout.sink
    if settings.family == "mesh":
        rows, cols = layout.shape
        for u in range(n):
            if u != t:
                yield from ((u, v) for v in mesh_neighbors(u, rows, cols) if v != s)
    elif settings.family == "bipartite":
        left, right = layout.shape
        yield from ((u, v) for u in range(1, 1 + left)
                    for v in range(1 + left, 1 + left + right))
    else:
        yield from ((u, v) for u in range(n - 1) for v in range(1, n) if u != v)


def planted_path(settings, layout):
    """Return the eligible arcs to protect for one positive s-to-t route.

    Return an empty set when path protection is disabled. Mesh uses a
    shuffled Manhattan walk. Bipartite protects one left-to-right arc
    because terminal arcs are compulsory. Digraph and fixed-degree use
    a seeded intermediate vertex when one is available.
    """
    if not settings.ensure_path:
        return set()
    dice = game_stream(settings.seed, "planted-path")
    s, t = layout.source, layout.sink
    if settings.family == "mesh":
        _, cols = layout.shape
        sy, sx = divmod(s, cols)
        ty, tx = divmod(t, cols)
        vertical_step = cols if sy < ty else -cols
        horizontal_step = 1 if sx < tx else -1
        steps = [vertical_step] * abs(ty - sy) + [horizontal_step] * abs(tx - sx)
        dice.shuffle(steps)
        result = set()
        for step in steps:
            result.add((s, s + step))
            s += step
        return result
    if settings.family == "bipartite":
        left, right = layout.shape
        # The terminal arcs are mandatory, so only a left-to-right arc needs planting.
        return {(dice.randint(1, left), dice.randint(left + 1, left + right))}
    if layout.count == 2:
        return {(s, t)}
    middle = dice.randrange(1, t)
    return {(s, middle), (middle, t)}


def pick_topology(settings, layout):
    """Select directed arcs and collect the realized density counts.

    Use Bernoulli trials except in fixed-degree mode. In that mode,
    reserve a degree slot for any protected arc and sample the rest
    without replacement. Return (arcs, eligible count, selected density
    arcs, protected arcs). The selected density count excludes
    mandatory bipartite terminal arcs. Capacity is assigned separately.
    """
    n, s, t = layout.count, layout.source, layout.sink
    forced = planted_path(settings, layout)
    dice = game_stream(settings.seed, "topology")
    if settings.family == "fixed-degree":
        if (n - 1) * settings.degree > MAX_ARCS:
            raise ValueError(f"the graph would exceed {MAX_ARCS:,} arcs; reduce size or degree")
        target_by_tail = dict(forced)
        edges = []
        eligible = 0
        for u in range(n - 1):
            pool = [v for v in range(1, n) if v != u]
            eligible += len(pool)
            reserved = target_by_tail.get(u)
            if reserved is not None:
                # Reserve a degree slot for the route and remove the
                # reserved destination from the remaining sample pool.
                pool.remove(reserved)
                edges.append((u, reserved))
            count = settings.degree - (reserved is not None)
            edges.extend((u, v) for v in dice.sample(pool, count))
        return edges, eligible, len(edges), len(forced)

    edges = []
    eligible = 0
    for arc in candidate_arcs(settings, layout):
        eligible += 1
        # Consume a draw even for a planted arc to preserve the unforced topology.
        selected = dice.random() < settings.density
        if selected or arc in forced:
            edges.append(arc)
            if len(edges) > MAX_ARCS:
                raise ValueError(f"the graph exceeded {MAX_ARCS:,} arcs; reduce size or density")
    density_edges = len(edges)
    if settings.family == "bipartite":
        # Add terminal arcs after counting density. Only left-to-right
        # pairs participate in the reported Bernoulli density.
        left, _ = layout.shape
        edges.extend((s, u) for u in range(1, left + 1))
        edges.extend((v, t) for v in range(left + 1, t))
    return edges, eligible, density_edges, len(forced)


def assign_capacity(settings, u, v, layout):
    """Return the integer capacity of an existing ordered edge.

    A terminal override takes precedence. Otherwise hash the seed and
    endpoints to a reproducible uniform quantile. Apply the requested
    balance transform, then map to an inclusive capacity bin. This
    keeps a common edge's capacity stable across densities when the
    seed, vertex layout, and capacity settings match.
    """
    if settings.terminal_cap is not None and (u == layout.source or v == layout.sink):
        return settings.terminal_cap
    lo, hi = settings.min_cap, settings.max_cap
    if lo == hi or settings.weights == 1.0:
        return hi
    # Derive the capacity from the ordered endpoints without consuming
    # the topology stream. Common arcs keep their weights across sweeps.
    edge_key = f"{settings.seed}:{u}:{v}".encode("ascii")
    bits = int.from_bytes(hashlib.blake2b(edge_key, digest_size=8, person=b"forge-capacity").digest(), "big")
    quantile = (bits >> 11) / 2**53
    if settings.weights == "uniform":
        return lo + int(quantile * (hi - lo + 1))
    shaped = settings.weights + (1.0 - settings.weights) * quantile**6
    return lo + min(hi - lo, int(shaped * (hi - lo + 1)))


def sketch_graph(settings, layout):
    """Build the chosen storage backend and return ordered graph triples.

    Populate the store using pick_topology and assign_capacity. Emit
    canonical numeric order by default or shuffle it using a separate
    stream. Return (edges, eligible density arcs, selected density arcs,
    protected path arcs). Reject excessive edge counts.
    """
    arcs, eligible, trial_edges, planted = pick_topology(settings, layout)
    if len(arcs) > MAX_ARCS:
        raise ValueError(f"the graph exceeded {MAX_ARCS:,} arcs; reduce size or density")
    # Both stores emit canonical numeric order. Shuffle only after
    # enumeration so the store choice cannot change the TSV.
    graph = (AdjacencyList if settings.store == "list" else AdjacencyMatrix)(layout.count)
    for u, v in arcs:
        graph.add(u, v, assign_capacity(settings, u, v, layout))
    edges = list(graph.edges())
    if settings.edge_order == "shuffled":
        game_stream(settings.seed, "serialization").shuffle(edges)
    return edges, eligible, trial_edges, planted


def analyze(edges, layout):
    """Derive generator diagnostics from the positive-capacity edge list.

    Compute isolated nonterminals, terminal totals, capacity statistics,
    and reachability with BFS. The minimum of source and sink totals is
    a cut upper bound. It can exceed maximum flow. Capacity statistics
    are None for an empty graph. Terminal vertices are counted even
    if the graph has no edges.
    """
    n, s, t = layout.count, layout.source, layout.sink
    # Count the terminals even if a zero-edge graph emits no TSV rows.
    connected = {s, t}
    adj = [[] for _ in range(n)]
    source_total = sink_total = 0
    for u, v, capacity in edges:
        connected.update((u, v))
        adj[u].append(v)
        if u == s:
            source_total += capacity
        if v == t:
            sink_total += capacity
    # Reachability identifies whether a positive-capacity route exists.
    # Compute its maximum flow with a separate solve.
    seen = {s}
    queue = deque([s])
    while queue:
        for v in adj[queue.popleft()]:
            if v not in seen:
                seen.add(v)
                queue.append(v)
    weights = [c for _, _, c in edges]
    return {
        "represented_vertices_before_declarations": len(connected),
        "isolated_nonterminals": sorted(set(range(n)) - connected),
        "source_out_capacity": source_total,
        "sink_in_capacity": sink_total,
        "source_sink_cut_upper_bound": min(source_total, sink_total),
        "s_to_t_path": t in seen,
        "capacity_min": min(weights, default=None),
        "capacity_median": statistics.median(weights) if weights else None,
        "capacity_max": max(weights, default=None),
    }


def replay_args(settings):
    """Return the already resolved settings as a CLI argument list.

    Use the concrete family, seed, sizes, and generation options so
    rerunning can reconstruct identical TSV. Output file locations
    are omitted so replay is safe to direct to a new destination.
    """
    size = "x".join(map(str, settings.size)) if isinstance(settings.size, tuple) else str(settings.size)
    args = ["python3", "graph_generator.py", "--type", settings.family, "--size", size,
            "--store", settings.store, "--min-cap", str(settings.min_cap), "--max-cap", str(settings.max_cap),
            "--weights", str(settings.weights), "--terminal-cap", str(settings.terminal_cap or "same"),
            "--ensure-path", "yes" if settings.ensure_path else "no",
            "--edge-order", settings.edge_order, "--include-isolates", "yes" if settings.include_isolates else "no",
            "--seed", str(settings.seed)]
    if settings.style is not None:
        args.extend(("--style", settings.style))
    if settings.density is not None:
        args.extend(("--density", str(settings.density)))
    elif settings.degree is not None:
        args.extend(("--degree", str(settings.degree)))
    if settings.family == "mesh":
        args.extend(("--terminals", settings.terminals))
    return args


def write_tsv(stream, names, edges, isolates):
    """Write ordered edges to an open text stream as three TSV fields.

    Convert numeric indices with the supplied names. Then write each
    optional isolate declaration as a zero-capacity self-loop. The
    solver recognizes the vertex and skips the self-loop. Leave the
    stream open for the caller.
    """
    for u, v, capacity in edges:
        stream.write(f"{names[u]}\t{names[v]}\t{capacity}\n")
    for u in isolates:
        stream.write(f"{names[u]}\t{names[u]}\t0\n")


def decoration(style, line):
    """Format one summary line with the selected ASCII theme.

    Return printable lines for sandwich, cow, fortress, or plain
    text. This routine has no effect on generation or TSV output.
    """
    if style == "cowsay":
        width = len(line) + 2
        return [f" {'_' * width}", f"< {line} >", f" {'-' * width}",
                r"        \   ^__^", r"         \  (oo)\_______",
                r"            (__)\       )\/", r"                ||----w |", r"                ||     ||"]
    if style == "fortress":
        return ["      _][_", "   _|_|_.._|_|_", r"  |#| |\__/| |#|     THE FLOW FORTRESS",
                "  |_|_|++++|_|_|", f"  (d) {line}"]
    if style == "sandwich":
        return ["          _________", "        / . . . . . \\", "       (_____________)",
                "        )=~===~=~===(     SANDWICH FORGE",
                f"       (_____________)   {line}"]
    return [line]


def preview(edges, layout, names):
    """Return a compact ASCII adjacency view for at most 16 vertices.

    Each row is a tail, each column a head, and + marks an ordinary
    arc. Terminal labels remain s and t. Larger graphs get a short
    explanation instead of a potentially unwieldy matrix.
    """
    if layout.count > 16:
        return ["Preview is available for graphs with up to 16 vertices."]
    aliases = {i: names[i] if names[i] in ("s", "t") else chr(65 + i)
               for i in range(layout.count)}
    present = {(u, v) for u, v, _ in edges}
    result = ["Arc preview (+ = an arc from row to column)",
              "    " + " ".join(aliases.values())]
    for i, label in aliases.items():
        result.append(f" {label}  " + " ".join("+" if (i, j) in present else "." for j in aliases))
    return result


def describe(settings, layout, stat, eligible, trials, count, dest):
    """Print the experimental settings and diagnostics to standard error.

    Show realized eligible density, observed capacities, reachability,
    and the cut upper bound, followed by seed and destination.
    Standard output remains available for the TSV stream.
    """
    header = f"{settings.family} | {layout.count:,} vertices | {count:,} arcs | {settings.store}"
    print("\n".join(decoration(settings.style, header)), file=sys.stderr)
    if eligible:
        print(f"  Density {trials / eligible:.1%} ({trials:,}/{eligible:,} eligible arcs).", file=sys.stderr)
    if stat["capacity_min"] is not None:
        print(f"  Capacity min/median/max {stat['capacity_min']}/{stat['capacity_median']:g}/{stat['capacity_max']}.",
              file=sys.stderr)
    path_status = "reachable" if stat["s_to_t_path"] else "unreachable"
    print(f"  s -> t {path_status}. Terminal cut upper bound {stat['source_sink_cut_upper_bound']:,}.", file=sys.stderr)
    print(f"  Seed {settings.seed} | TSV {dest or 'stdout'}", file=sys.stderr)


def cli():
    """Create the argument parser for use by the CLI and test harness.

    Group flags by topology, capacities, output, and reproducibility.
    Keep literal random tokens until resolve can combine them with
    the chosen family and seed. This routine does not generate a graph.
    """
    parser = argparse.ArgumentParser(
        description="Sandwich Forge builds reproducible max-flow inputs with standard-library Python.",
        epilog=("Examples:\n"
                "  python3 graph_generator.py --type mesh --size 6x8 --out grid.tsv\n"
                "  python3 graph_generator.py --type digraph --size 64 --density 15% --weights 0.2 --seed 543\n"
                "  python3 graph_generator.py --random-all --seed 42 --metadata dice.json --out dice.tsv\n"
                "Output is headerless TSV: tail<TAB>head<TAB>integer_capacity.\n"
                "Use --out to write a file or --clean to suppress opt-in display on stderr.\n"
                "See Graph_Generator_Guide.md for every option, graph model, and experiment."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"Sandwich Forge {VERSION}")
    topology = parser.add_argument_group("topology")
    topology.add_argument("--type", "--graph-type", dest="family", choices=(*FAMILIES, "random"),
                          help="digraph (default), mesh, bipartite, fixed-degree, or roll a family")
    topology.add_argument("--size", metavar="N|AxB|random",
                          help="vertices for digraph/fixed-degree, rows x cols for mesh, L x R for bipartite")
    topology.add_argument("--density", metavar="P|random",
                          help="probability such as 0.15 or 15%%; can set approximate fixed degree")
    topology.add_argument("--degree", metavar="K|random", help="exact out-degree for every non-sink in fixed-degree")
    topology.add_argument("--terminals", choices=("opposite", "random"), help="mesh terminal placement")
    topology.add_argument("--ensure-path", choices=("yes", "no", "random"), help="plant a legal route when yes (default no)")
    capacities = parser.add_argument_group("integer capacities")
    capacities.add_argument("--weights", "--balance", metavar="uniform|0..1|random",
                            help="uniform (default), 0 = strongly skewed low, 1 = all equal to max-cap")
    capacities.add_argument("--min-cap", metavar="C|random", help="minimum edge capacity (default 1)")
    capacities.add_argument("--max-cap", metavar="C|random", help="maximum edge capacity (default 32, bipartite 1)")
    capacities.add_argument("--terminal-cap", metavar="C|same|random", help="fixed capacity on arcs out of s or into t")
    outputs = parser.add_argument_group("storage and output")
    outputs.add_argument("--store", "--storage", choices=("list", "matrix", "random"), help="internal representation (default list)")
    outputs.add_argument("--edge-order", choices=("sorted", "shuffled", "random"), help="TSV edge order (default sorted)")
    outputs.add_argument("--include-isolates", choices=("yes", "no", "random"), help="declare isolated nonterminals with zero self-loops")
    outputs.add_argument("--out", "--output", metavar="PATH", default="-", help="new TSV file or '-' for stdout")
    outputs.add_argument("--metadata", type=Path, metavar="PATH", help="new JSON file with resolved settings, statistics, and replay command")
    outputs.add_argument("--style", choices=(*STYLES, "random"), help="opt in to a styled summary on stderr")
    outputs.add_argument("--preview", action="store_true", help="show a small ASCII map of arcs on stderr")
    outputs.add_argument("-q", "--quiet", "--clean", action="store_true", help="suppress art, summaries, and previews")
    chance = parser.add_argument_group("reproducibility")
    chance.add_argument("--seed", metavar="INT|random", help="unsigned 64-bit seed (default random)")
    chance.add_argument("--random-all", "--random", action="store_true", help="roll every unspecified applicable generation setting")
    return parser


def main():
    """Run the CLI from argument parsing through TSV and JSON output.

    Resolve the request and check file destinations before generation.
    Write TSV to stdout or an exclusively created file. Metadata is
    optional. Display is quiet by default. Send explicitly requested
    summaries and previews to stderr unless clean mode is active. Return zero on
    success, including an early-closing pipe. For invalid input or an
    I/O error, print a diagnostic and exit with status 2.
    """
    parser = cli()
    args = parser.parse_args()
    target = None if args.out == "-" else Path(args.out)
    try:
        if target and args.metadata and target.resolve() == args.metadata.resolve():
            raise ValueError("--out and --metadata must be different files")
        for dest in (target, args.metadata):
            if dest is not None:
                if not dest.parent.is_dir():
                    raise ValueError(f"output directory does not exist: {dest.parent}")
                if dest.exists() or dest.is_symlink():
                    raise ValueError(f"output already exists: {dest}")
        settings, layout = resolve(args)
        edges, eligible, trials, forced = sketch_graph(settings, layout)
        names = layout.labels()
        stats = analyze(edges, layout)
        isolated = stats.pop("isolated_nonterminals")
        declarations = isolated if settings.include_isolates else ()
        metadata = {
            "generator_version": VERSION, "python_version": sys.version.split()[0],
            "family": settings.family, "size": settings.size, "seed": settings.seed, "store": settings.store,
            "vertices": layout.count, "solver_vertices_with_declarations": stats["represented_vertices_before_declarations"] + len(declarations),
            "terminals": {"source": "s", "sink": "t", "source_index": layout.source, "sink_index": layout.sink},
            "density_setting": settings.density, "fixed_out_degree": settings.degree,
            "eligible_density_arcs": eligible, "actual_density_arcs": trials,
            "actual_density": trials / eligible if eligible else None,
            "arcs": len(edges), "isolate_declarations": len(declarations), "protected_path_arcs": forced,
            "weight_balance": settings.weights, "capacity_bounds": [settings.min_cap, settings.max_cap],
            "terminal_capacity_override": settings.terminal_cap, "edge_order": settings.edge_order,
            **stats, "replay": shlex.join(replay_args(settings)),
        }
        if target is not None:
            with target.open("x", encoding="utf-8", newline="\n") as stream:
                write_tsv(stream, names, edges, declarations)
        else:
            write_tsv(sys.stdout, names, edges, declarations)
            sys.stdout.flush()
        if args.metadata is not None:
            with args.metadata.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(metadata, stream, indent=2)
                stream.write("\n")
        if not args.quiet:
            if settings.style is not None:
                describe(settings, layout, stats, eligible, trials, len(edges), target)
            if args.preview:
                print("\n".join(preview(edges, layout, names)), file=sys.stderr)
    except BrokenPipeError:
        # Short-lived consumers such as head can exit successfully after a few rows.
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        return 0
    except (OSError, ValueError) as error:
        parser.exit(2, f"Sandwich Forge: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
