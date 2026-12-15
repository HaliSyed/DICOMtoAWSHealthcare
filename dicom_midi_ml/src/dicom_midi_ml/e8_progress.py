"""Progress file for the E8 runner: one line per file as it is scored, so a stopped run loses nothing.

Resuming is the same single scoring, not a second one: the same code (commit and tag), the same settings, the same files and the
same answer key, and only the files not yet scored are read by the detector (addendum 2.8, note of 12 Dec 2026). `load` refuses
anything else. The file holds no file names and no identifiers: a row is the position in the sorted file list and the decisions.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


class ProgressMismatch(RuntimeError):
    pass


def list_hash(names: list[str]) -> str:
    """SHA-256 of the sorted relative file names, one per line."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def start(path: Path, header: dict):
    """Create the progress file with its header line and return it open for appending."""
    if path.exists():
        raise ProgressMismatch(f"{path.name} already exists; use --resume to finish that run")
    fh = open(path, "a", encoding="utf-8", newline="\n")
    append(fh, {"header": header})
    return fh


def load(path: Path, header: dict):
    """Rows already scored, and the file open for appending. Refuses if the header differs. A line cut off by the stop is removed."""
    data = path.read_bytes()
    keep = data[: data.rfind(b"\n") + 1]            # drop a last line with no line end
    lines = [json.loads(x) for x in keep.decode("utf-8").splitlines()]
    if not lines or "header" not in lines[0]:
        raise ProgressMismatch("the progress file has no header; it cannot be resumed")
    old = lines[0]["header"]
    differ = sorted(k for k in set(old) | set(header) if old.get(k) != header.get(k))
    if differ:
        raise ProgressMismatch("not the same run, resume refused; these differ: " + ", ".join(differ))
    rows = [x for x in lines[1:] if "i" in x]
    if [r["i"] for r in rows] != list(range(len(rows))):
        raise ProgressMismatch("the progress rows are not in file order; resume refused")
    if len(keep) != len(data):
        path.write_bytes(keep)
    return rows, open(path, "a", encoding="utf-8", newline="\n")


def append(fh, row: dict) -> None:
    fh.write(json.dumps(row) + "\n")
    fh.flush()
    os.fsync(fh.fileno())
