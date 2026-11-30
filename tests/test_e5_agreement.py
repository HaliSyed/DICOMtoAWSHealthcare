"""E5 script (docs/protocol.md): fixture-only tests on stand-in forms. Nothing is written to results/."""
import csv
import json
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import e5_agreement as e5  # noqa: E402

HEADER = ["#", "Item (DICOM attribute)", "What it contains", "What the pipeline does (default profile)",
          "Your rating", "Your reason (one line)", "Research-utility profile"]
NOT, USE, ESS = "Not needed", "Useful", "Essential"


def _col(i):
    return "ABCDEFGH"[i]


def make_form(path: Path, ratings: list[str], reasons: list[str] | None = None, attributes: list[str] | None = None,
              filler_rows: int = 4) -> Path:
    """A minimal .xlsx with an Instructions sheet, a Ratings sheet (header after filler rows) and a third sheet."""
    n = len(ratings)
    attributes = attributes or [f"Attribute{i}" for i in range(1, n + 1)]
    reasons = reasons or [f"reason {i}" for i in range(1, n + 1)]
    rows = [["Instructions for the rater"] for _ in range(filler_rows)] + [HEADER]
    for i, (attr, rating, reason) in enumerate(zip(attributes, ratings, reasons), start=1):
        rows.append([str(i), attr, "what it contains", "what it does", rating, reason, "kept"])

    def cell(ref, value):
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>' if value != "" else ""

    body = "".join(
        f'<row r="{r}">' + "".join(cell(f"{_col(c)}{r}", v) for c, v in enumerate(row)) + "</row>"
        for r, row in enumerate(rows, start=1))
    sheet = f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{body}</sheetData></worksheet>'
    other = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>'
    workbook = ('<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                '<sheet name="Instructions" sheetId="1" r:id="rId1"/><sheet name="Ratings" sheetId="2" r:id="rId2"/>'
                '<sheet name="Dropdown options" sheetId="3" r:id="rId3"/></sheets></workbook>')
    rels = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Target="worksheets/sheet2.xml"/>'
            '<Relationship Id="rId3" Target="worksheets/sheet3.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", rels)
        z.writestr("xl/worksheets/sheet1.xml", other)
        z.writestr("xl/worksheets/sheet2.xml", sheet)
        z.writestr("xl/worksheets/sheet3.xml", other)
    return path


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


# --- the statistics ----------------------------------------------------------------------------

def test_kappa_matches_a_hand_calculation():
    # 20 both-yes, 5 yes/no, 10 no/yes, 15 both-no: po = 0.70, pe = 0.50, kappa = 0.40
    a = np.array([1] * 25 + [0] * 25)
    b = np.array([1] * 20 + [0] * 5 + [1] * 10 + [0] * 15)
    assert e5.cohens_kappa(a, b) == pytest.approx(0.4)


def test_perfect_agreement_is_one_and_chance_level_is_zero():
    a = np.array([0, 1, 2, 0, 1, 2])
    assert e5.cohens_kappa(a, a) == pytest.approx(1.0)
    assert e5.cohens_kappa(np.array([0, 0, 1, 1]), np.array([0, 1, 0, 1])) == pytest.approx(0.0)


def test_kappa_is_undefined_when_both_raters_use_one_category():
    same = np.array([2, 2, 2, 2])
    assert e5.cohens_kappa(same, same) is None


def test_weighted_kappa_equals_kappa_for_two_categories_and_penalises_near_misses_less():
    a = np.array([0, 0, 2, 2, 0, 2])
    b = np.array([0, 2, 2, 0, 0, 2])  # disagreements are 0 <-> 2 only
    assert e5.cohens_kappa(a, b, weighted=True) == pytest.approx(e5.cohens_kappa(a, b))
    near_a = np.array([0, 1, 1, 2, 2, 0])
    near_b = np.array([1, 1, 2, 2, 1, 0])  # every disagreement is one step
    assert e5.cohens_kappa(near_a, near_b, weighted=True) > e5.cohens_kappa(near_a, near_b)


def test_bootstrap_interval_contains_the_estimate_and_is_reproducible():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 3, 63)
    b = np.where(rng.random(63) < 0.8, a, rng.integers(0, 3, 63))
    est = e5.cohens_kappa(a, b)
    lo, hi, undefined = e5.bootstrap_ci(a, b, False, seed=20261125, resamples=500)
    assert lo <= est <= hi and undefined == 0
    assert e5.bootstrap_ci(a, b, False, seed=20261125, resamples=500) == (lo, hi, undefined)


# --- reading the forms -------------------------------------------------------------------------

def test_a_form_is_read_after_the_filler_rows(tmp_path):
    form = make_form(tmp_path / "f.xlsx", [ESS, USE, NOT], ["a", "b", "c"], ["PatientName", "PatientAge", "StationName"])
    items = e5.read_form(form)
    assert [i["attribute"] for i in items] == ["PatientName", "PatientAge", "StationName"]
    assert [i["rating"] for i in items] == [ESS, USE, NOT] and [i["reason"] for i in items] == ["a", "b", "c"]


