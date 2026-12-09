"""Define the solver interface and residual-network algorithms."""

from dataclasses import dataclass
from typing import Protocol

from model.flow_network import Edge, FlowNetwork, FlowResult


class FlowAlgorithm(Protocol):
    """Describe the name and solve method required by the benchmark."""

    @property
    def algorithm_name(self) -> str:
        """Return the algorithm's label for console and CSV output."""
        ...

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Return max flow for a network with distinct terminals."""
        ...


@dataclass
class _ResEdge:
    """Represent one arc in a pair of residual adjacency entries.

    `rev` indexes the paired entry in the destination's row. Only the
    forward entry holds a reference to the original edge, so assigning
    the final flow never writes to a synthetic reverse arc.
    """

    to: int
    rev: int
    remaining: int
    orig_edge: Edge | None


class FordFulkersonAlgorithm:
    """Implement Chapter 7.1 Ford-Fulkerson with iterative DFS."""

    @property
    def algorithm_name(self) -> str:
        """Return the label used for the DFS baseline."""
        return "Ford-Fulkerson (Ch 7.1)"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Return max flow and populate the original edge flows.

        The network must have distinct terminals and nonnegative integer
        capacities. Each solve starts from zero flow. Search positive
        residual arcs depth first and augment until the sink becomes
        unreachable. Reverse arcs let later paths cancel earlier flows.
        """
        n = network.node_count
        source = network.source
        sink = network.sink

        adj: list[list[_ResEdge]] = [[] for _ in range(n)]

        # Give each edge its own reverse arc. Keep separate pairs for
        # parallel edges and for edges in opposite directions.
        for edge in network.edges:
            edge.flow = 0
            fwd_idx = len(adj[edge.target])
            rev_idx = len(adj[edge.source])

            fwd = _ResEdge(
                to=edge.target,
                rev=fwd_idx,
                remaining=edge.capacity,
                orig_edge=edge,
            )
            rev = _ResEdge(
                to=edge.source,
                rev=rev_idx,
                remaining=0,
                orig_edge=None,
            )

            adj[edge.source].append(fwd)
            adj[edge.target].append(rev)

        total_flow = 0

        while True:
            # Visited vertices and parent links apply to one search.
            # A later augmentation can make new paths reachable.
            visited = [False] * n
            # Keep the vertex, its incoming residual arc, and the
            # smallest capacity found along the path so far.
            stack: list[tuple[int, int, int, int]] = [(source, -1, -1, 10 ** 18)]
            parent_node = [-1] * n
            parent_edge_idx = [-1] * n
            visited[source] = True

            found_sink = False
            path_flow = 0

            while stack:
                u, p_node, p_e_idx, bottleneck = stack.pop()
                parent_node[u] = p_node
                parent_edge_idx[u] = p_e_idx

                if u == sink:
                    found_sink = True
                    path_flow = bottleneck
                    break

                for idx, re in enumerate(adj[u]):
                    if not visited[re.to] and re.remaining > 0:
                        # Mark on discovery. Each vertex gets one
                        # parent and enters the stack at most once.
                        visited[re.to] = True
                        next_bottleneck = bottleneck if bottleneck < re.remaining else re.remaining
                        stack.append((re.to, u, idx, next_bottleneck))

            # When the sink is unreachable, the reachable vertices
            # define a cut with capacity equal to the current flow.
            if not found_sink:
                break

            total_flow += path_flow

            # Backtrack by arc index. Sending flow uses forward
            # capacity and makes the same amount available in reverse.
            curr = sink
            while curr != source:
                p = parent_node[curr]
                idx = parent_edge_idx[curr]
                fwd = adj[p][idx]
                rev = adj[curr][fwd.rev]

                fwd.remaining -= path_flow
                rev.remaining += path_flow

                curr = p

        # Recover original edge flow from the forward residual capacity.
        for u in range(n):
            for re in adj[u]:
                if re.orig_edge is not None:
                    re.orig_edge.flow = re.orig_edge.capacity - re.remaining

        return FlowResult(max_flow=total_flow)


class ScalingFordFulkersonAlgorithm:
    """Reserve a solver interface for scaling Ford-Fulkerson."""

    @property
    def algorithm_name(self) -> str:
        """Return the label reserved for capacity scaling."""
        return "Scaling Ford-Fulkerson"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Raise NotImplementedError until scaling is implemented."""
        raise NotImplementedError


class PreflowPushAlgorithm:
    """Reserve the solver interface for preflow-push."""

    @property
    def algorithm_name(self) -> str:
        """Return the label reserved for preflow-push."""
        return "Preflow-Push"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Raise NotImplementedError for the preflow-push stub."""
        raise NotImplementedError
