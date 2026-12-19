"""Check that every number in a claims file matches the result file it comes from. Needs no server and no data.

Claims file (CSV): id,value,source,path,tolerance,scale
  source   path to a JSON result file, relative to the repo root
  path     dotted path into the JSON, e.g. summary.primary.diff_points  (list items by index, e.g. rows.0.n)
  tolerance absolute tolerance on the scaled value (default 0)
  scale     optional factor applied to the file value before comparing (for example 100 for a percentage; default 1)
Usage: python tools/check_numbers.py claims.csv      Exit code 1 if any claim fails or a source is missing; every failure is listed.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def lookup(obj, path: str):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def check(claims_file: Path, root: Path = ROOT) -> list[str]:
    problems = []
    for row in csv.DictReader(open(claims_file, encoding="utf-8")):
        src = root / row["source"]
        if not src.exists():
            problems.append(f"{row['id']}: source file missing ({row['source']})"); continue
        try:
            got = lookup(json.load(open(src, encoding="utf-8")), row["path"])
        except (KeyError, IndexError, ValueError, TypeError):
            problems.append(f"{row['id']}: path not found ({row['path']})"); continue
        tol = float(row.get("tolerance") or 0)
        scale = float(row.get("scale") or 1)
        try:
            ok = abs(float(got) * scale - float(row["value"])) <= tol + 1e-9
        except (TypeError, ValueError):
            ok = str(got) == row["value"]
        if not ok:
            problems.append(f"{row['id']}: paper says {row['value']}, result file has {got}")
    return problems


if __name__ == "__main__":
    probs = check(Path(sys.argv[1]))
    print("\n".join(probs) if probs else "all claims match")
    sys.exit(1 if probs else 0)
