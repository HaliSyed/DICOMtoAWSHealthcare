"""List the files whose pixels must be hidden, from a MIDI-B answer key (addendum 2.1).

A file is on the list if any entry of its `AnswerData` has the action `<pixels_hidden>`. Output: a CSV with the columns
SOPInstanceUID, Modality, PatientID, in the answer key's own row order. Only the count and the checksum of the output are printed.

Usage: python make_positives_list.py <answer key .db> <out.csv> [--final]
The Test answer key is refused by the guard unless --final is given at the v0.5.0 tag with a clean tree, so for Test this runs only
inside the single Test run, and its output is not opened by anyone before the results are fixed. The same definition made the
Validation list of 9 Dec 2026 (35 files), which this script reproduces byte for byte (see tests and the record of 12 Dec 2026).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from dicom_midi_ml.guard import check_source

ACTION = "<pixels_hidden>"
REPO = Path(__file__).resolve().parents[2]


def has_action(answer_data: str) -> bool:
    """True if any entry of the AnswerData JSON has the action. A text match alone is not enough."""
    try:
        entries = json.loads(answer_data)
    except (TypeError, ValueError):
        return False
    values = entries.values() if isinstance(entries, dict) else entries
    return any(isinstance(e, dict) and e.get("action") == ACTION for e in values)


def positives(db: Path) -> list[tuple[str, str, str]]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        cur = con.execute('select SOPInstanceUID, Modality, PatientID, AnswerData from answer_data where AnswerData like ? order by "index"', (f"%{ACTION}%",))
        return [(str(u), str(m), str(p)) for u, m, p, data in cur if has_action(data)]
    finally:
        con.close()


def write(rows: list[tuple[str, str, str]], out: Path) -> str:
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["SOPInstanceUID", "Modality", "PatientID"]); w.writerows(rows)
    return hashlib.sha256(out.read_bytes()).hexdigest()


def main(argv: list[str] | None = None):
    ap = argparse.ArgumentParser()
    ap.add_argument("db"); ap.add_argument("out"); ap.add_argument("--final", action="store_true")
    a = ap.parse_args(argv)
    check_source(a.db, final=a.final, repo=REPO)
    check_source(a.out, final=a.final, repo=REPO)
    rows = positives(Path(a.db))
    digest = write(rows, Path(a.out))
    print(json.dumps({"files": len(rows), "sha256": digest}))


if __name__ == "__main__":
    main(sys.argv[1:])
