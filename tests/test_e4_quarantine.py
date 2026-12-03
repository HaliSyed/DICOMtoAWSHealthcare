"""E4 script (docs/protocol.md): fixture-only tests. Nothing is written to results/."""
import csv
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pydicom
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import e4_quarantine as e4  # noqa: E402
from dicom_deid.db import Instance  # noqa: E402
from dicom_deid.pipeline import ingest  # noqa: E402


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def midi_like(tmp_path_factory, synthetic_dir):
    src = tmp_path_factory.mktemp("e4_src")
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


@pytest.fixture(scope="module")
def e4_run(tmp_path_factory, midi_like):
    before = _results_listing()
    out = tmp_path_factory.mktemp("e4_out")
    files = e4.source_files(midi_like)
    result = e4.run(files, out, require_clean=False)
    return out, files, result, before


# --- the decision is the pipeline's own --------------------------------------------------------

def test_the_decision_equals_the_pipelines_status_and_reasons(midi_like, tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'p.sqlite').as_posix()}")
    ingest(midi_like, tmp_path / "rel", tmp_path / "q", engine, secret=e4.EXPERIMENT_SECRET)
    with Session(engine) as session:
        pipeline = {sop: (status, reason or "") for sop, status, reason in
                    session.execute(select(Instance.sop_instance_uid, Instance.status, Instance.status_reason))}
    ours_any = ours_burned = ours_residual = 0
    for path in e4.source_files(midi_like):
        modality, reasons = e4.decide(pydicom.dcmread(path))
        ours_any += bool(reasons)
        ours_burned += e4.BURNED_IN in reasons
        ours_residual += e4.RESIDUAL in reasons
        assert modality
    theirs_any = sum(s == "QUARANTINED" for s, _ in pipeline.values())
    theirs_burned = sum("BurnedInAnnotation" in r for _, r in pipeline.values())
    theirs_residual = sum("residual PHI check failed" in r for _, r in pipeline.values())
    assert (ours_any, ours_burned, ours_residual) == (theirs_any, theirs_burned, theirs_residual)
    assert theirs_any > 0 and theirs_any < len(pipeline)  # both outcomes occur in the fixture


# --- the table ---------------------------------------------------------------------------------

def test_totals_add_up_by_modality_and_overall(e4_run):
    _, files, result, _ = e4_run
    rows = [r for r in result["rows"] if r["reason"] == "any"]
    by = {r["modality"]: r for r in rows}
    per_modality = [r for m, r in by.items() if m not in ("ALL", "ALL_EXCEPT_US")]
    assert sum(r["total"] for r in per_modality) == by["ALL"]["total"] == len(files) - result["files_skipped"]
    assert sum(r["quarantined"] for r in per_modality) == by["ALL"]["quarantined"]
    us = by.get("US", {"total": 0, "quarantined": 0})
    assert by["ALL_EXCEPT_US"]["total"] == by["ALL"]["total"] - us["total"]


def test_any_is_at_least_each_reason_and_at_most_their_sum(e4_run):
    _, _, result, _ = e4_run
    cell = {(r["modality"], r["reason"]): r["quarantined"] for r in result["rows"]}
    for modality in {m for m, _ in cell}:
        a, b, any_ = cell[(modality, e4.BURNED_IN)], cell[(modality, e4.RESIDUAL)], cell[(modality, "any")]
        assert max(a, b) <= any_ <= a + b


def test_every_rate_has_its_count_denominator_and_an_ordered_interval(e4_run):
    _, _, result, _ = e4_run
    for r in result["rows"]:
        assert r["quarantined"] <= r["total"]
        if r["total"]:
            assert r["ci_low"] <= r["rate"] <= r["ci_high"] and r["rate"] == pytest.approx(r["quarantined"] / r["total"], abs=1e-4)


def test_quarantine_csv_has_the_schema_columns(e4_run):
    out, _, _, _ = e4_run
    assert list(_rows(out / "quarantine.csv")[0]) == ["modality", "reason", "quarantined", "total", "rate", "ci_low", "ci_high"]


# --- on-site suppression -----------------------------------------------------------------------

def test_cells_under_five_files_are_suppressed_on_site():
    counts = {"CT": Counter(total=120, any=30, burned_in_text_risk=25, residual_identifier_check_failed=7),
              "US": Counter(total=4, any=2, burned_in_text_risk=2),
              "MR": Counter(total=40, any=3, residual_identifier_check_failed=3)}
    rows = {(r["modality"], r["reason"]): r for r in e4.rows_from(counts, suppress=True)}
    assert rows[("CT", "any")]["quarantined"] == 30 and rows[("CT", "any")]["rate"] == 0.25
    assert rows[("US", "any")]["quarantined"] == "<5" and rows[("US", "any")]["total"] == "<5"    # fewer than 5 files
    assert rows[("MR", "any")]["quarantined"] == "<5" and rows[("MR", "any")]["total"] == 40       # fewer than 5 quarantined
    assert rows[("MR", "any")]["rate"] == "" and rows[("MR", "any")]["ci_low"] == ""
    assert rows[("ALL", "any")]["quarantined"] == 35                                                # the pooled cell is large enough


def test_nothing_is_suppressed_when_the_flag_is_off():
    rows = e4.rows_from({"US": Counter(total=4, any=2)}, suppress=False)
    assert all(r["quarantined"] != "<5" for r in rows)


# --- run record, privacy, reproducibility ------------------------------------------------------

def test_run_json_records_provenance_and_the_suppression_rule(e4_run, tmp_path, midi_like):
    out, files, _, _ = e4_run
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E4" and meta["seed"] == 20261125 and meta["finished_utc"] and len(meta["commit"]) == 40
    assert meta["dataset"]["files"] == len(files) and len(meta["dataset"]["sha256"]) == 64
    assert meta["dataset"]["suppressed_below"] is None
    e4.run(files, tmp_path, suppress=True, require_clean=False)
    assert json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))["dataset"]["suppressed_below"] == 5


def test_a_file_that_is_not_dicom_is_counted_as_skipped(midi_like, tmp_path):
    junk = tmp_path / "x.dcm"
    junk.write_text("not dicom", encoding="utf-8")
    result = e4.run(e4.source_files(midi_like)[:3] + [junk], tmp_path / "o", require_clean=False)
    assert result["files_skipped"] == 1


def test_outputs_hold_no_file_names_uids_or_paths(e4_run):
    out, _, _, _ = e4_run
    text = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert ".dcm" not in text and "2.25." not in text and str(out) not in text


def test_same_input_gives_an_identical_table(e4_run, tmp_path):
    out, files, _, _ = e4_run
    e4.run(files, tmp_path, require_clean=False)
    assert (tmp_path / "quarantine.csv").read_text(encoding="utf-8") == (out / "quarantine.csv").read_text(encoding="utf-8")


def test_nothing_is_written_to_the_repository_results_folder(e4_run):
    *_, before = e4_run
    assert _results_listing() == before
