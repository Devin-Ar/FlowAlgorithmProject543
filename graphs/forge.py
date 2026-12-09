"""Adapt a resolved Sandwich Forge graph to the project's flow-network model."""

from graph_generator import Layout, Settings, sketch_graph
from model.flow_network import Edge, FlowNetwork


def build_network(settings: Settings, layout: Layout) -> FlowNetwork:
    """Convert resolved Forge settings into an independent FlowNetwork.

    The layout supplies all vertex IDs, including isolates. Construct
    fresh Edge objects in generator output order so a solver can update
    their flows without mutating the layout or a previous network.
    """
    edges, _, _, _ = sketch_graph(settings, layout)
    # The declared vertex count and terminals come from the layout even
    # when an isolate or a terminal has no emitted edge.
    return FlowNetwork(
        node_count=layout.count,
        source=layout.source,
        sink=layout.sink,
        edges=[Edge(tail, head, capacity) for tail, head, capacity in edges],
        graph_type=settings.family,
    )
