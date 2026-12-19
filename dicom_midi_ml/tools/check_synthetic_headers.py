"""Header and vendor-element check of the synthetic DICOM files before they are released (F3, option A).

Why: the data package README says the files keep the MIDI-B source's device and vendor (private) elements and that
these were counted, not inspected. Before the images are released, every header element, private ones included, is
read and searched for anything that could point to a person, a place or an account. Values are never printed or
written: the report gives counts of files and elements per finding, by tag, so it can be shared.

Usage: python tools/check_synthetic_headers.py <folder with the package zips or .dcm files> <report.md> [--forbidden <local list>]

Reads headers only (pixel data is not decoded). Files inside .zip archives are read in place, nothing is unpacked to
disk. Exit code 0 if no finding needs a look by hand, 1 otherwise. Prepared and run on the 3,600 files of the package on 14 Dec 2026.
"""
from __future__ import annotations

import argparse
import collections
import io
import re
import sys
import zipfile
from pathlib import Path

import pydicom

# Device elements kept from the MIDI-B source: reported by fill count, and searched like everything else.
DEVICE = ["Manufacturer", "ManufacturerModelName", "DeviceSerialNumber", "SoftwareVersions", "StationName",
          "InstitutionName", "InstitutionAddress", "InstitutionalDepartmentName", "DeviceUID", "DetectorID", "GantryID"]
# Fields the generator fills on purpose (MIDI-B fictitious details, or our made-up values in the leaking group).
EXPECTED_FILLED = {"PatientName", "PatientID", "PatientBirthDate", "AccessionNumber", "ReferringPhysicianName"}
PATTERNS = {
    "email address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "web address": re.compile(r"(?i)\bhttps?://|\bwww\."),
    "phone-like number": re.compile(r"\+?\d[\d ()-]{8,}\d"),
    "12-digit number": re.compile(r"(?<![\d.])\d{12}(?![\d.])"),
    "postcode-like (UK)": re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b"),
    "file path": re.compile(r"[A-Za-z]:\\|/home/|/Users/"),
}
NUMERIC_VRS = {"UI", "DA", "DT", "TM", "DS", "IS", "AS"}
TEXT_VRS = {"AE", "AS", "CS", "DA", "DS", "DT", "IS", "LO", "LT", "PN", "SH", "ST", "TM", "UC", "UI", "UR", "UT"}


def dicom_sources(folder: Path):
    """Yield (name, bytes) for every DICOM file in the folder and in its .zip archives."""
    for p in sorted(folder.rglob("*")):
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                for n in sorted(z.namelist()):
                    if n.lower().endswith(".dcm"):
                        yield f"{p.name}:{n}", z.read(n)
        elif p.suffix.lower() == ".dcm":
            yield str(p.relative_to(folder)), p.read_bytes()


def element_text(el) -> str | None:
    """Text of an element for searching: text VRs as strings; private UN/OB values decoded leniently, since vendor text often hides there."""
    if el.VR in TEXT_VRS:
        v = el.value
        return "\\".join(str(x) for x in v) if isinstance(v, (list, pydicom.multival.MultiValue)) else str(v)
    if el.tag.is_private and el.VR in ("UN", "OB") and isinstance(el.value, (bytes, bytearray)):
        return bytes(el.value).decode("latin-1", errors="replace")
    return None


def walk(ds, path=""):
    for el in ds:
        if el.VR == "SQ":
            for i, item in enumerate(el.value or []):
                yield from walk(item, f"{path}{el.tag}[{i}].")
        else:
            yield f"{path}{el.tag}", el


def values(ds) -> dict[str, tuple[str, str, object]]:
    """Every element of the header (file meta included) as path -> (keyword, VR, value), for the comparison with the source."""
    out = {}
    for tag, el in walk(ds.file_meta) if getattr(ds, "file_meta", None) is not None else []:
        out["meta." + tag] = (el.keyword or "meta", el.VR, el.value)
    for tag, el in walk(ds):
        v = bytes(el.value) if isinstance(el.value, (bytes, bytearray)) else str(el.value)
        out[tag] = (el.keyword or ("private" if el.tag.is_private else "unknown"), el.VR, v)
    return out


def load_sources(source_csv: Path, source_root: Path, manifests: list[Path]):
    """Source header per synthetic file: the manifests name each file's source image, the source list gives its path in MIDI-B Validation."""
    import csv
    path_of = {r["name_given_to_generator"]: r["path_in_MIDI-B-Synthetic-Validation"] for r in csv.DictReader(open(source_csv, encoding="utf-8"))}
    headers = {n: values(pydicom.dcmread(source_root / p, stop_before_pixels=True, force=True)) for n, p in path_of.items()}
    source_of = {}
    for m in manifests:
        for r in csv.DictReader(open(m, encoding="utf-8")):
            source_of[f"{r['archive']}:{r['path_in_archive']}"] = r["source_image"]
    return headers, source_of


