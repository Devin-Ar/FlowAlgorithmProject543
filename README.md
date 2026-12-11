# Maximum-flow algorithms

**Sour Cabbage Sandwich · TCSS 543A Advanced Algorithms · University of Washington Tacoma · Autumn 2026**

This repository contains Python implementations of DFS Ford–Fulkerson,
capacity-scaling Ford–Fulkerson, and FIFO preflow-push for directed,
integer-capacity networks. It includes three default benchmark generators and
Sandwich Forge for reproducible edge-list inputs. Run `python3 main.py graph.tsv`
to get the maximum flow from all three solvers.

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

The tests cover an edgeless digraph, matching generator stores, file-mode
results and errors, a large integer bottleneck, and the recorded premade
benchmark and CSV export. The benchmark runs all three methods per graph.

| Default graph, in output order | Vertices | Directed arcs | Maximum flow |
| --- | ---: | ---: | ---: |
| Random (G(n, p)) | 50 | 343 | 185 |
| Mesh | 52 | 95 | 53 |
| Bipartite | 42 | 111 | 781 |

These results use the checked-in properties and generator order. Timing fields
vary by run. The smoke test and examples in this README were verified on
CPython 3.10.22 (arm64) and 3.14.8 (x86_64) on macOS 26.6.2.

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
    "expected_max_flows_in_order": [185, 185, 185, 53, 53, 53, 781, 781, 781]
  },
  "file_cli": {
    "argv": ["python3", "main.py", "graph.tsv"],
    "stdin": null,
    "stdout_format": "headerless TSV",
    "columns": ["method", "max_flow"],
    "source_label": "s",
    "sink_label": "t",
    "default_methods": ["dfs", "scaling", "preflow-push"],
    "method_flag": "--method",
    "method_choices": ["all", "dfs", "scaling", "preflow-push", "ford-fulkerson"],
    "expected_exit_code": 0,
    "input_error_exit_code": 2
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
      "preflow-push": 3
    }
  },
  "seeded_mesh": {
    "generate_argv": ["python3", "graph_generator.py", "--type", "mesh", "--size", "2x3", "--seed", "543", "--clean"],
    "expected_exit_code": 0,
    "stdout_format": "UTF-8 TSV with no header",
    "columns": ["tail", "head", "capacity"],
    "source_label": "s",
    "sink_label": "t",
    "expected_max_flow": 21,
    "expected_file_cli_stdout": "dfs\t21\nscaling\t21\npreflow-push\t21\n"
  }
}
```

## Solver availability

| Algorithm | Class | CLI selection |
| --- | --- | --- |
| DFS Ford–Fulkerson, Ch. 7.1 | `FordFulkersonAlgorithm` | `--method dfs` |
| Capacity-scaling Ford–Fulkerson, Ch. 7.3 | `ScalingFordFulkersonAlgorithm` | `--method scaling` |
| FIFO preflow-push, Ch. 7.4 | `PreflowPushAlgorithm` | `--method preflow-push` |

With a graph path, `main.py` runs all three methods unless a method is
selected. Running without a graph compares all three on the configured
benchmark graphs.

## Grade a supplied graph

Use a UTF-8 edge list with one directed edge per line and three fields for
tail, head, and nonnegative integer capacity. File mode uses terminal
labels `s` and `t` by default. Use `--source` and `--sink` to change them.
The Python API accepts any distinct terminal IDs.

```sh
python3 main.py graph.tsv
python3 main.py graph.tsv --method scaling
```

File mode prints one headerless TSV row per selected solver to stdout. Each
row contains the method name and its integer maximum flow. `--method all`
explicitly selects all three. The alias `--method ford-fulkerson` selects
`dfs`. File mode runs without an export prompt.
Invalid arguments, unreadable files, and malformed edge rows exit with
code 2 and a diagnostic on stderr.

### Direct Python example

The solver's return value is at `result.max_flow`. Each solve starts from
zero flow and writes the final assignments back to `edge.flow`.

```python
from algorithms.flows import (
    FordFulkersonAlgorithm,
    PreflowPushAlgorithm,
    ScalingFordFulkersonAlgorithm,
)
from model.flow_network import Edge, FlowNetwork

