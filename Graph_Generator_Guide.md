# Sandwich Forge

**TCSS 543A · Sour Cabbage Sandwich · Zach Turk’s graph-generator deliverable**

Sandwich Forge builds directed, integer-capacity maximum-flow graphs. It produces a three-column TSV and includes a Python adapter for this repository’s flow-network model. The generator is a single standard-library Python file. Copy `graph_generator.py` by itself to any machine with **Python 3.10 or newer** to generate graphs.

## Start here

Run commands from the repository root. Use `python` in place of `python3` if that is your Python 3 command.

```sh
python3 graph_generator.py --help
python3 graph_generator.py --type mesh --size 2x3 --seed 543 --style cowsay --preview --out grid.tsv
```

The repository’s Ford–Fulkerson solver returns flow **21** for this exact mesh. See the Python example below. The output is a UTF-8, headerless TSV edge list with one line per directed edge and three tab-separated fields: tail label, head label, and integer capacity. The default sends only TSV to stdout. Use `--out grid.tsv` to create a file, or `--clean` to explicitly suppress any display flags. ASCII art appears only with an explicit `--style`. Styles and previews go to stderr, so they never become graph rows.

```sh
python3 graph_generator.py --type bipartite --size 5x7 --density 30% --seed 543 -q > match.tsv

python3 graph_generator.py --random-all --seed 42 --out surprise.tsv --metadata surprise.json
```

Paths passed to `--out` or `--metadata` must be new files in existing directories. The program protects existing files. Shell redirection with `>` has the shell’s usual overwrite behavior. Use a fresh filename in either case. To capture an automatically rolled seed, use `--metadata` or opt in to the text summary with `--style plain`.

## The graph families

| `--type` | How to read `--size` | Eligible arcs and defaults |
| --- | --- | --- |
| `digraph` | `N` total vertices including `s` and `t`. Default `24`. | Each allowed ordered pair is independently selected with probability `--density`. Default `20%`. |
| `mesh` | `ROWSxCOLS` or `N` for an N-by-N mesh. Default `5x5`. | Candidate arcs connect orthogonal grid neighbors, in both directions where legal. Each direction has its own trial. Default density `100%`. Source and sink default to opposite corners. |
| `bipartite` | `LEFTxRIGHT` or `N` for N vertices on each side. Default `8x8`. Add two terminals to get total vertices. | Always add arcs from `s` to all left vertices and from all right vertices to `t`. Left-to-right pairs have independent trials. Default density `35%`, with capacity `1` on all arcs for the matching model. |
| `fixed-degree` | `N` total vertices including terminals. Default `24`. | The source and every intermediate vertex each choose exactly `K` distinct legal destinations. The sink chooses none. Default `K=min(4,N-2)` for N ≥ 3 and K = 1 for N = 2. |
| `random` | Give a valid size or use `random`. | Roll a family from the ones compatible with explicit family-specific settings and a supplied size. `digraph` is the random-edge model. `--type random` rolls the model itself. |

All models omit arcs into `s`, arcs out of `t`, and ordinary self-loops. `s` and `t` are distinct, and every other vertex is named with its numeric position, such as `v3`. Two opposite directed arcs can coexist. With the exception of optional isolate declarations, every written edge has positive integer capacity. Parallel arcs are outside the generator’s models.

Omitting the family uses `digraph`. Supplying `--degree` implies `fixed-degree`. Supplying `--terminals` or a size with an `x` implies `mesh`. Say `--type bipartite` explicitly for partitions.

## Every option

