"""E1 adapter (docs/protocol.md): fixture-only tests. The scorer is never run and nothing is written to results/."""
import csv
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pydicom
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from experiments import e1_midi_score as e1  # noqa: E402
from experiments import midi_b  # noqa: E402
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
    """The synthetic fixture files copied under `.dcm` names, as the MIDI-B images are."""
    src = tmp_path_factory.mktemp("midi_src")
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
def prepared(tmp_path_factory, midi_like):
    base = tmp_path_factory.mktemp("e1")
    files = e1.dicom_files(midi_like)
    counts = e1.prepare(files, base / "out", base / "work")
    return base, files, counts


# --- prepare(): output, mappings and quarantine decisions --------------------------------------

def test_every_file_is_written_even_if_it_would_be_quarantined(prepared):
    base, files, counts = prepared
    assert counts["files_written"] == len(files) > 0 and counts["files_skipped"] == 0
    assert len(list((base / "out").rglob("*.dcm"))) == len(files)
    status = _rows(base / "work" / "quarantine_status.csv")
    assert len(status) == len(files) and {r["quarantined"] for r in status} <= {"True", "False"}


def test_the_uid_mapping_holds_every_new_uid_the_scorer_will_look_up(prepared):
    base, files, _ = prepared
    mapping = {r["id_old"]: r["id_new"] for r in _rows(base / "work" / "uid_mapping.csv")}
    new_values = set(mapping.values())
    for path in files:
        original = pydicom.dcmread(path)
        for kw in ("SOPInstanceUID", "StudyInstanceUID", "SeriesInstanceUID"):
            assert mapping[str(original[kw].value)]  # the old UID is mapped
    for out in (base / "out").rglob("*.dcm"):
        ds = pydicom.dcmread(out)
        for kw in ("SOPInstanceUID", "StudyInstanceUID", "SeriesInstanceUID"):
            assert str(ds[kw].value) in new_values


def test_the_uid_mapping_agrees_with_what_is_in_each_file(prepared):
    base, files, _ = prepared
    mapping = {r["id_old"]: r["id_new"] for r in _rows(base / "work" / "uid_mapping.csv")}
    outputs = {str(pydicom.dcmread(p).SOPInstanceUID) for p in (base / "out").rglob("*.dcm")}
    for path in files:
        assert mapping[str(pydicom.dcmread(path).SOPInstanceUID)] in outputs


def test_the_patient_mapping_sends_each_original_id_to_the_token_written_in_the_files(prepared):
    base, files, _ = prepared
    mapping = {r["id_old"]: r["id_new"] for r in _rows(base / "work" / "patid_mapping.csv")}
    tokens = {str(pydicom.dcmread(p).PatientID) for p in (base / "out").rglob("*.dcm")}
    assert mapping and set(mapping.values()) == tokens
    for path in files:
        assert str(pydicom.dcmread(path).PatientID) in mapping


def test_the_quarantine_decision_equals_the_pipelines_own(prepared, midi_like, tmp_path):
    base, _, _ = prepared
    engine = create_engine(f"sqlite:///{(tmp_path / 'p.sqlite').as_posix()}")
    ingest(midi_like, tmp_path / "rel", tmp_path / "q", engine, secret=e1.E1_SECRET)
    with Session(engine) as session:
        pipeline = {sop: status == "QUARANTINED"
                    for sop, status in session.execute(select(Instance.sop_instance_uid, Instance.status))}
    ours = {r["sop_instance_uid"]: r["quarantined"] == "True" for r in _rows(base / "work" / "quarantine_status.csv")}
    assert ours == pipeline and True in pipeline.values() and False in pipeline.values()


def test_the_status_file_records_why_each_file_was_held_and_matches_the_pipeline(prepared, midi_like, tmp_path):
    base, _, _ = prepared
    rows = _rows(base / "work" / "quarantine_status.csv")
    assert list(rows[0]) == ["sop_instance_uid", "quarantined", "burned_in_text_risk", "residual_identifier_check_failed"]
    for r in rows:   # a file is held exactly when at least one of the two reasons applies
        assert (r["quarantined"] == "True") == (r["burned_in_text_risk"] == "True" or r["residual_identifier_check_failed"] == "True")
    engine = create_engine(f"sqlite:///{(tmp_path / 'p.sqlite').as_posix()}")
    ingest(midi_like, tmp_path / "rel", tmp_path / "q", engine, secret=e1.E1_SECRET)
    with Session(engine) as session:
        theirs = {sop: (reason or "") for sop, reason in session.execute(select(Instance.sop_instance_uid, Instance.status_reason))}
    for r in rows:
        reason = theirs[r["sop_instance_uid"]]
        assert (r["burned_in_text_risk"] == "True") == ("BurnedInAnnotation" in reason)
        assert (r["residual_identifier_check_failed"] == "True") == ("residual PHI check failed" in reason)
    assert any(r["burned_in_text_risk"] == "True" for r in rows)


