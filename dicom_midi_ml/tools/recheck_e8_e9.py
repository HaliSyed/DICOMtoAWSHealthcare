"""Second check of the E8 and E9b result files (addendum section 4). Needs no server and no data.

It recomputes the derived figures in each result file from the counts in the same file, with its own arithmetic
(standard library only; it does not import the project's statistics code), and checks that the flags follow from the
figures and the frozen values. It cannot check that the counts themselves are right; for E8 it recounts them only if the
per-file output is given. `tools/check_numbers.py` is the other half: it checks that printed numbers match the files.

Usage: python tools/recheck_e8_e9.py [--e8 <e8_summary.json> ...] [--e8-files <e8_files.csv.gz>] [--e9b <result.json>]
                                     [--write docs/review_E8_E9.md]
With no --e8 it checks every results/**/e8_summary.json. Files that do not exist yet are reported as "not present".
Exit code 1 if any check fails; every failure is listed.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
X_POINTS, C_MAX, THRESHOLD, DETECTOR = 20.0, 0.02, 0.3, "docTR"       # frozen values, addendum 2.5.2 and 2.7
MAE_BAR, N_E9B, SEED_E9B, FOLDS_E9B = 10.0, 488, 20261211, 5          # addendum 3.11


class Checks:
    def __init__(self):
        self.rows: list[tuple[str, str, str, str]] = []   # (file, check, outcome, detail)

    def add(self, file: str, name: str, ok: bool, detail: str = ""):
        self.rows.append((file, name, "ok" if ok else "FAIL", detail))

    def note(self, file: str, name: str, detail: str):
        self.rows.append((file, name, "not checked", detail))

    @property
    def failures(self):
        return [r for r in self.rows if r[2] == "FAIL"]


def close(a, b, tol=1e-9) -> bool:
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return abs(float(a) - float(b)) <= tol


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def exact(k: int, n: int, level: float = 0.95):
    """Clopper-Pearson interval by bisection on the binomial tail (standard library only)."""
    if n == 0:
        return (float("nan"), float("nan"))
    a = (1 - level) / 2
    tail = lambda p, lo_k: sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(lo_k, n + 1))   # P(X >= lo_k)

    def solve(f, target):   # f increasing in p
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) < target else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: tail(p, k), a)
    high = 1.0 if k == n else solve(lambda p: tail(p, k + 1), 1 - a)
    return (low, high)


def check_e8_summary(path: Path, c: Checks, rel: str):
    s = json.loads(path.read_text(encoding="utf-8"))
    m, p, run = s["methods"], s["primary"], s.get("run", {})
    bad_counts, bad_wilson = [], []
    for key, v in m.items():
        for side in ("leaking_held_back", "clean_held_back"):
            k, n, ci = v[side]
            if not (0 <= k <= n):
                bad_counts.append(f"method {key} {side}")
            lo, hi = wilson(k, n)
            if not (close(lo, ci[0]) and close(hi, ci[1])):
                bad_wilson.append(f"method {key} {side}")
    c.add(rel, "counts are between 0 and the number of files", not bad_counts, "; ".join(bad_counts))
    c.add(rel, "Wilson 95% intervals recomputed from the counts", not bad_wilson, "; ".join(bad_wilson))
    if any("leaking_ci95_exact" in v for v in m.values()):
        bad_exact = [key for key, v in m.items() if not all(close(x, y, 1e-6) for x, y in zip(exact(*v["leaking_held_back"][:2]), v["leaking_ci95_exact"]))]
        c.add(rel, "exact intervals for the leaking counts recomputed", not bad_exact, "methods " + ", ".join(bad_exact) if bad_exact else "")
        bad_boot = [f"method {key} {side}" for key, v in m.items() for side in ("leaking", "clean") if v[f"{side}_held_back"][1]
                    and not (v[f"{side}_ci95_patients"][0] - 1e-9 <= v[f"{side}_held_back"][0] / v[f"{side}_held_back"][1] <= v[f"{side}_ci95_patients"][1] + 1e-9)]
        c.add(rel, "each patient interval contains its share", not bad_boot, "; ".join(bad_boot))
        iv = s.get("intervals", {})
        c.add(rel, "intervals resample patients, 2000 resamples", "patients" in str(iv.get("ci95", "")) and iv.get("resamples") == 2000, str(iv.get("ci95", "")))
    for side in ("leaking_held_back", "clean_held_back"):
        ns = {v[side][1] for v in m.values() if v[side][1] > 0}
        c.add(rel, f"every scored method uses the same number of files ({side.split('_')[0]})", len(ns) <= 1, f"n = {sorted(ns)}")
    empty = [k for k, v in m.items() if v["leaking_held_back"][1] == 0 and v["clean_held_back"][1] == 0]
    if empty:
        c.note(rel, "methods with no decisions", "methods " + ", ".join(empty) + " are empty in this file")
    k1, n1, _ = m["1"]["leaking_held_back"]; k6, n6, _ = m["6"]["leaking_held_back"]
    c1, _, _ = m["1"]["clean_held_back"]; c6, nc6, _ = m["6"]["clean_held_back"]
    diff = 100.0 * (k6 - k1) / n1 if n1 and n1 == n6 else float("nan")
    share = c6 / nc6 if nc6 else float("nan")
    c.add(rel, "difference in points (method 6 minus method 1) recomputed", close(diff, p["diff_points"], 1e-6), f"{diff:.4f} against {p['diff_points']:.4f}")
    c.add(rel, "clean share held back by method 6 recomputed", close(share, p["clean_share_method6"]), f"{share:.6f} against {p['clean_share_method6']:.6f}")
    lo, hi = p["ci95"]
    c.add(rel, "interval of the difference contains the difference", bool(lo <= p["diff_points"] <= hi), f"[{lo:.2f}, {hi:.2f}]")
    c.add(rel, "X and C are the frozen values", close(p["X"], X_POINTS) and close(p["C"], C_MAX), f"X {p['X']}, C {p['C']}")
    c.add(rel, "X flag follows from the figures", p["meets_X"] == bool(diff >= X_POINTS and lo > 0), f"stored {p['meets_X']}")
    c.add(rel, "C flag follows from the figures", p["meets_C"] == bool(share <= C_MAX), f"stored {p['meets_C']}")
    c.add(rel, "overall flag is X and C together", p["method6_better"] == (p["meets_X"] and p["meets_C"]), f"stored {p['method6_better']}")
    c.add(rel, "method 6 holds back at least what method 1 does", k6 >= k1 and c6 >= c1, f"leaking {k6} and {k1}, clean {c6} and {c1}")
    k2, k3 = m["2"]["leaking_held_back"][0], m["3"]["leaking_held_back"][0]
    c.add(rel, "method 2 holds back at least what method 3 does", k2 >= k3 and m["2"]["clean_held_back"][0] >= m["3"]["clean_held_back"][0], f"leaking {k2} and {k3}")
    if run:
        c.add(rel, "files scored plus unscored equals files read", run["n_scored"] + run["unscored"] == run["n_files"], f"{run['n_scored']} + {run['unscored']} against {run['n_files']}")
        c.add(rel, "leaking plus clean equals files scored", n1 + m["1"]["clean_held_back"][1] == run["n_scored"], f"{n1} + {m['1']['clean_held_back'][1]} against {run['n_scored']}")
        cfg = run.get("config", {})
        c.add(rel, "detector and confidence threshold are the frozen ones", cfg.get("detector") == DETECTOR and close(cfg.get("confidence", -1), THRESHOLD), str(cfg))
    return s


def check_e8_files(path: Path, summary: dict, c: Checks, rel: str):
    """Recount from the per-file output."""
    rows = [r for r in csv.DictReader(gzip.open(path, "rt", newline="")) if not r.get("error")]
    bad = []
    for key, v in summary["methods"].items():
        for side, flag in (("leaking_held_back", "1"), ("clean_held_back", "0")):
            vals = [r[f"m{key}"] for r in rows if r["leaking"] == flag and r.get(f"m{key}", "") != ""]
            if [sum(x == "1" for x in vals), len(vals)] != v[side][:2]:
                bad.append(f"method {key} {side}")
    c.add(rel, "counts in the summary recounted from the per-file output", not bad, "; ".join(bad))
    if "intervals" in summary:
        c.note(rel, "interval of the difference", "resamples patients; the per-file output has no patient key by design, so it cannot be redone here")
    d = [int(r["m6"]) - int(r["m1"]) for r in rows if r["leaking"] == "1"]
    if d:
        c.add(rel, "difference in points recomputed from the per-file output", close(100.0 * sum(d) / len(d), summary["primary"]["diff_points"], 1e-6))


def check_tuning(path: Path, c: Checks, rel: str):
    t = json.loads(path.read_text(encoding="utf-8"))
    table = t["table"]
    bad = [str(r["threshold"]) for r in table if not close(r["leaking_share"], r["method3_held"]["leaking"] / r["n"]["leaking"])]
    c.add(rel, "leaking share recomputed from the counts at every threshold", not bad, "thresholds " + ", ".join(bad) if bad else "")
    c.add(rel, "frozen threshold 0.3 is in the table", any(close(r["threshold"], THRESHOLD) for r in table))
    with_c = "<= 2%" in t["rule"]   # the first tuning rule had no limit on clean files; the revised one has
    meets = [r["threshold"] for r in table if r["leaking_share"] >= 0.99 and (not with_c or r["clean_held"] / r["n"]["clean"] <= C_MAX)]
    c.add(rel, "the chosen threshold follows from the 99% rule", (t["chosen"] is None) == (not meets), f"chosen {t['chosen']}, thresholds meeting the rule: {meets or 'none'}")
    if "best_leaking_share_within_C" in t:
        best = max(r["leaking_share"] for r in table if r["clean_held"] / r["n"]["clean"] <= C_MAX)
        c.add(rel, "best leaking share within C recomputed", close(best, t["best_leaking_share_within_C"]), f"{best:.4f}")


def check_prerun(path: Path, c: Checks, rel: str):
    f = json.loads(path.read_text(encoding="utf-8"))
    c.add(rel, "subjects used is 488", f["n_used"] == N_E9B, str(f["n_used"]))
    c.add(rel, "total minus development subjects equals subjects used", f["n_total_with_age_and_T1"] - f["development_removed"] == f["n_used"])
    c.add(rel, "scanner counts add up to subjects used", sum(f["per_scanner"].values()) == f["n_used"], str(f["per_scanner"]))
    sizes = [f["n_used"] // FOLDS_E9B + (i < f["n_used"] % FOLDS_E9B) for i in range(FOLDS_E9B)]
    pooled = sum(s * v for s, v in zip(sizes, f["baseline_fold_mae"])) / f["n_used"]
    c.add(rel, "pooled baseline equals the size-weighted mean of the fold values (to rounding)", abs(pooled - f["baseline_pooled_mae"]) <= 0.011, f"{pooled:.3f} against {f['baseline_pooled_mae']}")
    return f


def longest_list(o) -> int:
    if isinstance(o, dict):
        return max([longest_list(v) for v in o.values()] + [0])
    if isinstance(o, list):
        return max([len(o)] + [longest_list(v) for v in o])
    return 0


def check_e9b(path: Path, prerun: dict | None, c: Checks, rel: str):
    r = json.loads(path.read_text(encoding="utf-8"))
    s = r["sanity_check"]
    lo, hi = s["improvement_ci95"]
    c.add(rel, "improvement equals baseline MAE minus model MAE", close(s["improvement_over_baseline"], s["mae_baseline"] - s["mae_exact_labels"], 1e-6))
    c.add(rel, "interval of the improvement contains the improvement", bool(lo <= s["improvement_over_baseline"] <= hi), f"[{lo:.2f}, {hi:.2f}]")
    c.add(rel, "MAE bar is the frozen 10.0 years", close(s["mae_bar"], MAE_BAR))
    c.add(rel, "MAE flag follows from the figures", s["meets_mae_bar"] == bool(s["mae_exact_labels"] <= MAE_BAR), f"MAE {s['mae_exact_labels']:.2f}")
    c.add(rel, "interval flag follows from the figures", s["interval_above_zero"] == bool(lo > 0))
    c.add(rel, "sanity check is the two conditions together and nothing else", s["passed"] == (s["meets_mae_bar"] and s["interval_above_zero"]), f"stored {s['passed']}")
    lc = r["label_comparison"]
    c.add(rel, "label comparison is present only if the sanity check passed", (lc is not None) == bool(s["passed"]))
    if lc:
        bad = []
        for name, d in lc["paired_differences"].items():
            a, b = name.split("_minus_")
            if not close(d["difference"], lc["mae"][a] - lc["mae"][b], 1e-6) or d["spans_zero"] != bool(d["ci95"][0] <= 0 <= d["ci95"][1]):
                bad.append(name)
        c.add(rel, "label differences and their zero flags recomputed", not bad, "; ".join(bad))
        c.add(rel, "exact-label MAE is the same in both parts", close(lc["mae"]["exact"], s["mae_exact_labels"], 1e-9))
    d = r["data"]
    c.add(rel, "subjects is 488 and scanner counts add up", d["n_subjects"] == N_E9B and sum(d["per_scanner"].values()) == N_E9B, str(d["per_scanner"]))
    st = r.get("settings", {})
    c.add(rel, "seed and fold count are the frozen ones", st.get("seed") == SEED_E9B and st.get("folds") == FOLDS_E9B, f"seed {st.get('seed')}, folds {st.get('folds')}")
    c.add(rel, "no per-subject values in the file", longest_list(r) < 50, f"longest list has {longest_list(r)} items")
    if prerun:
        c.add(rel, "scanner counts equal the pre-run facts", d["per_scanner"] == prerun["per_scanner"])
        c.add(rel, "baseline on recorded ages equals the pre-run baseline", abs(d["baseline_mae_on_recorded_ages_same_folds"] - prerun["baseline_pooled_mae"]) <= 0.006,
              f"{d['baseline_mae_on_recorded_ages_same_folds']:.3f} against {prerun['baseline_pooled_mae']}")


def check_costs(path: Path, c: Checks, rel: str):
    k = json.loads(path.read_text(encoding="utf-8"))
    for col, total in (("list", "total_list"), ("planning", "total_planning")):
        s = sum(v[col] for v in k["items"].values())
        c.add(rel, f"{col} total equals the sum of the items", close(s, k[total], 0.005), f"{s:.2f} against {k[total]}")


def report(c: Checks, commit: str) -> str:
    out = ["# Review of the E8 and E9b result files", "",
           f"Written by `tools/recheck_e8_e9.py` on {datetime.now(timezone.utc).strftime('%d %b %Y')} at commit {commit}.", "",
           "What this is: each derived figure and each flag in the result files is recomputed from the counts in the same file, with separate arithmetic, and compared with the frozen values. What it is not: it does not check that the counts are right (unless the per-file output is given), it does not read images or the answer key, and it is not a review by a person.", "",
           f"Result: {len(c.rows) - len(c.failures)} of {len(c.rows)} lines without a failure; {len(c.failures)} failed.", "",
           "| File | Check | Outcome | Detail |", "|---|---|---|---|"]
    out += [f"| `{f}` | {n} | {o} | {d} |" for f, n, o, d in c.rows]
    return "\n".join(out) + "\n"


def run(root: Path, e8: list[Path] | None = None, e8_files: Path | None = None, e9b: Path | None = None) -> Checks:
    c = Checks()
    rel = lambda p: p.resolve().relative_to(root.resolve()).as_posix() if p.resolve().is_relative_to(root.resolve()) else p.name
    summaries = e8 if e8 else sorted((root / "results").rglob("e8_summary.json"))
    last = None
    for p in summaries:
        last = check_e8_summary(p, c, rel(p))
    if not any(json.loads(p.read_text(encoding="utf-8")).get("run", {}).get("final") for p in summaries):
        c.note("E8 final result", "not present", "the Test run has not been made")
    if e8_files and last is not None:
        check_e8_files(e8_files, last, c, rel(e8_files))
    for p in sorted((root / "results").rglob("tuning.json")):
        check_tuning(p, c, rel(p))
    pre = root / "results" / "e9_prerun_facts.json"
    prerun = check_prerun(pre, c, rel(pre)) if pre.exists() else None
    if e9b and e9b.exists():
        check_e9b(e9b, prerun, c, rel(e9b))
    else:
        c.note("E9b result", "not present", "E9b has not been run")
    costs = root / "results" / "costs.json"
    if costs.exists():
        check_costs(costs, c, rel(costs))
    return c


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--e8", nargs="*"); ap.add_argument("--e8-files"); ap.add_argument("--e9b", default=str(ROOT / "results" / "e9b_final.json"))
    ap.add_argument("--write")
    a = ap.parse_args()
    checks = run(ROOT, [Path(p) for p in a.e8] if a.e8 else None, Path(a.e8_files) if a.e8_files else None, Path(a.e9b))
    for f, n, o, d in checks.rows:
        print(f"{o:11s} {f}: {n}" + (f" ({d})" if d else ""))
    print(f"{len(checks.failures)} failed of {len(checks.rows)}")
    if a.write:
        try:
            commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "unknown"
        except OSError:
            commit = "unknown"
        Path(a.write).write_text(report(checks, commit), encoding="utf-8")
    sys.exit(1 if checks.failures else 0)
