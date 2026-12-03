"""E2(a) script (docs/protocol.md): fixture-only tests on a hand-made scorer table. Nothing is written to results/."""
import csv
import json
import sqlite3
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import e2a_leak_capture as e2a  # noqa: E402

COLUMNS = ["index", "action", "check_passed", "dicom_iod", "hipaa_m", "hipaa_z", "tcia_p15", "tcia_ptkb", "tcia_rev",
           "instance", "patient"]


def _results_listing():
    results = REPO_ROOT / "results"
    return sorted(str(p) for p in results.rglob("*")) if results.exists() else []


def _make_db(path, rows):
    con = sqlite3.connect(path)
    con.execute("create table validation_results (" + ", ".join(
        f'"{c}" real' if c == "check_passed" else f'"{c}" text' for c in COLUMNS) + ")")
    for i, r in enumerate(rows):
        v = {c: None for c in COLUMNS} | {"index": i, "patient": "<p1>"} | r
        v["instance"] = f"<{v['instance']}>" if v["instance"] else None
        con.execute(f"insert into validation_results values ({','.join('?' * len(COLUMNS))})", [v[c] for c in COLUMNS])
    con.commit()
    con.close()


def _make_status(path, entries):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sop_instance_uid", "quarantined", "burned_in_text_risk", "residual_identifier_check_failed"])
        for sop, quarantined, burned, residual in entries:
            w.writerow([sop, quarantined, burned, residual])


@pytest.fixture(scope="module")
def scenario(tmp_path_factory):
    """Seven files with known outcomes.

    u1 leaks (HIPAA-G text), held by the residual check      u2 leaks (HIPAA-C date), held only by burned-in risk
    u3 leaks (HIPAA-R uid), NOT held                         u4 clean, held anyway (a false quarantine)
    u5 fails only a retention check: not a leak, not held    u6 leaks (HIPAA-A pixels) but has no quarantine decision
    u7 leaks twice (HIPAA-G text and HIPAA-H text), held by both reasons
    """
    before = _results_listing()
    base = tmp_path_factory.mktemp("e2a")
    db, status = base / "validation_results.db", base / "quarantine_status.csv"
    _make_db(db, [
        {"instance": "u1", "action": "<text_removed>", "check_passed": 0, "hipaa_z": "HIPAA-G"},
        {"instance": "u1", "action": "<uid_changed>", "check_passed": 1},
        {"instance": "u2", "action": "<date_shifted>", "check_passed": 0},
        {"instance": "u3", "action": "<uid_changed>", "check_passed": 0},
        {"instance": "u4", "action": "<uid_changed>", "check_passed": 1},
        {"instance": "u4", "action": "<text_removed>", "check_passed": 1, "hipaa_z": "HIPAA-G"},
        {"instance": "u5", "action": "<text_retained>", "check_passed": 0, "tcia_ptkb": "TCIA-PTKB-K"},
        {"instance": "u6", "action": "<pixels_hidden>", "check_passed": 0},
        {"instance": "u7", "action": "<text_removed>", "check_passed": 0, "hipaa_z": "HIPAA-G"},
        {"instance": "u7", "action": "<text_removed>", "check_passed": 0, "hipaa_m": "HIPAA-H"},
        {"instance": None, "action": "<text_removed>", "check_passed": 0, "hipaa_z": "HIPAA-G"},
    ])
    _make_status(status, [("u1", True, False, True), ("u2", True, True, False), ("u3", False, False, False),
                          ("u4", True, True, False), ("u5", False, False, False), ("u7", True, True, True)])
    out = base / "out"
    result = e2a.run(db, status, out, require_clean=False)
    return base, db, status, out, result, before


def _row(result, category):
    return next(r for r in result["rows"] if r["category"] == category)


def test_overall_capture_counts_only_decided_leaking_files(scenario):
    *_, result, _ = scenario
    r = _row(result, "ALL")
    assert r["leaking_files"] == 4 and r["quarantined"] == 3 and r["rate"] == 0.75   # u1, u2, u3, u7; u6 has no decision
    assert r["ci_low"] <= r["rate"] <= r["ci_high"]
    assert r["without_decision"] == 1


