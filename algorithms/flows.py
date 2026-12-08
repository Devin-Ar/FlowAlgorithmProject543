from dataclasses import dataclass
from typing import Protocol

from model.flow_network import Edge, FlowNetwork, FlowResult


class FlowAlgorithm(Protocol):
    @property
    def algorithm_name(self) -> str:
        """Return display name."""
        ...

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Compute maximum flow."""
        ...


@dataclass
class _ResEdge:
    """Internal residual graph edge entry."""
    to: int
    rev: int
    remaining: int
    orig_edge: Edge | None


class FordFulkersonAlgorithm:
    """Baseline Ford-Fulkerson maximum-flow solver using iterative DFS augmenting paths. The Chapter 7.1 one."""

    @property
    def algorithm_name(self) -> str:
        """Return algorithm label."""
        return "Ford-Fulkerson (Ch 7.1)"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Repeatedly finds residual paths from source to sink using DFS and pushes bottleneck flow, canceling flow
        along reverse residual edges when needed until no augmenting path remains."""
        n = network.node_count
        source = network.source
        sink = network.sink

        adj: list[list[_ResEdge]] = [[] for _ in range(n)]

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
            visited = [False] * n
            # Stack item: (current_node, parent_node, parent_edge_index, path_bottleneck)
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
                        visited[re.to] = True
                        next_bottleneck = bottleneck if bottleneck < re.remaining else re.remaining
                        stack.append((re.to, u, idx, next_bottleneck))

            if not found_sink:
                break

            total_flow += path_flow

            curr = sink
            while curr != source:
                p = parent_node[curr]
                idx = parent_edge_idx[curr]
                fwd = adj[p][idx]
                rev = adj[curr][fwd.rev]

                fwd.remaining -= path_flow
                rev.remaining += path_flow

                curr = p

        for u in range(n):
            for re in adj[u]:
                if re.orig_edge is not None:
                    re.orig_edge.flow = re.orig_edge.capacity - re.remaining

        return FlowResult(max_flow=total_flow)


class ScalingFordFulkersonAlgorithm:
    @property
    def algorithm_name(self) -> str:
        return "Scaling Ford-Fulkerson"

    def solve(self, network: FlowNetwork) -> FlowResult:
        # TODO: Implement the actual algorithm.
        raise NotImplementedError


class PreflowPushAlgorithm:
    @property
    def algorithm_name(self) -> str:
        return "Preflow-Push"

    def solve(self, network: FlowNetwork) -> FlowResult:
        # TODO: Implement the actual algorithm.
        raise NotImplementedError