for solver_class in (
    FordFulkersonAlgorithm,
    ScalingFordFulkersonAlgorithm,
    PreflowPushAlgorithm,
):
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

The example prints `3` three times, one line per solver.

Use contiguous numeric vertex IDs from `0` through `node_count - 1`, with
distinct source and sink IDs and nonnegative integer capacities. Put each
original arc in the edge list once, including parallel arcs when the input
contains them. Preserve row order to reproduce the same DFS choices. Preserve
the vertex count even if some vertices have no incident arcs.

### Generate and solve an edge-list file

Use a fresh path for `grid.tsv`, since Forge refuses to replace an
existing file.

```sh
python3 graph_generator.py --type mesh --size 2x3 --seed 543 --clean --out grid.tsv
python3 main.py grid.tsv
```

Expected output

```text
dfs	21
scaling	21
preflow-push	21
```

After extracting the Canvas sample archive, pass its graph path to the
same CLI. For example, the small mesh reports `6` for every method.

```sh
python3 main.py /path/to/graphGenerationCode/Mesh/smallMesh.txt
```

File mode accepts blank lines, comments starting with `#`, or whitespace
between the three fields. Zero-capacity rows retain vertex IDs. Self-loops
contribute neither net flow nor cut capacity and are omitted from the
network passed to the solver. Both terminals are declared even for an empty
file. For manual review, check `0 <= flow <= capacity` on each arc, zero net
flow at intermediate vertices, and equality between the reported flow and a
known cut bound when one is available.

Each of the eight Canvas fixtures below produced the published value with
all three solvers in the default CLI run and in individual `--method` runs.
Direct checks also verified edge capacity, flow conservation, and residual
cuts for all three solvers on each fixture.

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
An active vertex scans from its current arc and pushes to a residual
neighbor one level lower. After exhausting its arcs, it relabels to one
above the minimum residual-neighbor height, resets its cursor, and
rejoins the queue with any remaining excess.
At termination, the solver copies the assigned edge flows out of the
residual graph and returns the sink's net inflow as the maximum flow.

## Reproduce the benchmark and CSV

### Follow Devin's PowerShell demo

Open PowerShell in the project folder. If needed, create the local environment
with `py -3 -m venv .venv`. Run the default benchmark first and enter `n` at the
CSV prompt. Each algorithm returns 185 for Random, 53 for Mesh, and 781 for
Bipartite.

```powershell
.\.venv\Scripts\python.exe main.py
```

Create `premade` and generate the two seeded graphs. Use an empty folder on
a repeat run because Forge protects existing files.

```powershell
mkdir -Force .\premade | Out-Null
.\.venv\Scripts\python.exe graph_generator.py --type mesh --size 4x4 --min-cap 1 --max-cap 25 --seed 543 --out ".\premade\mesh_example.tsv"
.\.venv\Scripts\python.exe graph_generator.py --type digraph --size 24 --density 25% --min-cap 1 --max-cap 50 --seed 543 --out ".\premade\digraph_example.tsv"
.\.venv\Scripts\python.exe main.py --premade-dir .\premade
```

The digraph returns **84** and the mesh returns **5** under each method.
Enter `y` to export six rows to a timestamped CSV in Downloads. On macOS
or Linux, use `python3`, `mkdir -p premade`, and forward slashes.

`--premade-dir` reads top-level `.tsv` and `.txt` files. Use
`--premade-files file1.tsv file2.txt` to select specific graphs for benchmarking.
A positional file path prints machine-readable TSV with no prompt. An empty
premade directory produces an input error.

