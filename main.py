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
)
from model.benchmark_metrics import BenchmarkMetrics
from model.flow_network import Edge, FlowNetwork
from service.benchmark_service import BenchmarkService
from service.csv_exporter import CsvMetricsExporter, export


SOLVERS = {
    "dfs": FordFulkersonAlgorithm,
    "scaling": ScalingFordFulkersonAlgorithm,
    "preflow-push": PreflowPushAlgorithm,
}


def read_network(path: Path) -> FlowNetwork:
    """Read a course edge list with terminal labels s and t.

    Accept whitespace-separated fields, blank lines, and # comments.
    Preserve labels declared by zero-capacity rows and self-loops.
    Neither kind of arc can contribute to the net flow.
    """
    ids = {"s": 0, "t": 1}
    edges = []

    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            fields = line.partition("#")[0].split()
            if not fields:
                continue
            try:
                tail, head, raw_capacity = fields
                capacity = int(raw_capacity)
                if capacity < 0:
                    raise ValueError
            except ValueError as error:
                message = "expected tail head nonnegative_capacity"
                raise ValueError(f"{path}:{line_number}: {message}") from error

            # Keep numeric IDs dense and retain even isolated vertices.
            tail_id = ids.setdefault(tail, len(ids))
            head_id = ids.setdefault(head, len(ids))
            if capacity > 0 and tail_id != head_id:
                edges.append(Edge(tail_id, head_id, capacity))

    return FlowNetwork(len(ids), ids["s"], ids["t"], edges, path.stem)


def print_metrics(m: BenchmarkMetrics) -> None:
    """Print a run's label, graph size, max flow, and measured times."""
    print(f"ALGORITHM : {m.algorithm_name}")
    print(f"  Graph Type    : {m.graph_type} (V={m.node_count}, E={m.edge_count})")
    print(f"  Max Flow      : {m.max_flow}")
    print(f"  Algorithm Time: {m.algorithm_time_ms:.4f} ms ({m.algorithm_time_ns} ns)")
    print(f"  Total Run Time: {m.total_run_time_ms:.4f} ms")


def run_benchmark() -> None:
    """Run the benchmark and prompt for CSV export.

    Read the configuration next to this script. A response of `y` or
    `yes` writes a CSV to the default Downloads directory. Any other
    supplied response skips export.
    """
    config_path = Path(__file__).parent / "config" / "benchmark.properties"
    props = BenchmarkProperties.from_properties_file(config_path)
    service = BenchmarkService(props)
    CsvMetricsExporter()

    generators: list[GraphGenerator] = [
        RandomGraphGenerator(),
        MeshGraphGenerator(),
        BipartiteGraphGenerator(),
    ]

    # Keep the configured benchmark on its historical DFS baseline.
    algorithms: list[FlowAlgorithm] = [FordFulkersonAlgorithm()]

    print("Registered graph generators:", [g.graph_type_name for g in generators])
    print("Registered flow algorithms:", [a.algorithm_name for a in algorithms])

    # Generate each graph once. Its edge list can then be reused for
    # each registered solver that resets or replaces its flow state.
    networks = service.build_networks(generators)
    print(f"Generated {len(networks)} test networks from {config_path.name}.")

    recorded_metrics: list[BenchmarkMetrics] = []
    for network in networks:
        for algorithm in algorithms:
            print()
            metrics = service.run_single(algorithm, network)
            recorded_metrics.append(metrics)
            print_metrics(metrics)

    # Keep optional file I/O outside the measured runs.
    export_choice = input("\nExport metrics to CSV? (y/n): ").strip().lower()
    if export_choice in {"y", "yes"}:
        saved_path = export(recorded_metrics)
        print(f"CSV saved to: {saved_path}")
    else:
        print("CSV export skipped.")


def main(argv: Sequence[str] = ()) -> None:
    """Print file-mode TSV results or dispatch to the benchmark."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "graph", type=Path, nargs="?", help="input edge list (s to t)",
    )
    parser.add_argument(
        "--method", choices=("all", *SOLVERS),
        help="solver for a supplied graph (default: all)",
    )
    args = parser.parse_args(argv)

    if args.graph is None:
        if args.method is not None:
            parser.error("--method requires an input graph")
        run_benchmark()
        return

    try:
        network = read_network(args.graph)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    methods = tuple(SOLVERS) if args.method in (None, "all") else (args.method,)
    for method in methods:
        # Each solver starts from zero flow and builds its own residual graph.
        result = SOLVERS[method]().solve(network)
        print(f"{method}\t{result.max_flow}")


if __name__ == "__main__":
    main(sys.argv[1:])
