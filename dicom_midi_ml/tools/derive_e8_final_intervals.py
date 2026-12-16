"""Counts and exact (Clopper-Pearson) 95% intervals for the E8 final run, written as a result file.

Usage: python tools/derive_e8_final_intervals.py [results/e8_final]

Reads the per-file output of the single Test run (e8_files.csv.gz) and writes e8_exact_intervals.json beside it:
for methods 1, 2, 3 and 6, the files held back among the pixel-text files (positives) and among the clean files,
overall and for CR, DX and MG together, each with its share and exact interval (files as units).
Nothing is scored again; no Test image is read. The script stops if its counts or its intervals for the positives
differ from those the runner wrote in e8_summary.json.
"""
import csv
import gzip
import json
import sys
from math import exp, lgamma, log
from pathlib import Path

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "results" / "e8_final"


def tail_le(k, n, p):
    """P(X <= k) for a binomial(n, p), summed in log space."""
    if p <= 0: return 1.0
    if p >= 1: return 1.0 if k >= n else 0.0
    return min(1.0, sum(exp(lgamma(n + 1) - lgamma(i + 1) - lgamma(n - i + 1) + i * log(p) + (n - i) * log(1 - p)) for i in range(k + 1)))


def exact(k, n, alpha=0.05):
    if n == 0: return [None, None]
    def root(f):
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else root(lambda p: 1 - tail_le(k - 1, n, p) < alpha / 2)
    high = 1.0 if k == n else root(lambda p: tail_le(k, n, p) > alpha / 2)
    return [low, high]


yes = lambda v: v in ("1", "True")
with gzip.open(D / "e8_files.csv.gz", "rt", encoding="utf-8", newline="") as f:
    rows = [r for r in csv.DictReader(f) if not r["error"]]
summ = json.loads((D / "e8_summary.json").read_text(encoding="utf-8"))
assert summ["run"]["final"] is True and summ["run"]["tag"] == "v0.5.0"
groups = {"all": rows, "cr_dx_mg": [r for r in rows if r["modality"] in ("CR", "DX", "MG")]}
out = {"note": "Derived from e8_files.csv.gz of the single Test run by tools/derive_e8_final_intervals.py. Exact intervals are Clopper-Pearson, 95%, files as units. Nothing was scored again.",
       "run": {k: summ["run"][k] for k in ("commit", "tag", "utc_end", "n_files", "n_scored")}, "methods": {}}
for m in "1236":
    out["methods"][m] = {}
    for g, sub in groups.items():
        cell = {}
        for part, sel in (("positives", [r for r in sub if yes(r["leaking"])]), ("clean", [r for r in sub if not yes(r["leaking"])])):
            k, n = sum(yes(r[f"m{m}"]) for r in sel), len(sel)
            cell[part] = {"held_back": k, "files": n, "share": (k / n if n else None), "ci95_exact": exact(k, n)}
        out["methods"][m][g] = cell
    s = summ["methods"][m]
    a = out["methods"][m]["all"]
    assert [a["positives"]["held_back"], a["positives"]["files"]] == s["leaking_held_back"][:2] and [a["clean"]["held_back"], a["clean"]["files"]] == s["clean_held_back"][:2], f"counts differ from the summary, method {m}"
    assert all(abs(x - y) < 1e-6 for x, y in zip(a["positives"]["ci95_exact"], s["leaking_ci95_exact"])), f"exact interval of the positives differs from the summary, method {m}"
(D / "e8_exact_intervals.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
for m in "1236":
    for g in groups:
        for part in ("positives", "clean"):
            c = out["methods"][m][g][part]
            print(f"method {m} | {g:8} | {part:9} | {c['held_back']} of {c['files']} = {100 * c['share']:.2f}% ({100 * c['ci95_exact'][0]:.2f} to {100 * c['ci95_exact'][1]:.2f}%)")