def test_a_residual_identifier_is_recorded_as_its_own_reason(midi_like, tmp_path):
    """Put the patient's own name into a field the rules leave alone: the verifier must hold the file for that reason.

    DetectorDescription is in neither PS3.15 Table E.1-1 nor the pipeline's own lists, so nothing removes it."""
    source = e1.dicom_files(midi_like)[0]
    ds = pydicom.dcmread(source)
    name = str(ds.PatientName).split("^")[0] or "Smithfield"
    ds.DetectorDescription = f"detector for {name} and {ds.PatientID}"
    planted = tmp_path / "planted.dcm"
    ds.save_as(planted)
    e1.prepare([planted], tmp_path / "out", tmp_path / "work")
    row = _rows(tmp_path / "work" / "quarantine_status.csv")[0]
    assert row["residual_identifier_check_failed"] == "True" and row["quarantined"] == "True"


def test_a_file_that_is_not_dicom_is_skipped_and_counted(midi_like, tmp_path):
    junk = tmp_path / "not_an_image.dcm"
    junk.write_text("this is not a DICOM file", encoding="utf-8")
    counts = e1.prepare(e1.dicom_files(midi_like)[:2] + [junk], tmp_path / "out", tmp_path / "work")
    assert counts["files_written"] == 2 and counts["files_skipped"] == 1


def test_only_dcm_files_are_picked_up_from_a_retriever_folder(tmp_path):
    (tmp_path / "a").mkdir()
    for name in ("x.dcm", "y.DCM", "series.csv", "metadata"):
        (tmp_path / "a" / name).write_text("x", encoding="utf-8")
    assert [p.name for p in e1.dicom_files(tmp_path)] == ["x.dcm", "y.DCM"]


# --- config and scorer -------------------------------------------------------------------------

def test_the_config_has_every_key_the_scorer_checks(tmp_path):
    cfg = e1.write_config(tmp_path / "c.json", run_name="r", input_dir=tmp_path, output_root=tmp_path / "o",
                          answer_db=tmp_path / "a.db", uid_mapping=tmp_path / "u.csv",
                          patid_mapping=tmp_path / "p.csv", log_dir=tmp_path / "l", cpus=3)
    needed = {"run_name", "input_data_path", "output_data_path", "answer_db_file", "uid_mapping_file",
              "patid_mapping_file", "multiprocessing", "multiprocessing_cpus", "log_path", "log_level", "report_series"}
    assert needed <= set(cfg) and json.loads((tmp_path / "c.json").read_text(encoding="utf-8")) == cfg
    assert cfg["multiprocessing"] == "True" and cfg["multiprocessing_cpus"] == "3"
    assert all("\\" not in str(v) for v in cfg.values())


def test_the_scorer_runs_only_at_the_pinned_commit(monkeypatch, tmp_path):
    calls = []

    class Done:
        def __init__(self, out="", code=0):
            self.stdout, self.returncode = out, code

    def fake_run(args, **kw):
        calls.append((args, kw.get("cwd")))
        return Done(commit) if args[:2] == ["git", "rev-parse"] else Done()

    monkeypatch.setattr(e1.subprocess, "run", fake_run)
    commit = "0" * 40
    with pytest.raises(SystemExit):
        e1.run_scorer(tmp_path / "c.json", tmp_path, "python")
    commit = midi_b.SCORER_COMMIT
    calls.clear()
    e1.run_scorer(tmp_path / "c.json", tmp_path, "scorer-python")
    scripts = [c[0][1] for c in calls if c[0][0] == "scorer-python"]
    assert scripts == ["run_validation.py", "run_reports.py"] and all(c[1] == tmp_path for c in calls)


def test_a_failed_scorer_stage_is_an_error_without_quoting_its_output(monkeypatch, tmp_path):
    class Done:
        def __init__(self, out="", code=0):
            self.stdout, self.returncode = out, code

    monkeypatch.setattr(e1.subprocess, "run", lambda a, **k: Done(midi_b.SCORER_COMMIT) if a[0] == "git" else Done(code=3))
    with pytest.raises(RuntimeError, match="code 3"):
        e1.run_scorer(tmp_path / "c.json", tmp_path, "python")


# --- scores ------------------------------------------------------------------------------------

COLUMNS = ["index", "action", "check_passed", "dicom_iod", "hipaa_m", "hipaa_z", "tcia_p15", "tcia_ptkb", "tcia_rev"]


