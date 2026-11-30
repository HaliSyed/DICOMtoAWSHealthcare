"""
E7: age accuracy versus re-identification risk (docs/protocol.md, E7).

Runs the real `deidentify()` on the synthetic cohort under each profile and
measures, against the cohort's known true ages:

* age error: absolute difference in years between the true age at the study
  and the age the output allows, by age group (child under 2, 2 to 89, 90 and
  over). *basic* allows the midpoint of its 10-year band (`0-9` is 4.5, `10-19`
  is 14.5, ...; `90+` is 90). *utility* allows the `PatientAge` it keeps
  (capped at `090Y`, so 90 for ages of 90 and over). Error is always measured
  against the true age, never against a capped or banded value.
* uniqueness: share of studies that are unique (k = 1) and share with k < 5
  over four quasi-identifiers (age as kept by the profile, PatientSex,
  Modality, study year-month after date shifting); and the share of patients
  with at least one unique study. The unit of a record is one study.

Intervals: age-error medians and 95th percentiles use a seeded bootstrap that
resamples whole patients; shares use Wilson intervals (studies of one patient
are not independent, so these are optimistic and the paper says so).

The "true age" is continuous: days between birth and the study date, divided
by 365.25. A DICOM age is whole units, so *utility* below 90 differs from it
by up to one unit (under a month for infants, under a year for adults).

Writes results/E7/{run.json, age_error.csv, uniqueness.csv}. Aggregates only.

Usage:
    python experiments/e7_age_fidelity.py [--cohort data/experiments/cohort] [--out results/E7]
"""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pydicom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.cohort import DEFAULT_OUT as DEFAULT_COHORT, generate_cohort  # noqa: E402
from experiments.common import (  # noqa: E402
    PROTOCOL_SEED, Run, cluster_bootstrap, dataset_hash, wilson,
)
from dicom_deid.dicom_deid import PROFILES, deidentify  # noqa: E402

EXPERIMENT_SECRET = f"e7-age-fidelity-{PROTOCOL_SEED}".encode("ascii")
GROUPS = ("child_under_2", "adult_under_90", "age_90_and_over")
DEFAULT_RESULTS = Path("results/E7")


def true_age_years(birth: date, on: date) -> float:
    return (on - birth).days / 365.25


def age_group(age_years: float) -> str:
    if age_years < 2:
        return GROUPS[0]
    if age_years < 90:
        return GROUPS[1]
    return GROUPS[2]


def band_midpoint(band: str) -> float | None:
    """Age allowed by a 10-year band: its midpoint; `90+` is 90."""
    if band == "90+":
        return 90.0
    try:
        low, high = (int(x) for x in band.split("-"))
    except ValueError:
        return None
    return (low + high) / 2


def age_string_years(value: str) -> float | None:
    """A DICOM Age String (nnnD/W/M/Y) in years."""
    if len(value) != 4 or not value[:3].isdigit():
        return None
    n, unit = int(value[:3]), value[3]
    return {"D": n / 365.25, "W": n * 7 / 365.25, "M": n / 12, "Y": float(n)}.get(unit)


def evaluate(cohort_dir: Path, manifest: dict) -> list[dict]:
    """De-identify every cohort file under each profile; one record per study and profile."""
    records = []
    for row in manifest["instances"]:
        birth = date.fromisoformat(row["birth_date"])
        study = date.fromisoformat(row["study_date"])
        true = true_age_years(birth, study)
        for profile in PROFILES:
            ds = pydicom.dcmread(cohort_dir / row["file"])
            result = deidentify(ds, secret=EXPERIMENT_SECRET, profile=profile)
            out = result.dataset
            if profile == "basic":
                kept_age = result.age_band
                allowed = band_midpoint(kept_age)
            else:
                kept_age = str(out.get("PatientAge", "") or "")
                allowed = age_string_years(kept_age)
            records.append({
                "patient": row["patient"], "profile": profile, "group": age_group(true),
                "true_age": true, "allowed_age": allowed,
                "abs_error": None if allowed is None else abs(true - allowed),
                "quasi": (kept_age, str(out.get("PatientSex", "") or ""), str(out.get("Modality", "") or ""),
                          str(out.get("StudyDate", "") or "")[:6]),
            })
    return records


