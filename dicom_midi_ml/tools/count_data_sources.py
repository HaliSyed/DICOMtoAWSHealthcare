"""Counts of the MIDI-B sets and of the synthetic E8 sets, each taken from a manifest or list already held, with its source.

Usage: python tools/count_data_sources.py <study repo data folder> <data-package folder>
  e.g. python tools/count_data_sources.py D:/users/smrc/downloads/aicenna/DICOMAWS/data D:/midi_upload/zenodo_upload_flat

Reads no image. Sources, for each set:
  patients  rows of the challenge's patient-ID mapping file (MIDI-B-Patient-Mapping-<set>.csv)
  series    series listed in the TCIA download manifest (TCIA-MIDI-B-Synthetic-<set>_20250502.tcia)
  studies, images   the TCIA collection counts copied into the study's provenance note (data/midi/PROVENANCE.md),
            and for Test also recounted from the paths in our Test manifest (patient/study/series/file)
  synthetic files   rows of the two synthetic manifests of the data package
Writes results/data_counts.json and stops if two sources of the same count disagree.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, PKG = Path(sys.argv[1]), Path(sys.argv[2])
prov = (DATA / "midi" / "PROVENANCE.md").read_text(encoding="utf-8")
out = {"note": "Counts with their sources; written by tools/count_data_sources.py. No image was read.", "sets": {}, "sources": {}}
for s in ("Validation", "Test"):
    m = re.search(rf"\| Synthetic {s} \| [\d,]+ \| [\d,]+ \| .*? \| (\d+) subjects, (\d+) studies, (\d+) series, ([\d,]+) images", prov)
    tp, ts, tr, ti = (int(x.replace(",", "")) for x in m.groups())
    with open(DATA / "MIDI-B-Test-MIDI-B-Validation" / f"MIDI-B-Patient-Mapping-{s}.csv", encoding="utf-8", newline="") as f:
        patients = sum(1 for _ in csv.DictReader(f))
    lines = (DATA / f"TCIA-MIDI-B-Synthetic-{s}_20250502.tcia").read_text(encoding="utf-8").splitlines()
    series = sum(1 for l in lines[lines.index("ListOfSeriesToDownload=") + 1:] if l.strip())
    assert patients == tp and series == tr, f"{s}: mapping or manifest differs from the TCIA counts in the provenance note"
    out["sets"][s] = {"patients": patients, "studies": ts, "series": series, "images": ti}
    if s == "Test":
        with open(PKG / "MIDI-B-Synthetic-Test_manifest.csv", encoding="utf-8", newline="") as f:
            paths = [r["path_in_MIDI-B-Synthetic-Test"].split("/") for r in csv.DictReader(f)]
        rc = {"patients": len({p[0] for p in paths}), "studies": len({tuple(p[:2]) for p in paths}), "series": len({tuple(p[:3]) for p in paths}), "images": len(paths)}
        assert rc == out["sets"]["Test"], f"Test manifest recount {rc} differs"
        out["sets"]["Test"]["recounted_from_our_test_manifest"] = True
out["sets"]["both"] = {k: out["sets"]["Validation"][k] + out["sets"]["Test"][k] for k in ("patients", "studies", "series", "images")}
syn = {}
for name in ("synthetic_set_1_manifest.csv", "synthetic_set_rev1_manifest.csv"):
    with open(PKG / name, encoding="utf-8", newline="") as f:
        syn[name.replace("synthetic_", "").replace("_manifest.csv", "")] = sum(1 for _ in csv.DictReader(f))  # keys set_1, set_rev1
out["synthetic_e8"] = {"files_per_manifest": syn, "files_total": sum(syn.values())}
out["sources"] = {
    "patients": "rows of MIDI-B-Patient-Mapping-Validation.csv and MIDI-B-Patient-Mapping-Test.csv (challenge files, downloaded with the collection)",
    "series": "series listed in TCIA-MIDI-B-Synthetic-Validation_20250502.tcia and TCIA-MIDI-B-Synthetic-Test_20250502.tcia (TCIA download manifests)",
    "studies_and_images": "TCIA collection counts recorded in the study repository's data/midi/PROVENANCE.md (commit b892da2), checked there against the files on disk; Test also recounted from the paths of MIDI-B-Synthetic-Test_manifest.csv",
    "synthetic_e8": "rows of synthetic_set_1_manifest.csv and synthetic_set_rev1_manifest.csv (data package)",
}
(ROOT / "results" / "data_counts.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("sets", "synthetic_e8")}))
