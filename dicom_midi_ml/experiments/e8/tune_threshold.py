"""Tune the one E8 setting: the docTR confidence threshold (addendum 2.5). Development only; Test is refused.

collect: run docTR once with no confidence cut and store every word with its confidence, for the files of a directory
         (synthetic set: leaking, harmless, clean by file name; header identifiers are read from each file).
tune:    for thresholds 0.1 to 0.9 in steps of 0.1 compute, on the collected synthetic set, the share of leaking files held back by method 3
         (text matches a header identifier) and the number of harmless and clean files held back. Rule: the LARGEST threshold at which at
         least 99% of leaking files are held back; ties go to fewer clean files held back. Writes the table and the chosen value.
Usage: python tune_threshold.py collect <dir> <out.json> [cpu|cuda]   |   python tune_threshold.py tune <collected.json> <out.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pydicom

sys.path.insert(0, str(Path(__file__).parent))
from dev_detect_validation2 import identifiers, to_uint8_rgb  # noqa: E402
from dicom_midi_ml.guard import check_source  # noqa: E402
from dicom_midi_ml.matching import matches  # noqa: E402
from reading import read_text  # noqa: E402
import time  # noqa: E402

GRID = [round(0.1 * i, 1) for i in range(1, 10)]
TARGET = 0.99
C_MAX = 0.02  # clean files held back by method 3 may not exceed 2% of the clean files


def collect(src: str, out: str, device: str) -> None:
    check_source(src, final=False)
    from doctr.models import ocr_predictor
    m = ocr_predictor(pretrained=True)
    if device == "cuda":
        m = m.cuda()
    rows = []
    for p in sorted(Path(src).rglob("*.dcm")):
        ds = pydicom.dcmread(p)
        img = to_uint8_rgb(ds)
        if img is None:
            continue
        t0 = time.perf_counter()
        words = read_text(m, img)
        rows.append({"group": p.name.split("_")[0], "file": p.name, "ids": identifiers(ds), "words": words, "seconds": time.perf_counter() - t0})
        if len(rows) % 100 == 0:
            json.dump(rows, open(out, "w"))  # checkpoint, so a stopped server still leaves partial results
    json.dump(rows, open(out, "w"))
    print(len(rows), "files collected")


def tune(coll: str, out: str) -> None:
    rows = json.load(open(coll))
    table = []
    for t in GRID:
        held = {"leaking": 0, "harmless": 0, "clean": 0}; n = {"leaking": 0, "harmless": 0, "clean": 0}
        anyt = {"leaking": 0, "harmless": 0, "clean": 0}
        for r in rows:
            g = r["group"]
            if g not in n:
                continue
            n[g] += 1
            anyt[g] += bool([w for w, c in r["words"] if c >= t])
            held[g] += matches([w for w, c in r["words"] if c >= t], r["ids"])
        table.append({"threshold": t, "leaking_share": held["leaking"] / max(n["leaking"], 1), "harmless_held": held["harmless"], "clean_held": held["clean"], "method2_any_text_held": anyt, "method3_held": held, "n": n})
    ok = [r for r in table if r["leaking_share"] >= TARGET and r["clean_held"] <= C_MAX * r["n"]["clean"]]
    best = None
    if ok:
        top = max(r["threshold"] for r in ok)
        best = min((r for r in ok if r["threshold"] == top), key=lambda r: r["harmless_held"] + r["clean_held"])["threshold"]
    within_c = [r for r in table if r["clean_held"] <= C_MAX * r["n"]["clean"]]
    best_rate = max((r["leaking_share"] for r in within_c), default=None)
    json.dump({"best_leaking_share_within_C": best_rate, "rule": "largest threshold with leaking share >= 0.99 and clean files held back <= 2%; ties: fewer clean and harmless held back", "table": table, "chosen": best}, open(out, "w"), indent=1)
    print("chosen threshold:", best)


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "cpu")
    else:
        tune(sys.argv[2], sys.argv[3])
