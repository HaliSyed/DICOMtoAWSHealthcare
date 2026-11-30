"""
E5: clinical relevance of removed attributes: agreement between the raters (docs/protocol.md, E5).

Reads the three filled rating forms (`.xlsx`, sheet "Ratings") and writes:

* ratings.csv: one row per attribute with both raters' independent ratings and
  one-line reasons, plus Dr. Itrat Fatima's second form for the sensitivity
  analysis. `resolved` is left empty: the consensus round happens after kappa is
  computed and is added afterwards (the protocol publishes both).
* agreement.json: Cohen's kappa and linearly weighted kappa, each with a 95%
  bootstrap interval, the confusion matrix and the agreement rate.

Pairing, fixed in the protocol before this script ran:
  primary      Dr. Sana Ali  vs  Dr. Itrat Fatima, Paediatrics form
  sensitivity  Dr. Sana Ali  vs  Dr. Itrat Fatima, Paediatrics and Oncology form
Dr. Itrat Fatima's agreement with herself across her two forms is reported
separately and is not counted as inter-rater agreement.

The scale is ordered: not needed < useful < essential. The bootstrap resamples
the attributes with replacement (seeded). A resample in which kappa is undefined
(both raters use one category only) is skipped and counted.

Reads the form files with the standard library; no spreadsheet package is needed.

Usage:
    python experiments/e5_agreement.py [--out results/E5]
"""

import argparse
import csv
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.common import BOOTSTRAP_RESAMPLES, PROTOCOL_SEED, Run, dataset_hash  # noqa: E402

LABELS = ("Not needed", "Useful", "Essential")  # ordered, low to high
DOCS = Path("docs")
FORM_FILES = {
    "sana": DOCS / "E5_Clinical_Utility_Rating_Form_Dr_Syeda_Sana_Ali_Gyne.xlsx",
    "itrat_paeds": DOCS / "E5_Clinical_Utility_Rating_Form_Dr_Syeda_Itrat_Fatima_Paeds.xlsx",
    "itrat_onc": DOCS / "E5_Clinical_Utility_Rating_Form_Dr_Syeda_Itrat_Fatima_Paeds_Oncology.xlsx",
}
RATER_NAMES = {
    "sana": "Dr. Syeda Sana Ali (Obstetrics and Gynaecology)",
    "itrat_paeds": "Dr. Syeda Itrat Fatima (Paediatrics)",
    "itrat_onc": "Dr. Syeda Itrat Fatima (Paediatrics and Oncology)",
}
DEFAULT_RESULTS = Path("results/E5")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


# --- reading a form ----------------------------------------------------------------------------

def _sheet_rows(path: Path, sheet: str = "Ratings") -> list[dict]:
    z = zipfile.ZipFile(path)
    shared: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    book = ET.fromstring(z.read("xl/workbook.xml"))
    targets = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    target = next((targets[s.get(R_ID)] for s in book.find("m:sheets", NS) if s.get("name") == sheet), None)
    if target is None:
        raise ValueError(f"no sheet named {sheet!r}")
    target = target.lstrip("/")
    root = ET.fromstring(z.read(target if target.startswith("xl/") else "xl/" + target))
    rows = []
    for row in root.iter("{%s}row" % NS["m"]):
        cells = {}
        for c in row.findall("m:c", NS):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            v = c.find("m:v", NS)
            if c.get("t") == "s" and v is not None:
                cells[col] = shared[int(v.text)]
            elif c.get("t") == "inlineStr":
                cells[col] = "".join(t.text or "" for t in c.iter("{%s}t" % NS["m"]))
            else:
                cells[col] = v.text if v is not None else None
        rows.append(cells)
    return rows


def read_form(path: Path) -> list[dict]:
    """One dict per attribute: number, attribute, rating, reason. Fails on a blank or unknown rating."""
    rows = _sheet_rows(Path(path))
    header_at = next((i for i, r in enumerate(rows) if r.get("A") == "#"), None)
    if header_at is None:
        raise ValueError("no header row (a cell with '#') in the Ratings sheet")
    header = rows[header_at]
    col = {name: letter for letter, name in header.items() if name}
    for needed in ("Item (DICOM attribute)", "Your rating", "Your reason (one line)"):
        if needed not in col:
            raise ValueError(f"the Ratings sheet has no column {needed!r}")
    items = []
    for r in rows[header_at + 1:]:
        if not r.get("A"):
            continue
        rating = (r.get(col["Your rating"]) or "").strip()
        if rating not in LABELS:
            raise ValueError(f"item {r.get('A')}: the rating is blank or not one of {LABELS}")
        items.append({"number": str(r["A"]), "attribute": r.get(col["Item (DICOM attribute)"]) or "",
                      "rating": rating, "reason": (r.get(col["Your reason (one line)"]) or "").strip()})
    return items


def check_aligned(forms: dict[str, list[dict]]) -> None:
    """All forms must rate the same attributes in the same order."""
    keys = {name: [(i["number"], i["attribute"]) for i in items] for name, items in forms.items()}
    first = next(iter(keys.values()))
    for name, k in keys.items():
        if k != first:
            raise ValueError(f"the form for {name} does not list the same attributes in the same order")


# --- statistics --------------------------------------------------------------------------------

def _codes(ratings: list[str]) -> np.ndarray:
    return np.asarray([LABELS.index(r) for r in ratings])


