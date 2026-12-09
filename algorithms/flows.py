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

        # Track the outgoing capacity ceiling while pairing arcs.
        max_capacity = 0

        # Start each solve from zero flow. The paired reverse arcs
        # will let later augmentations cancel earlier assignments.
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

            if edge.source == source and edge.capacity > max_capacity:
                max_capacity = edge.capacity

        # A path starts on a source arc, so its initial bottleneck
        # cannot exceed the maximum capacity out of the source.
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

        Saturate the source arcs, then discharge active vertices until
        all nonterminal excess is gone. The sink's remaining excess is
        the net flow delivered to it.
        """
        n = network.node_count
        s = network.source
        t = network.sink
        E = network.edges

        if n==0 or s==t:
            for e in E:
                e.flow=0
            return FlowResult(max_flow=0)

        # Reserve a residual row for every vertex, including isolates.
        adj = []
        for i in range(n):
            adj.append([])

        # Keep input arcs distinct even when their endpoints match.
        for e in E:
            e.flow=0
            fwd_idx = len(adj[e.target])
            rev_idx = len(adj[e.source])

            fwd = _ResEdge(to=e.target, rev=fwd_idx, remaining=e.capacity, orig_edge=e)
            rev = _ResEdge(to=e.source, rev=rev_idx, remaining=0, orig_edge=None)

            adj[e.source].append(fwd)
            adj[e.target].append(rev)

        height = [0]*n
        excess = [0]*n
        in_queue_flag = [False]*n

        queue: deque[int] = deque()

        # Set the source above initially unlabelled vertices. An
        # active vertex can later relabel high enough to return excess.
        height[s] = n

        def enqueue(v: int) -> None:
            """Schedule a nonterminal with excess at most once."""
            if v != s and v != t and not in_queue_flag[v] and excess[v] > 0:
                in_queue_flag[v] = True
                queue.append(v)

        # Initialize the preflow by saturating the source's outgoing
        # residual arcs. This debits the source's excess.
        for fwd in adj[s]:
            cap = fwd.remaining
            if cap > 0:
                rev = adj[fwd.to][fwd.rev]
                fwd.remaining = 0
                rev.remaining += cap
                excess[fwd.to] += cap
                excess[s] -= cap
                enqueue(fwd.to)

        while queue:
            u = queue.popleft()
            in_queue_flag[u] = False

            # Keep discharging u through both pushes and relabels
            # until its excess reaches zero.
            while excess[u] > 0:
                pushed = False
                for re in adj[u]:
                    v = re.to
                    # A residual arc is admissible when it descends
                    # exactly one level.
                    if re.remaining>0 and height[u]==height[v]+1:
                        delta = excess[u] if excess[u] < re.remaining else re.remaining
                        rev = adj[v][re.rev]
                        re.remaining -= delta
                        rev.remaining += delta
                        excess[u] -= delta
                        excess[v] += delta
                        pushed = True

                        enqueue(v)
                        if excess[u]==0:
                            break

                # Once blocked, raise u just above its lowest
                # residual neighbor to make a push possible.
                if not pushed:
                    min_neighbor_height = 10 ** 18
                    for re in adj[u]:
                        if re.remaining > 0 and height[re.to] < min_neighbor_height:
                            min_neighbor_height = height[re.to]
                    height[u] = 1 + min_neighbor_height

        for u in range(n):
            for re in adj[u]:
                if re.orig_edge is not None:
                    re.orig_edge.flow = re.orig_edge.capacity - re.remaining

        # All intermediate vertices now obey conservation. Net inflow
        # at the sink equals net outflow at the source.
        return FlowResult(max_flow=excess[t])
