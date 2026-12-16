import csv
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import recheck_e8_e9 as r  # noqa: E402

from dicom_midi_ml import e8_methods  # noqa: E402


def _rows():
    rows = []
    for i in range(40):   # 40 leaking files: the rule catches 4, the detector 30
        rows.append({"leaking": True, "patient": f"p{i // 2}", "decisions": e8_methods.decide(i < 4, "CR", ["x"] if i < 30 else [], [])})
    for i in range(200):  # 200 clean files: 3 held back
        rows.append({"leaking": False, "patient": f"p{i // 2}", "decisions": e8_methods.decide(False, "CR", ["x"] if i < 3 else [], [])})
    return rows


def _write(tmp_path, rows):
    s = e8_methods.summarise(rows)
    s["run"] = {"final": False, "n_files": len(rows), "n_scored": len(rows), "unscored": 0, "config": {"detector": "docTR", "confidence": 0.3}}
    d = tmp_path / "results" / "x"; d.mkdir(parents=True)
    (d / "e8_summary.json").write_text(json.dumps(s))
    with gzip.open(d / "e8_files.csv.gz", "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["leaking", "modality"] + [f"m{k}" for k in range(1, 7)]); w.writeheader()
        for row in rows:
            w.writerow({"leaking": int(row["leaking"]), "modality": "CR", **{f"m{k}": ("" if v is None else int(v)) for k, v in row["decisions"].items()}})
    return d


def test_wilson_agrees_with_the_project_code():
    for k, n in ((0, 10), (3, 27), (27, 27), (0, 0)):
        a, b = r.wilson(k, n), e8_methods.wilson(k, n)
        assert all(r.close(x, y) for x, y in zip(a, b))
        a, b = r.exact(k, n), e8_methods.exact_interval(k, n)
        assert all(r.close(x, y, 1e-6) for x, y in zip(a, b))


def test_a_correct_summary_passes_and_is_recounted(tmp_path):
    d = _write(tmp_path, _rows())
    c = r.run(tmp_path, e8_files=d / "e8_files.csv.gz")
    assert not c.failures
    names = [row[1] for row in c.rows]
    assert "counts in the summary recounted from the per-file output" in names
    assert any(row[0] == "E9b result" and row[2] == "not checked" for row in c.rows)


def test_a_changed_figure_or_flag_is_caught(tmp_path):
    d = _write(tmp_path, _rows())
    p = d / "e8_summary.json"; s = json.loads(p.read_text())
    s["primary"]["diff_points"] += 1.0; s["primary"]["meets_C"] = False; s["methods"]["2"]["clean_held_back"][0] += 1
    p.write_text(json.dumps(s))
    failed = {row[1] for row in r.run(tmp_path, e8_files=d / "e8_files.csv.gz").failures}
    assert "difference in points (method 6 minus method 1) recomputed" in failed
    assert "C flag follows from the figures" in failed
    assert "Wilson 95% intervals recomputed from the counts" in failed
    assert "counts in the summary recounted from the per-file output" in failed


def _e9b(mae=8.0, passed=True, comparison=True):
    lo = 14.47 - mae - 1
    res = {"sanity_check": {"mae_exact_labels": mae, "mae_baseline": 14.47, "improvement_over_baseline": 14.47 - mae, "improvement_ci95": [lo, 14.47 - mae + 1],
                            "mae_bar": 10.0, "meets_mae_bar": mae <= 10.0, "interval_above_zero": lo > 0, "passed": passed},
           "label_comparison": None, "data": {"n_subjects": 488, "per_scanner": {"Guys": 283, "HH": 138, "IOP": 67}, "baseline_mae_on_recorded_ages_same_folds": 14.47},
           "settings": {"seed": 20261211, "folds": 5}}
    if comparison:
        res["label_comparison"] = {"mae": {"exact": mae, "basic": mae + 0.5, "utility": mae + 0.2}, "paired_differences": {
            "basic_minus_exact": {"difference": 0.5, "ci95": [0.1, 0.9], "spans_zero": False},
            "utility_minus_exact": {"difference": 0.2, "ci95": [-0.1, 0.5], "spans_zero": True},
            "basic_minus_utility": {"difference": 0.3, "ci95": [-0.1, 0.7], "spans_zero": True}}}
    return res


def _run_e9b(tmp_path, res):
    (tmp_path / "results").mkdir(exist_ok=True)
    p = tmp_path / "results" / "e9b_final.json"; p.write_text(json.dumps(res))
    return r.run(tmp_path, e9b=p)


def test_e9b_result_checks(tmp_path):
    assert not _run_e9b(tmp_path, _e9b()).failures
    # a pass recorded although the MAE is above the bar
    failed = {row[1] for row in _run_e9b(tmp_path, _e9b(mae=11.0, passed=True)).failures}
    assert "sanity check is the two conditions together and nothing else" in failed
    # a label comparison present although the check failed
    failed = {row[1] for row in _run_e9b(tmp_path, _e9b(mae=11.0, passed=False)).failures}
    assert failed == {"label comparison is present only if the sanity check passed"}
    # per-subject values must not be in the file
    res = _e9b(); res["predictions"] = list(range(488))
    assert "no per-subject values in the file" in {row[1] for row in _run_e9b(tmp_path, res).failures}


def test_committed_results_pass():
    assert not r.run(r.ROOT).failures
