"""First-pass number check of a paper draft (text) against the result files. Report only; the draft is not changed.

Usage: python tools/check_draft_numbers.py <draft text file> <official results folder of the first study> <report.md>

Every number in the draft is looked up among the numeric values of the result files: the first study's official
result folder (JSON and CSV files under 5 MB) and this repository's `results/` (JSON). A number with d decimals
matches a file value x if x, or 100 x for a percentage, rounds to it at d decimals. Comma thousands separators are
removed first. Kinds that are not results are listed apart and not looked up: reference numbers in brackets, years,
calendar dates, page counters, section and table numbers, experiment names (E1 to E9b), and identifiers such as
ORCID or DOI. Small whole numbers (20 or less, not a percentage) match too many file values to mean anything; they
are listed as "small counts, check by hand".
Limits: a value match is evidence, not proof (two different quantities can share a value). A derived number (a
difference, a sum, a ratio not stored in any file) shows as "no source" even when it is right.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRAFT, STUDY, REPORT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

pool = defaultdict(set)  # value -> {source}


def add(v, src):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return
    if x == x and abs(x) < 1e12:
        pool[x].add(src)


def walk(o, src):
    if isinstance(o, dict):
        for v in o.values(): walk(v, src)
    elif isinstance(o, list):
        for v in o: walk(v, src)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        add(o, src)
    elif isinstance(o, str) and re.fullmatch(r"-?\d+(\.\d+)?", o.strip()):
        add(o, src)


files = [p for p in STUDY.rglob("*") if p.is_file() and p.suffix in (".json", ".csv") and p.stat().st_size < 5_000_000]
files += [p for p in (ROOT / "results").rglob("*.json") if p.stat().st_size < 5_000_000]
for p in files:
    src = (f"study:{p.relative_to(STUDY).as_posix()}" if STUDY in p.parents else p.relative_to(ROOT).as_posix())
    if p.suffix == ".json":
        try: walk(json.loads(p.read_text(encoding="utf-8")), src)
        except Exception: pass
    else:
        with open(p, encoding="utf-8", newline="") as f:
            for row in csv.reader(f):
                for c in row: add(c.strip(), src) if re.fullmatch(r"-?\d+(\.\d+)?", c.strip()) else None
values = sorted(pool)

text = DRAFT.read_text(encoding="utf-8", errors="replace")
NUM = re.compile(r"(?<![\w.])(-?\d{1,3}(?:,\d{3})+|-?\d+(?:\.\d+)?)(\s?%)?")
rows = {"sourced": [], "nosource": [], "small": [], "skipped": []}
for ln, line in enumerate(text.splitlines(), 1):
    for m in NUM.finditer(line):
        raw, pct = m.group(1), bool(m.group(2))
        before, after = line[max(0, m.start() - 1):m.start()], line[m.end():m.end() + 1]
        ctx = line[max(0, m.start() - 45):m.end() + 45].strip()
        if before == "[" and after in ("]", ","):
            kind = "reference"
        elif re.search(r"(ORCID|doi|zenodo|10\.\d{4,}|arXiv|commit|seed|E\d|Table|Fig|Section|Deviation|deviation|page|/ \d+$|\d+ / \d+)", line[max(0, m.start() - 14):m.end() + 3], flags=re.I) and not pct:
            kind = "label or identifier"
        elif re.fullmatch(r"(19|20)\d\d", raw) and not pct:
            kind = "year"
        elif re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\.?\s*$", line[:m.start()]) or re.match(r"\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", line[m.end():]):
            kind = "date"
        else:
            kind = ""
        if kind:
            rows["skipped"].append((ln, raw + ("%" if pct else ""), kind, ctx)); continue
        v = float(raw.replace(",", ""))
        d = len(raw.split(".")[1]) if "." in raw else 0
        if not pct and d == 0 and abs(v) <= 20:
            rows["small"].append((ln, raw, ctx)); continue
        tol = 0.5 * 10 ** (-d) + 1e-9
        hits = set()
        for x in values:
            if abs(x - v) <= tol or (pct and abs(100 * x - v) <= tol) or (not pct and d > 0 and abs(100 * x - v) <= tol and v > 1):
                hits |= pool[x]
        if hits:
            rows["sourced"].append((ln, raw + ("%" if pct else ""), ctx, sorted(hits, key=lambda h: (not h.startswith("study:"), "e8_dev" in h or "dry" in h, h))))  # the first study's files first, development files last
        else:
            rows["nosource"].append((ln, raw + ("%" if pct else ""), ctx))

esc = lambda s: s.replace("|", "\\|")
out = [f"# Number check of the version 3 draft (first pass, report only)\n",
       f"Draft read: `{DRAFT.name}` (text extracted from the PDF). Result files searched: {len(files)}. The draft was not changed.\n",
       f"Counts: {len(rows['sourced'])} numbers with a source, {len(rows['nosource'])} with none, {len(rows['small'])} small counts to check by hand, {len(rows['skipped'])} not results (references, years, dates, labels, identifiers).\n",
       "## Numbers with no source in any result file\n", "| Line | Number | Context |", "|---|---|---|"]
out += [f"| {ln} | {n} | {esc(c)} |" for ln, n, c in rows["nosource"]]
out += ["\n## Numbers with a source\n", "| Line | Number | Source file(s), first three | Context |", "|---|---|---|---|"]
out += [f"| {ln} | {n} | {esc(', '.join(s[:3]))}{' and more' if len(s) > 3 else ''} | {esc(c)} |" for ln, n, c, s in rows["sourced"]]
out += ["\n## Small counts (20 or less), to check by hand\n", "| Line | Number | Context |", "|---|---|---|"]
out += [f"| {ln} | {n} | {esc(c)} |" for ln, n, c in rows["small"]]
out += ["\n## Not results (not looked up)\n", "| Line | Number | Kind | Context |", "|---|---|---|---|"]
out += [f"| {ln} | {n} | {k} | {esc(c)} |" for ln, n, k, c in rows["skipped"]]
REPORT.write_text("\n".join(out) + "\n", encoding="utf-8")
print({k: len(v) for k, v in rows.items()})
