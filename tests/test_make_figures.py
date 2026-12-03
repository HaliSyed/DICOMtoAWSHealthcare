"""Figure and table script (paper/figures/make_figures.py): fixture-only tests. Nothing is written to results/."""
import csv
import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_figures", REPO_ROOT / "paper" / "figures" / "make_figures.py")
mf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mf)

SVG = "{http://www.w3.org/2000/svg}"
AGE_ROWS = [
    # profile, group, n, median, p95, median ci, p95 ci  (made-up values)
    ("basic", "child_under_2", 40, 4.0, 5.5, 3.5, 4.5, 5.0, 6.0),
    ("basic", "adult_under_90", 300, 2.5, 5.0, 2.0, 3.0, 4.5, 5.5),
    ("basic", "age_90_and_over", 20, 4.5, 7.5, 2.5, 7.0, 5.0, 8.0),
    ("utility", "child_under_2", 40, 0.04, 0.08, 0.03, 0.05, 0.07, 0.09),
    ("utility", "adult_under_90", 300, 0.5, 1.0, 0.4, 0.6, 0.9, 1.1),
    ("utility", "age_90_and_over", 20, 4.5, 7.5, 2.5, 7.0, 5.0, 8.0),
]


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def _age_csv(path: Path) -> None:
    _write_csv(path, ["profile", "age_group", "n", "n_missing_age", "median_abs_error_years", "p95_abs_error_years",
                      "median_ci_low", "median_ci_high", "p95_ci_low", "p95_ci_high"],
               [[p, g, n, 0, med, p95, mlo, mhi, plo, phi] for p, g, n, med, p95, mlo, mhi, plo, phi in AGE_ROWS])


def _uniqueness_csv(path: Path) -> None:
    _write_csv(path, ["profile", "records", "unique_k1", "k_lt_5", "patients", "patients_with_unique_study",
                      "unique_k1_rate", "unique_k1_ci_low", "unique_k1_ci_high", "k_lt_5_rate", "k_lt_5_ci_low",
                      "k_lt_5_ci_high", "patients_with_unique_study_rate", "patients_with_unique_study_ci_low",
                      "patients_with_unique_study_ci_high"],
               [["basic", 400, 340, 400, 100, 100, 0.85, 0.81, 0.88, 1.0, 0.99, 1.0, 1.0, 0.96, 1.0],
                ["utility", 400, 390, 400, 100, 100, 0.975, 0.955, 0.987, 1.0, 0.99, 1.0, 1.0, 0.96, 1.0]])


def _linkage_json(path: Path) -> None:
    one = {"patients": 100, "patients_with_one_token": 100, "linkage_rate": 1.0, "linkage_ci_low": 0.963,
           "linkage_ci_high": 1.0, "token_collisions": 0, "intervals_checked": 600, "intervals_changed": 0,
           "intervals_unchanged_rate": 1.0, "intervals_unchanged_ci_low": 0.99, "intervals_unchanged_ci_high": 1.0,
           "max_interval_error_days": 0}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"basic": one, "utility": one}), encoding="utf-8")


def _all_inputs(root: Path) -> None:
    _age_csv(root / "E7" / "age_error.csv")
    _uniqueness_csv(root / "E7" / "uniqueness.csv")
    _linkage_json(root / "E3" / "linkage.json")


def _bars(svg_text: str) -> list[dict]:
    return [{"series": r.get("data-series"), "group": r.get("data-group"), "value": float(r.get("data-value")),
             "y": float(r.get("y")), "height": float(r.get("height"))}
            for r in ET.fromstring(svg_text).iter(f"{SVG}rect") if r.get("class") == "bar"]


def _repo_results() -> list[str]:
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


# --- number formats ------------------------------------------------------------------------------

def test_number_formats():
    assert mf.years(2.5342) == "2.53"
    assert mf.years("0.0385") == "0.04"
    assert mf.pct(0.8557) == "85.6%"
    assert mf.pct(1.0, 0) == "100%"
    assert mf.pct_range(0.8184, 0.8865) == "81.8 to 88.7%"


def test_values_on_a_rounding_boundary_round_half_up_as_written_in_the_file():
    # 2.675 is stored as 2.67499999... in binary, so a plain float format would print 2.67
    assert mf.years("2.675") == "2.68"
    assert mf.years(0.005) == "0.01"
    assert mf.years(0.0385) == "0.04"
    assert mf.pct(0.8865) == "88.7%"
    assert mf.pct(0.0005, 1) == "0.1%"
    assert mf.pct("1.0", 0) == "100%"


# --- SVG charts ----------------------------------------------------------------------------------

