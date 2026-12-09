from dataclasses import dataclass
from typing import Protocol
from collections import deque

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
        n = network.node_count
        #id of the source node
        source = network.source
        #id of the sink node
        sink = network.sink

        adj: list[list[_ResEdge]] = [[] for _ in range(n)]

        #coming out of source
        max_capacity = 0

        #Builds the original version of the residual graph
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
            
            #Finds the largest capacity coming out of the source node
            #Used later to set the scaling parameter
            if edge.source == source and edge.capacity > max_capacity:
                max_capacity = edge.capacity
        
        #Sets the scaling parameter to its largest possible starting value
        scaling_param = 1
        while scaling_param * 2 <= max_capacity:
            scaling_param *= 2

        total_flow = 0

        while scaling_param >= 1:
            #indexes are node ids
            nodes_visited = [False] * n
            
            #Stack item: (current_node, parent_node, parent_edge_index, path_bottleneck)
            stack: list[tuple[int, int, int, int]] = [(source, -1, -1, 10 ** 18)]
            
            #indexes are node ids
            #values are the parent node ids
            parent_nodes = [-1] * n
            
            #indexes are node ids
            #values are edge ids from parent node to current node
            parent_edges = [-1] * n
            
            bottleneck = 0

            while stack:
                current_node_id, parent_node_id, parent_edge_index, path_bottleneck = stack.pop()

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

        for node_id in range(n):
            for edge in adj[node_id]:
                if edge.orig_edge is not None:
                    edge.orig_edge.flow = edge.orig_edge.capacity - edge.remaining    
            

        return FlowResult(max_flow=total_flow)



class PreflowPushAlgorithm:
    @property
    def algorithm_name(self) -> str:
        return "Preflow-Push (FIFO implementation)"

    def solve(self, network: FlowNetwork) -> FlowResult:
        n = network.node_count # count of nodes
        s = network.source
        t = network.sink
        E = network.edges

        if n==0 or s==t:
            for e in E:
                e.flow=0
            return FlowResult(max_flow=0)

        # creates empty adjacency list for all nodes
        adj = []
        for i in range(n):
            adj.append([])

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

        height[s] = n

        def enqueue(v: int) -> None:
            if v != s and v != t and not in_queue_flag[v] and excess[v] > 0:
                in_queue_flag[v] = True
                queue.append(v)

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

            # Push u until its excess is used completely or it is relabeled.
            while excess[u] > 0:
                pushed = False
                for re in adj[u]:
                    v = re.to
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

        return FlowResult(max_flow=excess[s])