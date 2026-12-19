"""Diagnostic only (founder decision 11 Dec 2026): which synthetic LEAKING files does method 3 miss, and why. Synthetic set only; no thresholds or rules change.
Usage: python diagnose_missed.py <collected.json> <manifest.json> <diag_sizes.json> <threshold> <out.json>
Rows of collected.json are in sorted file-name order, so the leaking rows map to leaking_0000 onwards."""
import json, sys, collections
sys.path.insert(0, "src")
from dicom_midi_ml.matching import matches

coll, man, sizes, thr, out = sys.argv[1:6]; thr = float(thr)
rows = json.load(open(coll)); manifest = {m["file"]: m for m in json.load(open(man))["rows"]}
dims = {n: (r, c, m) for n, r, c, m in json.load(open(sizes))}
files = sorted(n for n in dims)  # same order as rglob on sorted names
assert len(files) == len(rows), (len(files), len(rows))
tab = collections.defaultdict(lambda: collections.Counter())
for n, r in zip(files, rows):
    if not n.startswith("leaking_"):
        continue
    m = manifest[n]; R, C, mod = dims[n]
    words = [w for w, c in r["words"] if c >= thr]
    read_any = bool(words); matched = matches(words, r["ids"])
    outcome = "held back" if matched else ("text read but no match" if read_any else "no text read")
    big = "long side >= 2000 px" if max(R, C) >= 2000 else "long side < 2000 px"
    for key, val in (("kind", m["kind"]), ("text size px", m["size_px"]), ("image size", big), ("modality", mod), ("contrast", m["contrast"])):
        tab[key][(str(val), outcome)] += 1
res = {k: {f"{v} | {o}": c for (v, o), c in sorted(cnt.items())} for k, cnt in tab.items()}
json.dump(res, open(out, "w"), indent=1)
for k, cnt in tab.items():
    print("==", k)
    vals = sorted({v for v, _ in cnt})
    for v in vals:
        a, b, c = (cnt[(v, o)] for o in ("held back", "text read but no match", "no text read"))
        print(f"  {v:22s} n={a+b+c:4d}  held back {a:4d}  read but no match {b:4d}  no text read {c:4d}  ({100*a/(a+b+c):.0f}% held back)")