def test_a_blank_or_unknown_rating_is_refused_without_quoting_it(tmp_path):
    form = make_form(tmp_path / "f.xlsx", [ESS, "Maybe", NOT])
    with pytest.raises(ValueError) as err:
        e5.read_form(form)
    assert "Maybe" not in str(err.value) and "item 2" in str(err.value)
    with pytest.raises(ValueError):
        e5.read_form(make_form(tmp_path / "g.xlsx", [ESS, "", NOT]))


def test_forms_must_list_the_same_attributes_in_the_same_order(tmp_path):
    a = e5.read_form(make_form(tmp_path / "a.xlsx", [ESS, USE], attributes=["A", "B"]))
    b = e5.read_form(make_form(tmp_path / "b.xlsx", [ESS, USE], attributes=["B", "A"]))
    with pytest.raises(ValueError):
        e5.check_aligned({"x": a, "y": b})
    e5.check_aligned({"x": a, "y": a})


# --- the run -----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def e5_run(tmp_path_factory):
    before = _results_listing()
    base = tmp_path_factory.mktemp("e5")
    n = 40
    sana = ([ESS] * 5 + [USE] * 10 + [NOT] * 25)
    itrat_paeds = ([ESS] * 7 + [USE] * 8 + [NOT] * 25)            # differs from Sana on 4 items (positions 5, 6, 15, 16)
    itrat_onc = list(itrat_paeds)
    itrat_onc[3] = USE                                           # her two forms differ on one item only
    forms = {
        "sana": make_form(base / "s.xlsx", sana, [f"s{i}" for i in range(n)]),
        "itrat_paeds": make_form(base / "p.xlsx", itrat_paeds, [f"p{i}" for i in range(n)]),
        "itrat_onc": make_form(base / "o.xlsx", itrat_onc, [f"o{i}" for i in range(n)]),
    }
    result = e5.run(forms, base / "out", require_clean=False)
    return base, forms, result, (sana, itrat_paeds, itrat_onc), before


def test_the_primary_pairing_is_sana_against_the_paediatrics_form(e5_run):
    _, _, result, (sana, paeds, onc), _ = e5_run
    assert "Paediatrics)" in result["primary"]["rater_2"] and "Oncology" not in result["primary"]["rater_2"]
    assert "Oncology" in result["sensitivity"]["rater_2"] and "Gynaecology" in result["rater_1"]
    assert result["primary"]["agree"] == sum(x == y for x, y in zip(sana, paeds))
    assert result["sensitivity"]["agree"] == sum(x == y for x, y in zip(sana, onc))
    expected = e5.cohens_kappa(e5._codes(sana), e5._codes(paeds))
    assert result["primary"]["kappa"]["estimate"] == pytest.approx(expected, abs=1e-4)


def test_her_agreement_with_herself_is_reported_separately(e5_run):
    _, _, result, _, _ = e5_run
    own = result["rater_2_across_her_two_forms"]
    assert own["agree"] == 39 and own["items"] == 40 and "not counted" in own["note"]
    assert own["differs_on"] == ["Attribute4"]


def test_agreement_json_has_kappa_weighted_kappa_intervals_and_the_confusion_matrix(e5_run):
    _, _, result, _, _ = e5_run
    for part in ("primary", "sensitivity"):
        r = result[part]
        for name in ("kappa", "weighted_kappa"):
            assert r[name]["ci_low"] <= r[name]["estimate"] <= r[name]["ci_high"]
        cm = r["confusion_matrix"]
        assert cm["labels"] == ["Not needed", "Useful", "Essential"]
        assert sum(map(sum, cm["counts"])) == r["items"] == 40


def test_ratings_csv_keeps_both_independent_ratings_and_leaves_resolved_empty(e5_run):
    base, _, _, _, _ = e5_run
    with open(base / "out" / "ratings.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 40 and rows[0]["reason_1"] == "s0" and rows[0]["reason_2"] == "p0"
    assert rows[0]["rater_2_sensitivity"] and all(r["resolved"] == "" for r in rows)
    assert set(rows[0]) >= {"attribute", "rater_1", "rater_2", "reason_1", "reason_2", "resolved"}


def test_run_json_hashes_the_three_forms(e5_run):
    base, _, _, _, _ = e5_run
    meta = json.loads((base / "out" / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E5" and meta["seed"] == 20261125 and meta["finished_utc"]
    assert meta["dataset"]["files"] == 3 and len(meta["dataset"]["sha256"]) == 64 and len(meta["commit"]) == 40


def test_outputs_contain_no_paths_and_the_run_is_reproducible(e5_run, tmp_path):
    base, forms, _, _, _ = e5_run
    text = "".join(p.read_text(encoding="utf-8") for p in (base / "out").iterdir())
    assert str(base) not in text and ".xlsx" not in text
    e5.run(forms, tmp_path, require_clean=False)
    for name in ("ratings.csv", "agreement.json"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (base / "out" / name).read_text(encoding="utf-8")


def test_nothing_is_written_to_the_repository_results_folder(e5_run):
    *_, before = e5_run
    assert _results_listing() == before
