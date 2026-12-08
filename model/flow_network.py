from dataclasses import dataclass, field


@dataclass
class Edge:
    """Directed edge with capacity and current flow."""

    source: int
    target: int
    capacity: int
    flow: int = 0


@dataclass
class FlowNetwork:
    """Directed flow graph with designated source and sink."""

    node_count: int
    source: int
    sink: int
    edges: list[Edge]
    graph_type: str


@dataclass
class FlowResult:
    """Output summary from a flow algorithm."""

    max_flow: int