### Default graph settings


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
| [`main.py`](main.py) | `main` dispatches to file mode or the benchmark. `read_network` loads a graph for file mode. `_collect_premade_paths` resolves benchmark files. `run_benchmark` measures all three solvers on every graph. `print_metrics` formats one benchmark sample for stdout. |
| [`algorithms/flows.py`](algorithms/flows.py) | `FlowAlgorithm.algorithm_name` exposes the display name, and `FlowAlgorithm.solve` defines the input and return contract. `_ResEdge` holds a residual entry and reverse index. `FordFulkersonAlgorithm.solve` performs stack-based augmentations. `ScalingFordFulkersonAlgorithm.solve` restricts augmenting searches to the active capacity threshold. `PreflowPushAlgorithm.solve` discharges excess via a FIFO queue, and its nested `enqueue` schedules eligible vertices once. Each solver writes back edge flows and supplies its own `algorithm_name`. |
| [`model/flow_network.py`](model/flow_network.py) | `Edge` stores endpoints, capacity, and assigned flow. `FlowNetwork` describes a network and its terminals. `FlowResult` holds the maximum flow. |
| [`model/benchmark_metrics.py`](model/benchmark_metrics.py) | `BenchmarkMetrics` records graph, solver, result, and timing fields. `algorithm_time_ms` converts the inner timer to milliseconds. |
| [`config/properties.py`](config/properties.py) | `BenchmarkProperties` defines defaults. `from_properties_file` loads recognized keys and converts them to numeric types. |
| [`graphs/generators.py`](graphs/generators.py) | `GraphGenerator` defines `graph_type_name` and `generate`. `RandomGraphGenerator.generate` samples a digraph, `MeshGraphGenerator.generate` builds the grid, and its `cell_id` maps grid cells to numeric IDs. `BipartiteGraphGenerator.generate` constructs the layered network and supplies fallback neighbors. Each generator's `graph_type_name` labels its cases. `_rand_capacity` draws a configured capacity. `load_edge_list` parses graph files and `clone_network` resets edge flows. `PremadeGraphGenerator` can load paths or a directory and replay fresh network copies. |
| [`graphs/forge.py`](graphs/forge.py) | `build_network` turns a resolved Forge graph into an independent `FlowNetwork` with all vertices, endpoints, and ordered arcs. |
| [`service/benchmark_service.py`](service/benchmark_service.py) | `BenchmarkService.__init__` retains settings. `build_networks` seeds and invokes generators. `run_single` measures a solve and returns the metrics. |
| [`service/csv_exporter.py`](service/csv_exporter.py) | `default_downloads_dir` supplies the default destination. `export` writes and returns the CSV. `CsvMetricsExporter` is a placeholder instantiated by the CLI. |
| [`test_forge.py`](test_forge.py) | `ForgeIntegrationTests.test_seeded_mesh` checks the known flow, `test_empty_digraph_preserves_isolates` checks zero flow, and `test_random_terminals_and_matched_stores` checks reproducibility across stores. |
| [`test_main.py`](test_main.py) | `FileCliTests.run_solver` invokes the CLI on temporary input. `test_all_methods_by_default` checks ordered TSV output, `test_requested_method` checks single-solver selection, and `test_invalid_capacity_reports_line` checks diagnostics and exit status. Other file-mode tests cover terminal labels and large capacities. `BenchmarkCliTests` checks the recorded workflow, CSV, and empty-directory error. |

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

## References and contributions

- Jon Kleinberg and Éva Tardos, *Algorithm Design* (2006), Chapter 7,
  sections 7.1, 7.3, and 7.4.
- The project brief and Canvas Q&A provide the assignment requirements, sample
  input format, fixture archive, and published expected values.
- Devin Arroyo contributed the DFS solver and benchmark scaffold. Sergey
  Rogozin contributed the scaling implementation. Zach Turk contributed
  Sandwich Forge and the adapter and integrated the team's FIFO
  implementation. [Graph generator](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/1) · [Scaling](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/3) · [Preflow-push](https://github.com/Devin-Ar/FlowAlgorithmProject543/pull/5)
