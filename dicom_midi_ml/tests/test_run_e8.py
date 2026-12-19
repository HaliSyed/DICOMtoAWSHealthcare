"""The E8 runner on a few made-up DICOM files with a stand-in detector: saving as it goes, resuming, the patient key, the positives list."""
import csv
import gzip
import json
import sqlite3
import sys
from pathlib import Path

import pytest

pytest.importorskip("dicom_deid")
from pydicom.dataset import FileDataset, FileMetaDataset  # noqa: E402
from pydicom.uid import ExplicitVRLittleEndian  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent.parent / "experiments" / "e8"))
import make_positives_list  # noqa: E402
import run_e8  # noqa: E402

from dicom_midi_ml import e8_progress, guard  # noqa: E402

FILES = [("PAT-A", "1.2.3.1", "CR"), ("PAT-A", "1.2.3.2", "CR"), ("PAT-B", "1.2.3.3", "DX"), ("PAT-B", "1.2.3.4", "CT"), ("PAT-C", "1.2.3.5", "MG"), ("PAT-C", "1.2.3.6", "CT")]
LEAKING = ["1.2.3.1", "1.2.3.3"]


class Stop(BaseException):
    """Stands in for a crash: not an Exception, so the runner does not record it as a file error."""


def _dicom(path: Path, patient: str, uid: str, modality: str):
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.1"; meta.MediaStorageSOPInstanceUID = uid; meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0" * 128)
    ds.SOPClassUID = meta.MediaStorageSOPClassUID; ds.SOPInstanceUID = uid; ds.Modality = modality; ds.BurnedInAnnotation = "NO"
    if patient:
        ds.PatientID = patient
    ds.Rows = ds.Columns = 8; ds.BitsAllocated = ds.BitsStored = 8; ds.HighBit = 7; ds.PixelRepresentation = 0
    ds.SamplesPerPixel = 1; ds.PhotometricInterpretation = "MONOCHROME2"; ds.PixelData = bytes(range(64))
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(path, enforce_file_format=True)


def _setup(tmp_path, files=FILES):
    src = tmp_path / "images"
    for n, (patient, uid, modality) in enumerate(files):
        _dicom(src / f"folder{n}" / f"{n}.dcm", patient, uid, modality)
    key = tmp_path / "key.csv"
    key.write_text("SOPInstanceUID\n" + "\n".join(LEAKING) + "\n")
    return src, key


class Detector:
    def __init__(self, stop_at=None):
        self.calls, self.stop_at = 0, stop_at

    def __call__(self, img):
        self.calls += 1
        if self.stop_at and self.calls == self.stop_at:
            raise Stop()
        return ["TEXT"]


def _run(src, key, out, detector, *extra):
    run_e8.main(["--source", str(src), "--answer-key", str(key), "--out", str(out), *extra], detector=detector)


def _summary(out):
    s = json.loads((out / "e8_summary.json").read_text())
    return {k: s[k] for k in ("methods", "primary", "intervals")}, s["run"]


def test_full_run_writes_no_identifiers(tmp_path):
    src, key = _setup(tmp_path)
    det = Detector(); _run(src, key, tmp_path / "out", det)
    stats, run = _summary(tmp_path / "out")
    assert det.calls == 6 and run["n_scored"] == 6 and run["leaking_files_found"] == 2 and run["answer_key_rows"] == 2
    assert stats["intervals"]["patients"] == 3 and stats["intervals"]["patients_with_leaking_files"] == 2
    assert stats["methods"]["6"]["leaking_held_back"][:2] == [2, 2]      # CR and DX with text
    assert stats["methods"]["6"]["clean_held_back"][:2] == [2, 4]        # the clean CR and MG files; CT keeps the rule's decision
    rows = list(csv.DictReader(gzip.open(tmp_path / "out" / "e8_files.csv.gz", "rt")))
    assert set(rows[0]) == {"modality", "leaking", "m1", "m2", "m3", "m4", "m5", "m6", "error", "seconds"}
    written = "".join(p.read_text(errors="ignore") if p.suffix != ".gz" else gzip.open(p, "rt").read() for p in (tmp_path / "out").iterdir())
    assert not any(x in written for x in ("PAT-", "1.2.3.", "folder", ".dcm"))