def test_age_error_chart_is_valid_svg_with_a_title_and_a_description():
    svg = mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS))))
    root = ET.fromstring(svg)                                   # raises if the SVG is not well-formed
    assert root.tag == f"{SVG}svg"
    assert root.find(f"{SVG}title").text == "Age error by age group (E7)"
    assert "95% bootstrap interval" in root.find(f"{SVG}desc").text


def open_text(rows):
    """Age rows as the lines csv.DictReader expects."""
    header = ("profile,age_group,n,n_missing_age,median_abs_error_years,p95_abs_error_years,"
              "median_ci_low,median_ci_high,p95_ci_low,p95_ci_high")
    return [header] + [",".join(str(x) for x in (p, g, n, 0, med, p95, mlo, mhi, plo, phi))
                       for p, g, n, med, p95, mlo, mhi, plo, phi in AGE_ROWS]


def test_bar_heights_are_proportional_to_the_values():
    bars = _bars(mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS)))))
    assert len(bars) == 6
    by = {(b["series"], b["group"]): b for b in bars}
    big, small = by[("Basic profile", "Under 2")], by[("Utility profile", "Under 2")]
    assert big["value"] == 4.0 and small["value"] == 0.04
    assert big["height"] / small["height"] == pytest.approx(4.0 / 0.04, rel=0.01)
    ninety = by[("Basic profile", "90 and over")], by[("Utility profile", "90 and over")]
    assert ninety[0]["height"] == pytest.approx(ninety[1]["height"])      # same value in both profiles gives the same bar


def test_every_bar_sits_on_the_baseline_and_inside_the_plot():
    svg = mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS))))
    root = ET.fromstring(svg)
    height = float(root.get("height"))
    for b in _bars(svg):
        assert b["y"] >= 70 - 0.1                                # not above the plot's top edge
        assert b["y"] + b["height"] == pytest.approx(height - 84, abs=0.2)   # bottom of every bar is the axis


def test_whiskers_run_from_the_lower_to_the_upper_bound():
    root = ET.fromstring(mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS)))))
    whiskers = [e for e in root.iter(f"{SVG}line") if e.get("class") == "whisker"]
    assert len(whiskers) == 6
    for w in whiskers:
        assert float(w.get("y2")) < float(w.get("y1"))          # SVG y grows downward, so the upper bound has the smaller y


def test_percentage_chart_is_capped_at_100():
    rows = list(csv.DictReader(open_text_uniqueness()))
    svg = mf.e7_uniqueness_chart(rows)
    bars = _bars(svg)
    assert [round(b["value"], 1) for b in bars] == [85.0, 97.5]
    texts = [t.text for t in ET.fromstring(svg).iter(f"{SVG}text")]
    assert "100" in texts and "100.0" not in texts               # the top of the axis is 100, written without a decimal


def test_bar_labels_round_the_same_way_as_the_tables():
    # 0.475 is on a rounding boundary: the table says 0.48, so the figure must not say 0.47
    rows = [{"profile": p, "age_group": g, "n": "10", "n_missing_age": "0", "median_abs_error_years": "0.475",
             "p95_abs_error_years": "1.0", "median_ci_low": "0.4", "median_ci_high": "0.6", "p95_ci_low": "0.9",
             "p95_ci_high": "1.1"} for p in ("basic", "utility") for g in mf.AGE_GROUPS]
    texts = [t.text for t in ET.fromstring(mf.e7_age_error_chart(rows)).iter(f"{SVG}text")]
    assert "0.48" in texts and "0.47" not in texts
    assert "0.48 (0.40 to 0.60)" in mf.e7_age_error_table(rows)


def test_legend_is_drawn_for_two_series_and_not_for_one():
    two = mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS))))
    texts = [t.text for t in ET.fromstring(two).iter(f"{SVG}text")]
    assert "Basic profile" in texts and "Utility profile" in texts
    one = mf.grouped_bar_chart("Title", "desc", ["g"], [{"name": "Only series", "color": "#000000", "values": [1.0]}], "y")
    assert "Only series" not in [t.text for t in ET.fromstring(one).iter(f"{SVG}text")]


def test_legend_does_not_overlap_the_plot_or_the_group_labels():
    root = ET.fromstring(mf.e7_age_error_chart(list(csv.DictReader(open_text(AGE_ROWS)))))
    swatches = [r for r in root.iter(f"{SVG}rect") if r.get("class") != "bar" and r.get("width") == "12"]
    assert len(swatches) == 2
    group_label_y = max(float(t.get("y")) for t in root.iter(f"{SVG}text") if t.text in ("Under 2", "2 to 89", "90 and over"))
    for s in swatches:
        assert float(s.get("y")) > group_label_y + 4             # below the group labels, so it cannot sit on a bar label
        assert float(s.get("y")) + 12 <= float(root.get("height"))


