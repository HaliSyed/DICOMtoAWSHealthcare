"""
Shared helpers for the experiment scripts (docs/results_schema.md).

Every experiment writes a `run.json` before any result, uses a seeded random
generator, and reports proportions with a 95% interval. The helpers here keep
that identical across experiments.
"""

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import numpy as np

PROTOCOL_SEED = 20261125
Z95 = 1.959963984540054
BOOTSTRAP_RESAMPLES = 2000

REPO_ROOT = Path(__file__).resolve().parent.parent


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def cluster_bootstrap(clusters: dict, stat, seed: int, resamples: int = BOOTSTRAP_RESAMPLES) -> tuple[float, float]:
    """95% percentile interval for `stat(values)`, resampling whole clusters.

    `clusters` maps a cluster key (here a patient) to the list of values it
    contributes; studies of one patient are not independent, so patients are
    resampled, not studies.
    """
    keys = list(clusters)
    if not keys:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    stats = []
    for _ in range(resamples):
        picks = rng.integers(0, len(keys), size=len(keys))
        values = [v for i in picks for v in clusters[keys[i]]]
        stats.append(stat(np.asarray(values, dtype=float)))
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return (float(lo), float(hi))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dataset_hash(paths) -> str:
    """SHA-256 of the sorted list of input-file hashes (results_schema.md)."""
    hashes = sorted(sha256_file(Path(p)) for p in paths)
    return hashlib.sha256("\n".join(hashes).encode("ascii")).hexdigest()


def git_commit(require_clean: bool = True) -> str:
    """Full commit hash of this repository; stops on a dirty tree if required."""
    def run(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()

    commit = run("rev-parse", "HEAD")
    if require_clean and run("status", "--porcelain"):
        raise SystemExit("the working tree has uncommitted changes; commit them first (results_schema.md)")
    return commit


def environment() -> dict:
    def version(pkg: str) -> str | None:
        try:
            return metadata.version(pkg)
        except metadata.PackageNotFoundError:
            return None

    ram = None
    try:
        import psutil
        ram = psutil.virtual_memory().total
    except ImportError:
        pass
    return {
        "os": platform.platform(), "cpu": platform.processor(), "ram_bytes": ram,
        "python": sys.version.split()[0],
        "packages": {p: version(p) for p in ("pydicom", "numpy", "SQLAlchemy", "psutil")},
    }


class Run:
    """Writes run.json before any result and completes it at the end."""

    def __init__(self, out_dir: Path, *, experiment: str, profile: str, seed: int | None, dataset: dict,
                 require_clean: bool = True, scorer: dict | None = None, deviations: list | None = None):
        self.path = Path(out_dir) / "run.json"
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        self.record = {
            "experiment": experiment, "commit": git_commit(require_clean), "started_utc": now_utc(),
            "finished_utc": None, "command": " ".join(sys.argv), "profile": profile, "seed": seed,
            "dataset": dataset, "scorer": scorer, "environment": environment(), "deviations": deviations or [],
        }
        self._write()

    def _write(self) -> None:
        self.path.write_text(json.dumps(self.record, indent=1), encoding="utf-8")

    def finish(self) -> None:
        self.record["finished_utc"] = now_utc()
        self._write()