def _results_db(path, rows):
    con = sqlite3.connect(path)
    con.execute("create table validation_results (" + ", ".join(
        f'"{c}" real' if c == "check_passed" else f'"{c}" text' for c in COLUMNS) + ")")
    for i, r in enumerate(rows):
        values = {"index": i, "action": None, "check_passed": None, "dicom_iod": None, "hipaa_m": None,
                  "hipaa_z": None, "tcia_p15": None, "tcia_ptkb": None, "tcia_rev": None, **r}
        con.execute(f"insert into validation_results values ({','.join('?' * len(COLUMNS))})", [values[c] for c in COLUMNS])
    con.commit()
    con.close()


@pytest.mark.parametrize("row,expected", [
    ({"action": "<tag_retained>", "dicom_iod": "DICOM-IOD-X"}, ("dicom", "DICOM-IOD-X")),
    ({"action": "<text_notnull>", "dicom_iod": "DICOM-IOD-Y"}, ("dicom", "DICOM-IOD-Y")),
    ({"action": "<date_shifted>"}, ("hipaa", "HIPAA-C")),
    ({"action": "<uid_changed>"}, ("hipaa", "HIPAA-R")),
    ({"action": "<pixels_hidden>"}, ("hipaa", "HIPAA-A")),
    ({"action": "<patid_consistent>"}, ("dicom", "DICOM-P15-BASIC-C")),
    ({"action": "<uid_consistent>"}, ("dicom", "DICOM-P15-BASIC-U")),
    ({"action": "<pixels_retained>"}, ("tcia", "TCIA-P15-PIX-K")),
    ({"action": "<text_removed>", "hipaa_m": "HIPAA-M", "hipaa_z": "HIPAA-Z"}, ("hipaa", "HIPAA-M")),
    ({"action": "<text_removed>", "hipaa_z": "HIPAA-Z", "tcia_p15": "T"}, ("hipaa", "HIPAA-Z")),
    ({"action": "<text_removed>", "tcia_p15": "TCIA-P", "tcia_rev": "R"}, ("tcia", "TCIA-P")),
    ({"action": "<text_removed>", "tcia_rev": "TCIA-REV"}, ("tcia", "TCIA-REV")),
    ({"action": "<text_retained>", "tcia_ptkb": "TCIA-K"}, ("tcia", "TCIA-K")),
    ({"action": "<text_retained>"}, ("unknown", "unknown")),
    ({"action": "<something_else>"}, ("unknown", "unknown")),
])
def test_categories_follow_the_scorers_own_rule(row, expected):
    assert e1.check_category(row) == expected


def test_scores_count_pass_fail_and_blank_per_category(tmp_path):
    db = tmp_path / "validation_results.db"
    _results_db(db, [
        {"action": "<uid_changed>", "check_passed": 1}, {"action": "<uid_changed>", "check_passed": 1},
        {"action": "<uid_changed>", "check_passed": 0}, {"action": "<uid_changed>", "check_passed": None},
        {"action": "<date_shifted>", "check_passed": 1},
        {"action": "<uid_consistent>", "check_passed": 0},
    ])
    rows = {r["category"]: r for r in e1.score_rows(db)}
    assert rows["All"]["passed"] == 3 and rows["All"]["failed"] == 2 and rows["All"]["blank"] == 1
    assert rows["All"]["total"] == 6 and rows["All"]["rate"] == 0.5
    assert rows["hipaa/HIPAA-R"]["total"] == 4 and rows["hipaa/HIPAA-R"]["rate"] == 0.5
    assert rows["hipaa"]["total"] == 5 and rows["dicom/DICOM-P15-BASIC-U"]["passed"] == 0
    for r in rows.values():
        assert 0 <= r["ci_low"] <= r["rate"] <= r["ci_high"] <= 1
    assert next(iter(rows)) == "All" and rows["All"]["tool"] == "dicom-deid"


# --- the run, with a stand-in scorer -----------------------------------------------------------

def _stand_in_scorer(config_path, scorer_dir, scorer_python):
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    out = Path(cfg["output_data_path"]) / cfg["run_name"]
    out.mkdir(parents=True, exist_ok=True)
    _results_db(out / "validation_results.db", [{"action": "<uid_changed>", "check_passed": 1},
                                                {"action": "<date_shifted>", "check_passed": 0}])
    (out / "scoring_report_instance.xlsx").write_bytes(b"stand-in")


@pytest.fixture
def answer_db(tmp_path):
    db = tmp_path / "answer.db"
    db.write_bytes(b"x")
    return db


