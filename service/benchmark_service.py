import random
import time

from algorithms.flows import FlowAlgorithm
from config.properties import BenchmarkProperties
from graphs.generators import GraphGenerator
from model.benchmark_metrics import BenchmarkMetrics
from model.flow_network import FlowNetwork


class BenchmarkService:
    """Coordinates test network creation and algorithm timing."""

    def __init__(self, properties: BenchmarkProperties) -> None:
        """Store benchmark configuration."""
        self.properties = properties

    def build_networks(self, generators: list[GraphGenerator]) -> list[FlowNetwork]:
        """Generate networks for each generator."""
        networks: list[FlowNetwork] = []
        for idx, gen in enumerate(generators):
            rng = random.Random(self.properties.random_seed + idx)
            networks.append(gen.generate(self.properties, rng))
        return networks

    def run_single(self, algorithm: FlowAlgorithm, network: FlowNetwork) -> BenchmarkMetrics:
        """Time and run one algorithm on a network."""
        run_start = time.perf_counter()

        algo_start_ns = time.perf_counter_ns()
        result = algorithm.solve(network)
        algo_time_ns = time.perf_counter_ns() - algo_start_ns

        total_run_time_ms = (time.perf_counter() - run_start) * 1000.0

        return BenchmarkMetrics(
            algorithm_name=algorithm.algorithm_name,
            graph_type=network.graph_type or "Unknown",
            node_count=network.node_count,
            edge_count=len(network.edges),
            max_flow=result.max_flow,
            algorithm_time_ns=algo_time_ns,
            total_run_time_ms=total_run_time_ms,
        )