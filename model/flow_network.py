"""Define the shared graph input and flow result records."""

from dataclasses import dataclass, field


@dataclass
class Edge:
    """Store an original directed arc and its mutable assigned flow.

    The endpoints are numeric vertex IDs. Capacity is a nonnegative
    integer. Solvers can write `flow` while keeping the input capacity.
    """

    source: int
    target: int
    capacity: int
    flow: int = 0


@dataclass
class FlowNetwork:
    """Describe a directed network with distinct source and sink IDs.

    Valid vertex IDs are in `range(node_count)`. The count includes
    isolates, and the order of `edges` affects DFS path selection.
    `graph_type` is a result label used by the benchmark.
    """

    node_count: int
    source: int
    sink: int
    edges: list[Edge]
    graph_type: str


@dataclass
class FlowResult:
    """Store the integer maximum flow returned by a solver."""

    max_flow: int
