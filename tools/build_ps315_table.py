"""Build src/dicom_deid/ps315_e11.py from a saved copy of DICOM PS3.15 Annex E.

The module holds Table E.1-1 (Attribute Confidentiality Profiles) as data: one row per attribute with its Basic
Application Level Confidentiality Profile action code and the columns of the options the pipeline uses. The table is
read from the standard's own HTML page, so nothing is typed by hand.

Usage:
    save https://dicom.nema.org/medical/dicom/current/output/chtml/part15/chapter_E.html as chapter_E.html, then
    python tools/build_ps315_table.py chapter_E.html src/dicom_deid/ps315_e11.py --edition 2026e --accessed 2026-11-30
"""

import argparse
import html
import re
from html.parser import HTMLParser

TAG = re.compile(r"\(([0-9A-Fa-fx]{4}),([0-9A-Fa-fx]{4})\)")


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell, self.in_cell = [], None, [], False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.in_cell, self.cell = True, []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.row is not None and self.in_cell:
            self.row.append(re.sub(r"\s+", " ", html.unescape("".join(self.cell))).strip())
            self.in_cell = False
        elif tag == "tr" and self.row is not None and self.tables:
            self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.in_cell:
            self.cell.append(data)


def read_rows(page: str) -> list[list[str]]:
    parser = _Tables()
    parser.feed(page)
    best = max(parser.tables, key=lambda t: sum(1 for r in t if len(r) >= 15 and TAG.fullmatch(r[1] if len(r) > 1 else "")))
    return [r for r in best if len(r) >= 15 and TAG.fullmatch(r[1])]


def build(rows: list[list[str]], edition: str, accessed: str) -> str:
    fixed, patterns = [], []
    for r in rows:
        name, tag, retired, _iod, basic = r[0], r[1], r[2], r[3], r[4]
        patient_chars, modified_dates, clean_desc = r[9], r[11], r[12]
        group, element = TAG.fullmatch(tag).groups()
        entry = (name, basic, modified_dates, clean_desc, patient_chars, retired)
        if "x" in (group + element).lower():
            patterns.append((group.lower(), element.lower()) + entry)
        else:
            fixed.append((int(group + element, 16),) + entry)
    fixed.sort()
    lines = [
        '"""DICOM PS3.15 Table E.1-1, Attribute Confidentiality Profiles, as data.',
        "",
        f"Edition {edition}, read from dicom.nema.org on {accessed} by tools/build_ps315_table.py. Do not edit by hand:",
        "rebuild it with that script. Each row is",
        "    (tag, name, basic, modified_dates, clean_descriptors, patient_characteristics, retired)",
        "where `basic` is the Basic Application Level Confidentiality Profile code (X remove, Z zero-length or dummy,",
        "D dummy, U replace UID, and the combinations X/Z, X/D, X/Z/D, Z/D, X/Z/U*) and the three option columns hold",
        "the code the standard gives under the Retain Longitudinal Temporal Information Modified Dates, Clean",
        "Descriptors and Retain Patient Characteristics options (K keep, C clean, or empty).",
        '"""',
        "",
        f"EDITION = {edition!r}",
        f"ACCESSED = {accessed!r}",
        "",
        "ROWS = (",
    ]
    lines += [f"    ({t:#010x}, {n!r}, {b!r}, {m!r}, {c!r}, {p!r}, {rt!r})," for t, n, b, m, c, p, rt in fixed]
    lines += [")", "", "# Rows whose tag has wildcards (repeating groups): (group, element, name, basic, ...).",
              "PATTERN_ROWS = ("]
    lines += [f"    ({g!r}, {e!r}, {n!r}, {b!r}, {m!r}, {c!r}, {p!r}, {rt!r})," for g, e, n, b, m, c, p, rt in patterns]
    lines += [")", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page")
    ap.add_argument("out")
    ap.add_argument("--edition", required=True)
    ap.add_argument("--accessed", required=True)
    args = ap.parse_args()
    rows = read_rows(open(args.page, encoding="utf-8", errors="replace").read())
    open(args.out, "w", encoding="utf-8", newline="\n").write(build(rows, args.edition, args.accessed))
    print(f"{len(rows)} rows written to {args.out}")


if __name__ == "__main__":
    main()
