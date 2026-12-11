"""Define the solver interface and residual-network algorithms."""

from dataclasses import dataclass
from typing import Protocol
from collections import deque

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

        # Keep an independent residual pair for every non-loop input arc.
        # Parallel and antiparallel arcs retain their own flow assignments.
        for edge in network.edges:
            edge.flow = 0
            if edge.source == edge.target:
                continue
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

        # Augmenting paths never enter the source, so its outgoing
        # residual capacities cannot exceed their initial maximum.
        max_source_capacity = max(
            (arc.remaining for arc in adj[source]), default=0
        )
        total_flow = 0

        while True:
            # Visited vertices and parent links apply to one search.
            # A later augmentation can make new paths reachable.
            visited = [False] * n
            # Keep the vertex, its incoming residual arc, and the
            # smallest capacity found along the path so far.
            stack: list[tuple[int, int, int, int]] = [
                (source, -1, -1, max_source_capacity)
            ]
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
    """Run DFS augmentations in descending power-of-two phases."""

    @property
    def algorithm_name(self) -> str:
        """Return the label for capacity-scaling Ford-Fulkerson."""
        return "Scaling Ford-Fulkerson"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Return max flow and populate each original arc's flow.

        Begin at the highest power of two bounded by an arc capacity
        out of the source, with a minimum threshold of one. Search only
        arcs with at least that much residual capacity. Halve the
        threshold when a search fails and finish after the unit phase.
        """
        n = network.node_count
        source = network.source
        sink = network.sink

        adj: list[list[_ResEdge]] = [[] for _ in range(n)]

        max_capacity = 0

        # Pair residual arcs and track the initial source capacity ceiling.
        for edge in network.edges:
            edge.flow = 0
            if edge.source == edge.target:
                continue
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

            if edge.source == source and edge.capacity > max_capacity:
                max_capacity = edge.capacity

        # A source arc bounds every path, so start at the largest power of
        # two at or below the source ceiling, or one if the ceiling is zero.
        scaling_param = 1
        while scaling_param * 2 <= max_capacity:
            scaling_param *= 2

        total_flow = 0

        while scaling_param >= 1:
            # Parent arrays use vertex IDs as keys. Store each incoming
            # arc's index within its parent's adjacency row.
            nodes_visited = [False] * n
            stack: list[tuple[int, int, int, int]] = [
                (source, -1, -1, max_capacity)
            ]
            parent_nodes = [-1] * n
            parent_edges = [-1] * n
            bottleneck = 0

            while stack:
                current_node_id, parent_node_id, parent_edge_index, path_bottleneck = stack.pop()

                # Finalize the parent on the first pop. Later entries
                # for that vertex represent alternative paths.
                if nodes_visited[current_node_id]:
                    continue
                else:
                    nodes_visited[current_node_id] = True

                parent_nodes[current_node_id] = parent_node_id
                parent_edges[current_node_id] = parent_edge_index

                if current_node_id == sink:
                    bottleneck = path_bottleneck
                    break

                for edge_index, edge in enumerate(adj[current_node_id]):
                    if not nodes_visited[edge.to] and edge.remaining >= scaling_param:
                        stack.append((
                            edge.to,
                            current_node_id,
                            edge_index,
                            path_bottleneck if path_bottleneck < edge.remaining else edge.remaining
                        ))

            # Keep the phase threshold after a successful search.
            # Send the full bottleneck and try the same threshold again.
            if bottleneck == 0:
                scaling_param //= 2
            else:
                total_flow += bottleneck

                current_node_id = sink
                while current_node_id != source:
                    parent_node_id = parent_nodes[current_node_id]
                    parent_edge_index = parent_edges[current_node_id]

                    forward_edge = adj[parent_node_id][parent_edge_index]
                    forward_edge.remaining -= bottleneck

                    reverse_edge = adj[current_node_id][forward_edge.rev]
                    reverse_edge.remaining += bottleneck

                    current_node_id = parent_node_id

        # Write flow back through the forward entry for each input arc.
        for node_id in range(n):
            for edge in adj[node_id]:
                if edge.orig_edge is not None:
                    edge.orig_edge.flow = (
                        edge.orig_edge.capacity - edge.remaining
                    )

        return FlowResult(max_flow=total_flow)


class PreflowPushAlgorithm:
    """Discharge active vertices in FIFO order with push and relabel."""

    @property
    def algorithm_name(self) -> str:
        """Return the label for FIFO preflow-push."""
        return "Preflow-Push (FIFO implementation)"

    def solve(self, network: FlowNetwork) -> FlowResult:
        """Return max flow and populate the original arc flows.

        Saturate source arcs and process active nonterminals in FIFO order.
        Each visit pushes until excess reaches zero or a relabel is needed.
        A relabeled vertex goes to the back of the queue. The sink's final
        excess is the net maximum flow.
        """
        n = network.node_count
        s = network.source
        t = network.sink
        E = network.edges

        if n == 0 or s == t:
            for e in E:
                e.flow = 0
            return FlowResult(max_flow=0)

        # Pair every non-loop input arc with its own reverse arc so the
        # solver can undo pushes without modifying other input arcs.
        adj: list[list[_ResEdge]] = [[] for _ in range(n)]
        for e in E:
            e.flow = 0
            if e.source == e.target:
                continue
            fwd_idx = len(adj[e.target])
            rev_idx = len(adj[e.source])
            adj[e.source].append(_ResEdge(to=e.target, rev=fwd_idx, remaining=e.capacity, orig_edge=e))
            adj[e.target].append(_ResEdge(to=e.source, rev=rev_idx, remaining=0, orig_edge=None))

        height = [0] * n
        excess = [0] * n
        # Keep a current arc for each vertex across FIFO visits. A relabel
        # resets the cursor because previously skipped arcs may now be usable.
        current = [0] * n
        in_queue = [False] * n
        queue: deque[int] = deque()

        def enqueue(v: int) -> None:
            """Schedule a nonterminal with positive excess at most once."""
            if v != s and v != t and not in_queue[v] and excess[v] > 0:
                in_queue[v] = True
                queue.append(v)

        # Set the source height to the vertex count and saturate its outgoing arcs.
        height[s] = n
        for fwd in adj[s]:
            cap = fwd.remaining
            if cap > 0:
                fwd.remaining = 0
                adj[fwd.to][fwd.rev].remaining += cap
                excess[fwd.to] += cap
                excess[s] -= cap
                enqueue(fwd.to)

        while queue:
            u = queue.popleft()
            in_queue[u] = False

            while excess[u] > 0:
                if current[u] == len(adj[u]):
                    # An active vertex has a residual route back to the source,
                    # so at least one positive residual neighbor is available.
                    min_h = min(height[re.to] for re in adj[u] if re.remaining > 0)
                    height[u] = 1 + min_h
                    current[u] = 0
                    enqueue(u)
                    break

                re = adj[u][current[u]]
                v = re.to
                if re.remaining > 0 and height[u] == height[v] + 1:
                    delta = min(excess[u], re.remaining)
                    re.remaining -= delta
                    adj[v][re.rev].remaining += delta
                    excess[u] -= delta
                    excess[v] += delta
                    enqueue(v)
                else:
                    current[u] += 1

        # Each forward residual arc retains the unused part of its own capacity.
        for u in range(n):
            for re in adj[u]:
                if re.orig_edge is not None:
                    re.orig_edge.flow = re.orig_edge.capacity - re.remaining

        return FlowResult(max_flow=excess[t])
