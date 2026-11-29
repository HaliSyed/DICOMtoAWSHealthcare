"""
E4: quarantine volume and reasons (docs/protocol.md, E4).

Counts the files the pipeline would hold back for review, by modality and by
recorded reason. The decision is the pipeline's own (`pipeline._process_file`):
a file is quarantined if the burned-in-annotation risk is flagged, or if the
independent verifier finds a residual identifier. The two reasons are reported
separately; a file with both counts under each, and "any" counts it once.

Rows of quarantine.csv: modality x reason, with `quarantined`, `total` (all
files of that modality), `rate`, and a Wilson 95% interval. Extra rows: `ALL`
and `ALL_EXCEPT_US`, because ultrasound is reported separately (its role in
obstetrics). Studies and series from one patient are not independent, so the
intervals are optimistic and the paper says so.

On-site mode (`--site`, for the Al-Kareem files): any cell with fewer than 5
files is suppressed. A row is suppressed when its `total` or its `quarantined`
count is below 5; its counts show as "<5" and no rate or interval is written.
File names, UIDs, dates and values never appear in any output. The input
manifest of file hashes stays on site; only its own SHA-256 and the counts are
written, in `run.json`.

Usage:
    python experiments/e4_quarantine.py --source data/tcia/MIDI-B-Synthetic-Validation
    python experiments/e4_quarantine.py --source DIR --all-files --site --out DIR     # on site
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import pydicom
from pydicom.errors import InvalidDicomError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.common import PROTOCOL_SEED, Run, dataset_hash, wilson  # noqa: E402
from dicom_deid.dicom_deid import deidentify  # noqa: E402
from dicom_deid.verify import find_residual_phi  # noqa: E402

EXPERIMENT_SECRET = f"e4-quarantine-{PROTOCOL_SEED}".encode("ascii")
BURNED_IN = "burned_in_text_risk"
RESIDUAL = "residual_identifier_check_failed"
REASONS = (BURNED_IN, RESIDUAL)
SUPPRESS_BELOW = 5
DEFAULT_RESULTS = Path("results/E4")
FIELDS = ["modality", "reason", "quarantined", "total", "rate", "ci_low", "ci_high"]


def decide(ds, secret: bytes = EXPERIMENT_SECRET) -> tuple[str, set[str]]:
    """The pipeline's quarantine decision for one file: (modality, set of reasons)."""
    modality = str(ds.get("Modality", "") or "") or "unknown"
    result = deidentify(ds, secret)
    reasons = set()
    if result.burned_in_risk:
        reasons.add(BURNED_IN)
    if find_residual_phi(result.dataset, result.original_identifiers, result.patient_token):
        reasons.add(RESIDUAL)
    return modality, reasons


def collect(files: list[Path]) -> tuple[dict[str, Counter], int]:
    """Per modality: counter with `total`, each reason and `any`. Also the number of unreadable files."""
    counts: dict[str, Counter] = {}
    skipped = 0
    for path in files:
        try:
            ds = pydicom.dcmread(path)
        except (InvalidDicomError, OSError):
            skipped += 1
            continue
        modality, reasons = decide(ds)
        c = counts.setdefault(modality, Counter())
        c["total"] += 1
        for r in reasons:
            c[r] += 1
        if reasons:
            c["any"] += 1
    return counts, skipped


def rows_from(counts: dict[str, Counter], suppress: bool = False, k: int = SUPPRESS_BELOW) -> list[dict]:
    groups = {m: counts[m] for m in sorted(counts)}
    groups["ALL"] = sum(counts.values(), Counter())
    groups["ALL_EXCEPT_US"] = sum((c for m, c in counts.items() if m != "US"), Counter())
    rows = []
    for modality, c in groups.items():
        total = c["total"]
        for reason in ("any", *REASONS):
            q = c[reason]
            if suppress and (total < k or q < k):
                rows.append({"modality": modality, "reason": reason, "quarantined": "<5",
                             "total": "<5" if total < k else total, "rate": "", "ci_low": "", "ci_high": ""})
                continue
            lo, hi = wilson(q, total)
            rows.append({"modality": modality, "reason": reason, "quarantined": q, "total": total,
                         "rate": round(q / total, 4) if total else "", "ci_low": round(lo, 4) if total else "",
                         "ci_high": round(hi, 4) if total else ""})
    return rows


def source_files(src: Path, all_files: bool = False) -> list[Path]:
    paths = (p for p in Path(src).rglob("*") if p.is_file())
    return sorted(p for p in paths if all_files or p.suffix.lower() == ".dcm")


def run(files: list[Path], out_dir: Path, name: str = "source folder", suppress: bool = False,
        require_clean: bool = True) -> dict:
    out_dir = Path(out_dir)
    dataset = {"name": name, "files": len(files), "sha256": dataset_hash(files), "suppressed_below": SUPPRESS_BELOW if suppress else None}
    meta = Run(out_dir, experiment="E4", profile="basic", seed=PROTOCOL_SEED, dataset=dataset, require_clean=require_clean)
    counts, skipped = collect(files)
    rows = rows_from(counts, suppress)
    with open(out_dir / "quarantine.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    meta.record["dataset"]["files_read"] = len(files) - skipped
    meta.record["dataset"]["files_skipped"] = skipped
    meta.finish()
    return {"rows": rows, "files_skipped": skipped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--all-files", action="store_true", help="read every file, not only .dcm (on-site files)")
    parser.add_argument("--site", action="store_true", help="on-site mode: suppress cells under 5 files")
    args = parser.parse_args(argv)
    files = source_files(args.source, args.all_files)
    result = run(files, args.out, suppress=args.site)
    overall = next(r for r in result["rows"] if r["modality"] == "ALL" and r["reason"] == "any")
    print(f"E4 written to {args.out}: {overall['quarantined']}/{overall['total']} files quarantined")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
