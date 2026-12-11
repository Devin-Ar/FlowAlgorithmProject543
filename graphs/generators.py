"""Generate benchmark networks and load supplied edge lists."""

from pathlib import Path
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


def load_edge_list(path: Path, source: str = "s", sink: str = "t") -> FlowNetwork:
    """Read UTF-8 edge triples with nonnegative integer capacities.

    Ignore blank lines and # comments. Keep arc order and parallel arcs.
    Zero-capacity rows and self-loops can declare vertices. Malformed
    rows raise ValueError with the file and line number.
    """
    if source == sink:
        raise ValueError("source and sink must differ")
    ids: dict[str, int] = {source: 0, sink: 1}
    edges: list[Edge] = []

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
                raise ValueError(
                    f"{path}:{line_number}: expected tail head nonnegative_capacity"
                ) from error

            # Register every vertex before filtering arcs with no flow contribution.
            tail_id = ids.setdefault(tail, len(ids))
            head_id = ids.setdefault(head, len(ids))
            if capacity > 0 and tail_id != head_id:
                edges.append(Edge(source=tail_id, target=head_id, capacity=capacity))

    return FlowNetwork(
        node_count=len(ids),
        source=ids[source],
        sink=ids[sink],
        edges=edges,
        graph_type=f"Premade ({path.stem})",
    )


def clone_network(network: FlowNetwork) -> FlowNetwork:
    """Return a fresh FlowNetwork copy with zeroed flow values."""
    return FlowNetwork(
        node_count=network.node_count,
        source=network.source,
        sink=network.sink,
        edges=[
            Edge(source=e.source, target=e.target, capacity=e.capacity, flow=0)
            for e in network.edges
        ],
        graph_type=network.graph_type,
    )


class PremadeGraphGenerator:
    """Replay supplied graphs in order with independent edge flows."""

    def __init__(self, networks: list[FlowNetwork], label: str = "Premade") -> None:
        """Store a nonempty list of input networks and a benchmark label."""
        if not networks:
            raise ValueError("PremadeGraphGenerator requires at least one FlowNetwork")
        self._networks = networks
        self._label = label
        self._index = 0

    @property
    def graph_type_name(self) -> str:
        """Return graph type label."""
        return self._label

    @classmethod
    def from_paths(cls, paths: list[Path], label: str = "Premade") -> "PremadeGraphGenerator":
        """Load premade graphs from explicit edge-list file paths."""
        return cls([load_edge_list(p) for p in paths], label=label)

    @classmethod
    def from_directory(
        cls, directory: Path, patterns: tuple[str, ...] = ("*.tsv", "*.txt")
    ) -> "PremadeGraphGenerator":
        """Load premade graphs matching patterns from a directory."""
        files: list[Path] = []
        for pattern in patterns:
            files.extend(sorted(directory.glob(pattern)))
        return cls.from_paths(files, label=f"Premade ({directory.name})")

    def generate(self, props: BenchmarkProperties, rng: random.Random) -> FlowNetwork:
        """Return a zero-flow copy of the next network, wrapping at the end."""
        network = self._networks[self._index % len(self._networks)]
        self._index += 1
        return clone_network(network)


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
                # Exclude self-loops, arcs into the source, and arcs out of the sink.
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

        # Draw terminal capacities first to preserve the seeded grid inputs.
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
