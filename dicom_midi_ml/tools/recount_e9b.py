"""Independent recount of the E9b result file. Uses no code of the runner and of the package, reads no image.

Usage: python tools/recount_e9b.py [results/e9b/e9b_result.json] [results/e9_prerun_facts.json]

The result file holds no per-subject value (by design), so the recount checks every figure that can be checked
from what is stored:
  1. the baseline MAE equals the pre-run figure (14.47 years, written before training) to two decimals, and the
     baseline fold MAEs equal the pre-run fold MAEs;
  2. the pooled MAE under exact labels equals the fold MAEs averaged with the fold sizes (488 split 98, 98, 98, 97, 97
     by the pre-set five folds), and the same for the baseline;
  3. the improvement equals baseline MAE minus model MAE, and lies inside its own interval;
  4. pass or fail is re-derived from the rule as written in addendum 3.11 (MAE at most 10.0 years, interval of the
     improvement above 0) and compared with the stored verdict;
  5. if the label comparison was run: each paired difference equals the difference of the two pooled MAEs and lies
     inside its interval, and "spans zero" matches the interval.
Prints one line per check and the number of differences; exit code 1 if any.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "results/e9b/e9b_result.json").read_text(encoding="utf-8"))
F = json.loads(Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "results/e9_prerun_facts.json").read_text(encoding="utf-8"))
diffs = 0


def check(name, ok, detail):
    global diffs
    diffs += not ok
    print(f"{'same' if ok else 'DIFFERENT'} | {name} | {detail}")


s = R["sanity_check"]
n = R["data"]["n_subjects"]
k = 5
sizes = [n // k + (1 if i < n % k else 0) for i in range(k)]  # how an even split of n into k parts falls
fm, fb = R["for_information_not_in_the_rule"]["fold_mae_exact_labels"], R["for_information_not_in_the_rule"]["fold_mae_baseline"]
check("subjects", n == F["n_used"] == 488, f"{n} in the result, {F['n_used']} in the pre-run facts")
check("baseline MAE against the pre-run figure", round(s["mae_baseline"], 2) == F["baseline_pooled_mae"], f"{s['mae_baseline']:.4f} against {F['baseline_pooled_mae']}")
check("baseline fold MAEs against the pre-run figures", [round(x, 2) for x in fb] == F["baseline_fold_mae"], f"{[round(x, 2) for x in fb]} against {F['baseline_fold_mae']}")
wm = sum(a * b for a, b in zip(fm, sizes)) / n
wb = sum(a * b for a, b in zip(fb, sizes)) / n
check("pooled MAE equals the size-weighted fold MAEs", abs(wm - s["mae_exact_labels"]) < 1e-6, f"{wm:.6f} against {s['mae_exact_labels']:.6f} (fold sizes {sizes})")
check("baseline MAE equals the size-weighted fold MAEs", abs(wb - s["mae_baseline"]) < 1e-6, f"{wb:.6f} against {s['mae_baseline']:.6f}")
gain = s["mae_baseline"] - s["mae_exact_labels"]
lo, hi = s["improvement_ci95"]
check("improvement equals baseline minus model", abs(gain - s["improvement_over_baseline"]) < 1e-9, f"{gain:.6f} against {s['improvement_over_baseline']:.6f}")
check("improvement inside its own interval", lo <= gain <= hi, f"{gain:.4f} in [{lo:.4f}, {hi:.4f}]")
bar = 10.0
verdict = s["mae_exact_labels"] <= bar and lo > 0
check("MAE bar is the pre-set 10.0", s["mae_bar"] == bar, f"{s['mae_bar']}")
check("pass or fail re-derived from the written rule", verdict == s["passed"] and (s["mae_exact_labels"] <= bar) == s["meets_mae_bar"] and (lo > 0) == s["interval_above_zero"],
      f"re-derived {'PASS' if verdict else 'FAIL'}, stored {'PASS' if s['passed'] else 'FAIL'}")
lc = R.get("label_comparison")
if lc:
    for key, d in lc["paired_differences"].items():
        a, b = key.split("_minus_")
        dd = lc["mae"][a] - lc["mae"][b]
        l2, h2 = d["ci95"]
        check(f"{key}: difference of the pooled MAEs", abs(dd - d["difference"]) < 1e-9, f"{dd:.6f} against {d['difference']:.6f}")
        check(f"{key}: inside its interval, spans-zero flag", l2 <= dd <= h2 and d["spans_zero"] == (l2 <= 0 <= h2), f"[{l2:.4f}, {h2:.4f}], spans zero {d['spans_zero']}")
    check("exact-label MAE same in both parts", abs(lc["mae"]["exact"] - s["mae_exact_labels"]) < 1e-9, f"{lc['mae']['exact']:.6f}")
else:
    check("label comparison absent only if the check failed", not s["passed"], "not run" + ("" if not s["passed"] else " although the check passed"))
print(f"differences: {diffs}")
sys.exit(1 if diffs else 0)
