"""Independent recount of the headline figures of E1 to E7 from the official result files.

Usage: python tools/recount_e1_e7.py <study official results folder>

It shares no code with build_experiment_record.py or check_numbers.py. Where the result folder holds
finer rows than the headline (per category, per modality, per plant, per rating, per timed run), the
headline is counted again from those rows. Each figure is then looked for, as text, in the record page.
"""
import csv
import json
import statistics
import sys
from pathlib import Path

S = Path(sys.argv[1])
REC = Path(__file__).resolve().parent.parent / "docs" / "experiment-record"
bad = 0


def rows(p):
    with open(S / p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def n(x):
    return f"{x:,}"


def report(exp, page, figures, notes=()):
    """figures: strings that must appear in the record page."""
    global bad
    text = (REC / page).read_text(encoding="utf-8")
    print(f"{exp}")
    for f in figures:
        ok = f in text
        bad += not ok
        print(f"   {'same' if ok else 'DIFFERENT'}: record page has \"{f}\"" if ok else f"   DIFFERENT: recount gives \"{f}\", not found in {page}")
    for x in notes:
        print(f"   note: {x}")


# E1: the All row, and again as the sum of the three top-level groups
e1 = rows("E1/test/scores.csv")
allr = next(r for r in e1 if r["category"] == "All")
top = [r for r in e1 if "/" not in r["category"] and r["category"] != "All"]
ps, ts = sum(int(r["passed"]) for r in top), sum(int(r["total"]) for r in top)
notes = [f"sum of groups {[r['category'] for r in top]}: {n(ps)} of {n(ts)}; All row: {n(int(allr['passed']))} of {n(int(allr['total']))}"]
if (ps, ts) != (int(allr["passed"]), int(allr["total"])):
    bad += 1; notes.append("GROUP SUM DIFFERS FROM THE ALL ROW")
report("E1", "E1.md", [f"{n(ps)} of {n(ts)}", f"{100 * ps / ts:.1f}%"], notes)

# E2(a): the ALL row, and the leaking count again from the detail file
e2a = next(r for r in rows("E2a/test/leak_capture.csv") if r["category"] == "ALL")
det = json.loads((S / "E2a/test/leak_capture_detail.json").read_text(encoding="utf-8"))
notes = [f"detail file: files_leaking {det.get('files_leaking')}, files_not_leaking {det.get('files_not_leaking')}"]
if str(det.get("files_leaking")) != e2a["leaking_files"]:
    bad += 1; notes.append("DETAIL FILE DIFFERS FROM THE ALL ROW")
q, L = int(e2a["quarantined"]), int(e2a["leaking_files"])
report("E2(a)", "E2a.md", [f"Of {n(L)} leaking files, {n(q)}", f"{100 * q / L:.1f}%"], notes)

# E2(b): counted from the list of plants
pl = rows("E2b/plants.csv")
det_n = sum(r["detected"] == "True" for r in pl)
fp = next(r for r in rows("E2b/sensitivity.csv") if r["location"].startswith("false_positive"))
report("E2(b)", "E2b.md", [f"{det_n} of {len(pl)} planted", f"{fp['detected']} of {fp['planted']}"],
       ["plants counted one by one; the no-plant figure has no finer file and is read from the summary"])

# E3: summary file only
e3 = json.loads((S / "E3/linkage.json").read_text(encoding="utf-8"))["basic"]
report("E3", "E3.md", [f"{e3['patients']} patients", f"linkage rate {100 * e3['patients_with_one_token'] / e3['patients']:.2f}%",
                       f"token collisions {e3['token_collisions']}", f"{e3['intervals_checked']} intervals checked, {e3['intervals_changed']} changed",
                       f"maximum interval error {e3['max_interval_error_days']} days"], ["no finer file in the result folder; read from the summary"])

# E4: the sum of the per-modality rows, against the ALL row
e4 = [r for r in rows("E4/test/quarantine.csv") if r["reason"] == "any"]
mod = [r for r in e4 if not r["modality"].startswith("ALL")]
qa, ta = sum(int(r["quarantined"]) for r in mod), sum(int(r["total"]) for r in mod)
allr = next(r for r in e4 if r["modality"] == "ALL")
notes = [f"sum of {len(mod)} modality rows: {n(qa)} of {n(ta)}; ALL row: {n(int(allr['quarantined']))} of {n(int(allr['total']))}"]
if (qa, ta) != (int(allr["quarantined"]), int(allr["total"])):
    bad += 1; notes.append("MODALITY SUM DIFFERS FROM THE ALL ROW")
report("E4", "E4.md", [f"Across {len(mod)} modalities, {n(qa)} of {n(ta)} files"], notes)

# E5: counted from the ratings, kappa computed here
ra = rows("E5/ratings.csv")
a, b = [r["rater_1"] for r in ra], [r["rater_2"] for r in ra]
agree = sum(x == y for x, y in zip(a, b)); N = len(ra)
pe = sum((a.count(k) / N) * (b.count(k) / N) for k in set(a) | set(b))
kappa = (agree / N - pe) / (1 - pe)
report("E5", "E5.md", [f"{agree} of {N} items agreed", f"kappa {kappa:.2f}"], ["agreement and kappa computed from the ratings; the interval is a bootstrap and is not recomputed"])

# E6: median, minimum and maximum of the measured runs
tm = [float(r["files_per_s"]) for r in rows("E6/timing.csv") if r["warmup"] == "False"]
report("E6", "E6.md", [f"{statistics.median(tm):.1f} files per second (range {min(tm):.1f} to {max(tm):.1f}) over {len(tm)} measured runs"])

# E7: summary file only
e7 = {r["profile"]: r for r in rows("E7/uniqueness.csv")}
f7 = [f"{e7[p]['unique_k1']} of {e7[p]['records']} ({100 * int(e7[p]['unique_k1']) / int(e7[p]['records']):.1f}%)" for p in ("basic", "utility")]
report("E7", "E7.md", f7, ["no finer file in the result folder; read from the summary"])

print(f"differences: {bad}")
sys.exit(1 if bad else 0)
