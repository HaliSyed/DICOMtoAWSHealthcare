"""E6 script (docs/protocol.md): fixture-only tests. Nothing is written to results/."""
import csv
import json
import shutil
import sys
from pathlib import Path

import pydicom
import pytest

pytest.importorskip("psutil")
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import e6_performance as e6  # noqa: E402


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


@pytest.fixture(scope="module")
def midi_like(tmp_path_factory, synthetic_dir):
    src = tmp_path_factory.mktemp("e6_src")
    n = 0
    for p in sorted(synthetic_dir.rglob("*")):
        if not p.is_file():
            continue
        try:
            pydicom.dcmread(p)
        except Exception:
            continue
        shutil.copy(p, src / f"{n:04d}.dcm")
        n += 1
    return src


def test_one_measurement_reports_files_bytes_seconds_and_peak_memory(midi_like, tmp_path):
    files = e6.source_files(midi_like)
    m = e6.measure_once(files, tmp_path / "w")
    assert m["files"] == len(files) > 0 and m["bytes"] == sum(p.stat().st_size for p in files)
    assert m["seconds"] > 0 and m["peak_rss_bytes"] > 10_000_000
    assert not (tmp_path / "w").exists()                      # the temporary ingest output is deleted
    assert all(p.exists() for p in files)                     # the input files are untouched


def test_peak_memory_is_a_positive_number_of_bytes():
    assert isinstance(e6.peak_rss_bytes(), int) and e6.peak_rss_bytes() > 0


def test_a_fresh_process_reports_its_own_measurement(midi_like, tmp_path):
    m = e6.spawn_one(midi_like, tmp_path / "w", all_files=False)
    assert set(m) == {"files", "bytes", "seconds", "peak_rss_bytes"} and m["files"] > 0


def test_a_failed_child_is_an_error_with_its_exit_code_only(monkeypatch, tmp_path):
    class Done:
        returncode, stdout = 7, "details that could hold values"

    monkeypatch.setattr(e6.subprocess, "run", lambda *a, **k: Done())
    with pytest.raises(RuntimeError) as err:
        e6.spawn_one(tmp_path, tmp_path, False)
    assert "code 7" in str(err.value) and "values" not in str(err.value)


def test_a_child_without_a_result_line_is_an_error(monkeypatch, tmp_path):
    class Done:
        returncode, stdout = 0, "no marker here"

    monkeypatch.setattr(e6.subprocess, "run", lambda *a, **k: Done())
    with pytest.raises(RuntimeError, match="no result line"):
        e6.spawn_one(tmp_path, tmp_path, False)


def test_rows_use_files_per_second_and_megabytes_of_a_million_bytes():
    row = e6.timing_row(3, False, {"files": 200, "bytes": 50_000_000, "seconds": 4.0, "peak_rss_bytes": 300_000_000})
    assert row["files_per_s"] == 50.0 and row["mb_per_s"] == 12.5 and row["peak_rss_mb"] == 300.0
    assert row["run"] == 3 and row["warmup"] is False


def test_the_summary_leaves_out_the_warm_up_and_gives_median_and_range():
    rows = [e6.timing_row(0, True, {"files": 10, "bytes": 10_000_000, "seconds": 100.0, "peak_rss_bytes": 900_000_000})]
    for i, seconds in enumerate([1.0, 2.0, 4.0, 5.0, 10.0], start=1):
        rows.append(e6.timing_row(i, False, {"files": 10, "bytes": 10_000_000, "seconds": seconds,
                                             "peak_rss_bytes": (100 + i) * 1_000_000}))
    s = e6.summarise(rows)
    assert s["measured_runs"] == 5
    assert s["seconds"] == {"median": 4.0, "min": 1.0, "max": 10.0}
    assert s["files_per_s"]["median"] == 2.5 and s["files_per_s"]["min"] == 1.0 and s["files_per_s"]["max"] == 10.0
    assert s["peak_rss_mb"]["max"] == 105.0                    # the warm-up's 900 MB is not counted


def test_a_run_makes_one_warm_up_then_five_measured_runs(midi_like, tmp_path):
    calls = []

    def fake(source, work, all_files):
        calls.append(Path(work).name)
        return {"files": 20, "bytes": 2_000_000, "seconds": 1.0 + len(calls), "peak_rss_bytes": 200_000_000}

    files = e6.source_files(midi_like)
    result = e6.run(files, midi_like, tmp_path / "o", tmp_path / "w", machine_note="test machine",
                    require_clean=False, runner=fake)
    assert calls == [f"run{i}" for i in range(6)]
    assert [r["warmup"] for r in result["rows"]] == [True, False, False, False, False, False]
    with open(tmp_path / "o" / "timing.csv", newline="", encoding="utf-8") as f:
        assert list(next(csv.reader(f))) == ["run", "warmup", "files", "bytes", "seconds", "files_per_s", "mb_per_s", "peak_rss_mb"]


def test_the_machine_is_stated_in_run_json(midi_like, tmp_path):
    files = e6.source_files(midi_like)
    e6.run(files, midi_like, tmp_path / "o", tmp_path / "w", machine_note="NVMe SSD", require_clean=False, runs=1, warmups=0,
           runner=lambda s, w, a: {"files": 1, "bytes": 1000, "seconds": 1.0, "peak_rss_bytes": 1_000_000})
    meta = json.loads((tmp_path / "o" / "run.json").read_text(encoding="utf-8"))
    env = meta["environment"]
    assert meta["experiment"] == "E6" and meta["finished_utc"] and len(meta["commit"]) == 40
    assert env["operator_note"] == "NVMe SSD" and env["cpu_count"] and env["disk_total_bytes"] > 0
    assert env["ram_bytes"] and env["python"] and "psutil" in env["packages"] and env["runs"] == 1 and env["warmups"] == 0
    assert meta["dataset"]["files"] == len(files) and len(meta["dataset"]["sha256"]) == 64


def test_a_real_run_end_to_end_on_the_fixture(midi_like, tmp_path):
    before = _results_listing()
    files = e6.source_files(midi_like)
    result = e6.run(files, midi_like, tmp_path / "o", tmp_path / "w", require_clean=False, runs=2, warmups=1)
    assert len(result["rows"]) == 3 and result["summary"]["measured_runs"] == 2
    assert all(r["files"] == len(files) and r["files_per_s"] > 0 and r["peak_rss_mb"] > 10 for r in result["rows"])
    text = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "o").iterdir())
    assert str(tmp_path) not in text and ".dcm" not in text
    assert _results_listing() == before
    assert not (tmp_path / "w").exists() or not any((tmp_path / "w").iterdir())
