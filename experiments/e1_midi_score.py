"""
E1: score the pipeline on MIDI-B with the official scoring script (docs/protocol.md, E1).

What this adapter does, in order:

1. `prepare`: de-identifies every MIDI-B image with the real pipeline code
   (basic profile) and writes the output as the scorer expects it. Every file is
   written, including those the pipeline would quarantine, because E1 scores the
   de-identified output and E2(a) then asks which of the leaking files the
   verifier held back. The quarantine decision is the pipeline's own (burned-in
   risk or residual-identifier check) and is saved beside the output.
2. It also writes *our own* old-to-new UID and patient-ID mapping files. The
   scorer finds each file's answer-key rows by looking up the file's new SOP
   Instance UID in the mapping, and its `uid_consistent` and `patid_consistent`
   checks pass only when the file holds exactly what the mapping says. The
   mapping is therefore the participant's own record of what it did. The official
   TCIA mapping files describe the reference curation, so they are not used here.
3. `write_config` and `run_scorer`: write the scorer's JSON config and run
   `run_validation.py` then `run_reports.py` of the scorer at the pinned commit
   (`experiments/midi_b.py`). The scorer has its own old dependencies (for
   example pydicom 2.2.1 and easyocr), so it runs in a separate Python
   (`--scorer-python`), not in this project's environment.
4. `score_rows`: reads the scorer's `validation_results.db` and writes
   `scores.csv`: pass rate per MIDI category and overall, with Wilson 95%
   intervals. A category's total counts pass, fail and blank results, as the
   scorer's own report does. The checks inside one file are not independent, so
   the intervals are optimistic and the paper says so.

Discipline (docs/protocol.md, 2.1). Develop on `--split validation` only. The
Test split is refused unless `--confirm-test-run` is given, the "development
complete" tag `v0.3.0` exists and HEAD is at or after it, and no earlier Test run
is recorded in the output folder (a repeat needs `--deviation` naming the
protocol entry). The tag is created only after every script is merged and E1 has
been developed on Validation; having `v0.2.0` (the frozen protocol) is not enough.

Writes results/E1/<split>/{run.json, scores.csv, scoring_output/}.

Usage:
    python experiments/e1_midi_score.py --split validation --scorer-python PATH_TO_SCORER_PYTHON
"""

import argparse
import csv
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pydicom
from pydicom.errors import InvalidDicomError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments import midi_b  # noqa: E402
from experiments.common import REPO_ROOT, Run, dataset_hash, wilson  # noqa: E402
from dicom_deid.dicom_deid import STANDARD_UID_ROOT, deidentify  # noqa: E402
from dicom_deid.pseudonym import remap_uid  # noqa: E402
from dicom_deid.verify import find_residual_phi  # noqa: E402

E1_SECRET = b"e1-midi-b-20261125"
TOOL = "dicom-deid"
CONFIG_NAME = "basic"
FREEZE_TAG = "v0.3.0"  # "development complete"; v0.2.0 is the frozen protocol and is not enough for the Test split
SPLITS = ("validation", "test")
SCORER_STAGES = (("validation", "run_validation.py"), ("reports", "run_reports.py"))


# --- step 1: prepare the pipeline's output and our own mappings --------------------------------

def dicom_files(src: Path) -> list[Path]:
    """The `.dcm` files under `src`, sorted. The TCIA retriever also writes a .csv and a bare
    metadata file per series; they are not images and are ignored."""
    return sorted(p for p in Path(src).rglob("*") if p.is_file() and p.suffix.lower() == ".dcm")


def uid_pairs(ds, secret: bytes) -> dict[str, str]:
    """Old-to-new UID for every UID element the pipeline remaps (same rule as `_apply_generic`)."""
    pairs = {}
    for elem in ds.iterall():
        if elem.VR != "UI" or (elem.keyword or "").endswith("ClassUID") or elem.value in (None, ""):
            continue
        values = list(elem.value) if isinstance(elem.value, (list, tuple)) or hasattr(elem.value, "_list") else [elem.value]
        for v in values:
            old = str(v)
            if old and not old.startswith(STANDARD_UID_ROOT):
                pairs[old] = remap_uid(old, secret)
    return pairs


