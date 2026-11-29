"""E3 script (docs/protocol.md): fixture-only tests. Nothing is written to results/."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments.e3_linkage import linkage_stats, run  # noqa: E402

FIXTURE_PATIENTS = 30


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


@pytest.fixture(scope="module")
def e3(tmp_path_factory):
    before = _results_listing()
    base = tmp_path_factory.mktemp("e3")
    out = base / "out"
    result = run(base / "cohort", out, require_clean=False, patients=FIXTURE_PATIENTS)
    return base, out, result, before


def _rec(patient, token, true_day, out_day):
    d0 = date(2020, 1, 1)
    return {"patient": patient, "token": token,
            "true_date": d0 + timedelta(days=true_day), "out_date": d0 + timedelta(days=out_day)}


# --- the statistics function, on hand-made records ---------------------------------------------

def test_perfect_linkage_gives_full_rates():
    recs = [_rec(1, "A", 0, 70), _rec(1, "A", 10, 80), _rec(1, "A", 40, 110), _rec(2, "B", 5, -30)]
    s = linkage_stats(recs)
    assert s["patients"] == 2 and s["patients_with_one_token"] == 2 and s["token_collisions"] == 0
    assert s["intervals_checked"] == 3 and s["intervals_changed"] == 0 and s["max_interval_error_days"] == 0


def test_a_patient_split_across_two_tokens_is_detected():
    s = linkage_stats([_rec(1, "A", 0, 0), _rec(1, "B", 7, 7)])
    assert s["patients_with_one_token"] == 0 and s["patients"] == 1


def test_a_shared_token_is_counted_as_a_collision():
    s = linkage_stats([_rec(1, "A", 0, 0), _rec(2, "A", 3, 3), _rec(3, "C", 1, 1)])
    assert s["token_collisions"] == 1


def test_a_changed_gap_is_counted_with_its_size():
    s = linkage_stats([_rec(1, "A", 0, 0), _rec(1, "A", 10, 13)])
    assert s["intervals_checked"] == 1 and s["intervals_changed"] == 1 and s["max_interval_error_days"] == 3


def test_every_pair_of_studies_is_checked_not_only_neighbours():
    s = linkage_stats([_rec(1, "A", 0, 0), _rec(1, "A", 10, 10), _rec(1, "A", 20, 20), _rec(1, "A", 30, 30)])
    assert s["intervals_checked"] == 6  # 4 studies: 4 choose 2


# --- the real pipeline, on the fixture cohort --------------------------------------------------

def test_pipeline_meets_all_three_expectations_on_the_cohort(e3):
    _, _, result, _ = e3
    for profile in ("basic", "utility"):
        s = result[profile]
        assert s["patients"] == FIXTURE_PATIENTS and s["patients_with_one_token"] == FIXTURE_PATIENTS
        assert s["token_collisions"] == 0
        assert s["intervals_changed"] == 0 and s["max_interval_error_days"] == 0
        assert s["intervals_checked"] >= FIXTURE_PATIENTS * 3  # 3 to 5 studies each: at least 3 pairs


def test_files_and_run_json(e3):
    _, out, result, _ = e3
    assert json.loads((out / "linkage.json").read_text(encoding="utf-8")) == result
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E3" and meta["seed"] == 20261125 and len(meta["commit"]) == 40
    assert meta["finished_utc"] and len(meta["dataset"]["sha256"]) == 64 and meta["scorer"] is None


def test_outputs_hold_no_tokens_ids_or_paths(e3):
    base, out, _, _ = e3
    text = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert "MRN" not in text and "p000" not in text and "IM0001" not in text and str(base) not in text


def test_same_seed_gives_identical_results(e3, tmp_path):
    base, out, _, _ = e3
    run(base / "cohort", tmp_path, require_clean=False)
    assert (tmp_path / "linkage.json").read_text(encoding="utf-8") == (out / "linkage.json").read_text(encoding="utf-8")


def test_nothing_is_written_to_the_repository_results_folder(e3):
    *_, before = e3
    assert _results_listing() == before
