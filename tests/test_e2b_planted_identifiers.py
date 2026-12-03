"""E2(b) script (docs/protocol.md): fixture-only tests. Nothing is written to results/."""
import csv
import json
import sys
from pathlib import Path

import pydicom
import pytest
from pydicom.dataset import Dataset

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments.e2b_planted_identifiers import (  # noqa: E402
    LOCATIONS, N_FILES, plant, run,
)

FIXTURE_PATIENTS = 30


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def e2b(tmp_path_factory):
    before = _results_listing()
    base = tmp_path_factory.mktemp("e2b")
    out = base / "out"
    result = run(base / "cohort", out, require_clean=False, patients=FIXTURE_PATIENTS)
    return base, out, result, before


# --- plant(): each location really holds the value -------------------------------------------

def test_plant_writes_the_value_into_each_location():
    ds = Dataset()
    assert plant(ds, "top_level", "ZETA12345") == "DerivationDescription" and ds.DerivationDescription == "ZETA12345"

    ds = Dataset()
    plant(ds, "nested_sequence", "ZETA12345")
    assert ds.RequestAttributesSequence[0].RequestedProcedureDescription == "ZETA12345"

    ds = Dataset()
    plant(ds, "private_tag", "ZETA12345")
    assert any(e.tag.is_private and e.value == "ZETA12345" for e in ds.iterall())

    ds = Dataset()
    plant(ds, "free_text", "ZETA12345")
    assert "ZETA12345" in ds.ImageComments


def test_unknown_location_is_rejected():
    with pytest.raises(ValueError):
        plant(Dataset(), "pixel_data", "x")


# --- the design: counts and sampling ---------------------------------------------------------

def test_two_hundred_plants_fifty_per_location_over_at_least_twenty_files(e2b):
    _, out, result, _ = e2b
    plants = _rows(out / "plants.csv")
    assert len(plants) == 200
    for location in LOCATIONS:
        assert sum(p["location"] == location for p in plants) == 50
    assert len({p["file_index"] for p in plants}) == N_FILES >= 20


def test_sensitivity_rows_are_consistent(e2b):
    _, _, result, _ = e2b
    rows = {r["location"]: r for r in result["sensitivity"]}
    assert set(rows) == {*LOCATIONS, "overall", "false_positive_files_with_no_plant"}
    assert rows["overall"]["planted"] == 200
    assert sum(rows[loc]["detected"] for loc in LOCATIONS) == rows["overall"]["detected"]
    for r in rows.values():
        assert 0 <= r["ci_low"] <= r["sensitivity"] <= r["ci_high"] <= 1
    fp = rows["false_positive_files_with_no_plant"]
    assert fp["planted"] > 0 and fp["detected"] <= fp["planted"]  # files tested on unplanted output


# --- the accounting is per plant, whatever the verifier does ---------------------------------

def test_a_blind_verifier_gets_zero_sensitivity(tmp_path):
    result = run(tmp_path / "c", tmp_path / "o", require_clean=False, patients=FIXTURE_PATIENTS,
                 verifier=lambda ds, ids, token: [])
    rows = {r["location"]: r for r in result["sensitivity"]}
    assert rows["overall"]["detected"] == 0 and rows["false_positive_files_with_no_plant"]["detected"] == 0


def test_a_verifier_that_only_reads_comments_detects_only_free_text(tmp_path):
    def comments_only(ds, ids, token):
        return ["ImageComments: contains an original identifier"] if "ImageComments" in ds else []

    result = run(tmp_path / "c", tmp_path / "o", require_clean=False, patients=FIXTURE_PATIENTS,
                 verifier=comments_only)
    rows = {r["location"]: r for r in result["sensitivity"]}
    assert rows["free_text"]["detected"] == 50
    assert rows["top_level"]["detected"] == rows["nested_sequence"]["detected"] == rows["private_tag"]["detected"] == 0


def test_a_flag_that_was_already_there_is_not_counted_as_a_detection(tmp_path):
    result = run(tmp_path / "c", tmp_path / "o", require_clean=False, patients=FIXTURE_PATIENTS,
                 verifier=lambda ds, ids, token: ["always flagged"])
    rows = {r["location"]: r for r in result["sensitivity"]}
    assert rows["overall"]["detected"] == 0
    assert rows["false_positive_files_with_no_plant"]["detected"] == rows["false_positive_files_with_no_plant"]["planted"]


# --- outputs ---------------------------------------------------------------------------------

def test_run_json_records_provenance(e2b):
    _, out, _, _ = e2b
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E2b" and meta["seed"] == 20261125 and len(meta["commit"]) == 40
    assert meta["finished_utc"] and len(meta["dataset"]["sha256"]) == 64


def test_outputs_hold_no_planted_values_ids_or_paths(e2b):
    base, out, _, _ = e2b
    text = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert "MRN" not in text and "p000" not in text and "IM0001" not in text and str(base) not in text
    assert set(_rows(out / "plants.csv")[0]) == {"location", "attribute", "file_index", "detected"}


def test_same_seed_gives_identical_files(e2b, tmp_path):
    base, out, _, _ = e2b
    run(base / "cohort", tmp_path, require_clean=False)
    for name in ("plants.csv", "sensitivity.csv"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (out / name).read_text(encoding="utf-8")


def test_nothing_is_written_to_the_repository_results_folder(e2b):
    *_, before = e2b
    assert _results_listing() == before


# --- on-site mode: a folder that holds other files too -----------------------------------------

def test_a_source_folder_with_stray_files_runs_and_counts_them(tmp_path, synthetic_dir):
    import shutil

    from experiments.e2b_planted_identifiers import run_source

    src = tmp_path / "site"
    src.mkdir()
    n = 0
    for p in sorted(synthetic_dir.rglob("*")):
        if p.is_file():
            try:
                pydicom.dcmread(p)
            except Exception:
                continue
            shutil.copy(p, src / f"f{n:03d}")      # no extension, as on-site files may be
            n += 1
    (src / "thumbs.db").write_bytes(b"\x00\x01\x02 not dicom")
    (src / "notes.txt").write_text("log", encoding="utf-8")
    run_source(src, tmp_path / "out", require_clean=False)
    meta = json.loads((tmp_path / "out" / "run.json").read_text(encoding="utf-8"))
    assert meta["dataset"]["files"] == n and meta["dataset"]["files_not_dicom"] == 2
    assert (tmp_path / "out" / "sensitivity.csv").exists()