def _write_mapping(path: Path, mapping: dict[str, str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id_old", "id_new"])
        writer.writerows(sorted(mapping.items()))


def prepare(files: list[Path], out_dir: Path, work_dir: Path, secret: bytes = E1_SECRET,
            profile: str = "basic") -> dict:
    """De-identify `files` into `out_dir`; write our UID and patient-ID mappings and the quarantine
    decisions into `work_dir`. Returns counts only."""
    out_dir, work_dir = Path(out_dir), Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    uid_map: dict[str, str] = {}
    patid_map: dict[str, str] = {}
    status: list[tuple[str, bool, bool, bool]] = []   # (new SOP UID, quarantined, burned-in risk, residual identifier)
    read = skipped = quarantined = 0

    for path in files:
        try:
            ds = pydicom.dcmread(path)
        except (InvalidDicomError, OSError):
            skipped += 1
            continue
        uid_map.update(uid_pairs(ds, secret))
        old_patient_id = str(ds.get("PatientID", "") or "")
        result = deidentify(ds, secret, profile=profile)
        deid = result.dataset
        if not all(k in deid for k in ("SOPInstanceUID", "StudyInstanceUID", "SeriesInstanceUID")):
            skipped += 1
            continue
        burned_in = bool(result.burned_in_risk)
        residual = bool(find_residual_phi(deid, result.original_identifiers, result.patient_token))
        reasons = burned_in or residual
        if old_patient_id:
            patid_map[old_patient_id] = result.patient_token
        target = out_dir / str(deid.StudyInstanceUID) / str(deid.SeriesInstanceUID) / f"{deid.SOPInstanceUID}.dcm"
        target.parent.mkdir(parents=True, exist_ok=True)
        deid.save_as(target, enforce_file_format=True)
        status.append((str(deid.SOPInstanceUID), reasons, burned_in, residual))
        quarantined += reasons
        read += 1

    _write_mapping(work_dir / "uid_mapping.csv", uid_map)
    _write_mapping(work_dir / "patid_mapping.csv", patid_map)
    with open(work_dir / "quarantine_status.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # the two reasons are the pipeline's own: burned-in-text risk, and the residual-identifier check
        writer.writerow(["sop_instance_uid", "quarantined", "burned_in_text_risk", "residual_identifier_check_failed"])
        writer.writerows(sorted(status))
    return {"files_seen": len(files), "files_written": read, "files_skipped": skipped,
            "quarantined": quarantined, "uid_mappings": len(uid_map), "patient_mappings": len(patid_map)}


# --- step 2: the scorer ------------------------------------------------------------------------

def write_config(path: Path, *, run_name: str, input_dir: Path, output_root: Path, answer_db: Path,
                 uid_mapping: Path, patid_mapping: Path, log_dir: Path, cpus: int = 1) -> dict:
    """The scorer's JSON config (see its config_example_win.json). Paths are absolute, with forward slashes."""
    def p(x: Path) -> str:
        return Path(x).resolve().as_posix()

    config = {
        "run_name": run_name, "input_data_path": p(input_dir), "output_data_path": p(output_root),
        "answer_db_file": p(answer_db), "uid_mapping_file": p(uid_mapping), "patid_mapping_file": p(patid_mapping),
        "multiprocessing": "True" if cpus > 1 else "False", "multiprocessing_cpus": str(cpus),
        "log_path": p(log_dir), "log_level": "info", "report_series": "False",
    }
    Path(path).write_text(json.dumps(config, indent=2), encoding="utf-8")
    return config


def scorer_commit(scorer_dir: Path) -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=scorer_dir, capture_output=True, text=True,
                          check=True).stdout.strip()


def run_scorer(config_path: Path, scorer_dir: Path, scorer_python: str) -> None:
    """Run the official scorer at the pinned commit. Stops if the checkout is not the pin."""
    scorer_dir = Path(scorer_dir)
    found = scorer_commit(scorer_dir)
    if found != midi_b.SCORER_COMMIT:
        raise SystemExit(f"the scorer is at {found[:12]}, not the pinned {midi_b.SCORER_COMMIT[:12]}")
    for stage, script in SCORER_STAGES:
        done = subprocess.run([scorer_python, script, str(config_path)], cwd=scorer_dir)
        if done.returncode != 0:
            raise RuntimeError(f"scorer stage '{stage}' exited with code {done.returncode}")


# --- step 3: scores ----------------------------------------------------------------------------

def check_category(row: dict) -> tuple[str, str]:
    """The scorer's own category rule (modules/reports_helper.py, `check_category`), copied so the
    rates here equal its category report. Anything it cannot place is ('unknown', 'unknown')."""
    action = row.get("action")
    if action in ("<tag_retained>", "<text_notnull>"):
        return ("dicom", row.get("dicom_iod") or "unknown")
    fixed = {"<date_shifted>": ("hipaa", "HIPAA-C"), "<uid_changed>": ("hipaa", "HIPAA-R"),
             "<pixels_hidden>": ("hipaa", "HIPAA-A"), "<patid_consistent>": ("dicom", "DICOM-P15-BASIC-C"),
             "<uid_consistent>": ("dicom", "DICOM-P15-BASIC-U"), "<pixels_retained>": ("tcia", "TCIA-P15-PIX-K")}
    if action in fixed:
        return fixed[action]
    if action == "<text_removed>":
        order = (("hipaa", "hipaa_m"), ("hipaa", "hipaa_z"), ("tcia", "tcia_p15"), ("tcia", "tcia_ptkb"), ("tcia", "tcia_rev"))
    elif action == "<text_retained>":
        order = (("tcia", "tcia_p15"), ("tcia", "tcia_ptkb"), ("tcia", "tcia_rev"))
    else:
        return ("unknown", "unknown")
    for category, column in order:
        if row.get(column):
            return (category, str(row[column]))
    return ("unknown", "unknown")


def score_rows(validation_db: Path, tool: str = TOOL, config: str = CONFIG_NAME) -> list[dict]:
    """Pass, fail and blank counts per category from the scorer's `validation_results` table."""
    con = sqlite3.connect(f"file:{Path(validation_db).as_posix()}?mode=ro", uri=True)
    try:
        cur = con.execute("select * from validation_results")
        names = [d[0] for d in cur.description]
        tallies: dict[str, list[int]] = {}
        for values in cur:
            row = dict(zip(names, values))
            category, sub = check_category(row)
            passed = row.get("check_passed")
            slot = 0 if passed == 1 else 1 if passed == 0 else 2
            for label in ("All", category, f"{category}/{sub}"):
                tallies.setdefault(label, [0, 0, 0])[slot] += 1
    finally:
        con.close()

    rows = []
    for label in sorted(tallies, key=lambda s: (s != "All", s)):
        ok, failed, blank = tallies[label]
        total = ok + failed + blank
        lo, hi = wilson(ok, total)
        rows.append({"tool": tool, "config": config, "category": label, "passed": ok, "failed": failed,
                     "blank": blank, "total": total, "rate": round(ok / total, 4),
                     "ci_low": round(lo, 4), "ci_high": round(hi, 4)})
    return rows


# --- discipline for the Test split -------------------------------------------------------------

def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True)


def check_test_allowed(out_dir: Path, confirmed: bool, deviation: str | None) -> None:
    """Refuse a Test run before the freeze, without confirmation, or a second time without a deviation."""
    if not confirmed:
        raise SystemExit("the Test split needs --confirm-test-run (it is scored once, at the frozen commit)")
    if _git("rev-parse", "-q", "--verify", f"refs/tags/{FREEZE_TAG}").returncode != 0:
        raise SystemExit(f"the release tag {FREEZE_TAG} does not exist yet; the Test split waits until development is complete")
    if _git("merge-base", "--is-ancestor", FREEZE_TAG, "HEAD").returncode != 0:
        raise SystemExit(f"HEAD is not at or after {FREEZE_TAG}")
    if (Path(out_dir) / "run.json").exists() and not deviation:
        raise SystemExit("a Test run is already recorded; a repeat must name its deviation with --deviation")


# --- the run -----------------------------------------------------------------------------------

def run(split: str, src_dir: Path, answer_db: Path, scorer_dir: Path, out_dir: Path, work_dir: Path,
        scorer_python: str = sys.executable, cpus: int = 1, require_clean: bool = True,
        confirm_test: bool = False, deviation: str | None = None, scorer_runner=run_scorer) -> dict:
    if split not in SPLITS:
        raise ValueError(f"split must be one of {SPLITS}")
    out_dir, work_dir = Path(out_dir), Path(work_dir)
    if split == "test":
        check_test_allowed(out_dir, confirm_test, deviation)
    if not Path(answer_db).is_file():
        raise SystemExit(f"the answer key database is not there: extract it first ({Path(answer_db).name})")

    files = dicom_files(src_dir)
    fields = midi_b.scorer_run_fields()
    dataset = {"name": "MIDI-B Synthetic", "split": split, **fields["dataset_ref"], "files": len(files),
               "sha256": dataset_hash(files)}
    meta = Run(out_dir, experiment="E1", profile="basic", seed=None, dataset=dataset, require_clean=require_clean,
               scorer=fields["scorer"], deviations=[deviation] if deviation else [])

    scored_dir, scorer_out, logs = work_dir / "deidentified", work_dir / "scorer_output", work_dir / "logs"
    if scored_dir.exists():
        shutil.rmtree(scored_dir)
    counts = prepare(files, scored_dir, work_dir)
    run_name = f"e1_{split}"
    config_path = work_dir / "scorer_config.json"
    write_config(config_path, run_name=run_name, input_dir=scored_dir, output_root=scorer_out,
                 answer_db=answer_db, uid_mapping=work_dir / "uid_mapping.csv",
                 patid_mapping=work_dir / "patid_mapping.csv", log_dir=logs, cpus=cpus)
    scorer_runner(config_path, scorer_dir, scorer_python)

    scorer_result = scorer_out / run_name
    rows = score_rows(scorer_result / "validation_results.db")
    fields_out = ["tool", "config", "category", "passed", "failed", "blank", "total", "rate", "ci_low", "ci_high"]
    with open(out_dir / "scores.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields_out)
        writer.writeheader()
        writer.writerows(rows)
    if (out_dir / "scoring_output").exists():
        shutil.rmtree(out_dir / "scoring_output")
    shutil.copytree(scorer_result, out_dir / "scoring_output")
    meta.finish()
    return {"counts": counts, "scores": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--src", type=Path, default=None)
    parser.add_argument("--answer-db", type=Path, default=None)
    parser.add_argument("--scorer-dir", type=Path, default=Path("data/midi/MIDI_validation_script"))
    parser.add_argument("--scorer-python", default=sys.executable, help="a Python with the scorer's dependencies")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=None)
    parser.add_argument("--cpus", type=int, default=1)
    parser.add_argument("--confirm-test-run", action="store_true")
    parser.add_argument("--deviation", default=None)
    args = parser.parse_args(argv)
    name = args.split.capitalize()
    src = args.src or Path(f"data/tcia/MIDI-B-Synthetic-{name}")
    answer_db = args.answer_db or Path(f"data/midi/answer_keys/{args.split}/MIDI-B-Answer-Key-{name}.db")
    out = args.out or Path(f"results/E1/{args.split}")
    work = args.work or Path(f"data/experiments/e1/{args.split}")
    result = run(args.split, src, answer_db, args.scorer_dir, out, work, args.scorer_python, args.cpus,
                 confirm_test=args.confirm_test_run, deviation=args.deviation)
    overall = next(r for r in result["scores"] if r["category"] == "All")
    print(f"E1 {args.split}: {overall['passed']}/{overall['total']} checks passed -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