def age_error_rows(records: list[dict], seed: int) -> list[dict]:
    rows = []
    for profile in PROFILES:
        for group in GROUPS:
            sel = [r for r in records if r["profile"] == profile and r["group"] == group]
            have = [r for r in sel if r["abs_error"] is not None]
            row = {"profile": profile, "age_group": group, "n": len(have), "n_missing_age": len(sel) - len(have)}
            if have:
                errs = np.asarray([r["abs_error"] for r in have])
                by_patient: dict[int, list[float]] = {}
                for r in have:
                    by_patient.setdefault(r["patient"], []).append(r["abs_error"])
                med_ci = cluster_bootstrap(by_patient, np.median, seed)
                p95_ci = cluster_bootstrap(by_patient, lambda v: np.percentile(v, 95), seed + 1)
                row.update({
                    "median_abs_error_years": round(float(np.median(errs)), 4),
                    "p95_abs_error_years": round(float(np.percentile(errs, 95)), 4),
                    "median_ci_low": round(med_ci[0], 4), "median_ci_high": round(med_ci[1], 4),
                    "p95_ci_low": round(p95_ci[0], 4), "p95_ci_high": round(p95_ci[1], 4),
                })
            rows.append(row)
    return rows


def uniqueness_rows(records: list[dict]) -> list[dict]:
    rows = []
    for profile in PROFILES:
        sel = [r for r in records if r["profile"] == profile]
        counts = Counter(r["quasi"] for r in sel)
        n = len(sel)
        unique = sum(1 for r in sel if counts[r["quasi"]] == 1)
        lt5 = sum(1 for r in sel if counts[r["quasi"]] < 5)
        patients = {r["patient"] for r in sel}
        with_unique = {r["patient"] for r in sel if counts[r["quasi"]] == 1}
        row = {"profile": profile, "records": n, "unique_k1": unique, "k_lt_5": lt5,
               "patients": len(patients), "patients_with_unique_study": len(with_unique)}
        for name, k, total in (("unique_k1", unique, n), ("k_lt_5", lt5, n),
                               ("patients_with_unique_study", len(with_unique), len(patients))):
            lo, hi = wilson(k, total)
            row[f"{name}_rate"] = round(k / total, 4) if total else None
            row[f"{name}_ci_low"], row[f"{name}_ci_high"] = round(lo, 4), round(hi, 4)
        rows.append(row)
    return rows


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run(cohort_dir: Path, out_dir: Path, seed: int = PROTOCOL_SEED, require_clean: bool = True,
        patients: int | None = None) -> dict:
    """Run E7 on the cohort in `cohort_dir` (built from the seed if absent)."""
    cohort_dir, out_dir = Path(cohort_dir), Path(out_dir)
    truth = cohort_dir / "ground_truth.json"
    if truth.exists():
        manifest = json.loads(truth.read_text(encoding="utf-8"))
    else:
        manifest = generate_cohort(cohort_dir, seed, **({} if patients is None else {"patients": patients}))
    files = [cohort_dir / r["file"] for r in manifest["instances"]]
    dataset = {"name": "synthetic cohort", "generator": manifest["generator"], "seed": manifest["seed"],
               "patients": manifest["patients"], "studies": len(files), "sha256": dataset_hash(files)}
    meta = Run(out_dir, experiment="E7", profile="basic+utility", seed=seed, dataset=dataset,
               require_clean=require_clean)
    records = evaluate(cohort_dir, manifest)
    age = age_error_rows(records, seed)
    uniq = uniqueness_rows(records)
    _write_csv(out_dir / "age_error.csv", age)
    _write_csv(out_dir / "uniqueness.csv", uniq)
    meta.finish()
    return {"age_error": age, "uniqueness": uniq}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cohort", type=Path, default=DEFAULT_COHORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run(args.cohort, args.out)
    print(f"E7 written to {args.out}: {sum(r['n'] for r in result['age_error'])} age records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
