"""Export recorded benchmark rows as a timestamped UTF-8 CSV file."""

import csv
from datetime import datetime
from pathlib import Path

from model.benchmark_metrics import BenchmarkMetrics


def default_downloads_dir() -> Path:
    """Return the default output path under the current user's home."""
    return Path.home() / "Downloads"


def export(metrics_list: list[BenchmarkMetrics], output_dir: Path | None = None) -> Path:
    """Write an ordered CSV and return its path.

    Create the destination directory if needed. The filename's timestamp
    is local time with one-second precision. An identical destination
    path in the same second is opened in write mode again.
    """
    target_dir = output_dir if output_dir is not None else default_downloads_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = target_dir / f"flow_benchmark_{timestamp}.csv"

    fieldnames = [
        "algorithm_name",
        "graph_type",
        "node_count",
        "edge_count",
        "max_flow",
        "algorithm_time_ns",
        "algorithm_time_ms",
        "total_run_time_ms",
    ]

    # Let csv.DictWriter handle line endings and quote labels containing
    # a comma, such as the name of the random-graph model.
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for m in metrics_list:
            writer.writerow({
                "algorithm_name": m.algorithm_name,
                "graph_type": m.graph_type,
                "node_count": m.node_count,
                "edge_count": m.edge_count,
                "max_flow": m.max_flow,
                "algorithm_time_ns": m.algorithm_time_ns,
                "algorithm_time_ms": f"{m.algorithm_time_ms:.4f}",
                "total_run_time_ms": f"{m.total_run_time_ms:.4f}",
            })

    return out_path


class CsvMetricsExporter:
    """Retain the existing exporter placeholder used by the CLI."""

    pass
