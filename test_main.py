"""Check file-mode input and the solver CLI output contract."""

import csv
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


MAIN = Path(__file__).with_name("main.py")
GRAPH = (
    "\ufeff# Two parallel source arcs and a direct path.\n"
    "s\ta\t1\n"
    "s a 2\n"
    "\n"
    "a\tt\t2 # bottleneck\n"
    "s\tt\t1\n"
    "isolated\tisolated\t0\n"
)


class FileCliTests(unittest.TestCase):
    """Invoke main with a temporary input file and no stdin."""

    def run_solver(self, graph, *args):
        """Run the file CLI and capture its stdout, stderr, and exit code."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "graph.tsv"
            path.write_text(graph, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(MAIN), str(path), *args],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
            )

    def test_all_methods_by_default(self):
        """Print one TSV row per solver in the documented order."""
        result = self.run_solver(GRAPH)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            result.stdout, "dfs\t3\nscaling\t3\npreflow-push\t3\n"
        )

    def test_requested_method(self):
        """Print only the method selected on the command line."""
        for method in ("dfs", "scaling", "preflow-push"):
            with self.subTest(method=method):
                result = self.run_solver(GRAPH, "--method", method)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(result.stdout, f"{method}\t3\n")

    def test_large_augmenting_path_capacity(self):
        """Send the exact bottleneck on a path with large capacities."""
        capacity = 10**30 + 123
        graph = f"s\ta\t{capacity + 1}\na\tt\t{capacity}\n"

        for method in ("dfs", "scaling"):
            with self.subTest(method=method):
                result = self.run_solver(graph, "--method", method)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(result.stdout, f"{method}\t{capacity}\n")

    def test_alternate_terminal_labels(self):
        """Accept custom terminal labels and the previous DFS method name."""
        result = self.run_solver(
            "start end 7\n", "--source", "start", "--sink", "end",
            "--method", "ford-fulkerson",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "dfs\t7\n")

    def test_invalid_capacity_reports_line(self):
        """Report a malformed edge on stderr and emit no partial result."""
        result = self.run_solver("s\ta\t2\na\tt\t-1\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("graph.tsv:2: expected tail head", result.stderr)


class BenchmarkCliTests(unittest.TestCase):
    """Exercise the benchmark workflow through the same CLI as the presentation."""

    def test_premade_workflow_matches_presentation(self):
        """Generate Devin's inputs and check the six exported flow rows."""
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            premade = home / "premade"
            premade.mkdir()
            generator = MAIN.with_name("graph_generator.py")
            for family, size, maximum, flags in (
                ("mesh", "4x4", "25", ()),
                ("digraph", "24", "50", ("--density", "25%")),
            ):
                target = premade / f"{family}_example.tsv"
                subprocess.run(
                    [sys.executable, str(generator), "--type", family,
                     "--size", size, *flags, "--min-cap", "1", "--max-cap",
                     maximum, "--seed", "543", "--out", str(target)],
                    check=True, capture_output=True, text=True, timeout=10,
                )

            result = subprocess.run(
                [sys.executable, str(MAIN), "--premade-dir", str(premade)],
                input="y\n", env={**os.environ, "HOME": directory, "USERPROFILE": directory},
                capture_output=True, text=True, timeout=10, check=True,
            )
            self.assertIn("Loaded 2 premade test networks.", result.stdout)
            csv_path, = (home / "Downloads").glob("flow_benchmark_*.csv")
            with csv_path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(
                [row["algorithm_name"] for row in rows],
                ["Ford-Fulkerson (Ch 7.1)", "Scaling Ford-Fulkerson",
                 "Preflow-Push (FIFO implementation)"] * 2,
            )
            observed = [
                (row["graph_type"], int(row["node_count"]), int(row["edge_count"]), int(row["max_flow"]))
                for row in rows
            ]
            self.assertEqual(
                observed,
                [("Premade (digraph_example)", 24, 119, 84)] * 3
                + [("Premade (mesh_example)", 16, 44, 5)] * 3,
            )

    def test_empty_premade_directory_reports_error(self):
        """Fail clearly when the requested benchmark directory has no graphs."""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(MAIN), "--premade-dir", directory],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
            )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("no .tsv or .txt graph files found", result.stderr)


if __name__ == "__main__":
    unittest.main()
