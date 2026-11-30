"""E7 script (docs/protocol.md): fixture-only tests. Nothing is written to results/."""
import csv
import json
import sys
from datetime import date
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import common  # noqa: E402
from experiments.e7_age_fidelity import (  # noqa: E402
    age_group, age_string_years, band_midpoint, run, true_age_years,
)

FIXTURE_PATIENTS = 30  # 20 under 2, 5 over 90, 5 other: the smallest cohort the generator allows


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


@pytest.fixture(scope="module")
def e7(tmp_path_factory):
    before = _results_listing()
    base = tmp_path_factory.mktemp("e7")
    out = base / "out"
    result = run(base / "cohort", out, require_clean=False, patients=FIXTURE_PATIENTS)
    return base, out, result, before


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_band_midpoints_follow_the_protocol():
    assert band_midpoint("0-9") == 4.5 and band_midpoint("10-19") == 14.5
    assert band_midpoint("80-89") == 84.5 and band_midpoint("90+") == 90.0
    assert band_midpoint("unknown") is None


def test_age_strings_convert_to_years():
    assert age_string_years("090Y") == 90.0
    assert age_string_years("024M") == pytest.approx(2.0)
    assert age_string_years("014D") == pytest.approx(14 / 365.25)
    assert age_string_years("010W") == pytest.approx(70 / 365.25)
    assert age_string_years("bad") is None and age_string_years("12") is None


def test_true_age_is_continuous_and_groups_split_at_2_and_90():
    assert true_age_years(date(2000, 1, 1), date(2002, 1, 1)) == pytest.approx(2.0, abs=0.01)
    assert age_group(1.99) == "child_under_2" and age_group(2.0) == "adult_under_90"
    assert age_group(89.99) == "adult_under_90" and age_group(90.0) == "age_90_and_over"


def test_outputs_exist_and_cover_both_profiles(e7):
    _, out, result, _ = e7
    assert (out / "run.json").exists() and (out / "age_error.csv").exists() and (out / "uniqueness.csv").exists()
    age = _rows(out / "age_error.csv")
    assert {(r["profile"], r["age_group"]) for r in age} == {
        (p, g) for p in ("basic", "utility") for g in ("child_under_2", "adult_under_90", "age_90_and_over")}
    assert {r["profile"] for r in _rows(out / "uniqueness.csv")} == {"basic", "utility"}


def test_run_json_records_provenance(e7):
    _, out, _, _ = e7
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E7" and meta["seed"] == 20261125
    assert len(meta["commit"]) == 40 and meta["started_utc"] and meta["finished_utc"]
    assert meta["profile"] == "basic+utility" and meta["scorer"] is None and meta["deviations"] == []
    assert len(meta["dataset"]["sha256"]) == 64 and meta["dataset"]["patients"] == FIXTURE_PATIENTS
    assert "python" in meta["environment"] and "pydicom" in meta["environment"]["packages"]


def test_ninety_plus_is_capped_so_error_is_true_age_minus_90(e7):
    _, _, result, _ = e7
    for row in (r for r in result["age_error"] if r["age_group"] == "age_90_and_over"):
        assert row["n"] > 0
        # the cohort's over-90s are 90 to 98 years, so the error from the cap is 0 to 8 years
        assert 0 <= row["median_abs_error_years"] <= 9


def test_utility_keeps_infant_age_within_one_unit_but_basic_does_not(e7):
    _, _, result, _ = e7
    child = {r["profile"]: r for r in result["age_error"] if r["age_group"] == "child_under_2"}
    assert child["utility"]["p95_abs_error_years"] < 1 / 12 + 0.01      # at most one month
    assert child["basic"]["median_abs_error_years"] >= 2.5               # band midpoint 4.5, child under 2
    assert child["utility"]["median_abs_error_years"] < child["basic"]["median_abs_error_years"]


def test_age_error_has_ordered_intervals(e7):
    _, _, result, _ = e7
    for r in result["age_error"]:
        assert r["median_ci_low"] <= r["median_abs_error_years"] <= r["median_ci_high"]
        assert r["p95_ci_low"] <= r["p95_abs_error_years"] <= r["p95_ci_high"]


def test_uniqueness_counts_are_consistent_and_utility_is_not_less_unique(e7):
    _, _, result, _ = e7
    u = {r["profile"]: r for r in result["uniqueness"]}
    for r in u.values():
        assert r["unique_k1"] <= r["k_lt_5"] <= r["records"]
        assert r["patients_with_unique_study"] <= r["patients"] == FIXTURE_PATIENTS
        assert r["unique_k1_ci_low"] <= r["unique_k1_rate"] <= r["unique_k1_ci_high"]
    # exact age separates records at least as finely as a 10-year band
    assert u["utility"]["unique_k1"] >= u["basic"]["unique_k1"]


def test_outputs_hold_no_identifiers_or_paths(e7):
    base, out, _, _ = e7
    text = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert "MRN" not in text and "p000" not in text and "IM0001" not in text and str(base) not in text


def test_same_seed_gives_identical_files(e7, tmp_path):
    base, out, _, _ = e7
    run(base / "cohort", tmp_path, require_clean=False)
    for name in ("age_error.csv", "uniqueness.csv"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (out / name).read_text(encoding="utf-8")


def test_nothing_is_written_to_the_repository_results_folder(e7):
    *_, before = e7
    assert _results_listing() == before


def test_clean_tree_is_required_by_default(monkeypatch):
    class Done:
        def __init__(self, out):
            self.stdout = out

    def fake_run(args, **kw):
        return Done("abc" * 13 + "a" if "rev-parse" in args else " M some_file.py\n")

    monkeypatch.setattr(common.subprocess, "run", fake_run)
    with pytest.raises(SystemExit):
        common.git_commit(require_clean=True)
    assert len(common.git_commit(require_clean=False)) == 40