def test_capture_is_split_by_reason(scenario):
    *_, result, _ = scenario
    r = _row(result, "ALL")
    assert r["quarantined_by_residual_check"] == 2          # u1 and u7 were held by the residual-identifier check
    assert r["quarantined_by_burned_in_only"] == 1          # u2 was held only by the burned-in-text risk flag
    assert r["quarantined_by_residual_check"] + r["quarantined_by_burned_in_only"] == r["quarantined"]


def test_each_hipaa_category_is_reported_and_a_file_can_count_in_two(scenario):
    *_, result, _ = scenario
    g, h = _row(result, "hipaa/HIPAA-G"), _row(result, "hipaa/HIPAA-H")
    assert (g["leaking_files"], g["quarantined"]) == (2, 2)    # u1 and u7
    assert (h["leaking_files"], h["quarantined"]) == (1, 1)    # u7 again
    assert (_row(result, "hipaa/HIPAA-R")["leaking_files"], _row(result, "hipaa/HIPAA-R")["quarantined"]) == (1, 0)
    assert (_row(result, "hipaa/HIPAA-C")["leaking_files"], _row(result, "hipaa/HIPAA-C")["quarantined"]) == (1, 1)


def test_a_failed_retention_check_is_not_a_leak(scenario):
    *_, result, _ = scenario
    assert result["detail"]["files_not_leaking"] == 2           # u4 (clean) and u5 (only a retention failure)
    assert "tcia" not in " ".join(r["category"] for r in result["rows"])


def test_the_cost_of_quarantining_clean_files_is_reported(scenario):
    *_, result, _ = scenario
    d = result["detail"]["not_leaking_but_quarantined"]
    assert (d["quarantined"], d["files"], d["rate"], d["specificity"]) == (1, 2, 0.5, 0.5)    # u4 held, u5 not
    assert result["detail"]["overall_quarantine"] == {"quarantined": 4, "files": 6}
    assert result["detail"]["files_without_quarantine_decision"] == 1 and result["detail"]["scorer_rows_without_a_file"] == 1


def test_the_definition_is_written_in_the_output(scenario):
    out = scenario[3]
    detail = json.loads((out / "leak_capture_detail.json").read_text(encoding="utf-8"))
    assert "text_removed" in detail["definition_of_a_leaking_file"] and "retention" in detail["definition_of_a_leaking_file"]


def test_run_json_hashes_the_two_inputs(scenario):
    out = scenario[3]
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E2a" and meta["seed"] == 20261125 and meta["finished_utc"] and len(meta["commit"]) == 40
    assert meta["dataset"]["inputs"] == 2 and len(meta["dataset"]["sha256"]) == 64


def test_outputs_hold_no_uids_or_paths_and_the_run_is_reproducible(scenario, tmp_path):
    base, db, status, out, _, _ = scenario
    text = "".join(p.read_text(encoding="utf-8") for p in out.iterdir())
    assert "u1" not in text and "u7" not in text and str(base) not in text
    e2a.run(db, status, tmp_path, require_clean=False)
    for name in ("leak_capture.csv", "leak_capture_detail.json"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (out / name).read_text(encoding="utf-8")


def test_a_pipeline_that_held_everything_would_show_it_in_the_cost(tmp_path):
    db, status = tmp_path / "v.db", tmp_path / "s.csv"
    _make_db(db, [{"instance": "a", "action": "<uid_changed>", "check_passed": 0},
                  {"instance": "b", "action": "<uid_changed>", "check_passed": 1}])
    _make_status(status, [("a", True, True, False), ("b", True, True, False)])
    result = e2a.run(db, status, tmp_path / "o", require_clean=False)
    assert _row(result, "ALL")["rate"] == 1.0                                       # every leak "captured" ...
    assert result["detail"]["not_leaking_but_quarantined"]["specificity"] == 0.0     # ... because everything was held


def test_nothing_is_written_to_the_repository_results_folder(scenario):
    assert _results_listing() == scenario[5]
