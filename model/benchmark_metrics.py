"""Represent the result and elapsed times for a single benchmark run."""

from dataclasses import dataclass


@dataclass
class BenchmarkMetrics:
    """Record a graph's size, flow value, and two wall-clock durations.

    Solver time is stored as integer nanoseconds. The total measures the
    enclosing timed interval in milliseconds.
    """

    algorithm_name: str
    graph_type: str
    node_count: int
    edge_count: int
    max_flow: int
    algorithm_time_ns: int
    total_run_time_ms: float

    @property
    def algorithm_time_ms(self) -> float:
        """Convert solver time to milliseconds."""
        return self.algorithm_time_ns / 1_000_000.0