def test_a_stopped_run_keeps_its_rows_and_resumes_on_unscored_files_only(tmp_path):
    src, key = _setup(tmp_path)
    _run(src, key, tmp_path / "whole", Detector())
    out = tmp_path / "out"
    with pytest.raises(Stop):
        _run(src, key, out, Detector(stop_at=4))
    assert not (out / "e8_summary.json").exists()
    assert sum('"i"' in x for x in (out / "e8_progress.jsonl").read_text().splitlines()) == 3
    with pytest.raises(SystemExit, match="--resume"):              # starting again is refused
        _run(src, key, out, Detector())
    with open(out / "e8_progress.jsonl", "a") as f:                # a line cut off by the stop
        f.write('{"i": 3, "modality": "C')
    det = Detector(); _run(src, key, out, det, "--resume")
    assert det.calls == 3                                           # only the three unscored files
    stats, run = _summary(out)
    assert stats == _summary(tmp_path / "whole")[0]                 # same figures as a run that was never stopped
    assert len(run["starts"]) == 2 and [s["at"] for s in run["starts"]] == [0, 3]
    with pytest.raises(SystemExit, match="scored once"):           # a finished run cannot be started again
        _run(src, key, out, Detector(), "--resume")


def test_resume_is_refused_if_anything_differs(tmp_path):
    src, key = _setup(tmp_path)
    out = tmp_path / "out"
    with pytest.raises(Stop):
        _run(src, key, out, Detector(stop_at=2))
    key.write_text("SOPInstanceUID\n1.2.3.1\n")
    with pytest.raises(e8_progress.ProgressMismatch, match="answer_key_sha256"):
        _run(src, key, out, Detector(), "--resume")
    key.write_text("SOPInstanceUID\n" + "\n".join(LEAKING) + "\n")
    _dicom(src / "folder9" / "9.dcm", "PAT-D", "1.2.3.9", "CT")
    with pytest.raises(e8_progress.ProgressMismatch, match="file_list_sha256"):
        _run(src, key, out, Detector(), "--resume")
    with pytest.raises(SystemExit, match="no progress file"):
        _run(src, key, tmp_path / "other", Detector(), "--resume")


def test_no_patient_key_stops_before_anything_is_scored(tmp_path):
    src, key = _setup(tmp_path, FILES[:3] + [("", "1.2.3.4", "CT")])
    det = Detector()
    with pytest.raises(SystemExit, match="stopped before scoring: 1 of 4"):
        _run(src, key, tmp_path / "out", det)
    assert det.calls == 0 and not (tmp_path / "out").exists()


def test_test_paths_are_refused(tmp_path):
    with pytest.raises(guard.TestSetBlocked):
        run_e8.main(["--source", "MIDI-B-Synthetic-Test", "--answer-key", "k.csv", "--out", str(tmp_path / "o")], detector=Detector())
    with pytest.raises(guard.TestSetBlocked, match="v0.5.0"):      # this checkout is not the v0.5.0 tag
        run_e8.main(["--source", "MIDI-B-Synthetic-Test", "--answer-key", "k.csv", "--out", str(tmp_path / "o"), "--final"], detector=Detector())
    with pytest.raises(guard.TestSetBlocked):
        make_positives_list.main(["answer_keys/test/MIDI-B-Answer-Key-Test.db", str(tmp_path / "p.csv")])


def test_positives_list_uses_the_action_not_a_text_match(tmp_path):
    db = tmp_path / "key.db"
    con = sqlite3.connect(db)
    con.execute('create table answer_data ("index" integer, Modality text, PatientID integer, SOPInstanceUID text, AnswerData text)')
    hidden = json.dumps({"1": {"action": "<retained>"}, "2": {"action": "<pixels_hidden>", "action_text": "x"}})
    con.executemany("insert into answer_data values (?,?,?,?,?)", [
        (2, "DX", 22, "1.2.2", hidden),
        (0, "CT", 11, "1.2.0", json.dumps({"1": {"action": "<pixels_retained>"}})),
        (1, "CR", 33, "1.2.1", hidden),
        (3, "MG", 44, "1.2.3", json.dumps({"1": {"action": "<text_retained>", "action_text": "<pixels_hidden>"}}))])   # the words only
    con.commit(); con.close()
    out = tmp_path / "positives.csv"
    make_positives_list.main([str(db), str(out)])
    assert out.read_bytes() == b"SOPInstanceUID,Modality,PatientID\r\n1.2.1,CR,33\r\n1.2.2,DX,22\r\n"


