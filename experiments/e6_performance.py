"""
E6: performance (docs/protocol.md, E6).

Times the full ingest (read, de-identify, verify, write files and database) of
a folder of DICOM files: one warm-up run, then 5 measured runs. For each run:
files, bytes, seconds, files per second, MB per second (1 MB = 10^6 bytes) and
peak memory (the process's peak resident set size, read with psutil).

Each run is a fresh child process, so its peak memory is its own: a process's
peak cannot be reset, and one process running six ingests would report the
maximum of all six. The child writes its ingest output into a temporary folder
that is deleted afterwards. Timing covers the `ingest()` call only, not the
start of Python or the clean-up.

The machine is stated in run.json: OS, CPU, RAM, Python version and package
versions, the disk size, and a free-text `--machine-note` for what the program
cannot see (for example "NVMe SSD"). Results differ between machines; only the
stated machine's numbers are reported. No success threshold is set.

Writes results/E6/{run.json, timing.csv, summary.json}.

Usage:
    python experiments/e6_performance.py --source data/tcia/MIDI-B-Synthetic-Validation --machine-note "NVMe SSD"
    python experiments/e6_performance.py --source DIR --all-files --out DIR --machine-note "..."   # on site
"""

import argparse
import csv
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.common import PROTOCOL_SEED, Run, dataset_hash  # noqa: E402

EXPERIMENT_SECRET = f"e6-performance-{PROTOCOL_SEED}".encode("ascii")
WARMUPS, RUNS = 1, 5
MB = 1_000_000
MARKER = "E6_RESULT "
DEFAULT_RESULTS = Path("results/E6")
FIELDS = ["run", "warmup", "files", "bytes", "seconds", "files_per_s", "mb_per_s", "peak_rss_mb"]


def source_files(src: Path, all_files: bool = False) -> list[Path]:
    paths = (p for p in Path(src).rglob("*") if p.is_file())
    return sorted(p for p in paths if all_files or p.suffix.lower() == ".dcm")


def peak_rss_bytes() -> int:
    """This process's peak resident set size."""
    import psutil

    mem = psutil.Process().memory_info()
    peak = getattr(mem, "peak_wset", None)  # Windows keeps the peak
    if peak is not None:
        return int(peak)
    import resource  # Linux and macOS

    scale = 1 if sys.platform == "darwin" else 1024  # ru_maxrss is bytes on macOS, kilobytes on Linux
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale)


def measure_once(files: list[Path], work_dir: Path) -> dict:
    """One full ingest of `files` into `work_dir`; returns files, bytes, seconds and this process's peak memory."""
    from sqlalchemy import create_engine

    from dicom_deid.pipeline import ingest

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    src = Path(tempfile.mkdtemp(dir=work_dir, prefix="in_"))
    try:
        for i, p in enumerate(files):  # a flat view of exactly these files for the ingest
            _link_or_copy(p, src / f"{i:07d}.dcm")
        total_bytes = sum(p.stat().st_size for p in files)
        engine = create_engine(f"sqlite:///{(work_dir / 'e6.sqlite').as_posix()}")
        start = time.perf_counter()
        summary = ingest(src, work_dir / "released", work_dir / "quarantine", engine, secret=EXPERIMENT_SECRET)
        seconds = time.perf_counter() - start
        engine.dispose()
        return {"files": summary.files_seen, "bytes": total_bytes, "seconds": seconds, "peak_rss_bytes": peak_rss_bytes()}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _link_or_copy(source: Path, target: Path) -> None:
    """A hard link when the file system allows it (no copy of tens of GB), else a copy. Reading is all that is done."""
    try:
        os.link(source, target)
    except OSError:
        shutil.copyfile(source, target)


def spawn_one(source: Path, work_dir: Path, all_files: bool) -> dict:
    """Run one measurement in a fresh Python process and read back its result line."""
    cmd = [sys.executable, str(Path(__file__).resolve()), "--one-run", "--source", str(source), "--work", str(work_dir)]
    if all_files:
        cmd.append("--all-files")
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"a measured run exited with code {done.returncode}")
    lines = [ln for ln in done.stdout.splitlines() if ln.startswith(MARKER)]
    if not lines:
        raise RuntimeError("a measured run printed no result line")
    return json.loads(lines[-1][len(MARKER):])


def timing_row(index: int, warmup: bool, m: dict) -> dict:
    return {"run": index, "warmup": warmup, "files": m["files"], "bytes": m["bytes"], "seconds": round(m["seconds"], 4),
            "files_per_s": round(m["files"] / m["seconds"], 3), "mb_per_s": round(m["bytes"] / MB / m["seconds"], 3),
            "peak_rss_mb": round(m["peak_rss_bytes"] / MB, 1)}


def summarise(rows: list[dict]) -> dict:
    """Median and range over the measured (non warm-up) runs."""
    measured = [r for r in rows if not r["warmup"]]
    out = {"measured_runs": len(measured)}
    for key in ("files_per_s", "mb_per_s", "peak_rss_mb", "seconds"):
        values = [r[key] for r in measured]
        out[key] = {"median": statistics.median(values), "min": min(values), "max": max(values)}
    return out


def run(files: list[Path], source: Path, out_dir: Path, work_dir: Path, machine_note: str = "", all_files: bool = False,
        runs: int = RUNS, warmups: int = WARMUPS, require_clean: bool = True, runner=spawn_one) -> dict:
    out_dir, work_dir = Path(out_dir), Path(work_dir)
    dataset = {"name": "source folder", "files": len(files), "bytes": sum(p.stat().st_size for p in files),
               "sha256": dataset_hash(files)}
    meta = Run(out_dir, experiment="E6", profile="basic", seed=None, dataset=dataset, require_clean=require_clean)
    meta.record["environment"].update({"cpu_count": os.cpu_count(), "disk_total_bytes": shutil.disk_usage(out_dir).total,
                                       "operator_note": machine_note, "runs": runs, "warmups": warmups})
    meta._write()
    rows = []
    for i in range(warmups + runs):
        measurement = runner(source, work_dir / f"run{i}", all_files)
        rows.append(timing_row(i, i < warmups, measurement))
    with open(out_dir / "timing.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    summary = summarise(rows)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    meta.finish()
    return {"rows": rows, "summary": summary}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--work", type=Path, default=Path("data/experiments/e6"))
    parser.add_argument("--all-files", action="store_true", help="read every file, not only .dcm (on-site files)")
    parser.add_argument("--machine-note", default="", help="what the program cannot see, e.g. the disk type")
    parser.add_argument("--one-run", action="store_true", help="internal: one measurement, printed as a result line")
    args = parser.parse_args(argv)
    files = source_files(args.source, args.all_files)
    if args.one_run:
        print(MARKER + json.dumps(measure_once(files, args.work)))
        return 0
    result = run(files, args.source, args.out, args.work, args.machine_note, args.all_files)
    s = result["summary"]
    print(f"E6 written to {args.out}: median {s['files_per_s']['median']} files/s over {s['measured_runs']} runs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
