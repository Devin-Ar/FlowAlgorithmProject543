from pathlib import Path

from algorithms.flows import (
    FlowAlgorithm,
    FordFulkersonAlgorithm,
#    PreflowPushAlgorithm,
#    ScalingFordFulkersonAlgorithm,
)
from config.properties import BenchmarkProperties
from graphs.generators import (
    BipartiteGraphGenerator,
    GraphGenerator,
    MeshGraphGenerator,
    RandomGraphGenerator,
)
from model.benchmark_metrics import BenchmarkMetrics
from service.benchmark_service import BenchmarkService
from service.csv_exporter import CsvMetricsExporter, export


def print_metrics(m: BenchmarkMetrics) -> None:
    """Print formatted metrics for one run."""
    print(f"ALGORITHM : {m.algorithm_name}")
    print(f"  Graph Type    : {m.graph_type} (V={m.node_count}, E={m.edge_count})")
    print(f"  Max Flow      : {m.max_flow}")
    print(f"  Algorithm Time: {m.algorithm_time_ms:.4f} ms ({m.algorithm_time_ns} ns)")
    print(f"  Total Run Time: {m.total_run_time_ms:.4f} ms")


def main() -> None:
    """Run configured network flow benchmarks."""
    config_path = Path(__file__).parent / "config" / "benchmark.properties"
    props = BenchmarkProperties.from_properties_file(config_path)
    service = BenchmarkService(props)
    CsvMetricsExporter()

    generators: list[GraphGenerator] = [
        RandomGraphGenerator(),
        MeshGraphGenerator(),
        BipartiteGraphGenerator(),
    ]

    algorithms: list[FlowAlgorithm] = [
        FordFulkersonAlgorithm(),
#        ScalingFordFulkersonAlgorithm(),
#        PreflowPushAlgorithm(),
    ]

    print("Registered graph generators:", [g.graph_type_name for g in generators])
    print("Registered flow algorithms:", [a.algorithm_name for a in algorithms])

    networks = service.build_networks(generators)
    print(f"Generated {len(networks)} test networks from {config_path.name}.")

    recorded_metrics: list[BenchmarkMetrics] = []
    for network in networks:
        for algorithm in algorithms:
            print()
            metrics = service.run_single(algorithm, network)
            recorded_metrics.append(metrics)
            print_metrics(metrics)

    export_choice = input("\nExport metrics to CSV? (y/n): ").strip().lower()
    if export_choice in {"y", "yes"}:
        saved_path = export(recorded_metrics)
        print(f"CSV saved to: {saved_path}")
    else:
        print("CSV export skipped.")


if __name__ == "__main__":
    main()