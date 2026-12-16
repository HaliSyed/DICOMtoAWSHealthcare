"""Development only: how the v0.3.0 burned-in rule behaves on MIDI-B Synthetic Validation (headers only; pixels are not read).

Reads every .dcm under --source, applies dicom_deid.burned_in_risk, and joins the answer-key list of files whose pixels must be hidden.
Writes counts only. Refuses Test paths (see guard).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
from pathlib import Path

import pydicom
from dicom_deid.dicom_deid import burned_in_risk

from dicom_midi_ml.guard import check_source


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--positives", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    check_source(a.source, final=False)
    pos = {r["SOPInstanceUID"] for r in csv.DictReader(open(a.positives))}
    total = collections.Counter(); flagged = collections.Counter(); pos_seen = 0; pos_flagged = 0; errors = 0
    pos_detail = []
    for p in Path(a.source).rglob("*.dcm"):
        try:
            ds = pydicom.dcmread(p, stop_before_pixels=True)
        except Exception as e:  # type only, never the value
            errors += 1
            continue
        mod = str(ds.get("Modality", "?"))
        risk = burned_in_risk(ds)
        total[mod] += 1
        flagged[mod] += bool(risk)
        if str(ds.get("SOPInstanceUID", "")) in pos:
            pos_seen += 1; pos_flagged += bool(risk)
            pos_detail.append({"modality": mod, "flagged": bool(risk), "BurnedInAnnotation": str(ds.get("BurnedInAnnotation", "unset"))})
    out = {"files": sum(total.values()), "unreadable": errors, "positives_in_answer_key": len(pos), "positives_found_in_files": pos_seen,
           "positives_flagged_by_rule": pos_flagged, "flagged_by_modality": {m: [flagged[m], total[m]] for m in sorted(total)},
           "files_flagged": sum(flagged.values()), "positives_detail": pos_detail}
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "positives_detail"}))


if __name__ == "__main__":
    main()
