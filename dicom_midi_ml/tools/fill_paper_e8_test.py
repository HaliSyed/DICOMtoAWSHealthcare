"""Fill the E8 Test sentences of the paper draft from the result files. No value is typed in.

Usage: python tools/fill_paper_e8_test.py messages/paper_v3_paste_ready_E8_E9_2026-12-13.md

Reads results/e8_final/e8_summary.json, results/e8_final/e8_exact_intervals.json and
results/e8_synthetic_primary/e8_summary.json. Replaces only the three paragraphs and the table cell that were
marked [MISSING: Test run]; stops if one of them is not found exactly once. Running it twice changes nothing more.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = Path(sys.argv[1])
s = json.loads((ROOT / "results/e8_final/e8_summary.json").read_text(encoding="utf-8"))
x = json.loads((ROOT / "results/e8_final/e8_exact_intervals.json").read_text(encoding="utf-8"))["methods"]
syn = json.loads((ROOT / "results/e8_synthetic_primary/e8_summary.json").read_text(encoding="utf-8"))
assert s["run"]["final"] is True and s["run"]["tag"] == "v0.5.0"


def cell(c, d):
    return f"{c['held_back']:,} of {c['files']:,} ({100 * c['share']:.{d}f}%, exact 95% interval {100 * c['ci95_exact'][0]:.{d}f} to {100 * c['ci95_exact'][1]:.{d}f})"


pr = s["primary"]
met_b = "met" if pr["meets_C"] else "not met"
both = syn["primary"]["meets_X"] and pr["meets_C"]
m6, m1 = x["6"], x["1"]
plo, phi = (100 * v for v in pr["clean_share_method6_ci95_patients"])
us = m1["all"]["clean"]["held_back"] - m1["cr_dx_mg"]["clean"]["held_back"]  # clean files held back by the rule outside CR, DX, MG
c6 = m6["all"]["clean"]
para_b = (f"*Primary comparison, part (b), MIDI-B Test.* Method 6 held back {c6['held_back']:,} of {c6['files']:,} clean files ({100 * c6['share']:.2f}%; exact 95% interval {100 * c6['ci95_exact'][0]:.2f} to {100 * c6['ci95_exact'][1]:.2f}, or {plo:.2f} to {phi:.2f} resampling the {s['intervals']['patients']} patients); "
          f"method 1 held back {cell(m1['all']['clean'], 2)}. Among clean CR, DX and MG files the rate for method 6 was {cell(m6['cr_dx_mg']['clean'], 1)}, against {cell(m1['cr_dx_mg']['clean'], 1)} for method 1. "
          f"Part (b) is {met_b}: the limit is {100 * pr['C']:.0f}% of all clean Test files, and CR, DX and MG are {sum(v['files'] for v in m6['cr_dx_mg'].values())} of the {s['run']['n_scored']:,} files. "
          f"Of the {m1['all']['positives']['files']} Test files whose pixels must be hidden, method 1 held back {cell(m1['all']['positives'], 1)}, method 2 {cell(x['2']['all']['positives'], 1)}, "
          f"method 3 {cell(x['3']['all']['positives'], 1)} and method 6 {cell(x['6']['all']['positives'], 1)} (Table S-E8-3).")
para_out = ("*Outcome.* " + ("Both parts of the pre-set rule are met, so method 6 is judged better than method 1 under that rule." if both else "The pre-set rule is not met in both parts, so method 6 is not judged better than method 1 under that rule.")
            + f" The rule does not look at clean CR, DX and MG files on their own, where method 6 held back {100 * m6['cr_dx_mg']['clean']['share']:.1f}%.")
sent_lim = (f"On MIDI-B Test it held back {m6['cr_dx_mg']['clean']['held_back']} of the {m6['cr_dx_mg']['clean']['files']} clean CR, DX and MG files ({100 * m6['cr_dx_mg']['clean']['share']:.1f}%); "
            f"the other {m6['all']['clean']['held_back'] - m6['cr_dx_mg']['clean']['held_back']} clean files it held back are files the header rule already holds back.")
assert m6["all"]["clean"]["held_back"] - m6["cr_dx_mg"]["clean"]["held_back"] == us, "the clean files held back outside CR, DX and MG differ between methods 1 and 6"

t = P.read_text(encoding="utf-8").replace("\r\n", "\n")
lines = t.split("\n")
done = 0
for i, l in enumerate(lines):
    if l.startswith("*Primary comparison, part (b), MIDI-B Test.*"):
        lines[i] = para_b; done += 1
    elif l.startswith("*Outcome.*"):
        lines[i] = para_out; done += 1
    elif l.startswith("- Method 6 reads text in clean images too:"):
        head = l.split(" [MISSING: Test run")[0] if "[MISSING: Test run" in l else l.split(" On MIDI-B Test it held back")[0]
        lines[i] = head + " " + sent_lim; done += 1
    elif l.startswith("| S-E8-3 |"):
        lines[i] = "| S-E8-3 | Test counts per method with exact intervals; per modality | `docs/supplement/S-E8-3_test_counts.md`, from `results/e8_final/` |"; done += 1
assert done == 4, f"{done} of 4 places found"
P.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print(para_b); print(para_out); print(sent_lim)
