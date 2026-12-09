"""Check file-mode input and the solver CLI output contract."""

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

    def test_invalid_capacity_reports_line(self):
        """Report a malformed edge on stderr and emit no partial result."""
        result = self.run_solver("s\ta\t2\na\tt\t-1\n")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("graph.tsv:2: expected tail head", result.stderr)


if __name__ == "__main__":
    unittest.main()
