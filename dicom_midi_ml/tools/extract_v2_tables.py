"""Copy four tables of the published paper version 2 into the supplement folder, unchanged.

Usage: python tools/extract_v2_tables.py <path to DICOM-deid-preprint-v2-2026-12-06.pdf> [output folder]

Source: Zenodo record 24899378 (doi 10.5281/zenodo.24899378). The script stops unless the file's MD5 equals the one
Zenodo publishes for it. Text is taken from the PDF with `pdftotext` (poppler); nothing is typed in and no word is changed.
Each table is written as the page text in its printed layout, cut at the table's first and last line.
Table S2 is also written as a table and checked against the E5 ratings file when its folder is given by V2_E5_RATINGS.

  v2 Table S1 (pages 27 to 30) and v2 Table I (page 6)  ->  S1_from_v2.md
  v2 Table S2 (pages 30 to 31)                          ->  S2_from_v2.md
  v2 Table D (page 11)                                  ->  S4_from_v2.md
"""
import csv
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "supplement"
MD5 = "efcdd1d114dde48268474d0e4418c4e6"
SRC = "published paper version 2, `DICOM-deid-preprint-v2-2026-12-06.pdf`, Zenodo record 24899378, MD5 " + MD5

got = hashlib.md5(PDF.read_bytes()).hexdigest()
assert got == MD5, f"this is not the published version 2 file (MD5 {got})"


def pages(first, last, mode="-layout"):
    return subprocess.run(["pdftotext", mode, "-enc", "UTF-8", "-f", str(first), "-l", str(last), str(PDF), "-"], capture_output=True, check=True).stdout.decode("utf-8").replace("\f", "\n")


def cut(text, start, end=None, keep_end=True):
    """Lines from the first one containing `start` to the first later one containing `end` (or to the last line)."""
    lines = text.splitlines()
    a = next(i for i, l in enumerate(lines) if start in l)
    b = next((i for i in range(a + 1, len(lines)) if end in lines[i]), len(lines) - 1) if end else len(lines) - 1
    block = lines[a:(b + 1 if keep_end or not end else b)]
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(l.rstrip() for l in block)


def write(name, title, parts):
    body = "\n\n".join(f"## {h}\n\n```text\n{t}\n```" if pre else f"## {h}\n\n{t}" for h, t, pre in parts)
    (OUT / name).write_text(f"# {title}\n\nCopied unchanged by `tools/extract_v2_tables.py` from the {SRC}. Page footers of the PDF are left in place where a table runs over a page.\n\n{body}\n", encoding="utf-8")
    print("written:", name)


OUT.mkdir(parents=True, exist_ok=True)
table_i = cut(pages(6, 6), "Table I. De-identification rules", "Replaced by an accession token")
s1 = cut(pages(27, 30, "-raw"), "Table S1. The 63 items rated in E5", "63 TextComments")
# on page 30 the reading order gives the caption of Table S2 before the last rows of Table S1; that caption belongs to S2 and is taken out here
s2_caption = cut(s1, "Table S2. The eight E5 items", "use the independent ratings")
s1 = s1.replace(s2_caption + "\n", "")
assert "Table S2" not in s1
assert len(re.findall(r"(?m)^\d+ [A-Z]", s1)) == 63, "Table S1 does not show 63 numbered items"
write("S1_from_v2.md", "Table S1 (version 2 Table S1, with version 2 Table I)",
      [("Version 2, Table S1 (pages 27 to 30), words in reading order: the PDF does not give the column borders, so each row reads item, basic profile, research-utility profile, with line breaks as printed", s1, True), ("Version 2, Table I (page 6)", table_i, True)])

s2_layout = cut(pages(30, 31), "Table S2. The eight E5 items")
raw = cut(pages(30, 31, "-raw"), "Table S2. The eight E5 items")
# rows of Table S2 in reading order: number, item, two ratings, agreed rating, reason
body = "\n".join(l for l in raw.splitlines() if not re.match(r"^(Page \d+ of \d+|# Item .*|Fatima|Agreed Reason agreed at the meeting)$", l.strip()))
body = body[body.index("\n4 PatientBirthDate"):]
RATING = r"(Not\s+needed|Useful|Essential)"
rows = []
for chunk in re.split(r"\n(?=\d+ [A-Z])", body.strip()):
    m = re.match(rf"(\d+) (.+?)\s+{RATING}\s+{RATING}\s+{RATING}\s+(.+)$", chunk, flags=re.S)
    assert m, f"row not understood: {chunk[:60]!r}"
    no, item, r1, r2, agreed, reason = (re.sub(r"\s+", " ", x).strip() for x in m.groups())
    rows.append([no, item.replace("- ", "-"), r1, r2, agreed, reason.replace("age- adapted", "age-adapted")])
assert len(rows) == 8, f"{len(rows)} rows found, 8 expected"
check = "not checked against the ratings file (V2_E5_RATINGS not set)"
if os.environ.get("V2_E5_RATINGS"):
    with open(os.environ["V2_E5_RATINGS"], encoding="utf-8", newline="") as f:
        rat = list(csv.DictReader(f))
    differ = [(i + 1, r) for i, r in enumerate(rat) if r["rater_1"] != r["rater_2"]]
    assert [str(n) for n, _ in differ] == [r[0] for r in rows], "the items of Table S2 are not the items on which the two ratings differ in ratings.csv"
    for (n, r), row in zip(differ, rows):
        assert (r["rater_1"], r["rater_2"]) == (row[2], row[3]), f"item {n}: the PDF and ratings.csv differ"
    check = "checked against `E5/ratings.csv`: the same eight items and the same two independent ratings for each; the agreed rating is not in that file"
table = "\n".join(["| # | Item | S. S. Ali | S. I. Fatima | Agreed | Reason agreed at the meeting |", "|---|---|---|---|---|---|"] + ["| " + " | ".join(r) + " |" for r in rows])
write("S2_from_v2.md", "Table S2 (version 2 Table S2)",
      [("Version 2, Table S2 (pages 30 to 31), page text", s2_layout, True), (f"The same eight rows as a table ({check})", table, False)])

write("S4_from_v2.md", "Table S4 (version 2 Table D)", [("Version 2, Table D (page 11)", cut(pages(11, 11), "Evidence source", "separately)"), True)])
