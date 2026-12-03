"""Check the pipeline against every row of DICOM PS3.15 Table E.1-1.

A dataset is built that carries each attribute of the table with a recognisable sentinel value, the pipeline is run on
it, and each attribute is classified as removed, emptied, replaced (a different non-empty value) or kept. The outcome is
compared with what the table's Basic Application Level Confidentiality Profile code allows:

    X        removed
    Z        emptied or replaced by a dummy (removal is stricter and accepted)
    D        replaced by a dummy (emptying or removal is stricter and accepted)
    U        replaced (a remapped UID); removal or emptying is accepted
    combos   any outcome allowed by one of the letters (X/Z/D, X/Z, X/D, Z/D, X/Z/U*)

A value that is kept unchanged is a gap, except where an option the pipeline claims allows it (see `Options`).
The check is run twice, with the attributes at the top level and inside a sequence item, because rules must reach
nested attributes.

    python -m dicom_deid.ps315_check [--profile basic|utility] [--nested]
"""

import argparse
from dataclasses import dataclass

from pydicom.datadict import dictionary_VR
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence
from pydicom.tag import Tag

from . import ps315_e11
from .ps315 import CLEANED_DESCRIPTORS, KEPT_CHARACTERISTICS, UTILITY_CHARACTERISTICS

SENTINEL_UID = "1.2.3.4.5.6"
SECRET = b"ps315-check"
SENTINEL_BY_VR = {
    "AE": "SENTINEL", "AS": "030Y", "AT": Tag(0x0010, 0x0010), "CS": "SENTINEL", "DA": "20200101", "DS": "1.5",
    "DT": "20200101101010", "FD": 1.5, "FL": 1.5, "IS": "5", "LO": "Sentinel value", "LT": "Sentinel text",
    "OB": b"\x01\x02", "OD": b"\x01" * 8, "OF": b"\x01" * 4, "OL": b"\x01" * 4, "OV": b"\x01" * 8, "OW": b"\x01\x02",
    "PN": "Sentinel^Name", "SH": "SENTINEL", "SL": 5, "SS": 5, "ST": "Sentinel text", "SV": 5, "TM": "101010",
    "UC": "Sentinel", "UI": SENTINEL_UID, "UL": 5, "UN": b"\x01\x02", "UR": "http://example.org/sentinel", "US": 5,
    "UT": "Sentinel text", "UV": 5,
}
CONTAINER = (0x0054, 0x0220)  # View Code Sequence: not in the table, so it can carry the nested copies


@dataclass
class Options:
    """What the pipeline retains on purpose, and the option of the standard that allows it."""
    # Retain Longitudinal Temporal Information Modified Dates Option: dates and date-times are shifted; a time of day is
    # not a calendar date and is kept.
    modified_dates: bool = True
    # Clean Descriptors Option: these descriptions are kept with names and dates redacted from the text.
    cleaned_descriptors: frozenset = CLEANED_DESCRIPTORS
    # Retain Patient Characteristics Option: the characteristics the profile keeps.
    kept_characteristics: frozenset = KEPT_CHARACTERISTICS

ALLOWED = {"X": {"removed"}, "Z": {"removed", "emptied", "replaced"}, "D": {"removed", "emptied", "replaced"},
           "U": {"removed", "emptied", "replaced"}, "U*": {"removed", "emptied", "replaced"}}


def allowed_outcomes(code: str) -> set[str]:
    out: set[str] = set()
    for letter in code.split("/"):
        out |= ALLOWED[letter]
    return out


def _guess_vr(name: str) -> str:
    """A VR for an attribute newer than the installed pydicom dictionary, from its name. The check only needs a VR that
    can carry a value; the rule for the attribute does not depend on it."""
    if name.endswith("Sequence"):
        return "SQ"
    for word, vr in (("DateTime", "DT"), ("URI", "UR"), ("Comment", "LT")):
        if word in name:
            return vr
    return "LO"


_FALLBACK_VR: dict[int, str] = {}


def _vr(tag: int) -> str | None:
    try:
        return dictionary_VR(Tag(tag)).split(" or ")[0]
    except KeyError:
        return _FALLBACK_VR.get(tag)


for _row in ps315_e11.ROWS:
    try:
        dictionary_VR(Tag(_row[0]))
    except KeyError:
        _FALLBACK_VR[_row[0]] = _guess_vr(_row[1])


def _sentinel(vr: str):
    if vr == "SQ":
        item = Dataset()
        item.add_new(Tag(0x0008, 0x1155), "UI", SENTINEL_UID)
        return Sequence([item])
    return SENTINEL_BY_VR[vr]


def testable_rows() -> tuple[list[tuple], list[tuple]]:
    """(rows the check can build, rows it cannot): file meta, directory and rows with no known VR are not built."""
    ok, skipped = [], []
    for row in ps315_e11.ROWS:
        tag = row[0]
        if tag >> 16 in (0x0002, 0x0004) or _vr(tag) is None or _vr(tag) not in SENTINEL_BY_VR and _vr(tag) != "SQ":
            skipped.append(row)
        else:
            ok.append(row)
    return ok, skipped


