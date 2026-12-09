"""Generate the three in-memory graph families used by the benchmark."""

import random
from typing import Protocol

from config.properties import BenchmarkProperties
from model.flow_network import Edge, FlowNetwork


class GraphGenerator(Protocol):
    """Interface for flow-network generators."""

    @property
    def graph_type_name(self) -> str:
        """Return graph type label."""
        ...

    def generate(self, props: BenchmarkProperties, rng: random.Random) -> FlowNetwork:
        """Build one network using the caller's seeded random stream."""
        ...


def _rand_capacity(props: BenchmarkProperties, rng: random.Random) -> int:
    """Draw an integer from the inclusive bounds, even if reversed."""
    low = min(props.capacity_min, props.capacity_max)
    high = max(props.capacity_min, props.capacity_max)
    return rng.randint(low, high)


class RandomGraphGenerator:
    """Random directed flow network generator."""

    @property
    def graph_type_name(self) -> str:
        """Return graph type label."""
        return "Random (G(n, p))"

    def generate(self, props: BenchmarkProperties, rng: random.Random) -> FlowNetwork:
        """Sample legal directed arcs independently with probability p.

        The requested vertex count includes the two terminal vertices.
        """
        n = max(2, props.default_node_count)
        source = 0
        sink = n - 1
        edges: list[Edge] = []

        for u in range(n):
            for v in range(n):
                # Exclude loops and arcs against the terminal boundary.
                if u == v or v == source or u == sink:
                    continue
                if rng.random() < props.edge_probability:
                    edges.append(Edge(source=u, target=v, capacity=_rand_capacity(props, rng)))

        return FlowNetwork(
            node_count=n,
            source=source,
            sink=sink,
            edges=edges,
            graph_type=self.graph_type_name,
        )


class MeshGraphGenerator:
    """Grid mesh flow network generator."""

    @property
    def graph_type_name(self) -> str:
        """Return graph type label."""
        return "Mesh"

    def generate(self, props: BenchmarkProperties, rng: random.Random) -> FlowNetwork:
        """Build a directed grid with rightward and downward arcs.

        Each row has one arc from the source to its first column and one
        from its last column to the sink. Dimensions count cells only.
        """
        rows = max(2, props.mesh_rows)
        cols = max(2, props.mesh_cols)
        grid_nodes = rows * cols

        source = 0
        sink = grid_nodes + 1
        total_nodes = grid_nodes + 2
        edges: list[Edge] = []

        def cell_id(r: int, c: int) -> int:
            """Return a row-major ID, reserving zero for the source."""
            return 1 + r * cols + c

        # Attach terminal arcs before drawing the grid capacities.
        for r in range(rows):
            edges.append(Edge(source=source, target=cell_id(r, 0), capacity=_rand_capacity(props, rng)))
            edges.append(Edge(source=cell_id(r, cols - 1), target=sink, capacity=_rand_capacity(props, rng)))

        for r in range(rows):
            for c in range(cols):
                u = cell_id(r, c)
                if c + 1 < cols:
                    edges.append(Edge(source=u, target=cell_id(r, c + 1), capacity=_rand_capacity(props, rng)))
                if r + 1 < rows:
                    edges.append(Edge(source=u, target=cell_id(r + 1, c), capacity=_rand_capacity(props, rng)))

        return FlowNetwork(
            node_count=total_nodes,
            source=source,
            sink=sink,
            edges=edges,
            graph_type=self.graph_type_name,
        )


class BipartiteGraphGenerator:
    """Bipartite flow network generator."""

    @property
    def graph_type_name(self) -> str:
        """Return graph type label."""
        return "Bipartite"

    def generate(self, props: BenchmarkProperties, rng: random.Random) -> FlowNetwork:
        """Build a weighted network with arcs s to left to right to t.

        Each left vertex gets at least one right neighbor. All arcs use
        the configured capacity range.
        """
        left_count = max(1, props.bipartite_left)
        right_count = max(1, props.bipartite_right)

        source = 0
        left_start = 1
        right_start = left_start + left_count
        sink = right_start + right_count
        total_nodes = sink + 1
        edges: list[Edge] = []

        # Keep terminal IDs separate from both contiguous partitions.
        left_nodes = [left_start + i for i in range(left_count)]
        right_nodes = [right_start + j for j in range(right_count)]

        for u in left_nodes:
            edges.append(Edge(source=source, target=u, capacity=_rand_capacity(props, rng)))

        for v in right_nodes:
            edges.append(Edge(source=v, target=sink, capacity=_rand_capacity(props, rng)))

        for u in left_nodes:
            has_edge = False
            for v in right_nodes:
                if rng.random() < props.edge_probability:
                    edges.append(Edge(source=u, target=v, capacity=_rand_capacity(props, rng)))
                    has_edge = True
            if not has_edge:
                # Keep every left vertex connected to some right vertex,
                # even when none of its Bernoulli trials succeed.
                chosen_v = rng.choice(right_nodes)
                edges.append(Edge(source=u, target=chosen_v, capacity=_rand_capacity(props, rng)))

        return FlowNetwork(
            node_count=total_nodes,
            source=source,
            sink=sink,
            edges=edges,
            graph_type=self.graph_type_name,
        )