def test_a_single_group_does_not_produce_slab_bars():
    svg = mf.e7_uniqueness_chart(list(csv.DictReader(open_text_uniqueness())))
    widths = [float(r.get("width")) for r in ET.fromstring(svg).iter(f"{SVG}rect") if r.get("class") == "bar"]
    assert widths and max(widths) <= 96


def open_text_uniqueness():
    return ["profile,records,unique_k1,k_lt_5,patients,patients_with_unique_study,unique_k1_rate,unique_k1_ci_low,"
            "unique_k1_ci_high,k_lt_5_rate,k_lt_5_ci_low,k_lt_5_ci_high,patients_with_unique_study_rate,"
            "patients_with_unique_study_ci_low,patients_with_unique_study_ci_high",
            "basic,400,340,400,100,100,0.85,0.81,0.88,1.0,0.99,1.0,1.0,0.96,1.0",
            "utility,400,390,400,100,100,0.975,0.955,0.987,1.0,0.99,1.0,1.0,0.96,1.0"]


def test_text_in_a_title_is_escaped():
    svg = mf.grouped_bar_chart("A < B & C", "desc", ["g"], [{"name": "s", "color": "#000000", "values": [1.0]}], "y")
    assert ET.fromstring(svg).find(f"{SVG}title").text == "A < B & C"   # parses back to the original text


# --- tables --------------------------------------------------------------------------------------

def test_age_error_table_reproduces_the_file_values():
    table = mf.e7_age_error_table(list(csv.DictReader(open_text(AGE_ROWS))))
    lines = table.strip().splitlines()
    assert lines[0].startswith("| Age group | n |")
    assert "| Under 2 | 40 | 4.00 (3.50 to 4.50) | 5.50 | 0.04 (0.03 to 0.05) | 0.08 |" in lines
    assert "| 2 to 89 | 300 | 2.50 (2.00 to 3.00) | 5.00 | 0.50 (0.40 to 0.60) | 1.00 |" in lines
    assert len(lines) == 5


def test_uniqueness_table_reproduces_the_file_values():
    table = mf.e7_uniqueness_table(list(csv.DictReader(open_text_uniqueness())))
    assert "| Basic | 340 (85.0%) | 81.0 to 88.0% | 400 (100%) | 100 of 100 |" in table
    assert "| Utility | 390 (97.5%) | 95.5 to 98.7% | 400 (100%) | 100 of 100 |" in table


def test_linkage_table_counts_unchanged_gaps():
    path_data = {"basic": {"patients": 100, "patients_with_one_token": 99, "linkage_ci_low": 0.95, "linkage_ci_high": 0.999,
                           "token_collisions": 1, "intervals_checked": 600, "intervals_changed": 3,
                           "max_interval_error_days": 7}}
    line = mf.e3_table(path_data).strip().splitlines()[-1]
    assert line == "| Basic | 99 of 100 (95.0 to 99.9%) | 1 | 597 of 600 | 7 |"


def test_e2b_table_labels_the_false_positive_row():
    rows = [{"location": "top_level", "detected": "48", "planted": "50", "sensitivity": "0.96", "ci_low": "0.865", "ci_high": "0.989"},
            {"location": "overall", "detected": "190", "planted": "200", "sensitivity": "0.95", "ci_low": "0.91", "ci_high": "0.975"},
            {"location": "false_positive_files_with_no_plant", "detected": "2", "planted": "40", "sensitivity": "0.05",
             "ci_low": "0.014", "ci_high": "0.165"}]
    table = mf.e2b_table(rows)
    assert "| Top-level attribute | 48 | 50 | 96.0% (86.5 to 98.9%) |" in table
    assert "| Files with nothing planted that were flagged | 2 | 40 | 5.0% (1.4 to 16.5%) |" in table
    bars = _bars(mf.e2b_chart(rows))
    assert [b["group"] for b in bars] == ["Top-level attribute", "Overall"]      # the false-positive row is not drawn as a bar


def test_e2a_table_reports_the_cost_of_quarantining_clean_files():
    rows = [{"category": "ALL", "leaking_files": "100", "quarantined": "90", "rate": "0.9", "ci_low": "0.83", "ci_high": "0.94",
             "quarantined_by_residual_check": "89", "quarantined_by_burned_in_only": "1", "without_decision": "0"}]
    detail = {"not_leaking_but_quarantined": {"quarantined": 6, "files": 20, "rate": 0.3, "ci_low": 0.15, "ci_high": 0.52,
                                              "specificity": 0.7}}
    table = mf.e2a_table(rows, detail)
    assert "| ALL | 100 | 90 (90.0%; 83.0 to 94.0%) | 89 | 1 |" in table
    assert "quarantined anyway: 6 (30.0%; 15.0 to 52.0%); specificity 70.0%." in table


