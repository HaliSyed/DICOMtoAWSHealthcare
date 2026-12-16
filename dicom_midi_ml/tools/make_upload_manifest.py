"""Manifest of a downloaded TCIA folder, for an upload that can be checked.

Why: the Test images must reach the server unchanged. TCIA's downloader
leaves one `md5hashes.csv` per series folder (Filename, MD5Hash). This tool
hashes every file as bytes (no image is opened), compares each `.dcm` with
TCIA's own MD5, and writes one line per file with its size, MD5 and SHA-256.
The same tool, with --verify, rechecks a copy of the folder against that
manifest on the server. It prints counts and checksums only, never a name.

  build:   python tools/make_upload_manifest.py build FOLDER MANIFEST.csv
               [--expect-dcm N] [--expect-bytes N]
  verify:  python tools/make_upload_manifest.py verify FOLDER MANIFEST.csv

Exit code 0 only if every check passes. The manifest holds folder names, so
it is written outside the repository and is not committed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys

TCIA_LIST = "md5hashes.csv"
FIELDS = ["path", "bytes", "md5", "sha256", "tcia_md5"]
CHUNK = 1 << 20


def hash_file(path: str) -> tuple[int, str, str]:
    """Size, MD5 and SHA-256 of a file, read as bytes in chunks."""
    md5, sha, size = hashlib.md5(), hashlib.sha256(), 0
    with open(path, "rb") as fh:
        while True:
            block = fh.read(CHUNK)
            if not block:
                break
            size += len(block)
            md5.update(block)
            sha.update(block)
    return size, md5.hexdigest(), sha.hexdigest()


def walk(folder: str) -> list[str]:
    """Relative paths of every file, forward slashes, sorted (stable order)."""
    out = []
    for base, _dirs, names in os.walk(folder):
        for name in names:
            rel = os.path.relpath(os.path.join(base, name), folder)
            out.append(rel.replace(os.sep, "/"))
    return sorted(out)


def tcia_hashes(folder: str, files: list[str]) -> dict[str, str]:
    """TCIA's MD5 per file, keyed by relative path, from every md5hashes.csv."""
    out = {}
    for rel in files:
        if os.path.basename(rel) != TCIA_LIST:
            continue
        series = os.path.dirname(rel)
        with open(os.path.join(folder, rel), newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                key = (series + "/" if series else "") + row["Filename"].strip()
                out[key] = row["MD5Hash"].strip().lower()
    return out


def manifest_hash(rows: list[dict]) -> str:
    """One checksum for the whole manifest, independent of line endings."""
    h = hashlib.sha256()
    for r in rows:
        h.update("|".join(str(r[f]) for f in FIELDS).encode("utf-8") + b"\n")
    return h.hexdigest()


def build(folder: str, out_path: str, expect_dcm: int | None, expect_bytes: int | None) -> int:
    files = walk(folder)
    tcia = tcia_hashes(folder, files)
    rows, dcm, dcm_bytes, all_bytes, mismatch, unlisted = [], 0, 0, 0, 0, 0
    for rel in files:
        size, md5, sha = hash_file(os.path.join(folder, rel))
        listed = tcia.get(rel, "")
        all_bytes += size
        if rel.lower().endswith(".dcm"):
            dcm += 1
            dcm_bytes += size
            if not listed:
                unlisted += 1
            elif listed != md5:
                mismatch += 1
        rows.append({"path": rel, "bytes": size, "md5": md5, "sha256": sha, "tcia_md5": listed})
    have = set(files)
    missing = sum(1 for key in tcia if key not in have)
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"files: {len(rows)}")
    print(f"dcm files: {dcm}")
    print(f"dcm bytes: {dcm_bytes}")
    print(f"all bytes: {all_bytes}")
    print(f"TCIA list entries: {len(tcia)}")
    print(f"dcm files with MD5 different from TCIA: {mismatch}")
    print(f"dcm files not in a TCIA list: {unlisted}")
    print(f"TCIA list entries with no file: {missing}")
    print(f"manifest sha256: {manifest_hash(rows)}")
    ok = mismatch == 0 and unlisted == 0 and missing == 0
    if expect_dcm is not None and dcm != expect_dcm:
        print(f"FAILED: expected {expect_dcm} dcm files")
        ok = False
    if expect_bytes is not None and all_bytes != expect_bytes:
        print(f"FAILED: expected {expect_bytes} bytes in all files")
        ok = False
    print("RESULT: " + ("all checks passed" if ok else "FAILED"))
    return 0 if ok else 1


def verify(folder: str, manifest_path: str) -> int:
    with open(manifest_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    want = {r["path"]: r for r in rows}
    files = walk(folder)
    extra = sum(1 for rel in files if rel not in want)
    absent, different = 0, 0
    have = set(files)
    for rel, r in want.items():
        if rel not in have:
            absent += 1
            continue
        size, _md5, sha = hash_file(os.path.join(folder, rel))
        if size != int(r["bytes"]) or sha != r["sha256"]:
            different += 1
    print(f"manifest lines: {len(rows)}")
    print(f"manifest sha256: {manifest_hash(rows)}")
    print(f"files in folder: {len(files)}")
    print(f"missing from folder: {absent}")
    print(f"different size or SHA-256: {different}")
    print(f"in folder but not in manifest: {extra}")
    ok = absent == 0 and different == 0 and extra == 0
    print("RESULT: " + ("folder matches the manifest" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("folder")
    b.add_argument("manifest")
    b.add_argument("--expect-dcm", type=int)
    b.add_argument("--expect-bytes", type=int, help="bytes of all files, as in the provenance record")
    v = sub.add_parser("verify")
    v.add_argument("folder")
    v.add_argument("manifest")
    a = p.parse_args(argv)
    if a.cmd == "build":
        return build(a.folder, a.manifest, a.expect_dcm, a.expect_bytes)
    return verify(a.folder, a.manifest)


if __name__ == "__main__":
    sys.exit(main())
