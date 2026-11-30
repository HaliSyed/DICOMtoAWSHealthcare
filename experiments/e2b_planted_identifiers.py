"""
E2(b): does the independent verifier catch identifiers the rules miss?
(docs/protocol.md, E2(b)).

Method. A seeded random sample of 25 input files is de-identified with the real
pipeline. For each file, 8 plants are made: 2 in each of 4 locations, so 200
plants in total, 50 per location, over 25 files (the protocol asks for at least
20). A plant is one of the file's own identifying values (its patient ID, a
name part, accession number, ...) written into a fresh copy of the
de-identified output:

* top_level:        a top-level attribute (DerivationDescription, InstitutionalDepartmentName,
                    DeviceSerialNumber, rotating);
* nested_sequence:  RequestedProcedureDescription inside a RequestAttributesSequence item;
* private_tag:      a private element in group 0029;
* free_text:        inside the sentence of ImageComments.

Each plant goes into its own in-memory copy, so a detection is attributable to
that plant, and a plant is "detected" when the verifier raises an issue that the
unplanted output did not. The plants are made from this specification,
independently of the de-identification and verifier rules. Nothing is written
to disk except the aggregate results, so there are no temporary copies to delete.

False positives: the verifier is also run on the unplanted output of every
other input file, to count files it flags with nothing planted.

Writes results/E2b/{run.json, plants.csv, sensitivity.csv}. The planted value is
never stored; files are referred to by position in a sorted list.

Usage:
    python experiments/e2b_planted_identifiers.py [--cohort data/experiments/cohort] [--out results/E2b]
    python experiments/e2b_planted_identifiers.py --source DIR [--out DIR]   # any folder of DICOM files, e.g. on site
"""

import argparse
import copy
import csv
import json
import random
import sys
import warnings
from pathlib import Path

import pydicom
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError
from pydicom.sequence import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.cohort import DEFAULT_OUT as DEFAULT_COHORT, generate_cohort  # noqa: E402
from experiments.common import PROTOCOL_SEED, Run, dataset_hash, wilson  # noqa: E402
from dicom_deid.dicom_deid import collect_identifiers, deidentify  # noqa: E402
from dicom_deid.verify import find_residual_phi  # noqa: E402

EXPERIMENT_SECRET = f"e2b-planted-{PROTOCOL_SEED}".encode("ascii")
LOCATIONS = ("top_level", "nested_sequence", "private_tag", "free_text")
N_FILES = 25
PLANTS_PER_LOCATION_PER_FILE = 2          # 25 files x 4 locations x 2 = 200 plants, 50 per location
TOP_LEVEL_ATTRIBUTES = ("DerivationDescription", "InstitutionalDepartmentName", "DeviceSerialNumber")
PRIVATE_GROUP, PRIVATE_CREATOR = 0x0029, "E2B-PLANT"
DEFAULT_RESULTS = Path("results/E2b")