def test_e5_table_handles_defined_and_undefined_kappa():
    kappa = {"estimate": 0.6123, "ci_low": 0.42, "ci_high": 0.78}
    data = {"rater_1": "Rater A", "primary": {"rater_2": "Rater B", "items": 63, "agree": 50, "kappa": kappa, "weighted_kappa": kappa},
            "sensitivity": {"rater_2": "Rater C", "items": 63, "agree": 63,
                            "kappa": {"estimate": None, "ci_low": None, "ci_high": None},
                            "weighted_kappa": {"estimate": 1.0, "ci_low": None, "ci_high": None}}}
    table = mf.e5_table(data)
    assert "| Primary | Rater A and Rater B | 50 of 63 | 0.61 (0.42 to 0.78) | 0.61 (0.42 to 0.78) |" in table
    assert "| Sensitivity | Rater A and Rater C | 63 of 63 | undefined | 1.00 (interval undefined) |" in table


# --- building from a results folder ----------------------------------------------------------------

def test_build_writes_what_it_can_and_names_what_is_missing(tmp_path):
    _all_inputs(tmp_path / "results")
    written, skipped = mf.build(tmp_path / "results", tmp_path / "figures")
    assert sorted(written) == ["fig_e7_age_error.svg", "fig_e7_uniqueness.svg", "table_e3_linkage.md",
                               "table_e7_age_error.md", "table_e7_uniqueness.md"]
    assert sorted(skipped) == ["E2a/test/leak_capture.csv", "E2b/sensitivity.csv", "E5/agreement.json"]
    for name in written:
        assert (tmp_path / "figures" / name).stat().st_size > 0


def test_build_gives_identical_bytes_when_run_twice(tmp_path):
    _all_inputs(tmp_path / "results")
    mf.build(tmp_path / "results", tmp_path / "one")
    mf.build(tmp_path / "results", tmp_path / "two")
    names = sorted(p.name for p in (tmp_path / "one").iterdir())
    assert names == sorted(p.name for p in (tmp_path / "two").iterdir())
    for name in names:
        assert (tmp_path / "one" / name).read_bytes() == (tmp_path / "two" / name).read_bytes()


def test_output_has_no_timestamps_dashes_or_curly_quotes(tmp_path):
    _all_inputs(tmp_path / "results")
    mf.build(tmp_path / "results", tmp_path / "figures")
    for p in (tmp_path / "figures").iterdir():
        text = p.read_text(encoding="utf-8")
        assert not any(ch in text for ch in "—–“”‘’"), p.name
        assert "2026" not in text and "T0" not in text, p.name      # nothing date-like was written


def test_validation_split_is_not_used_unless_asked_for(tmp_path):
    results = tmp_path / "results"
    _write_csv(results / "E2a" / "validation" / "leak_capture.csv",
               ["category", "leaking_files", "quarantined", "rate", "ci_low", "ci_high", "quarantined_by_residual_check",
                "quarantined_by_burned_in_only", "without_decision"], [["ALL", 10, 9, 0.9, 0.6, 0.98, 9, 0, 0]])
    written, skipped = mf.build(results, tmp_path / "default")
    assert not any("e2a" in n for n in written) and "E2a/test/leak_capture.csv" in skipped
    written, skipped = mf.build(results, tmp_path / "dev", e2a_split="validation")
    assert written == ["table_e2a_leak_capture_validation.md"]      # the file name says which split it came from


def test_e2b_output_is_drawn_when_its_file_exists(tmp_path):
    _write_csv(tmp_path / "results" / "E2b" / "sensitivity.csv", ["location", "detected", "planted", "sensitivity", "ci_low", "ci_high"],
               [["top_level", 50, 50, 1.0, 0.929, 1.0], ["overall", 50, 50, 1.0, 0.929, 1.0]])
    written, _ = mf.build(tmp_path / "results", tmp_path / "figures")
    assert sorted(written) == ["fig_e2b_sensitivity.svg", "table_e2b_sensitivity.md"]


def test_command_line_prints_what_was_written_and_skipped(tmp_path, capsys):
    _all_inputs(tmp_path / "results")
    code = mf.main(["--results", str(tmp_path / "results"), "--out", str(tmp_path / "figures")])
    out = capsys.readouterr().out
    assert code == 0
    assert "wrote 5 files" in out and "skipped (input not found)" in out and "E5/agreement.json" in out


def test_nothing_is_written_to_the_repo_results_folder(tmp_path):
    before = _repo_results()
    _all_inputs(tmp_path / "results")
    mf.build(tmp_path / "results", tmp_path / "figures")
    assert _repo_results() == before
