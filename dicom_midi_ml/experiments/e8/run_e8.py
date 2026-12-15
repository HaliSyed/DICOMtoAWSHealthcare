"""E8 runner (addendum 2.3, 2.6 and 4). One file in, one row out; then the summary.

Dry run:   python run_e8.py --source <validation dir> --answer-key <csv> --out <dir>             (never Test)
Final run: python run_e8.py --source <test dir> --answer-key <csv> --out <dir> --final            (only at the v0.5.0 tag with a clean tree; see guard)
Resume:    the same command with --resume, after a stop. Same code, settings, files and answer key; only unscored files are read.
The guard refuses any Test path unless --final is given and HEAD is the v0.5.0 tag with a clean working tree.
Each decision is written to e8_progress.jsonl as it is made. Intervals resample patients; the patient key (PatientID from the header)
is held in memory only and is not written to any file. If any readable file has no PatientID the run stops before anything is scored.
Detector: docTR (addendum 2.4), confidence 0.3, frozen under Deviation 16 (addendum 2.5.2). Methods 4 and 5 are read from optional
per-file JSON files made by dev_comparators_validation.py style runs and are left empty if absent.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import logging
import platform
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import pydicom
from dicom_deid.dicom_deid import burned_in_risk

from dicom_midi_ml import e8_progress
from dicom_midi_ml.e8_methods import decide, summarise
from dicom_midi_ml.guard import check_source

sys.path.insert(0, str(Path(__file__).parent))
from dev_detect_validation2 import identifiers, to_uint8_rgb  # noqa: E402

CONFIG = {"detector": "docTR", "confidence": 0.3}  # FROZEN 11 Dec 2026: chosen after seeing data under Deviation 16; the 99% rule was not met


def make_detector(device: str):
    from doctr.models import ocr_predictor
    m = ocr_predictor(pretrained=True)
    if device == "cuda":
        m = m.cuda()
    thr = CONFIG["confidence"]
    from reading import read_text
    return lambda img: [w for w, c in read_text(m, img) if c >= thr]


REPO = Path(__file__).resolve().parents[2]


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def _version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return ""


def patient_keys(files: list[Path]) -> list[str | None]:
    """PatientID per file, from the header only (pixels are not read). None where the header cannot be read."""
    keys: list[str | None] = []
    for p in files:
        try:
            keys.append(str(pydicom.dcmread(p, stop_before_pixels=True, specific_tags=["PatientID"]).get("PatientID", "") or "").strip())
        except Exception:  # the full read below records the error type
            keys.append(None)
    return keys


class WarningCount:
    """Counts library warnings instead of printing them.

    Why: the file-reading library quotes values from the file in its warnings (a UID that is not in the
    standard form, for example). A run log must name the attribute and never the value, so the text is dropped
    and only the number is kept.
    """

    def __init__(self):
        self.n = 0

    def __call__(self, message, category, filename, lineno, file=None, line=None):
        self.n += 1


def source_keys(files: list[Path]) -> list[str | None]:
    """Source image of each synthetic file, from the manifest.json the generator wrote next to it.

    Why: every synthetic leaking file carries its own made-up PatientID, but the files are drawn on a small number of
    source images, and files from one source are not independent. Intervals on the synthetic set therefore resample
    source images. The key is the SHA-256 of the source file, which names nobody. None where a file is not listed.
    """
    tables: dict[Path, dict[str, str]] = {}
    keys: list[str | None] = []
    for p in files:
        if p.parent not in tables:
            m = p.parent / "manifest.json"
            tables[p.parent] = {r["file"]: r["source_sha256"] for r in json.loads(m.read_text())["rows"]} if m.exists() else {}
        keys.append(tables[p.parent].get(p.name))
    return keys


def main(argv: list[str] | None = None, detector=None):
    count = WarningCount()
    level = logging.getLogger("pydicom").level
    with warnings.catch_warnings():
        warnings.simplefilter("always")
        warnings.showwarning = count
        logging.getLogger("pydicom").setLevel(logging.ERROR)
        try:
            return _main(argv, detector, count)
        finally:
            logging.getLogger("pydicom").setLevel(level)


def _main(argv, detector, count: WarningCount):
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--answer-key", required=True, help="CSV with a SOPInstanceUID column for files whose pixels must be hidden")
    ap.add_argument("--out", required=True)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--resume", action="store_true", help="finish a stopped run: same code, settings, files and answer key")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--cluster-by", choices=["patient", "synthetic-source"], default="patient",
                    help="what the bootstrap resamples: patients (PatientID; always for MIDI-B) or the source images of a synthetic set")
    a = ap.parse_args(argv)
    if a.final and a.cluster_by != "patient":
        sys.exit("refused: the final run on MIDI-B resamples patients; --cluster-by is for synthetic sets only")
    check_source(a.source, final=a.final, repo=REPO)
    check_source(a.answer_key, final=a.final, repo=REPO)
    out = Path(a.out); progress = out / "e8_progress.jsonl"
    if (out / "e8_summary.json").exists():
        sys.exit(f"refused: {out} already holds a finished run; a set is scored once")
    if progress.exists() and not a.resume:
        sys.exit(f"refused: {progress} exists from a stopped run; finish it with --resume, do not start again")
    if a.resume and not progress.exists():
        sys.exit("refused: --resume given but there is no progress file to resume")
    key = {r["SOPInstanceUID"] for r in csv.DictReader(open(a.answer_key))}
    files = sorted(Path(a.source).rglob("*.dcm"))
    patients = patient_keys(files)
    header_warnings = count.n
    if a.cluster_by == "synthetic-source":
        patients = source_keys(files)
        unlisted = sum(k is None for k in patients)
        if unlisted:
            sys.exit(f"stopped before scoring: {unlisted} of {len(files)} files are not listed in a manifest.json next to them, so intervals over source images are not possible; nothing was scored")
    no_key = sum(k == "" for k in patients)
    if no_key:
        sys.exit(f"stopped before scoring: {no_key} of {len(files)} files have no PatientID, so intervals over patients are not possible; nothing was scored")
    header = {"commit": _git("rev-parse", "HEAD"), "tag": " ".join(_git("tag", "--points-at", "HEAD").split()), "final": a.final, "config": CONFIG, "cluster_by": a.cluster_by,
              "device": a.device, "n_files": len(files), "file_list_sha256": e8_progress.list_hash([f.relative_to(a.source).as_posix() for f in files]),
              "answer_key_sha256": hashlib.sha256(Path(a.answer_key).read_bytes()).hexdigest(), "answer_key_rows": len(key),
              "python": platform.python_version(), "versions": {n: _version(n) for n in ("python-doctr", "torch", "pydicom", "numpy")}}
    out.mkdir(parents=True, exist_ok=True)
    done, fh = e8_progress.load(progress, header) if a.resume else ([], e8_progress.start(progress, header))
    e8_progress.append(fh, {"start": datetime.now(timezone.utc).isoformat(timespec="seconds"), "at": len(done)})
    detect = detector or make_detector(a.device)
    for i in range(len(done), len(files)):
        t0 = time.perf_counter(); w0 = count.n
        row: dict = {"i": i, "modality": "?", "leaking": ""}
        try:
            ds = pydicom.dcmread(files[i])
            row["modality"] = str(ds.get("Modality", "?")); leaking = str(ds.get("SOPInstanceUID", "")) in key; row["leaking"] = int(leaking)
            rule = bool(burned_in_risk(ds))
            texts: list[str] = []
            if "PixelData" in ds:
                img = to_uint8_rgb(ds)
                texts = detect(img) if img is not None else []
            row.update({f"m{k}": ("" if v is None else int(v)) for k, v in decide(rule, row["modality"], texts, identifiers(ds)).items()})
        except Exception as e:  # type only, never the value
            row["error"] = type(e).__name__
        row["seconds"] = round(time.perf_counter() - t0, 4); row["warnings"] = count.n - w0
        e8_progress.append(fh, row); done.append(row)
    fh.close()
    scored = [(r, patients[r["i"]]) for r in done if "error" not in r]
    summ = summarise([{"leaking": bool(r["leaking"]), "patient": pat, "decisions": {k: (None if r[f"m{k}"] == "" else bool(r[f"m{k}"])) for k in range(1, 7)}} for r, pat in scored])
    summ["intervals"]["resampled_unit"] = "patient (PatientID)" if a.cluster_by == "patient" else "source image of the synthetic file (source_sha256 in the generator's manifest); the count under 'patients' is the number of source images"
    starts = [x for x in map(json.loads, progress.read_text(encoding="utf-8").splitlines()) if "start" in x]
    summ["run"] = {"final": a.final, "n_files": len(done), "n_scored": len(scored), "unscored": len(done) - len(scored),
                   "leaking_files_found": sum(bool(r["leaking"]) for r, _ in scored), "seconds": round(sum(r["seconds"] for r in done), 1),
                   "library_warnings": {"header_pass": header_warnings, "scoring": sum(r.get("warnings", 0) for r in done), "note": "counted, text not kept"},
                   "starts": starts, "utc_end": datetime.now(timezone.utc).isoformat(timespec="seconds"), **header}
    with gzip.open(out / "e8_files.csv.gz", "wt", newline="") as f:
        cols = ["modality", "leaking"] + [f"m{k}" for k in range(1, 7)] + ["error", "seconds"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", restval="")
        w.writeheader(); w.writerows(done)
    (out / "e8_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({"primary": summ["primary"], "run": summ["run"]}))


if __name__ == "__main__":
    main()
