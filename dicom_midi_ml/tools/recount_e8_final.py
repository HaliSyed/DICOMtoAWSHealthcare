"""Independent recount of the E8 final figures from the per-file output of the Test run.

Usage: python tools/recount_e8_final.py [results/e8_final]

It shares no code with the runner, the record builder or the number check. It counts the decisions in
e8_files.csv.gz again, computes the exact (Clopper-Pearson) intervals itself, and compares the result with
e8_summary.json and with the text of the record page. Any difference is printed and the exit code is 1.
The per-file output holds no file name and no patient key, so the intervals over patients cannot be
recomputed here; they are checked only for being present in the page as the summary gives them.
"""
import csv
import gzip
import json
import re
import sys
from math import exp, lgamma, log
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "e8_final"
# the record prints large counts with a thousands separator (29,633); the separator is removed before text is compared
PAGE = re.sub(r"(?<=\d),(?=\d{3})", "", (ROOT / "docs" / "experiment-record" / "E8-final.md").read_text(encoding="utf-8"))
bad = 0


def yes(v):
    return v in ("1", "True")


def binom_cdf(k, n, p):
    """P(X <= k), summed in log space so that it also works for the 29,633 clean files."""
    if p <= 0: return 1.0
    if p >= 1: return 1.0 if k >= n else 0.0
    return min(1.0, sum(exp(lgamma(n + 1) - lgamma(i + 1) - lgamma(n - i + 1) + i * log(p) + (n - i) * log(1 - p)) for i in range(0, k + 1)))


def exact_interval(k, n, alpha=0.05):
    """Clopper-Pearson by bisection on the binomial tail (n is small: the files whose pixels must be hidden)."""
    def solve(f, lo, hi):
        for _ in range(200):
            mid = (lo + hi) / 2
            if f(mid): lo = mid
            else: hi = mid
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: 1 - binom_cdf(k - 1, n, p) < alpha / 2, 0.0, 1.0)
    high = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) > alpha / 2, 0.0, 1.0)
    return low, high


def check(label, ok, detail):
    global bad
    bad += not ok
    print(f"   {'same' if ok else 'DIFFERENT'}: {label} | {detail}")


with gzip.open(D / "e8_files.csv.gz", "rt", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
summ = json.loads((D / "e8_summary.json").read_text(encoding="utf-8"))
scored = [r for r in rows if not r["error"]]
leak = [r for r in scored if yes(r["leaking"])]
clean = [r for r in scored if not yes(r["leaking"])]
cdm = [r for r in clean if r["modality"] in ("CR", "DX", "MG")]
print(f"rows {len(rows)} | scored {len(scored)} | not readable {len(rows) - len(scored)} | pixels must be hidden {len(leak)} | clean {len(clean)} | clean CR, DX, MG {len(cdm)}")
run = summ["run"]
check("files, scored, not readable", (len(rows), len(scored), len(rows) - len(scored)) == (run["n_files"], run["n_scored"], run["unscored"]),
      f"summary {run['n_files']}, {run['n_scored']}, {run['unscored']}")
check("files whose pixels must be hidden", len(leak) == run["leaking_files_found"], f"summary {run['leaking_files_found']}")
check("run is final at v0.5.0", run["final"] is True and run["tag"] == "v0.5.0", f"final {run['final']} tag {run['tag']}")

for m in "1236":
    kl, kc, kd = (sum(yes(r[f"m{m}"]) for r in g) for g in (leak, clean, cdm))
    sm = summ["methods"][m]
    print(f"method {m}")
    check("pixel-text files held back", [kl, len(leak)] == sm["leaking_held_back"][:2], f"recount {kl} of {len(leak)}; summary {sm['leaking_held_back'][:2]}")
    check("clean files held back", [kc, len(clean)] == sm["clean_held_back"][:2], f"recount {kc} of {len(clean)}; summary {sm['clean_held_back'][:2]}")
    lo, hi = exact_interval(kl, len(leak)) if leak else (0.0, 1.0)
    check("exact interval", all(abs(a - b) < 5e-4 for a, b in zip((lo, hi), sm["leaking_ci95_exact"])), f"recount {100 * lo:.1f} to {100 * hi:.1f}%; summary {100 * sm['leaking_ci95_exact'][0]:.1f} to {100 * sm['leaking_ci95_exact'][1]:.1f}%")
    plo, phi = sm["clean_ci95_patients"]
    for text in (f"{kl} of {len(leak)} ({100 * lo:.1f} to {100 * hi:.1f}%)",
                 f"{kc} of {len(clean)} ({100 * kc / max(len(clean), 1):.2f}%; {100 * plo:.2f} to {100 * phi:.2f}%)",
                 f"{kd} of {len(cdm)} ({100 * kd / max(len(cdm), 1):.1f}%)"):
        check("record page", text in PAGE, f"\"{text}\"")
    elo, ehi = exact_interval(kc, len(clean))
    print(f"   for information, exact interval of the clean share (files as units; the record gives the interval over patients): {kc} of {len(clean)} = {100 * kc / len(clean):.2f}% ({100 * elo:.2f} to {100 * ehi:.2f}%)")
    if cdm:
        dlo, dhi = exact_interval(kd, len(cdm))
        print(f"   for information, clean CR, DX and MG: {kd} of {len(cdm)} = {100 * kd / len(cdm):.1f}% (exact {100 * dlo:.1f} to {100 * dhi:.1f}%)")

share6 = sum(yes(r["m6"]) for r in clean) / max(len(clean), 1)
pr = summ["primary"]
print("primary comparison, 2% part")
check("share of clean files held back by method 6", abs(share6 - pr["clean_share_method6"]) < 1e-9, f"recount {100 * share6:.3f}%; summary {100 * pr['clean_share_method6']:.3f}%")
check("2% part", (share6 <= pr["C"]) == pr["meets_C"], f"recount {'met' if share6 <= pr['C'] else 'not met'}; summary {'met' if pr['meets_C'] else 'not met'}")
check("record page states the outcome", f"The 2% part is {'met' if share6 <= pr['C'] else 'not met'}" in PAGE, "sentence in E8-final.md")
print(f"differences: {bad}")
sys.exit(1 if bad else 0)
