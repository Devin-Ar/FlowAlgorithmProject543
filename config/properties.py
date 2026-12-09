"""Load benchmark graph parameters from a properties file."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class BenchmarkProperties:
    """Store graph settings and the reserved warmup counter.

    The defaults match the checked-in properties file. The benchmark
    currently reads `warmup_runs` but performs one timed solve per case.
    """

    random_seed: int = 42
    default_node_count: int = 50
    edge_probability: float = 0.15
    mesh_rows: int = 5
    mesh_cols: int = 10
    bipartite_left: int = 20
    bipartite_right: int = 20
    capacity_min: int = 1
    capacity_max: int = 100
    warmup_runs: int = 1

    @classmethod
    def from_properties_file(cls, path: Path) -> "BenchmarkProperties":
        """Read UTF-8 key-value lines, defaulting missing keys.

        A later duplicate replaces an earlier value. Skip blank lines,
        full-line comments, and lines without `=`. File and numeric
        conversion errors propagate to the caller.
        """
        raw: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            # Split once. Only the recognized keys are converted below.
            key, value = stripped.split("=", 1)
            raw[key.strip()] = value.strip()

        return cls(
            random_seed=int(raw.get("random.seed", cls.random_seed)),
            default_node_count=int(raw.get("default.node.count", cls.default_node_count)),
            edge_probability=float(raw.get("edge.probability", cls.edge_probability)),
            mesh_rows=int(raw.get("mesh.rows", cls.mesh_rows)),
            mesh_cols=int(raw.get("mesh.cols", cls.mesh_cols)),
            bipartite_left=int(raw.get("bipartite.left", cls.bipartite_left)),
            bipartite_right=int(raw.get("bipartite.right", cls.bipartite_right)),
            capacity_min=int(raw.get("capacity.min", cls.capacity_min)),
            capacity_max=int(raw.get("capacity.max", cls.capacity_max)),
            warmup_runs=int(raw.get("warmup.runs", cls.warmup_runs)),
        )