def plant(ds: Dataset, location: str, value: str, variant: int = 0) -> str:
    """Write `value` into `ds` at `location` and return the attribute it went into.

    A plant may be longer than the attribute's VR allows (an address in a short
    field); pydicom's length warning is not relevant to the test, so it is muted.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return _plant(ds, location, value, variant)


def _plant(ds: Dataset, location: str, value: str, variant: int) -> str:
    if location == "top_level":
        keyword = TOP_LEVEL_ATTRIBUTES[variant % len(TOP_LEVEL_ATTRIBUTES)]
        setattr(ds, keyword, value)
        return keyword
    if location == "nested_sequence":
        item = Dataset()
        item.RequestedProcedureDescription = value
        ds.RequestAttributesSequence = Sequence([item])
        return "RequestAttributesSequence.RequestedProcedureDescription"
    if location == "private_tag":
        block = ds.private_block(PRIVATE_GROUP, PRIVATE_CREATOR, create=True)
        block.add_new(0x01, "LO", value)
        return f"private ({PRIVATE_GROUP:04X},xx01)"
    if location == "free_text":
        ds.ImageComments = f"Reviewed {value} with the referring team."
        return "ImageComments"
    raise ValueError(f"unknown location {location!r}")


def _issues(verifier, ds: Dataset, identifiers: list[str], token: str) -> set[str]:
    return set(verifier(ds, identifiers, token))


def make_plants(files: list[Path], seed: int, verifier=find_residual_phi) -> tuple[list[dict], list[Path]]:
    """Choose the sample, make every plant, and test it. Returns (plant rows, files not sampled)."""
    rng = random.Random(seed)
    ordered = sorted(files)
    sample = sorted(rng.sample(ordered, min(N_FILES, len(ordered))))
    rows = []
    for file_index, path in enumerate(sample):
        source = pydicom.dcmread(path)
        identifiers = collect_identifiers(source)
        result = deidentify(pydicom.dcmread(path), secret=EXPERIMENT_SECRET)
        clean, token = result.dataset, result.patient_token
        baseline = _issues(verifier, clean, identifiers, token)
        if not identifiers:
            continue
        for location in LOCATIONS:
            for variant in range(PLANTS_PER_LOCATION_PER_FILE):
                copy_ds = copy.deepcopy(clean)
                value = rng.choice(identifiers)
                attribute = plant(copy_ds, location, value, variant)
                new = _issues(verifier, copy_ds, identifiers, token) - baseline
                rows.append({"location": location, "attribute": attribute, "file_index": file_index,
                             "detected": bool(new)})
    return rows, [p for p in ordered if p not in sample]


def false_positives(unplanted: list[Path], verifier=find_residual_phi) -> tuple[int, int]:
    """(files flagged, files tested) on unplanted output."""
    flagged = 0
    for path in unplanted:
        identifiers = collect_identifiers(pydicom.dcmread(path))
        result = deidentify(pydicom.dcmread(path), secret=EXPERIMENT_SECRET)
        if verifier(result.dataset, identifiers, result.patient_token):
            flagged += 1
    return flagged, len(unplanted)


def sensitivity_rows(plants: list[dict], flagged: int, tested: int) -> list[dict]:
    rows = []
    for location in (*LOCATIONS, "overall"):
        sel = [p for p in plants if location == "overall" or p["location"] == location]
        k, n = sum(p["detected"] for p in sel), len(sel)
        lo, hi = wilson(k, n)
        rows.append({"location": location, "detected": k, "planted": n,
                     "sensitivity": round(k / n, 4) if n else None, "ci_low": round(lo, 4), "ci_high": round(hi, 4)})
    lo, hi = wilson(flagged, tested)
    # For this row `detected` is files flagged and `planted` is files tested (nothing was planted).
    rows.append({"location": "false_positive_files_with_no_plant", "detected": flagged, "planted": tested,
                 "sensitivity": round(flagged / tested, 4) if tested else None,
                 "ci_low": round(lo, 4), "ci_high": round(hi, 4)})
    return rows


def _write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_on_files(files: list[Path], out_dir: Path, dataset: dict, seed: int = PROTOCOL_SEED,
                 require_clean: bool = True, verifier=find_residual_phi) -> dict:
    out_dir = Path(out_dir)
    meta = Run(out_dir, experiment="E2b", profile="basic", seed=seed, dataset=dataset, require_clean=require_clean)
    plants, unplanted = make_plants(files, seed, verifier)
    flagged, tested = false_positives(unplanted, verifier)
    sens = sensitivity_rows(plants, flagged, tested)
    _write_csv(out_dir / "plants.csv", plants, ["location", "attribute", "file_index", "detected"])
    _write_csv(out_dir / "sensitivity.csv", sens, ["location", "detected", "planted", "sensitivity", "ci_low", "ci_high"])
    meta.finish()
    return {"plants": plants, "sensitivity": sens}


def run(cohort_dir: Path, out_dir: Path, seed: int = PROTOCOL_SEED, require_clean: bool = True,
        patients: int | None = None, verifier=find_residual_phi) -> dict:
    """Run E2(b) on the synthetic cohort in `cohort_dir` (built from the seed if absent)."""
    cohort_dir = Path(cohort_dir)
    truth = cohort_dir / "ground_truth.json"
    if truth.exists():
        manifest = json.loads(truth.read_text(encoding="utf-8"))
    else:
        manifest = generate_cohort(cohort_dir, seed, **({} if patients is None else {"patients": patients}))
    files = [cohort_dir / r["file"] for r in manifest["instances"]]
    dataset = {"name": "synthetic cohort", "generator": manifest["generator"], "seed": manifest["seed"],
               "patients": manifest["patients"], "studies": len(files), "sha256": dataset_hash(files)}
    return run_on_files(files, out_dir, dataset, seed, require_clean, verifier)


def run_source(source: Path, out_dir: Path, seed: int = PROTOCOL_SEED, require_clean: bool = True) -> dict:
    """Run E2(b) on every DICOM file under `source` (for example the on-site files).

    Files that are not DICOM (a log, a thumbnail) are left out and counted in `files_not_dicom`
    in run.json, so one stray file does not stop an on-site run."""
    everything = sorted(p for p in Path(source).rglob("*") if p.is_file())
    files = [p for p in everything if _is_dicom(p)]
    dataset = {"name": "source folder", "files": len(files), "files_not_dicom": len(everything) - len(files),
               "sha256": dataset_hash(files)}
    return run_on_files(files, out_dir, dataset, seed, require_clean)


def _is_dicom(path: Path) -> bool:
    try:
        pydicom.dcmread(path, stop_before_pixels=True)
        return True
    except (InvalidDicomError, OSError):
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cohort", type=Path, default=DEFAULT_COHORT)
    parser.add_argument("--source", type=Path, default=None, help="a folder of DICOM files instead of the cohort")
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    args = parser.parse_args(argv)
    result = run_source(args.source, args.out) if args.source else run(args.cohort, args.out)
    overall = next(r for r in result["sensitivity"] if r["location"] == "overall")
    print(f"E2(b) written to {args.out}: {overall['detected']}/{overall['planted']} plants detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
