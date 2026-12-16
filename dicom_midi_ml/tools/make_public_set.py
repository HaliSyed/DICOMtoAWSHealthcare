"""Copy the files chosen for the public release into a new folder, then scan the copy.

Why: the release is made by copying chosen files into a new public repository as new commits. The history of this
repository is never published. This tool makes the copy from the committed state only, leaves out what must stay
private, and refuses to call the copy clean if the scan finds anything.

Usage: python tools/make_public_set.py <new empty folder> [--forbidden <file>] [--reviewed <file>]

--forbidden names a local text file, one literal string per line, that must not appear anywhere in the copy
(account numbers, storage names, server names, names of people or places). That file is never committed, so the
strings themselves are not published by this tool. Exit code 0 only if the working tree is clean and the scan is empty.

--reviewed names the scan record of hits a person has looked at and found false, one per line as "<hit exactly as printed> | <reason>".
The patterns and the forbidden list stay strict: a reviewed hit is still found and printed with its reason, it is only not counted.
A hit that is not on the record word for word still counts, so any new or changed hit needs a new review.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Left out of the public set. A folder ends with "/".
LEFT_OUT = [
    "messages/",                      # working notes and drafts
    "submission/",                    # journal submission files (figures, supplement PDF); not part of the release (founder, 14 Dec 2026)
    "docs/compute.md",                # names servers and storage; public only if masked
    "docs/cost_ledger.md",            # as above; the cost page of the experiment record carries the public figures
    "docs/cost_ledger.csv",
    "docs/paper_record_guidance.md",  # internal guidance
    "scripts/aws/",                   # server set-up; founder to decide
    "results/e8_final/e8_files.csv.gz",  # per-file output on MIDI-B Test: aggregates only are released (founder, 13 Dec 2026)
    "docs/protocol_addendum_E8_E9.md",  # released as docs/addendum-release/: the v0.4.0 text redacted, plus the amendments (approver, 14 Dec 2026)
    "tools/make_addendum_release.py",   # builds those files; holds the redacted items in pieces
]

# Redactions made in the public copy only (founder, 13 Dec 2026). The private files, their history and the tags are not
# changed. Each entry: (which files, pattern, replacement, note for the release notes and the checksum list). The
# patterns are written so that this file itself holds neither the budget figure nor the bucket name.
REDACT = [
    (lambda f: f == "docs/experiment-record/E8-freeze.md", r"`docs/protocol_addendum_E8_E9\.md` section 2\.5\.2",
     "`docs/addendum-release/protocol_addendum_E8_E9_v0.4.0_redacted.md` section 2.5.2",
     "path changed to the released copy of the addendum at v0.4.0 (the addendum itself is released as docs/addendum-release/)"),
    (lambda f: f.endswith(".log"), r"dicom-midi-ml-use1-[0-9a-f]{8}", "<private-bucket>",
     "redacted copy; storage bucket name replaced by <private-bucket>"),
]

GENERIC = {
    "cloud access key": r"AKIA[0-9A-Z]{16}",
    "token": r"ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|xox[bp]-[A-Za-z0-9-]{10,}",
    "private key block": r"BEGIN [A-Z ]*PRIVATE KEY",
    "secret assignment": r"(?i)aws_secret_access_key\s*=\s*\S+",
    "12-digit number (possible account number)": r"(?<![\d.])\d{12}(?![\d.])",
    "server id": r"\bi-[0-9a-f]{17}\b",
    "email address": r"[A-Za-z0-9._%+-]+@(?!example\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "claim word": r"(?i)\bcompliant\b|\bcertified\b|HIPAA de-identified",
    "long dash": "—",
}
PER_FILE = re.compile(r"\.csv\.gz$|progress\.jsonl$|\.dcm$|\.nii(\.gz)?$|\.pt$|\.pth$|\.ckpt$|\.npy$|\.npz$")
SELF = "tools/make_public_set.py"  # holds the patterns themselves


def chosen() -> list[str]:
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    return [f for f in files if f and not any(f == x or (x.endswith("/") and f.startswith(x)) for x in LEFT_OUT)]


def scan(folder: Path, forbidden: list[str]) -> list[str]:
    hits = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(folder).as_posix()
        if PER_FILE.search(rel):
            hits.append(f"{rel}: a data or per-file output file")
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            hits.append(f"{rel}: not a text file, check by hand"); continue
        if rel != SELF:
            for name, pat in GENERIC.items():
                n = len(re.findall(pat, text))
                if n:
                    hits.append(f"{rel}: {name} ({n})")
        low = text.lower()
        for i, word in enumerate(forbidden):
            if word.lower() in low:
                hits.append(f"{rel}: forbidden string number {i + 1} of the local list")  # the string itself is not printed
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--forbidden")
    ap.add_argument("--reviewed")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"refused: {out} is not empty")
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    files = chosen()
    redacted = []
    for f in files:
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / f, out / f)
        for match, pat, new, note in REDACT:
            if match(f):
                text = (out / f).read_text(encoding="utf-8")
                text, n = re.subn(pat, new, text)
                if n:
                    (out / f).write_text(text, encoding="utf-8", newline="")
                    redacted.append((f, n, note))
    (out / "REDACTIONS.txt").write_text("".join(f"{f}: {note} ({n} place{'s' if n > 1 else ''})\n" for f, n, note in redacted), encoding="utf-8")
    forbidden = [w.strip() for w in Path(a.forbidden).read_text(encoding="utf-8").splitlines() if w.strip()] if a.forbidden else []
    found = scan(out, forbidden)
    record = {}
    if a.reviewed:
        for line in Path(a.reviewed).read_text(encoding="utf-8").splitlines():
            if " | " in line and not line.startswith("#"):
                hit, reason = line.split(" | ", 1)
                record[hit.strip()] = reason.strip()
    reviewed = [(h, record[h]) for h in found if h in record]
    hits = [h for h in found if h not in record]
    print(f"files copied: {len(files)}")
    print(f"left out by rule: {', '.join(LEFT_OUT)}")
    for f, n, note in redacted:
        print(f"redacted: {f}: {note} ({n})")
    print(f"local forbidden strings checked: {len(forbidden)}")
    print(f"working tree clean: {'yes' if not dirty else 'NO (the copy may differ from the last commit)'}")
    print(f"scan hits: {len(hits)}")
    for h in hits:
        print("  " + h)
    print(f"hits found and reviewed as false (not counted): {len(reviewed)}")
    for h, why in reviewed:
        print(f"  {h} | reviewed: {why}")
    ok = not hits and not dirty
    print("RESULT: " + ("copy is clean" if ok else "NOT CLEAN, do not publish"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
