# Maximum-flow algorithms

**Sour Cabbage Sandwich · TCSS 543A Advanced Algorithms · University of Washington Tacoma · Autumn 2026**

This repository contains Python implementations of DFS Ford–Fulkerson,
capacity-scaling Ford–Fulkerson, and FIFO preflow-push for directed,
integer-capacity networks. It includes three default benchmark generators and
Sandwich Forge for reproducible edge-list inputs. Start with the smoke test,
then use the solver API to grade a supplied graph.

## Run the smoke test

Use Python **3.10 or later** from the repository root. The standard library is
the only dependency. There is no build step, package installation, network
access, or IDE requirement. If your environment uses `python` for Python 3,
substitute it for `python3` throughout.

```sh
python3 --version
python3 -m unittest discover -v
printf 'n\n' | python3 main.py
```

The three existing tests cover a known-flow mesh, an edgeless digraph with
isolates, and equal results for the two generator stores. The last command
answers the interactive export prompt with `n`, so it exits without writing a CSV.

| Default graph, in output order | Vertices | Directed arcs | Maximum flow |
| --- | ---: | ---: | ---: |
| Random (G(n, p)) | 50 | 343 | 185 |
| Mesh | 52 | 95 | 53 |
| Bipartite | 42 | 111 | 781 |

These results use the checked-in properties and generator order. Timing fields
vary by run. The smoke test and examples in this README were verified on
CPython 3.14.8, macOS 26.6.2 (arm64).

## Machine-readable grading contract

The first JSON block below declares the verified commands, stable values, and
interfaces for this checkout. Commands use the repository root as their
working directory. An automated grader can pass the supplied input to
`subprocess.run(..., input=..., text=True, capture_output=True)` and compare
numeric results. Keep stdout and stderr separate when capturing generator
output. The student benchmark's timings are observations and are unsuitable
as pass/fail thresholds.

```json
{
  "minimum_python": "3.10",
  "dependencies": [],
  "working_directory": ".",
  "tests": {
    "argv": ["python3", "-m", "unittest", "discover", "-v"],
    "expected_exit_code": 0
  },
  "benchmark": {
    "argv": ["python3", "main.py"],
    "stdin": "n\n",
    "expected_exit_code": 0,
    "max_flow_stdout_regex": "(?m)^  Max Flow +: ([0-9]+)$",
    "expected_max_flows_in_order": [185, 53, 781]
  },
  "solver_api": {
    "module": "algorithms.flows",
    "method": "solve",
    "input_type": "model.flow_network.FlowNetwork",
    "result_type": "model.flow_network.FlowResult",
    "result_field": "max_flow",
    "mutates": ["FlowNetwork.edges[*].flow"],
    "classes": {
      "dfs": "FordFulkersonAlgorithm",
      "scaling": "ScalingFordFulkersonAlgorithm",
      "preflow-push": "PreflowPushAlgorithm"
    }
  },
  "hand_check": {
    "expected_max_flow": 3,
    "expected_edge_flows_in_order": [2, 2, 1],
    "observed_return_values": {
      "dfs": 3,
      "scaling": 3,
      "preflow-push": -3
    },
    "known_failure": "preflow-push returns signed source excess"
  },
  "seeded_mesh": {
    "generate_argv": ["python3", "graph_generator.py", "--type", "mesh", "--size", "2x3", "--seed", "543", "--clean"],
    "expected_exit_code": 0,
    "stdout_format": "UTF-8 TSV with no header",
    "columns": ["tail", "head", "capacity"],
    "source_label": "s",
    "sink_label": "t",
    "expected_max_flow": 21
  }
}
```

## Solver availability and known issue

| Algorithm | Class | Status in this checkout |
| --- | --- | --- |
| DFS Ford–Fulkerson, Ch. 7.1 | `FordFulkersonAlgorithm` | Implemented and enabled in `main.py`. |
| Capacity-scaling Ford–Fulkerson, Ch. 7.3 | `ScalingFordFulkersonAlgorithm` | Implemented. Call `solve` directly or select `scaling` in the fixture runner below. |
| FIFO preflow-push, Ch. 7.4 | `PreflowPushAlgorithm` | Implemented. Its current return value has the wrong sign for positive flows. |

