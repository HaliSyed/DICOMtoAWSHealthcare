"""Method 3 matcher for E8 (addendum 2.3): does text read from the pixels match an identifier in the file's own header?

Same rule as the verifier (dicom_deid.verify): identifiers of 5 or more characters match as a case-insensitive substring; shorter ones only as a whole token.
Dates: header dates are YYYYMMDD; dates read from pixels (dd.mm.yyyy, mm.dd.yyyy, yyyy-mm-dd, yyyy/mm/dd) are converted before matching, trying both day-first and month-first
for the dotted and slashed forms.
"""

from __future__ import annotations

import re

MIN_LEN = 5
_DATE = re.compile(r"(?<!\d)(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})(?!\d)")


def _valid(y: int, m: int, d: int) -> str | None:
    if 1900 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31:
        return f"{y:04d}{m:02d}{d:02d}"
    return None


def dates_in(text: str) -> set[str]:
    """All YYYYMMDD dates that a date-looking string in `text` can mean."""
    out: set[str] = set()
    for a, b, c in _DATE.findall(text):
        a_, b_, c_ = int(a), int(b), int(c)
        if len(a) == 4:  # yyyy-mm-dd
            v = _valid(a_, b_, c_)
            if v:
                out.add(v)
        elif len(c) == 4:  # dd.mm.yyyy or mm.dd.yyyy: both readings are tried
            for m_, d_ in ((b_, a_), (a_, b_)):
                v = _valid(c_, m_, d_)
                if v:
                    out.add(v)
    return out


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def matches(texts: list[str], ids: list[str]) -> bool:
    """Revision 1 (Deviation 15): case and punctuation are ignored, and a name written as FAMILY^GIVEN is also tried as its parts.

    Identifiers of 5 or more characters match as a substring of the text with all punctuation and spaces removed; shorter ones only as a whole
    token of the text split at punctuation and spaces. Dates are handled as before. The rule is general and not tuned to any file.
    """
    blob = " ".join(texts)
    low = blob.lower()
    flat = _alnum(blob)
    tokens = set(t for t in re.split(r"[^a-z0-9]+", low) if t)
    dates = dates_in(blob)
    candidates: list[str] = []
    for i in ids:
        candidates.append(i)
        candidates.extend(p for p in re.split(r"[\^\s,]+", i) if p)
    for i in candidates:
        il = _alnum(i)
        if not il:
            continue
        if re.fullmatch(r"\d{8}", il) and il in dates:
            return True
        if len(il) >= MIN_LEN:
            if il in flat:
                return True
        elif il in tokens:
            return True
    return False