| Option | Accepted values and behavior |
| --- | --- |
| `--type`, `--graph-type` | Choose a family from the table or `random`. |
| `--size` | `N`, `AxB` for mesh or bipartite, or `random`. Rolled total sizes are 8–128 for digraph and fixed degree. Rolled mesh sides are 3–10 and bipartite sides 4–24. |
| `--density` | A probability in `0..1`, a percentage such as `15%`, or `random`. For fixed degree, it converts to the nearest whole share of the maximum feasible K. Choose one of `--density` and `--degree` in that family. |
| `--degree` | An exact out-degree from 0 to max(1, N−2), or `random`. The sink has out-degree zero. |
| `--terminals` | Mesh only. `opposite` picks opposite corners. `random` draws two distinct cells using the seed. |
| `--ensure-path` | `yes`, `no`, or `random`. Default `no`. Protect one legal positive-capacity path. A fixed-degree graph keeps K by reserving outgoing slots. Degree zero cannot support the path. |
| `--weights`, `--balance` | `uniform`, a balance number from `0` to `1`, or `random`. See the capacity model below. |
| `--min-cap`, `--max-cap` | Positive integers, or `random`. Defaults are `1` and `32`, with max `1` for bipartite graphs unless a higher minimum is supplied. Bounds are inclusive and may be equal. |
| `--terminal-cap` | Positive integer, `same`, or `random`. Overrides capacity on arcs leaving `s` or entering `t`. `same` applies the regular per-edge distribution. The override may exceed `--max-cap`. |
| `--store`, `--storage` | `list`, `matrix`, or `random`. Default `list`. The setting changes the data structure inside the generator. Both serialize the same graph bytes under matched resolved settings. |
| `--edge-order` | `sorted`, `shuffled`, or `random`. It changes the order of positive edge rows without changing the graph. Shuffling uses its own seed stream. |
| `--include-isolates` | `yes`, `no`, or `random`. Default `no`. A zero-capacity self-loop declares an isolated nonterminal. A TSV reader can use this row to retain the vertex and omit the self-loop from the residual network. The Python adapter preserves isolated vertices through the model’s vertex count. |
| `--seed` | Unsigned 64-bit integer or `random`. Omit it to draw a fresh seed. Use `--metadata` or `--style plain` to capture an automatically rolled seed. |
| `--random-all`, `--random` | Roll all unspecified applicable generation options. Explicit generation values win. Output paths and presentation settings stay under your control. Use `--style random` to roll a visual style. |
| `--out`, `--output` | Send TSV to a new path or `-` for stdout. Default `-`. |
| `--metadata` | Write a JSON record to a new path. See “Replaying an experiment.” |
| `--style` | Opt in with `sandwich`, `cowsay`, `fortress`, `plain`, or `random`. `plain` prints stats without art. The default displays no summary or decoration. |
| `--preview` | Show a row-to-column ASCII diagram for up to 16 vertices. A `+` marks an arc. |
| `--clean`, `--quiet`, `-q` | Suppress summary, art, and preview even when explicitly requested. Graph output stays headerless TSV. |
| `--help`, `--version` | Show help or the generator version. |

### How density works

The optional summary and JSON report selected eligible arcs divided by all eligible arcs. For the bipartite model, the denominator is **LEFT × RIGHT** and the mandatory terminal arcs are excluded from both density counts. The total arc count includes them. For a Bernoulli graph, the realized density varies around the requested probability. Protected path arcs can raise it. With density `0` and `--ensure-path yes`, only the protected route plus any mandatory bipartite terminal arcs are present.

For fixed degree, the denominator counts all legal ordered pairs. The numerator is exactly `(N − 1) × K`. The source always has one more available destination than an intermediate vertex when N ≥ 3, so the resulting density may differ slightly from the value used to select K.

### How weight balance works

Each eligible edge has its own reproducible quantile `u` in [0, 1), derived from the seed and the edge’s two numeric IDs. The uniform model places it in an integer bin from the minimum through the maximum. For a numeric balance `b`, the generator transforms the quantile to `b + (1 − b) × u^6` before binning. At **0**, most capacities are near the minimum with a long upper tail. At **1**, the ordinary capacity is exactly `--max-cap`. As balance increases, ordinary capacities converge toward the ceiling. Integer binning can make small ranges reach equality sooner.

The balance changes the total capacity as well as its concentration. For a tighter comparison, fix `--terminal-cap` and report actual source totals. A terminal override applies after the weight model. The value reported as **terminal cut upper bound** is min(total capacity leaving `s`, total capacity entering `t`). Run the solver for a certified maximum flow.

### List versus matrix

The list stores O(V + E) slots. The matrix reserves O(V²) cells and scans the full rows to emit nonzero arcs. Printing TSV removes storage details. The solver in this repository builds its own residual network from the adapted edge list. Use this flag to test graph construction and serialization, holding topology, capacity, and edge order fixed.

The generator bounds inputs at **4,096 vertices**, **1,000,000 ordinary arcs**, and capacities at **1,000,000,000**. Dense storage supports up to **2,048 vertices**. A rolled store chooses list for a graph that exceeds the matrix limit. Large, dense generation can take time even before a solver starts.

## Replaying an experiment

The JSON includes the version, Python version, seed, resolved family, size, capacity policy and bounds, terminal indices, store, edge order, graph statistics, and a shell-quoted `replay` command. The command prints TSV to stdout by default. Append `--out <new.tsv>` or redirect to a new file to save it.

```sh
python3 graph_generator.py --type digraph --size 64 --density random --weights random \
  --store random --seed 543 --out trial.tsv --metadata trial.json
```

Use the same generator version, resolved options, and Python release when reproducing a published experiment. The seed is split into independent streams for option selection, topology, terminal placement, path protection, and row shuffling. Capacities use a separate per-edge hash, so changing the density preserves the weights of common arcs when the seed, vertices, and capacity policy are fixed. A stored TSV is the definitive input for the solver benchmark.

### Experiment recipes

