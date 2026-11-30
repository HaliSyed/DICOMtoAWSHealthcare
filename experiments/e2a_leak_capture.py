"""
E2(a): of the files E1 scores as still leaking, how many did the pipeline quarantine? (docs/protocol.md, E2(a))

Inputs are the two outputs of an E1 run: the scorer's `validation_results.db` and the adapter's
`quarantine_status.csv` (which records, for each file, whether it was held back and why).

Definition of a *leaking file* (the protocol does not fix one, so it is fixed here and stated in the paper):
a file with at least one failed check in a HIPAA category whose action removes or alters something:
`text_removed`, `date_shifted`, `pixels_hidden` or `uid_changed`. Failed retention checks (the benchmark
rewarding information that was kept) are not leaks and are not counted.

Reported, so the number cannot be read on its own:
* capture: leaking files that were quarantined, overall and per HIPAA category (Wilson 95% interval);
* by reason: of the captured files, how many were held by the residual-identifier check (what the verifier is
  for) and how many only by the burned-in-text risk flag;
* cost: among files with no failed HIPAA check, the share that was quarantined anyway, and its complement
  (specificity). A pipeline that quarantined everything would capture every leak, so capture alone proves little.

Files in the scorer's table that have no quarantine decision (the pipeline did not produce them) are counted and
left out of every rate. Studies of one patient are not independent, so the intervals are optimistic; the paper says so.

Writes {run.json, leak_capture.csv, leak_capture_detail.json}. Aggregates only: no UIDs, file names or values.

Usage:
    python experiments/e2a_leak_capture.py --scorer-db .../validation_results.db --status .../quarantine_status.csv --out results/E2a/validation
"""

import argparse
import csv
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.common import PROTOCOL_SEED, Run, dataset_hash, wilson  # noqa: E402
from experiments.e1_midi_score import check_category  # noqa: E402

LEAK_ACTIONS = {"<text_removed>", "<date_shifted>", "<pixels_hidden>", "<uid_changed>"}
DEFINITION = ("A file is leaking if at least one HIPAA-category check with the action text_removed, date_shifted, "
              "pixels_hidden or uid_changed failed. Failed retention checks are not leaks.")
DEFAULT_RESULTS = Path("results/E2a/validation")


def read_status(path: Path) -> dict[str, dict]:
    """New SOP UID -> {quarantined, burned_in, residual}."""
    status = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            status[r["sop_instance_uid"]] = {
                "quarantined": r["quarantined"] == "True",
                "burned_in": r["burned_in_text_risk"] == "True",
                "residual": r["residual_identifier_check_failed"] == "True",
            }
    return status


def leaking_files(scorer_db: Path) -> tuple[dict[str, set[str]], set[str], int]:
    """(HIPAA subcategory -> files with a failed leak check, every file seen, rows with no file)."""
    con = sqlite3.connect(f"file:{Path(scorer_db).as_posix()}?mode=ro", uri=True)
    by_category: dict[str, set[str]] = defaultdict(set)
    seen: set[str] = set()
    no_file = 0
    try:
        cur = con.execute("select * from validation_results")
        names = [d[0] for d in cur.description]
        for values in cur:
            row = dict(zip(names, values))
            file_id = str(row.get("instance") or "").strip("<>")
            if not file_id:
                no_file += 1
                continue
            seen.add(file_id)
            if row.get("check_passed") == 0 and row.get("action") in LEAK_ACTIONS:
                category, sub = check_category(row)
                if category == "hipaa":
                    by_category[sub].add(file_id)
    finally:
        con.close()
    return by_category, seen, no_file


def _summarise(files: set[str], status: dict[str, dict]) -> dict:
    decided = [f for f in files if f in status]
    held = [f for f in decided if status[f]["quarantined"]]
    n, k = len(decided), len(held)
    lo, hi = wilson(k, n)
    return {"leaking_files": n, "quarantined": k, "rate": round(k / n, 4) if n else "",
            "ci_low": round(lo, 4) if n else "", "ci_high": round(hi, 4) if n else "",
            "quarantined_by_residual_check": sum(status[f]["residual"] for f in held),
            "quarantined_by_burned_in_only": sum(status[f]["burned_in"] and not status[f]["residual"] for f in held),
            "without_decision": len(files) - n}


def run(scorer_db: Path, status_csv: Path, out_dir: Path, require_clean: bool = True) -> dict:
    out_dir = Path(out_dir)
    dataset = {"name": "E1 outputs", "inputs": 2, "sha256": dataset_hash([Path(scorer_db), Path(status_csv)])}
    meta = Run(out_dir, experiment="E2a", profile="basic", seed=PROTOCOL_SEED, dataset=dataset, require_clean=require_clean)

    status = read_status(status_csv)
    by_category, seen, rows_without_file = leaking_files(scorer_db)
    any_leak = set().union(*by_category.values()) if by_category else set()

    rows = [{"category": "ALL", **_summarise(any_leak, status)}]
    for sub in sorted(by_category):
        rows.append({"category": "hipaa/" + sub, **_summarise(by_category[sub], status)})

    clean = {f for f in seen if f not in any_leak}
    clean_decided = [f for f in clean if f in status]
    clean_held = sum(status[f]["quarantined"] for f in clean_decided)
    lo, hi = wilson(clean_held, len(clean_decided))
    all_decided = [f for f in seen if f in status]
    detail = {
        "definition_of_a_leaking_file": DEFINITION,
        "files_in_scorer_table": len(seen),
        "files_without_quarantine_decision": len(seen) - len(all_decided),
        "scorer_rows_without_a_file": rows_without_file,
        "files_leaking": rows[0]["leaking_files"],
        "files_not_leaking": len(clean_decided),
        "overall_quarantine": {"quarantined": sum(status[f]["quarantined"] for f in all_decided), "files": len(all_decided)},
        "not_leaking_but_quarantined": {
            "quarantined": clean_held, "files": len(clean_decided),
            "rate": round(clean_held / len(clean_decided), 4) if clean_decided else None,
            "ci_low": round(lo, 4), "ci_high": round(hi, 4),
            "specificity": round(1 - clean_held / len(clean_decided), 4) if clean_decided else None},
    }
    fields = ["category", "leaking_files", "quarantined", "rate", "ci_low", "ci_high",
              "quarantined_by_residual_check", "quarantined_by_burned_in_only", "without_decision"]
    with open(out_dir / "leak_capture.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "leak_capture_detail.json").write_text(json.dumps(detail, indent=1), encoding="utf-8")
    meta.finish()
    return {"rows": rows, "detail": detail}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scorer-db", type=Path, required=True)
    parser.add_argument("--status", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run(args.scorer_db, args.status, args.out)
    r = result["rows"][0]
    print(f"E2(a): {r['quarantined']}/{r['leaking_files']} leaking files quarantined -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