def check(folder: Path, forbidden: list[str], sources=None):
    files = 0
    private_creators = collections.Counter()      # creator -> files
    private_elements = collections.Counter()      # files having any private element
    device_filled = collections.Counter()         # keyword -> files with a value
    findings = collections.defaultdict(set)       # (kind, origin, tag, keyword) -> files
    diffs = collections.defaultdict(set)          # (change, tag, keyword) -> files, against the file's own source image
    private_as_source = 0
    unreadable = 0
    for name, data in dicom_sources(folder):
        try:
            ds = pydicom.dcmread(io.BytesIO(data), stop_before_pixels=True, force=True)
        except Exception:
            unreadable += 1
            continue
        files += 1
        src = None
        if sources is not None:
            headers, source_of = sources
            src = headers.get(source_of.get(name, ""), None)
            if src is None:
                diffs[("no source image found in the manifests", "-", "-")].add(name)
            else:
                mine = values(ds)
                for t in sorted(set(mine) | set(src)):
                    if t not in src:
                        diffs[("added", t, mine[t][0])].add(name)
                    elif t not in mine:
                        diffs[("removed", t, src[t][0])].add(name)
                    elif mine[t][2] != src[t][2]:
                        diffs[("changed", t, mine[t][0])].add(name)
                priv = lambda h: {t: v for t, v in h.items() if not t.startswith("meta.") and int(t.split(".")[-1][1:5], 16) % 2 == 1}  # odd group: private
                private_as_source += priv(mine) == priv(src)
        creators, has_private = set(), False
        for kw in DEVICE:
            if str(ds.get(kw, "") or "").strip():
                device_filled[kw] += 1
        for tag, el in walk(ds):
            if el.tag.is_private:
                has_private = True
                if el.tag.is_private_creator:
                    creators.add(str(el.value).strip())
            text = element_text(el)
            if not text:
                continue
            kw = el.keyword or ("private" if el.tag.is_private else "unknown")
            v = bytes(el.value) if isinstance(el.value, (bytes, bytearray)) else str(el.value)
            origin = "no source given" if src is None else ("same as in the MIDI-B source" if tag in src and src[tag][2] == v else "new or changed by the generator")
            for kind, pat in PATTERNS.items():
                if kind in ("12-digit number", "phone-like number") and el.VR in NUMERIC_VRS:
                    continue  # UIDs, dates, times and numbers are digit runs by design
                if pat.search(text):
                    findings[(kind, origin, tag, kw)].add(name)
            low = text.lower()
            for i, w in enumerate(forbidden):
                if w.lower() in low:
                    findings[(f"forbidden string number {i + 1} of the local list", origin, tag, kw)].add(name)
            if not el.tag.is_private and el.VR == "PN" and kw not in EXPECTED_FILLED and text.strip():
                findings[("person name in a field the generator does not fill", origin, tag, kw)].add(name)
        for c in creators:
            private_creators[c] += 1
        private_elements[has_private] += 1
    return files, unreadable, private_creators, private_elements, device_filled, findings, diffs, private_as_source


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder"); ap.add_argument("report"); ap.add_argument("--forbidden")
    ap.add_argument("--source-list", help="source_images_midi_b_validation.csv")
    ap.add_argument("--source-root", help="folder MIDI-B-Synthetic-Validation")
    ap.add_argument("--manifests", nargs="*", default=[])
    a = ap.parse_args(argv)
    forbidden = [w.strip() for w in Path(a.forbidden).read_text(encoding="utf-8").splitlines() if w.strip()] if a.forbidden else []
    sources = load_sources(Path(a.source_list), Path(a.source_root), [Path(m) for m in a.manifests]) if a.source_list else None
    files, unreadable, creators, private, device, findings, diffs, private_same = check(Path(a.folder), forbidden, sources)
    out = [f"# Header and vendor-element check of the synthetic files", "",
           f"Files read: {files}. Unreadable: {unreadable}. Files with private (vendor) elements: {private[True]}. "
           f"Local forbidden strings checked: {len(forbidden)}. No value is printed.", ""]
    if sources is not None:
        out += [f"Compared element by element with each file's own MIDI-B Validation source image ({len(sources[0])} source images): "
                f"files whose private elements are identical to their source's: {private_same} of {files}.", "",
                "## Differences from the source image (files)", "", "| Change | Tag | Element | Files |", "|---|---|---|---|"]
        out += [f"| {c} | {t} | {kw} | {len(v)} |" for (c, t, kw), v in sorted(diffs.items())] or ["| none | | | |"]
        out += [""]
    out += ["## Private creators (files)", "", "| Creator | Files |", "|---|---|"]
    out += [f"| {c or '(empty)'} | {n} |" for c, n in sorted(creators.items())]
    out += ["", "## Device elements kept from the source (files with a value)", "", "| Element | Files |", "|---|---|"]
    out += [f"| {k} | {device.get(k, 0)} |" for k in DEVICE]
    out += ["", "## Findings for a look by hand (files)", "", "| Finding | Where the value comes from | Tag | Element | Files |", "|---|---|---|---|---|"]
    out += [f"| {k} | {o} | {t} | {kw} | {len(v)} |" for (k, o, t, kw), v in sorted(findings.items())] or ["| none | | | | |"]
    Path(a.report).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"files {files}, unreadable {unreadable}, findings {len(findings)}, differences from source {len(diffs)}, private as source {private_same}; report: {a.report}")
    return 0 if not findings and not unreadable else 1


if __name__ == "__main__":
    sys.exit(main())