- **Capacity-range sweep.** Run the command below at ceilings `8`, `64`, `512`, and `4096` using the same seed for all ceilings. Repeat with new seeds, pairing the graphs by seed. Compare augmentations for the DFS methods and runtime for all three.
- **Edge-order sensitivity.** Duplicate the capacity-sweep input with `--edge-order shuffled` and keep every other setting fixed. Compare certified flow and augmentation counts. DFS can take different paths in a different input order.
- **Synthetic storage comparison.** Generate the same input under each `--store` and compare the files with `cmp` on macOS/Linux or `fc /b` on Windows. Time repeated generator runs separately if measuring construction cost.
- **Weighted bipartite comparison.** Compare default capacity-one matching with `--max-cap 100 --weights 0 --terminal-cap 12`, keeping size, density, and seed fixed. The weighted model allows more than one unit through a vertex.
- **Corner cases.** Use `--density 0 --ensure-path no` for known zero flow on a digraph or bipartite network. Add isolate declarations when the number of named vertices matters.
- **Meshes with thin bottlenecks.** Vary the grid aspect ratio and use `--density 70% --ensure-path yes --terminal-cap 2`. Compare opposite-corner and random terminals. Record the resulting terminal positions in JSON.
- **Repeats versus replicates.** Repeat solver timing on the *same* TSV to measure runtime noise. Generate additional seeds at the same parameters to measure variability between graph instances.

```sh
python3 graph_generator.py --type digraph --size 64 --density 15% --weights uniform \
  --max-cap 4096 --seed 543 --out capacity-4096.tsv --metadata capacity-4096.json

python3 graph_generator.py --type fixed-degree --size 128 --degree 6 --seed 543 \
  --ensure-path yes --style fortress --out degree-6.tsv
```

For a matched experiment, capture the actual density, V, E, capacity range, and terminal capacities. If you omit isolate declarations, an edge-list consumer learns nonterminal IDs only from the edges that mention them. The TSV terminal labels are always `s` and `t` wherever their arcs appear. The metadata reports both the intended vertex count and the solver-visible count.

## Use a generated network with the repository solver

The existing benchmark still runs its configured generators. To use Sandwich Forge in your own benchmark, parse the generation options, resolve them, and pass the result to the adapter. It preserves the numeric terminal IDs, all vertices, and the generated edge order. Use a fresh network for each solve because the solver updates edge flows.

```python
from algorithms.flows import FordFulkersonAlgorithm
from graph_generator import cli, resolve
from graphs.forge import build_network

options = cli().parse_args(["--type", "mesh", "--size", "2x3", "--seed", "543"])
network = build_network(*resolve(options))
print(FordFulkersonAlgorithm().solve(network).max_flow)  # 21
```

Run `python3 -m unittest -v test_forge` from the repository root. The checks cover a known-flow mesh, an edgeless graph, randomized terminals, and equivalent list and matrix inputs.

### Code map

| Routine | Role |
| --- | --- |
| `cli`, `resolve`, `choose_family`, `resolve_size`, `make_layout` | Parse and validate arguments, decide any random parameters, and establish the vertex layout and terminals. |
| `game_stream`, `assign_capacity` | Separate random decisions and map a stable per-edge quantile to a positive integer capacity. |
| `candidate_arcs`, `mesh_neighbors`, `planted_path`, `pick_topology` | Describe eligible arcs, optionally protect one route, and apply Bernoulli sampling or exact degree. |
| `AdjacencyList`, `AdjacencyMatrix`, `sketch_graph` | Store and serialize the same graph with either backend. |
| `analyze`, `replay_args`, `write_tsv` | Compute diagnostics, provide a resolved command, and write solver-compatible data. |
| `decoration`, `preview`, `describe`, `main` | Render terminal feedback, assemble metadata, and handle file output and CLI errors. |

### Troubleshooting

- **“Output already exists.”** Choose a new filename or explicitly move the old file before running again.
- **“Matrix storage supports up to 2,048 vertices.”** Use `--store list` or reduce the total size. For a mesh, multiply the dimensions to get V.
- **Maximum flow is 0.** Use `--style plain` or inspect metadata for an unreachable sink. Increase density, use another seed, or add `--ensure-path yes`.
- **The generator ran but the output file is empty.** An empty TSV is a valid zero-edge graph. An edgeless network has a maximum flow of zero.
- **Bipartite weights stay at 1.** Increase `--max-cap` if you want weighted bipartite flow.
- **The solver uses fewer vertices than requested.** Recreate the graph with `--include-isolates yes` or use metadata to keep the intended V in your analysis.

### Attribution

Graph families follow the TCSS 543A final-project discussion and course graph examples. The generator uses original Python code and standard-library randomness and hashing. Terminology follows Kleinberg and Tardos, *Algorithm Design*, chapter 7. The ASCII illustrations are original drawings inspired by classic cowsay, Dwarf Fortress, and the team name. OpenAI Codex assisted Zach Turk with this CLI draft, documentation, and verification.

[TCSS 543A project brief](https://canvas.uw.edu/courses/1923030/files/156418868?wrap=1) · [December 2 project discussion](https://canvas.uw.edu/courses/1923030/discussion_topics/10892082) · [Canvas test-fixture clarifications](https://canvas.uw.edu/courses/1923030/discussion_topics/10728354)
