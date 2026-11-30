"""
E3: longitudinal linkage and time intervals (docs/protocol.md, E3).

Runs the real `deidentify()` on the synthetic cohort under each profile and
checks, against the cohort's known patients and study dates:

* linkage: every patient keeps exactly one token;
* collisions: no token is shared by two patients;
* intervals: every gap between two studies of one patient (all pairs, not only
  neighbours) is unchanged to the day after date shifting.

Any non-zero interval error is reported with its size. Failures are defects,
not threshold misses; the protocol sets no threshold.

Writes results/E3/{run.json, linkage.json}. Aggregates only: no tokens, IDs,
dates or file names appear in the output.

Usage:
    python experiments/e3_linkage.py [--cohort data/experiments/cohort] [--out results/E3]
"""

import argparse
import json
import sys
from collections import defaultdict
from datetime import date, datetime
from itertools import combinations
from pathlib import Path

import pydicom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.cohort import DEFAULT_OUT as DEFAULT_COHORT, generate_cohort  # noqa: E402
from experiments.common import PROTOCOL_SEED, Run, dataset_hash, wilson  # noqa: E402
from dicom_deid.dicom_deid import PROFILES, deidentify  # noqa: E402

EXPERIMENT_SECRET = f"e3-linkage-{PROTOCOL_SEED}".encode("ascii")
DEFAULT_RESULTS = Path("results/E3")


def _day(yyyymmdd: str) -> date:
    return datetime.strptime(yyyymmdd, "%Y%m%d").date()


def linkage_stats(records: list[dict]) -> dict:
    """Linkage, collision and interval statistics from per-study records.

    Each record has `patient` (ground truth), `token` (what the pipeline wrote),
    `true_date` and `out_date` (dates before and after de-identification).
    """
    tokens_of: dict[int, set] = defaultdict(set)
    patients_of: dict[str, set] = defaultdict(set)
    studies_of: dict[int, list] = defaultdict(list)
    for r in records:
        tokens_of[r["patient"]].add(r["token"])
        patients_of[r["token"]].add(r["patient"])
        studies_of[r["patient"]].append(r)

    patients = len(tokens_of)
    one_token = sum(1 for t in tokens_of.values() if len(t) == 1)
    collisions = sum(1 for p in patients_of.values() if len(p) > 1)

    checked = changed = 0
    max_error = 0
    for studies in studies_of.values():
        for a, b in combinations(studies, 2):
            true_gap = (b["true_date"] - a["true_date"]).days
            out_gap = (b["out_date"] - a["out_date"]).days
            checked += 1
            if true_gap != out_gap:
                changed += 1
                max_error = max(max_error, abs(true_gap - out_gap))

    link_lo, link_hi = wilson(one_token, patients)
    unch_lo, unch_hi = wilson(checked - changed, checked)
    return {
        "patients": patients,
        "patients_with_one_token": one_token,
        "linkage_rate": round(one_token / patients, 4) if patients else None,
        "linkage_ci_low": round(link_lo, 4), "linkage_ci_high": round(link_hi, 4),
        "token_collisions": collisions,
        "intervals_checked": checked,
        "intervals_changed": changed,
        "intervals_unchanged_rate": round((checked - changed) / checked, 4) if checked else None,
        "intervals_unchanged_ci_low": round(unch_lo, 4), "intervals_unchanged_ci_high": round(unch_hi, 4),
        "max_interval_error_days": max_error,
    }


def evaluate(cohort_dir: Path, manifest: dict) -> dict[str, list[dict]]:
    """De-identify every cohort file under each profile; one record per study."""
    per_profile: dict[str, list[dict]] = {p: [] for p in PROFILES}
    for row in manifest["instances"]:
        true_date = date.fromisoformat(row["study_date"])
        for profile in PROFILES:
            ds = pydicom.dcmread(cohort_dir / row["file"])
            result = deidentify(ds, secret=EXPERIMENT_SECRET, profile=profile)
            per_profile[profile].append({
                "patient": row["patient"], "token": result.patient_token,
                "true_date": true_date, "out_date": _day(str(result.dataset.StudyDate)),
            })
    return per_profile


def run(cohort_dir: Path, out_dir: Path, seed: int = PROTOCOL_SEED, require_clean: bool = True,
        patients: int | None = None) -> dict:
    """Run E3 on the cohort in `cohort_dir` (built from the seed if absent)."""
    cohort_dir, out_dir = Path(cohort_dir), Path(out_dir)
    truth = cohort_dir / "ground_truth.json"
    if truth.exists():
        manifest = json.loads(truth.read_text(encoding="utf-8"))
    else:
        manifest = generate_cohort(cohort_dir, seed, **({} if patients is None else {"patients": patients}))
    files = [cohort_dir / r["file"] for r in manifest["instances"]]
    dataset = {"name": "synthetic cohort", "generator": manifest["generator"], "seed": manifest["seed"],
               "patients": manifest["patients"], "studies": len(files), "sha256": dataset_hash(files)}
    meta = Run(out_dir, experiment="E3", profile="basic+utility", seed=seed, dataset=dataset,
               require_clean=require_clean)
    result = {profile: linkage_stats(records) for profile, records in evaluate(cohort_dir, manifest).items()}
    (out_dir / "linkage.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    meta.finish()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cohort", type=Path, default=DEFAULT_COHORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run(args.cohort, args.out)
    for profile, s in result.items():
        print(f"{profile}: {s['patients_with_one_token']}/{s['patients']} patients linked, "
              f"{s['token_collisions']} collisions, {s['intervals_changed']}/{s['intervals_checked']} intervals changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
