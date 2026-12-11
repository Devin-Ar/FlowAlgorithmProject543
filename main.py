"""Solve an input edge list or run the configured benchmark."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from algorithms.flows import (
    FlowAlgorithm,
    FordFulkersonAlgorithm,
    PreflowPushAlgorithm,
    ScalingFordFulkersonAlgorithm,
)
from config.properties import BenchmarkProperties
from graphs.generators import (
    BipartiteGraphGenerator,
    GraphGenerator,
    MeshGraphGenerator,
    RandomGraphGenerator,
    clone_network,
    load_edge_list,
)
from model.benchmark_metrics import BenchmarkMetrics
from model.flow_network import FlowNetwork
from service.benchmark_service import BenchmarkService
from service.csv_exporter import CsvMetricsExporter, export


SOLVERS = {
    "dfs": FordFulkersonAlgorithm,
    "scaling": ScalingFordFulkersonAlgorithm,
    "preflow-push": PreflowPushAlgorithm,
}


def read_network(path: Path, source: str = "s", sink: str = "t") -> FlowNetwork:
    """Read one edge list for file mode and label it with its filename stem."""
    network = load_edge_list(path, source, sink)
    network.graph_type = path.stem
    return network


def _collect_premade_paths(
    premade_dir: Path | None, premade_files: Sequence[Path] | None
) -> list[Path]:
    """Collect top-level .tsv and .txt files followed by explicit paths."""
    paths: list[Path] = []
    if premade_dir is not None:
        if not premade_dir.is_dir():
            raise ValueError(f"premade directory does not exist: {premade_dir}")
        for pattern in ("*.tsv", "*.txt"):
            paths.extend(sorted(path for path in premade_dir.glob(pattern) if path.is_file()))
    if premade_files:
        for file_path in premade_files:
            if not file_path.is_file():
                raise ValueError(f"premade file does not exist: {file_path}")
            paths.append(file_path)
    if premade_dir is not None and not paths:
        raise ValueError(f"no .tsv or .txt graph files found in {premade_dir}")
    return paths


def print_metrics(m: BenchmarkMetrics) -> None:
    """Print a run's label, graph size, max flow, and measured times."""
    print(f"ALGORITHM : {m.algorithm_name}")
    print(f"  Graph Type    : {m.graph_type} (V={m.node_count}, E={m.edge_count})")
    print(f"  Max Flow      : {m.max_flow}")
    print(f"  Algorithm Time: {m.algorithm_time_ms:.4f} ms ({m.algorithm_time_ns} ns)")
    print(f"  Total Run Time: {m.total_run_time_ms:.4f} ms")


def run_benchmark(
    premade_dir: Path | None = None,
    premade_files: Sequence[Path] | None = None,
) -> None:
    """Run the benchmark and prompt for CSV export.

    Read the configuration next to this script. A response of `y` or
    `yes` writes a CSV to the default Downloads directory. Any other
    supplied response or closed stdin skips export.
    """
    config_path = Path(__file__).parent / "config" / "benchmark.properties"
    props = BenchmarkProperties.from_properties_file(config_path)
    service = BenchmarkService(props)
    CsvMetricsExporter()

    # Compare every solver on the same ordered graph inputs.
    algorithms: list[FlowAlgorithm] = [
        FordFulkersonAlgorithm(),
        ScalingFordFulkersonAlgorithm(),
        PreflowPushAlgorithm(),
    ]
    print("Registered flow algorithms:", [a.algorithm_name for a in algorithms])

    premade_paths = _collect_premade_paths(premade_dir, premade_files)
    if premade_paths:
        print("Registered graph generators:", ["Premade"])
        networks = [load_edge_list(p) for p in premade_paths]
        print(f"Loaded {len(networks)} premade test networks.")
    else:
        generators: list[GraphGenerator] = [
            RandomGraphGenerator(),
            MeshGraphGenerator(),
            BipartiteGraphGenerator(),
        ]
        print("Registered graph generators:", [g.graph_type_name for g in generators])
        networks = service.build_networks(generators)
        print(f"Generated {len(networks)} test networks from {config_path.name}.")

    recorded_metrics: list[BenchmarkMetrics] = []
    for network in networks:
        for algorithm in algorithms:
            print()
            # Clone outside the timer so each solver receives the same zero-flow input.
            run_net = clone_network(network)
            metrics = service.run_single(algorithm, run_net)
            recorded_metrics.append(metrics)
            print_metrics(metrics)

    # Keep optional file I/O outside the measured runs.
    try:
        export_choice = input("\nExport metrics to CSV? (y/n): ").strip().lower()
    except EOFError:
        export_choice = ""
    if export_choice in {"y", "yes"}:
        saved_path = export(recorded_metrics)
        print(f"CSV saved to: {saved_path}")
    else:
        print("CSV export skipped.")


def main(argv: Sequence[str] = ()) -> None:
    """Print file-mode TSV results or dispatch to the benchmark."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "graph", type=Path, nargs="?", help="input edge list for file mode",
    )
    parser.add_argument(
        "--method", choices=("all", *SOLVERS, "ford-fulkerson"),
        help="solver for a supplied graph (default: all)",
    )
    parser.add_argument("--source", help="file-mode source label (default: s)")
    parser.add_argument("--sink", help="file-mode sink label (default: t)")
    parser.add_argument(
        "--premade-dir", type=Path,
        help="directory of premade edge-list graphs (.tsv/.txt) for benchmark mode",
    )
    parser.add_argument(
        "--premade-files", type=Path, nargs="+",
        help="one or more premade edge-list files for benchmark mode",
    )
    args = parser.parse_args(argv)

    if args.graph is None:
        if args.method is not None:
            parser.error("--method requires an input graph")
        if args.source is not None or args.sink is not None:
            parser.error("--source and --sink require an input graph")
        try:
            run_benchmark(
                premade_dir=args.premade_dir,
                premade_files=args.premade_files,
            )
        except (OSError, ValueError) as error:
            parser.error(str(error))
        return

    if args.premade_dir is not None or args.premade_files is not None:
        parser.error("--premade-dir and --premade-files apply to benchmark mode without a positional graph")

    try:
        network = read_network(args.graph, args.source or "s", args.sink or "t")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    selected = "dfs" if args.method == "ford-fulkerson" else args.method
    methods = tuple(SOLVERS) if selected in (None, "all") else (selected,)
    for method in methods:
        # Each solver starts from zero flow and builds its own residual graph.
        result = SOLVERS[method]().solve(network)
        print(f"{method}\t{result.max_flow}")


if __name__ == "__main__":
    main(sys.argv[1:])