def build_dataset(rows, nested: bool) -> Dataset:
    ds = Dataset()
    target = Dataset() if nested else ds
    for row in rows:
        target.add_new(Tag(row[0]), _vr(row[0]), _sentinel(_vr(row[0])))
    for group, element, name in ((0x6000, 0x3000, "Overlay Data"), (0x6000, 0x4000, "Overlay Comments"), (0x5000, 0x3000, "Curve Data")):
        target.add_new(Tag(group, element), "OW" if element == 0x3000 else "LT", SENTINEL_BY_VR["OW"] if element == 0x3000 else "Sentinel text")
    if nested:
        ds.add_new(Tag(*CONTAINER), "SQ", Sequence([target]))
    ds.add_new(Tag(0x0008, 0x0060), "CS", "CT")  # Modality is not in the table
    return ds


def classify(before, after) -> str:
    if after is None:
        return "removed"
    value = after.value
    if value is None or (not isinstance(value, (int, float)) and len(value) == 0):
        return "emptied"
    if after.VR == "SQ":
        return "replaced" if any(i.get((0x0008, 0x1155)) is None or str(i[(0x0008, 0x1155)].value) != SENTINEL_UID for i in value) else "kept"
    return "kept" if value == before.value else "replaced"


def exempt(row, outcome: str, options: Options, profile: str) -> str | None:
    """The option that allows this row's outcome, or None."""
    tag, _name, _basic, modified, descriptor, characteristic, _retired = row
    pair = (tag >> 16, tag & 0xFFFF)
    vr = _vr(tag)
    if options.modified_dates and modified == "C" and vr in ("DA", "DT") and outcome in ("removed", "replaced"):
        return "modified dates option: shifted"
    if options.modified_dates and modified == "C" and vr == "TM" and outcome in ("kept", "removed"):
        return "modified dates option: time of day kept"
    if outcome in ("kept", "replaced", "emptied") and pair in options.cleaned_descriptors and descriptor == "C":
        return "clean descriptors option: text cleaned"
    kept = options.kept_characteristics | (UTILITY_CHARACTERISTICS if profile == "utility" else frozenset())
    if outcome in ("kept", "replaced") and pair in kept and characteristic == "K":
        return "retain patient characteristics option: kept (the utility profile writes a derived exact age)"
    return None


def run_check(deidentify, profile: str = "basic", nested: bool = False, options: Options | None = None) -> list[dict]:
    options = options or Options()
    rows, _ = testable_rows()
    ds = build_dataset(rows, nested)
    original = {r[0]: ds[Tag(CONTAINER)].value[0][Tag(r[0])] if nested else ds[Tag(r[0])] for r in rows}
    import copy
    originals = {t: copy.deepcopy(e) for t, e in original.items()}
    deidentify(ds, secret=SECRET, profile=profile)
    scope = ds[Tag(CONTAINER)].value[0] if nested and Tag(CONTAINER) in ds else (Dataset() if nested else ds)
    results = []
    for row in rows:
        tag = row[0]
        after = scope[Tag(tag)] if Tag(tag) in scope else None
        outcome = classify(originals[tag], after)
        code = row[2]
        reason = exempt(row, outcome, options, profile)
        ok = outcome in allowed_outcomes(code) or reason is not None
        results.append({"tag": f"({tag >> 16:04X},{tag & 0xFFFF:04X})", "name": row[1], "code": code, "outcome": outcome,
                        "ok": ok, "option": reason})
    for group, element, label in ((0x6000, 0x3000, "Overlay Data (60xx,3000)"), (0x6000, 0x4000, "Overlay Comments (60xx,4000)"),
                                  (0x5000, 0x3000, "Curve Data (50xx,xxxx)")):
        present = Tag(group, element) in scope
        results.append({"tag": f"({group:04X},{element:04X})", "name": label, "code": "X", "outcome": "kept" if present else "removed",
                        "ok": not present, "option": None})
    return results


def summarise(results: list[dict]) -> dict:
    gaps = [r for r in results if not r["ok"]]
    return {"rows_checked": len(results), "gaps": len(gaps), "allowed_by_option": sum(1 for r in results if r["ok"] and r["option"]),
            "stricter_than_the_standard": sum(1 for r in results if r["ok"] and not r["option"] and r["outcome"] in ("removed", "emptied")
                                               and r["code"] not in ("X",) and "X" not in r["code"] and r["outcome"] == "removed"),
            "gap_rows": gaps}


def main(argv=None) -> int:
    from .dicom_deid import deidentify
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=("basic", "utility"), default="basic")
    ap.add_argument("--nested", action="store_true")
    args = ap.parse_args(argv)
    _, skipped = testable_rows()
    summary = summarise(run_check(deidentify, args.profile, args.nested))
    print(f"profile {args.profile}, {'nested' if args.nested else 'top level'}: {summary['rows_checked']} rows checked, "
          f"{len(skipped)} not built (file meta, directory, no VR), {summary['gaps']} gaps, {summary['allowed_by_option']} allowed by an option")
    by_code: dict[str, int] = {}
    for r in summary["gap_rows"]:
        by_code[r["code"]] = by_code.get(r["code"], 0) + 1
        name = r["name"][:46].encode("ascii", "replace").decode()
        print(f"  GAP {r['tag']} {name:46} code {r['code']:7} -> {r['outcome']}")
    if by_code:
        print("gaps by code:", ", ".join(f"{c} {n}" for c, n in sorted(by_code.items(), key=lambda kv: -kv[1])))
    return 1 if summary["gaps"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