def test_library_warnings_are_counted_and_never_printed(tmp_path, capsys):
    """A warning that quotes a value must not reach the log; only its count is kept, also across a resume."""
    import warnings

    class Noisy(Detector):
        def __call__(self, img):
            warnings.warn("value 9.9.9.SECRET quoted by a library")
            return super().__call__(img)

    src, key = _setup(tmp_path)
    with pytest.raises(Stop):
        _run(src, key, tmp_path / "out", Noisy(stop_at=4))
    _run(src, key, tmp_path / "out", Noisy(), "--resume")
    _, run = _summary(tmp_path / "out")
    assert run["library_warnings"]["scoring"] == 6
    printed = capsys.readouterr()
    assert "SECRET" not in printed.out and "SECRET" not in printed.err
    for f in (tmp_path / "out").iterdir():
        data = gzip.open(f).read() if f.suffix == ".gz" else f.read_bytes()
        assert b"SECRET" not in data


def _synthetic(tmp_path, listed=True):
    """Six leaking files drawn on two source images, each with its own made-up PatientID, as the generator writes them."""
    src = tmp_path / "syn" / "leaking"
    rows = []
    for n in range(6):
        _dicom(src / f"leaking_{n:04d}.dcm", f"FAKE-{n}", f"1.2.9.{n}", "CR")
        rows.append({"file": f"leaking_{n:04d}.dcm", "group": "leaking", "source_sha256": "a" * 64 if n < 3 else "b" * 64})
    (src / "manifest.json").write_text(json.dumps({"seed": 1, "per_group": 6, "rows": rows if listed else rows[:5]}))
    key = tmp_path / "key.csv"
    key.write_text("SOPInstanceUID\n" + "\n".join(f"1.2.9.{n}" for n in range(6)) + "\n")
    return src, key


def test_synthetic_set_resamples_source_images_and_runs_without_clean_files(tmp_path):
    src, key = _synthetic(tmp_path)
    _run(src, key, tmp_path / "out", Detector(), "--cluster-by", "synthetic-source")
    s = json.loads((tmp_path / "out" / "e8_summary.json").read_text())
    assert s["intervals"]["patients"] == 2 and "source image" in s["intervals"]["resampled_unit"]
    assert s["run"]["cluster_by"] == "synthetic-source" and s["run"]["leaking_files_found"] == 6
    assert s["methods"]["6"]["leaking_held_back"][:2] == [6, 6] and s["methods"]["6"]["clean_held_back"][:2] == [0, 0]
    assert s["primary"]["diff_points"] == 100.0
    text = (tmp_path / "out" / "e8_summary.json").read_text() + (tmp_path / "out" / "e8_progress.jsonl").read_text()
    assert "FAKE" not in text and "a" * 64 not in text  # neither key is written
    _run(src, key, tmp_path / "out_p", Detector())
    assert json.loads((tmp_path / "out_p" / "e8_summary.json").read_text())["intervals"]["patients"] == 6


def test_synthetic_set_stops_before_scoring_if_a_file_is_not_in_the_manifest(tmp_path):
    src, key = _synthetic(tmp_path, listed=False)
    det = Detector()
    with pytest.raises(SystemExit, match="stopped before scoring"):
        _run(src, key, tmp_path / "out", det, "--cluster-by", "synthetic-source")
    assert det.calls == 0 and not (tmp_path / "out").exists()


def test_final_run_refuses_any_other_cluster(tmp_path):
    src, key = _synthetic(tmp_path)
    with pytest.raises(SystemExit, match="resamples patients"):
        _run(src, key, tmp_path / "out", Detector(), "--final", "--cluster-by", "synthetic-source")


def test_resume_refuses_a_different_cluster(tmp_path):
    src, key = _synthetic(tmp_path)
    with pytest.raises(Stop):
        _run(src, key, tmp_path / "out", Detector(stop_at=3), "--cluster-by", "synthetic-source")
    with pytest.raises((SystemExit, e8_progress.ProgressMismatch)):
        _run(src, key, tmp_path / "out", Detector(), "--resume")