def cohens_kappa(a: np.ndarray, b: np.ndarray, weighted: bool = False) -> float | None:
    """Cohen's kappa; with `weighted`, linear weights 1 - |i - j| / (k - 1). None if undefined."""
    k = len(LABELS)
    confusion = np.zeros((k, k))
    for x, y in zip(a, b):
        confusion[x, y] += 1
    n = confusion.sum()
    weights = np.ones((k, k)) - np.eye(k) if not weighted else np.abs(np.subtract.outer(range(k), range(k))) / (k - 1)
    expected = np.outer(confusion.sum(axis=1), confusion.sum(axis=0)) / n
    observed_disagreement = (weights * confusion).sum() / n
    expected_disagreement = (weights * expected).sum() / n
    if expected_disagreement == 0:
        return None
    return float(1 - observed_disagreement / expected_disagreement)


def bootstrap_ci(a: np.ndarray, b: np.ndarray, weighted: bool, seed: int,
                 resamples: int = BOOTSTRAP_RESAMPLES) -> tuple[float | None, float | None, int]:
    """95% percentile interval over item resamples; also the number of undefined resamples."""
    rng = np.random.default_rng(seed)
    values, undefined = [], 0
    for _ in range(resamples):
        idx = rng.integers(0, len(a), size=len(a))
        k = cohens_kappa(a[idx], b[idx], weighted)
        if k is None:
            undefined += 1
        else:
            values.append(k)
    if not values:
        return None, None, undefined
    lo, hi = np.percentile(values, [2.5, 97.5])
    return float(lo), float(hi), undefined


def agreement(r1: list[str], r2: list[str], seed: int) -> dict:
    a, b = _codes(r1), _codes(r2)
    out = {"items": int(len(a)), "agree": int((a == b).sum()), "agreement_rate": round(float((a == b).mean()), 4)}
    for name, weighted, offset in (("kappa", False, 0), ("weighted_kappa", True, 1)):
        est = cohens_kappa(a, b, weighted)
        lo, hi, undefined = bootstrap_ci(a, b, weighted, seed + offset)
        out[name] = {"estimate": None if est is None else round(est, 4),
                     "ci_low": None if lo is None else round(lo, 4),
                     "ci_high": None if hi is None else round(hi, 4), "undefined_resamples": undefined}
    matrix = np.zeros((len(LABELS), len(LABELS)), dtype=int)
    for x, y in zip(a, b):
        matrix[x, y] += 1
    out["confusion_matrix"] = {"labels": list(LABELS), "rows_are": "rater_1", "columns_are": "rater_2",
                               "counts": matrix.tolist()}
    return out


# --- the run -----------------------------------------------------------------------------------

def run(forms: dict[str, Path], out_dir: Path, seed: int = PROTOCOL_SEED, require_clean: bool = True) -> dict:
    out_dir = Path(out_dir)
    paths = [Path(forms[k]) for k in ("sana", "itrat_paeds", "itrat_onc")]
    dataset = {"name": "E5 rating forms", "files": len(paths), "sha256": dataset_hash(paths)}
    meta = Run(out_dir, experiment="E5", profile="basic", seed=seed, dataset=dataset, require_clean=require_clean)

    data = {name: read_form(forms[name]) for name in ("sana", "itrat_paeds", "itrat_onc")}
    check_aligned(data)
    rating = {name: [i["rating"] for i in items] for name, items in data.items()}

    result = {
        "scale": list(LABELS),
        "rater_1": RATER_NAMES["sana"],
        "primary": {"rater_2": RATER_NAMES["itrat_paeds"], **agreement(rating["sana"], rating["itrat_paeds"], seed)},
        "sensitivity": {"rater_2": RATER_NAMES["itrat_onc"], **agreement(rating["sana"], rating["itrat_onc"], seed)},
        "rater_2_across_her_two_forms": {
            "note": "agreement with herself; not counted as inter-rater agreement",
            **agreement(rating["itrat_paeds"], rating["itrat_onc"], seed),
            "differs_on": [data["itrat_paeds"][i]["attribute"] for i in range(len(rating["itrat_paeds"]))
                           if rating["itrat_paeds"][i] != rating["itrat_onc"][i]],
        },
    }
    (out_dir / "agreement.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

    fields = ["attribute", "rater_1", "rater_2", "reason_1", "reason_2",
              "rater_2_sensitivity", "reason_2_sensitivity", "resolved"]
    with open(out_dir / "ratings.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for s, p, o in zip(data["sana"], data["itrat_paeds"], data["itrat_onc"]):
            writer.writerow({"attribute": s["attribute"], "rater_1": s["rating"], "rater_2": p["rating"],
                             "reason_1": s["reason"], "reason_2": p["reason"],
                             "rater_2_sensitivity": o["rating"], "reason_2_sensitivity": o["reason"], "resolved": ""})
    meta.finish()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    for key, default in FORM_FILES.items():
        parser.add_argument(f"--{key.replace('_', '-')}", type=Path, default=default)
    args = parser.parse_args(argv)
    forms = {key: getattr(args, key) for key in FORM_FILES}
    result = run(forms, args.out)
    p = result["primary"]
    print(f"E5 written to {args.out}: kappa {p['kappa']['estimate']}, {p['agree']}/{p['items']} agree")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