The default CLI prints one result per graph for DFS. For all three methods,
call each class with a fresh copy of the same network. On the hand-check below,
DFS and scaling return **3**. FIFO preflow-push assigns the same edge flows
`[2, 2, 1]` but returns **−3** because it reports source excess, defined as
inflow minus outflow. The expected maximum flow is **3**. A check of the
returned value should report the discrepancy as a failure.

## Grade a supplied graph

`main.py` generates its own benchmark graphs. To pass an exact fixture to the
solver, construct a `FlowNetwork` or use the edge-list example below. The solver's
return value is an integer at `result.max_flow`. The call resets original edge
flows and writes their solved values back to `edge.flow`.

### Direct Python example

```python
from algorithms.flows import FordFulkersonAlgorithm, ScalingFordFulkersonAlgorithm
from model.flow_network import Edge, FlowNetwork

for solver_class in (FordFulkersonAlgorithm, ScalingFordFulkersonAlgorithm):
    network = FlowNetwork(
        node_count=3,
        source=0,
        sink=2,
        edges=[Edge(0, 1, 3), Edge(1, 2, 2), Edge(0, 2, 1)],
        graph_type="hand-check",
    )
    result = solver_class().solve(network)
    assert result.max_flow == 3
    assert [edge.flow for edge in network.edges] == [2, 2, 1]
    print(result.max_flow)
```

The example prints `3` twice. To reproduce the preflow-push discrepancy, use
`PreflowPushAlgorithm` with the same input and compare its reported value
and final edge flows against the grading contract above.

Use contiguous numeric vertex IDs from `0` through `node_count - 1`, with
distinct source and sink IDs and nonnegative integer capacities. Put each
original arc in the edge list once, including parallel arcs when the input
contains them. Preserve row order to reproduce the same DFS choices. Preserve
the vertex count even if some vertices have no incident arcs.

### Generate and solve an edge-list file

The following POSIX shell example generates a reproducible fixture, reads the
three-column course format, and prints only the maximum flow. Run the two
commands from the repository root. Use a fresh path for `grid.tsv`, since Forge
refuses to replace an existing file.

```sh
python3 graph_generator.py --type mesh --size 2x3 --seed 543 --clean --out grid.tsv

python3 - grid.tsv s t <<'PY'
from pathlib import Path
import sys

from algorithms.flows import (
    FordFulkersonAlgorithm,
    PreflowPushAlgorithm,
    ScalingFordFulkersonAlgorithm,
)
from model.flow_network import Edge, FlowNetwork

filename, source, sink, *options = sys.argv[1:]
method = options[0] if options else "dfs"
solvers = {
    "dfs": FordFulkersonAlgorithm,
    "scaling": ScalingFordFulkersonAlgorithm,
    "preflow-push": PreflowPushAlgorithm,
}
if len(options) > 1 or method not in solvers:
    raise SystemExit("choose dfs, scaling, or preflow-push")
if source == sink:
    raise SystemExit("source and sink must be distinct")

path = Path(filename)
ids = {source: 0, sink: 1}
edges = []
for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
    fields = line.partition("#")[0].split()
    if not fields:
        continue
    try:
        tail, head, raw_capacity = fields
        capacity = int(raw_capacity)
        if capacity < 0:
            raise ValueError
    except ValueError:
        raise SystemExit(f"{path}:{line_number}: expected tail head nonnegative_capacity")
    tail_id = ids.setdefault(tail, len(ids))
    head_id = ids.setdefault(head, len(ids))
    if capacity > 0 and tail_id != head_id:
        edges.append(Edge(tail_id, head_id, capacity))

network = FlowNetwork(len(ids), ids[source], ids[sink], edges, path.stem)
print(solvers[method]().solve(network).max_flow)
PY
```

Expected output for `grid.tsv` is `21` with DFS (the default) or with scaling.
To select a different method, add `scaling` or `preflow-push` after the sink
argument and before `<<'PY'`. The preflow-push call currently prints `-21` for
that mesh. For another graph, change the filename and terminal labels on the
`python3 -` line. For example, use
`python3 - /path/to/graphGenerationCode/Mesh/smallMesh.txt s t` with the same
here-document after extracting the Canvas sample archive. Its expected value
is `6`.

