"""Create reproducible networks and measure solver calls."""

import random
import time

from algorithms.flows import FlowAlgorithm
from config.properties import BenchmarkProperties
from graphs.generators import GraphGenerator
from model.benchmark_metrics import BenchmarkMetrics
from model.flow_network import FlowNetwork


class BenchmarkService:
    """Build graph inputs and time one solve at a time."""

    def __init__(self, properties: BenchmarkProperties) -> None:
        """Retain settings and the base seed for subsequent runs."""
        self.properties = properties

    def build_networks(self, generators: list[GraphGenerator]) -> list[FlowNetwork]:
        """Return one network per generator in registration order."""
        networks: list[FlowNetwork] = []
        for idx, gen in enumerate(generators):
            # A generator receives an independent stream. Its position
            # sets its seed. Preserve the order when reproducing a run.
            rng = random.Random(self.properties.random_seed + idx)
            networks.append(gen.generate(self.properties, rng))
        return networks

    def run_single(self, algorithm: FlowAlgorithm, network: FlowNetwork) -> BenchmarkMetrics:
        """Return the result and timing metrics from a single solve.

        The solver timer includes any residual setup inside `solve`.
        Graph generation, console printing, and CSV writing are outside
        both measurements. The algorithm may mutate edge flows.
        """
        run_start = time.perf_counter()

        # Use nanoseconds for the inner interval and wall-clock
        # milliseconds for the enclosing interval.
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
