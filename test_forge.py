"""Check Sandwich Forge output and compatibility with the group's solver."""

import io
import unittest

from algorithms.flows import (
    FordFulkersonAlgorithm,
    PreflowPushAlgorithm,
    ScalingFordFulkersonAlgorithm,
)
from graph_generator import cli, resolve, write_tsv
from graphs.forge import build_network


class ForgeIntegrationTests(unittest.TestCase):
    """Verify that the adapter preserves graph semantics across generator options."""

    def test_seeded_mesh(self):
        """Verify the known flow of 21 for every solver on the mesh."""
        settings, layout = resolve(cli().parse_args([
            "--type", "mesh", "--size", "2x3", "--seed", "543",
        ]))
        network = build_network(settings, layout)
        rows = io.StringIO()
        labels = layout.labels()
        triples = [(edge.source, edge.target, edge.capacity) for edge in network.edges]
        write_tsv(rows, labels, triples, ())
        self.assertEqual(len(rows.getvalue().splitlines()), len(network.edges))
        for solver in (
            FordFulkersonAlgorithm(),
            ScalingFordFulkersonAlgorithm(),
            PreflowPushAlgorithm(),
        ):
            with self.subTest(algorithm=solver.algorithm_name):
                result = solver.solve(build_network(settings, layout))
                self.assertEqual(result.max_flow, 21)

    def test_empty_digraph_preserves_isolates(self):
        """An edgeless input retains every vertex and has zero maximum flow."""
        settings, layout = resolve(cli().parse_args([
            "--type", "digraph", "--size", "12", "--density", "0", "--seed", "543",
        ]))
        network = build_network(settings, layout)
        self.assertEqual((network.node_count, network.source, network.sink), (12, 0, 11))
        self.assertEqual(network.edges, [])
        self.assertEqual(FordFulkersonAlgorithm().solve(network).max_flow, 0)

    def test_random_terminals_and_matched_stores(self):
        """A protected route survives either store with the same random terminals."""
        options = [
            "--type", "mesh", "--size", "4x3", "--density", "0",
            "--terminals", "random", "--ensure-path", "yes",
            "--min-cap", "9", "--max-cap", "9", "--seed", "42",
        ]
        parser = cli()
        list_graph = build_network(*resolve(parser.parse_args([*options, "--store", "list"])))
        matrix_graph = build_network(*resolve(parser.parse_args([*options, "--store", "matrix"])))
        self.assertEqual(list_graph, matrix_graph)
        self.assertEqual(list_graph.node_count, 12)
        self.assertNotEqual(list_graph.source, list_graph.sink)
        self.assertEqual(FordFulkersonAlgorithm().solve(list_graph).max_flow, 9)


if __name__ == "__main__":
    unittest.main()