The example accepts blank lines, comments starting with `#`, or whitespace
between the three fields. Zero-capacity rows retain vertex IDs. Self-loops
contribute neither net flow nor cut capacity and are omitted from the
network passed to the solver. Both terminals are declared even for an empty
file. For manual review, check `0 <= flow <= capacity` on each arc, zero net
flow at intermediate vertices, and equality between the reported flow and a
known cut bound when one is available.

| Canvas sample, relative to the extracted archive | Expected flow |
| --- | ---: |
| `Bipartite/g1.txt` | 150 |
| `Bipartite/g2.txt` | 898 |
| `FixedDegree/20v-3out-4min-355max.txt` | 368 |
| `FixedDegree/100v-5out-25min-200max.txt` | 517 |
| `Mesh/smallMesh.txt` | 6 |
| `Mesh/mediumMesh.txt` | 39 |
| `Random/n10-m10-cmin5-cmax10-f30.txt` | 25 |
| `Random/n100-m100-cmin10-cmax20-f949.txt` | 949 |

The small random fixture ends in `f30`. Use the instructor's corrected result
of **25**. The archive also contains `Bipartite/output.txt`, which has no
published expected flow in the Q&A. [Canvas fixture archive](https://canvas.uw.edu/courses/1923030/files/153237797?wrap=1) · [Instructor's fixture clarifications](https://canvas.uw.edu/courses/1923030/discussion_topics/10728354)

## How the DFS implementation works

1. Build adjacency rows with a forward and a reverse residual arc for each
   original arc. The reverse index lets a push update both in constant time.
2. Search positive residual capacity with a stack. Each discovered vertex
   has one parent for that search. A stack entry carries the smallest capacity
   seen along its path.
3. On reaching the sink, send that bottleneck and update the residual pairs.
   Reverse capacity permits subsequent paths to cancel previously sent flow.
4. When the sink becomes unreachable, flow equals the capacity of the cut
   induced by the reachable set. Recover each original arc's flow from its
   input capacity minus forward residual capacity.

For integer capacities, a successful augmentation increases the flow by at
least one. With `V` vertices, `E` original arcs, and maximum flow value `F`,
one DFS search takes O(V + E) time and the run takes
O((V + E)(F + 1)) time and O(V + E) auxiliary space. Arc order can change
which paths the stack explores and therefore runtime. The return object
contains the flow value. This implementation does not emit a separate
min-cut certificate or an augmentation count.

### Capacity scaling

The scaling solver also uses residual arc pairs and a stack. It starts at the
largest power of two that fits an outgoing source arc's capacity, with a
minimum threshold of one. Each search considers only arcs with residual
capacity at least that threshold. Successful searches send the full path
bottleneck. A failed search halves the threshold. With integer capacities,
the search at threshold one considers all usable residual arcs, so the
last failed search establishes optimality.

### FIFO preflow-push

The preflow solver raises the source height to `V` and saturates its outgoing
arcs. Intermediate vertices may temporarily hold flow in excess of what they
send onward. A FIFO queue holds nonterminal vertices with positive excess.
An active vertex pushes only along a positive residual arc to a vertex
one height lower. If it cannot push, it relabels to one above its lowest
residual neighbor. Discharge continues until the vertex has no excess.
At termination, the solver copies the assigned edge flows out of the
residual graph. The known issue above concerns how it reports the final
value.

## Reproduce the benchmark and CSV

`main.py` resolves [`config/benchmark.properties`](config/benchmark.properties)
relative to the script. The service seeds each registered generator with the
configured seed plus its zero-based index. The current order is random,
mesh, then bipartite.

| Property | Default | What it controls |
| --- | --- | --- |
| `random.seed` | 42 | Base seed. The committed run uses 42, 43, and 44. |
| `default.node.count` | 50 | Random graph vertex count including terminals. Clamped to at least 2. |
| `edge.probability` | 0.15 | Inclusion probability for legal random arcs and bipartite cross-partition arcs. Use a value from 0 through 1. |
| `mesh.rows`, `mesh.cols` | 5, 10 | Grid dimensions excluding the 2 terminals. Each dimension is clamped to at least 2. |
| `bipartite.left`, `bipartite.right` | 20, 20 | Partition sizes excluding the 2 terminals. Each size is clamped to at least 1. |
| `capacity.min`, `capacity.max` | 1, 100 | Inclusive integer capacity range. Use nonnegative values. The generator sorts the two bounds. |
| `warmup.runs` | 1 | Parsed configuration field. The current service times one solve per case with no warmup loop. |

The random graph samples legal ordered vertex pairs. The benchmark mesh
attaches the source and sink at the left and right boundaries and connects
cells to the right and down. The benchmark bipartite graph assigns weighted
capacities and gives each left vertex a right neighbor even when all of its
trials fail. Forge also offers mesh and bipartite models with different
construction rules. Use the same generator and saved input for matched
solver comparisons.

To export after a run, supply `y` at the prompt or use
`printf 'y\n' | python3 main.py`. The CLI writes
`~/Downloads/flow_benchmark_YYYYMMDD_HHMMSS.csv` in local time. To avoid a
Downloads write in an automated grader, supply `n`. From Python,
`service.csv_exporter.export(metrics, output_dir=Path(...))` accepts a
chosen directory and returns the actual filename.

| CSV column | Type | Meaning |
| --- | --- | --- |
| `algorithm_name` | text | Name reported by the solver. |
| `graph_type` | text | Generated or supplied graph label. |
| `node_count` | integer | Vertex count including terminals and any isolates. |
| `edge_count` | integer | Number of original directed arcs in the input. |
| `max_flow` | integer | Value returned by the solver. |
| `algorithm_time_ns` | integer | Wall-clock interval around `solve` including internal residual setup. |
| `algorithm_time_ms` | decimal text | Inner interval converted to milliseconds and printed to four decimal places. |
| `total_run_time_ms` | decimal text | Enclosing timed interval in milliseconds, printed to four decimal places. |

Use a CSV parser because graph labels can contain commas. Graph generation,
metrics formatting, printing, and export sit outside the two timers. The
benchmark reports one wall-clock sample per algorithm and graph. A report
that compares timings should record the input, configuration, Python and OS
versions, and the repeated measurements used for that comparison.

## Generate new test inputs

```sh
python3 graph_generator.py --help
python3 graph_generator.py --type digraph --size 64 --density 15% \
  --max-cap 4096 --seed 543 --clean --out sweep.tsv --metadata sweep.json
```

Forge prints headerless TSV to stdout by default and sends opt-in preview or
art to stderr. Both output paths above must be new files in existing
directories. The metadata includes the seed, resolved settings, actual
graph statistics, and a replay command. Record the exact TSV for each result.
Use `--include-isolates yes` when a file must declare isolated nonterminals.
In Python, `graphs.forge.build_network(*resolve(options))` preserves the
complete vertex layout without needing TSV round-tripping.

[Sandwich Forge reference and experiment recipes](Graph_Generator_Guide.md)

## Source map and routine index

| Module | Routines and purpose |
| --- | --- |
| [`main.py`](main.py) | `main` loads settings, registers solvers and generators, and runs the benchmark. `print_metrics` formats one sample for stdout. |
| [`algorithms/flows.py`](algorithms/flows.py) | `FlowAlgorithm.algorithm_name` exposes the display name, and `FlowAlgorithm.solve` defines the input and return contract. `_ResEdge` holds a residual entry and reverse index. `FordFulkersonAlgorithm.solve` performs stack-based augmentations. `ScalingFordFulkersonAlgorithm.solve` restricts augmenting searches to the active capacity threshold. `PreflowPushAlgorithm.solve` discharges excess via a FIFO queue, and its nested `enqueue` schedules eligible vertices once. Each solver writes back edge flows and supplies its own `algorithm_name`. |
| [`model/flow_network.py`](model/flow_network.py) | `Edge` stores endpoints, capacity, and assigned flow. `FlowNetwork` describes a network and its terminals. `FlowResult` holds the maximum flow. |
| [`model/benchmark_metrics.py`](model/benchmark_metrics.py) | `BenchmarkMetrics` records graph, solver, result, and timing fields. `algorithm_time_ms` converts the inner timer to milliseconds. |
| [`config/properties.py`](config/properties.py) | `BenchmarkProperties` defines defaults. `from_properties_file` loads recognized keys and converts them to numeric types. |
| [`graphs/generators.py`](graphs/generators.py) | `GraphGenerator` defines `graph_type_name` and `generate`. `RandomGraphGenerator.generate` samples a digraph, `MeshGraphGenerator.generate` builds the grid, and its `cell_id` maps grid cells to numeric IDs. `BipartiteGraphGenerator.generate` constructs the layered network and supplies fallback neighbors. Each generator's `graph_type_name` labels its cases. `_rand_capacity` draws an integer within the configured range. |
| [`graphs/forge.py`](graphs/forge.py) | `build_network` turns a resolved Forge graph into an independent `FlowNetwork` with all vertices, endpoints, and ordered arcs. |
| [`service/benchmark_service.py`](service/benchmark_service.py) | `BenchmarkService.__init__` retains settings. `build_networks` seeds and invokes generators. `run_single` measures a solve and returns the metrics. |
| [`service/csv_exporter.py`](service/csv_exporter.py) | `default_downloads_dir` supplies the default destination. `export` writes and returns the CSV. `CsvMetricsExporter` is a placeholder instantiated by the CLI. |
| [`test_forge.py`](test_forge.py) | `ForgeIntegrationTests.test_seeded_mesh` checks the known flow, `test_empty_digraph_preserves_isolates` checks zero flow, and `test_random_terminals_and_matched_stores` checks reproducibility across stores. |

| [`graph_generator.py`](graph_generator.py) component | Routines and purpose |
| --- | --- |
| Settings and labels | `Settings` holds resolved options. `Layout` stores the vertex arrangement. `Layout.labels` maps numeric IDs to TSV names. |
| Storage | `AdjacencyList` and `AdjacencyMatrix` each provide `__init__` for allocation, `add` to write one arc, and `edges` to enumerate arcs in canonical order. |
| Option validation | `integer` checks bounds, `fraction` parses ratios, `resolve_size` parses or rolls dimensions, and `choose_family` resolves the graph model. `resolve` assembles validated settings and its nested `option` resolves explicit or random values. |
| Seed and topology | `game_stream` derives an independent random stream, `make_layout` chooses vertex IDs and terminals, and `mesh_neighbors` enumerates orthogonal neighbors. `candidate_arcs` yields legal arcs, `planted_path` chooses a protected route, and `pick_topology` selects the actual graph. |
| Weights and diagnostics | `assign_capacity` computes reproducible capacities, `sketch_graph` builds and orders weighted edges, and `analyze` computes reachability and other input diagnostics. |
| Serialization and CLI | `replay_args` emits resolved CLI arguments, `write_tsv` writes the edge list, `decoration`, `preview`, and `describe` produce optional human-readable output, `cli` builds the argument parser, and `main` runs generation and writes the outputs. |

## Course submission checklist

- Package the exact test inputs and their output files alongside the runnable
  sources. Record the commit, Python version, and OS used for the output.
- Include screenshots of the runs with an explanation of the reported values.
- Upload the ZIP and separate documentation PDF in Canvas. Use the routine
  index above when preparing the PDF and include a worked output for every
  submitted test file.

[Canvas code and testing assignment](https://canvas.uw.edu/courses/1923030/assignments/11748040) · [Project brief](https://canvas.uw.edu/courses/1923030/files/156418868?wrap=1)

## References and AI appendix

- Jon Kleinberg and Éva Tardos, *Algorithm Design* (2006), Chapter 7,
  sections 7.1, 7.3, and 7.4.
- The project brief and Canvas Q&A provide the assignment requirements, sample
  input format, fixture archive, and published expected values.
- Devin Arroyo contributed the DFS solver and benchmark scaffold. Sergey
  Rogozin contributed the scaling implementation. Zach Turk contributed
  Sandwich Forge and the adapter and integrated the team's FIFO
  implementation. [Graph generator](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/1) · [Scaling](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/3) · [Preflow-push](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/5)

OpenAI Codex (GPT-6.2 Sol) assisted with this documentation update. The prompt
was:

> your task is a new pull request to Devin's git repo. The task is to add extensive pep8 comments throughout the code, to exceed instructor's project requirements.
>
> The next task is to add an exceptionally thorough readme file. The file is required to be human friendly for our course grader, and also machine friendly for automated grading.

The follow-up prompt was:

> readme looks good. there's new code and merge conflicts. roll-back the PR, redo the readme and comments for the latest changes on master and re-submit pr

Verification included reviewing each module, executing the README examples,
comparing the code's structure with the pre-documentation revision, and
running the existing test suite. The generator contribution's attribution is
recorded in [the generator guide](Graph_Generator_Guide.md#attribution).