def test_a_validation_run_writes_provenance_scores_and_the_scorer_output(midi_like, answer_db, tmp_path):
    before = _results_listing()
    result = e1.run("validation", midi_like, answer_db, tmp_path, tmp_path / "o", tmp_path / "w",
                    require_clean=False, scorer_runner=_stand_in_scorer)
    meta = json.loads((tmp_path / "o" / "run.json").read_text(encoding="utf-8"))
    assert meta["experiment"] == "E1" and meta["seed"] is None and meta["finished_utc"]
    assert meta["scorer"] == {"repository": midi_b.SCORER_REPOSITORY, "commit": midi_b.SCORER_COMMIT}
    assert meta["dataset"]["split"] == "validation" and meta["dataset"]["doi"] == midi_b.DATASET_DOI
    assert meta["dataset"]["copy_date"] == midi_b.DATASET_COPY_DATE and len(meta["dataset"]["sha256"]) == 64
    scores = _rows(tmp_path / "o" / "scores.csv")
    assert scores[0]["category"] == "All" and scores[0]["total"] == "2"
    assert (tmp_path / "o" / "scoring_output" / "validation_results.db").exists()
    assert result["counts"]["files_written"] > 0
    text = (tmp_path / "o" / "scores.csv").read_text(encoding="utf-8")
    assert str(tmp_path) not in text and ".dcm" not in text
    assert _results_listing() == before  # nothing written to the repository's results/


def test_a_missing_answer_key_stops_before_anything_is_run(midi_like, tmp_path):
    with pytest.raises(SystemExit):
        e1.run("validation", midi_like, tmp_path / "missing.db", tmp_path, tmp_path / "o", tmp_path / "w",
               require_clean=False, scorer_runner=_stand_in_scorer)
    assert not (tmp_path / "o").exists()


# --- the Test split is guarded -----------------------------------------------------------------

class _Git:
    """A stand-in for `git` that knows which release tags exist and whether HEAD is at or after them."""

    def __init__(self, tags=("v0.3.0",), ancestor=True):
        self.tags, self.ancestor = tuple(tags), ancestor

    def __call__(self, *args):
        class R:
            returncode = 0
        r = R()
        if args[0] == "rev-parse":  # git rev-parse -q --verify refs/tags/<tag>
            r.returncode = 0 if args[-1].removeprefix("refs/tags/") in self.tags else 1
        if args[0] == "merge-base":  # git merge-base --is-ancestor <tag> HEAD
            r.returncode = 0 if (args[2] in self.tags and self.ancestor) else 1
        return r


def test_the_test_split_needs_confirmation(tmp_path):
    with pytest.raises(SystemExit, match="confirm"):
        e1.check_test_allowed(tmp_path, confirmed=False, deviation=None)


def test_the_test_split_waits_for_the_release_tag(monkeypatch, tmp_path):
    monkeypatch.setattr(e1, "_git", _Git(tags=()))
    with pytest.raises(SystemExit, match="does not exist"):
        e1.check_test_allowed(tmp_path, confirmed=True, deviation=None)


def test_the_lock_requires_the_development_complete_tag_v0_3_0():
    assert e1.FREEZE_TAG == "v0.3.0"


def test_the_frozen_protocol_tag_alone_is_not_enough_for_the_test_split(monkeypatch, tmp_path):
    monkeypatch.setattr(e1, "_git", _Git(tags=("v0.2.0",)))   # the protocol is frozen, development is not complete
    with pytest.raises(SystemExit, match="v0.3.0"):
        e1.check_test_allowed(tmp_path, confirmed=True, deviation=None)


def test_the_test_split_needs_head_at_or_after_the_tag(monkeypatch, tmp_path):
    monkeypatch.setattr(e1, "_git", _Git(ancestor=False))
    with pytest.raises(SystemExit, match="not at or after"):
        e1.check_test_allowed(tmp_path, confirmed=True, deviation=None)


def test_the_test_split_is_allowed_once_and_a_repeat_needs_a_deviation(monkeypatch, tmp_path):
    monkeypatch.setattr(e1, "_git", _Git())
    e1.check_test_allowed(tmp_path, confirmed=True, deviation=None)          # first run: allowed
    (tmp_path / "run.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="deviation"):
        e1.check_test_allowed(tmp_path, confirmed=True, deviation=None)      # repeat: refused
    e1.check_test_allowed(tmp_path, confirmed=True, deviation="deviation 1")  # repeat with a deviation


def test_a_test_run_is_refused_before_any_work_without_the_tag(midi_like, answer_db, tmp_path, monkeypatch):
    monkeypatch.setattr(e1, "_git", _Git(tags=()))
    with pytest.raises(SystemExit):
        e1.run("test", midi_like, answer_db, tmp_path, tmp_path / "o", tmp_path / "w", require_clean=False,
               confirm_test=True, scorer_runner=_stand_in_scorer)
    assert not (tmp_path / "o").exists() and not (tmp_path / "w").exists()
