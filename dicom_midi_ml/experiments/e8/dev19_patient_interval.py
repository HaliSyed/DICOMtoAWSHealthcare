"""Deviation 19: the part (a) interval of the primary E8 comparison, recomputed by resampling patients.

Why: addendum section 1 fixes "bootstrap resampling patients (E8)". The synthetic primary run (12 Dec 2026) resampled the
56 source images, which come from 43 MIDI-B Validation patients. The run saved only its summary, so the per-file
decisions are taken from the saved output of the revision 1 tuning run on the same 1,800 files and the same detector
(docTR 1.2.0, threshold 0.3). Before any new figure is reported, this script checks that those decisions reproduce the
primary run's saved counts and its image-level interval exactly. Only synthetic files are used; no Test file is read.

Usage: python experiments/e8/dev19_patient_interval.py <collected.json> <synthetic_set_rev1_manifest.csv>
       <source_images_midi_b_validation.csv> <out.json>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from dicom_midi_ml.e8_methods import summarise  # noqa: E402

THRESHOLD = 0.3  # frozen (addendum 2.5.2)
SAVED = Path(__file__).resolve().parents[2] / "results" / "e8_synthetic_primary" / "e8_summary.json"


def main(collected: str, manifest: str, sources: str, out: str) -> int:
    rows_c = json.load(open(collected, encoding="utf-8"))
    if len(rows_c) != 1800:
        raise SystemExit("refused: expected 1,800 files in the tuning output")
    man = {r["path_in_archive"]: r for r in csv.DictReader(open(manifest, encoding="utf-8"))}
    patient_of = {r["sha256"]: r["path_in_MIDI-B-Synthetic-Validation"].split("/")[0]
                  for r in csv.DictReader(open(sources, encoding="utf-8"))}
    rows_img, rows_pat, mismatch = [], [], 0
    for i, r in enumerate(rows_c):
        if r["group"] != "leaking":
            continue
        m = man[f"set_rev1/p{i // 300}/{r['file']}"]  # the tuning output lists the six shards in order, 300 files each
        mismatch += m["text_drawn"] not in r["ids"]   # the drawn text must be among the file's own identifiers
        any_text = any(c >= THRESHOLD for _, c in r["words"])
        dec = {1: False, 2: any_text, 3: None, 4: None, 5: None, 6: any_text}  # method 1 sees no pixels; all files CR, DX or MG
        rows_img.append({"leaking": True, "patient": m["source_sha256"], "decisions": dec})
        rows_pat.append({"leaking": True, "patient": patient_of[m["source_sha256"]], "decisions": dec})
    if mismatch:
        raise SystemExit(f"refused: {mismatch} files do not match the manifest")
    img, pat = summarise(rows_img), summarise(rows_pat)
    saved = json.load(open(SAVED, encoding="utf-8"))
    same = (img["primary"]["diff_points"] == saved["primary"]["diff_points"] and img["primary"]["ci95"] == saved["primary"]["ci95"]
            and img["methods"][6]["leaking_held_back"][:2] == saved["methods"]["6"]["leaking_held_back"][:2])
    if not same:
        raise SystemExit("refused: the tuning output does not reproduce the saved primary result; nothing reported")
    res = {
        "source": "per-file decisions from the revision 1 tuning output (same 1,800 files, docTR 1.2.0, threshold 0.3); "
                  "they reproduce the saved primary run exactly (counts, point estimate and image-level interval)",
        "leaking_files": len(rows_pat), "source_images": img["intervals"]["patients"], "patients": pat["intervals"]["patients"],
        "method1_held_back": img["methods"][1]["leaking_held_back"][:2], "method6_held_back": img["methods"][6]["leaking_held_back"][:2],
        "diff_points": pat["primary"]["diff_points"],
        "ci95_patients": pat["primary"]["ci95"], "ci95_source_images_saved": saved["primary"]["ci95"],
        "lower_bound_above_0": pat["primary"]["ci95"][0] > 0, "meets_X_at_patient_level": pat["primary"]["meets_X"],
        "resamples": pat["intervals"]["resamples"], "seed": pat["intervals"]["seed"],
        "test_files_read": 0,
    }
    Path(out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
