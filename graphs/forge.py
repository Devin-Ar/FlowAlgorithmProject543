"""Adapt a resolved Sandwich Forge graph to the project's flow-network model."""

from graph_generator import Layout, Settings, sketch_graph
from model.flow_network import Edge, FlowNetwork


def build_network(settings: Settings, layout: Layout) -> FlowNetwork:
    """Generate a network while preserving terminal IDs, isolates, and arc order."""
    edges, _, _, _ = sketch_graph(settings, layout)
    return FlowNetwork(
        node_count=layout.count,
        source=layout.source,
        sink=layout.sink,
        edges=[Edge(tail, head, capacity) for tail, head, capacity in edges],
        graph_type=settings.family,
    )
