"""E8 decision rules and measures (addendum 2.3 and 2.6). Pure functions, no I/O, so they can be tested without images.

Methods: 1 rule (v0.3.0 header rule); 2 any text found; 3 text matches a header identifier; 4 Presidio; 5 AWS pipeline;
6 rule, or detector finds any text in CR, DX or MG.
"""
from __future__ import annotations

import math

import numpy as np

from .matching import matches

BLIND_MODALITIES = ("CR", "DX", "MG")
X_POINTS = 20.0   # confirmed by the authors, 10 Dec 2026
C_MAX = 0.02      # confirmed by the authors, 10 Dec 2026
BOOT_SEED = 20261211
BOOT_RESAMPLES = 2000


def decide(rule_flag: bool, modality: str, texts: list[str], header_ids: list[str], presidio_flag: bool | None = None, aws_flag: bool | None = None) -> dict[int, bool | None]:
    any_text = bool(texts)
    return {
        1: bool(rule_flag),
        2: any_text,
        3: matches(texts, header_ids),
        4: presidio_flag,
        5: aws_flag,
        6: bool(rule_flag) or (modality in BLIND_MODALITIES and any_text),
    }


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def exact_interval(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact (Clopper-Pearson) interval for k of n, as addendum 2.1 asks for the MIDI-B positives."""
    if n == 0:
        return (float("nan"), float("nan"))
    from scipy.stats import beta
    a = (1 - level) / 2
    lo = 0.0 if k == 0 else float(beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a, k + 1, n - k))
    return (lo, hi)


def _percentiles(values: np.ndarray) -> list[float]:
    values = values[~np.isnan(values)]
    if not len(values):
        return [float("nan"), float("nan")]
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def summarise(rows: list[dict]) -> dict:
    """rows: {"leaking": bool, "patient": key, "decisions": {method: bool|None}}.

    Returns per-method counts and the primary comparison. Bootstrap intervals resample patients (addendum 1): 2,000 resamples,
    fixed seed, percentile method; every file of a drawn patient goes into the resample. The patient key is used here only and
    is not written anywhere. The third item of each count list is a Wilson interval over files, kept for comparison with earlier files.
    """
    if any(r.get("patient") in (None, "") for r in rows):
        raise ValueError("every row needs a patient key: intervals resample patients (addendum 1)")
    out: dict = {"methods": {}}
    pos = [r for r in rows if r["leaking"]]
    neg = [r for r in rows if not r["leaking"]]
    patients = sorted({str(r["patient"]) for r in rows}); where = {p: i for i, p in enumerate(patients)}
    n_pat = len(patients)
    rng = np.random.default_rng(BOOT_SEED)
    draws = rng.integers(0, n_pat, (BOOT_RESAMPLES, n_pat)) if n_pat else np.zeros((0, 0), dtype=int)

    def per_patient(group: list[dict], value) -> tuple[np.ndarray, np.ndarray]:
        """Sum of value(row) and number of rows with a value, per patient."""
        k, n = np.zeros(n_pat), np.zeros(n_pat)
        for r in group:
            v = value(r)
            if v is not None:
                k[where[str(r["patient"])]] += float(v); n[where[str(r["patient"])]] += 1
        return k, n

    def boot(k: np.ndarray, n: np.ndarray) -> np.ndarray:
        if not n_pat:
            return np.array([])
        den = n[draws].sum(axis=1)
        return np.divide(k[draws].sum(axis=1), den, out=np.full(len(den), np.nan), where=den > 0)

    for m in range(1, 7):
        entry = {}
        for name, group in (("leaking", pos), ("clean", neg)):
            k, n = per_patient(group, lambda r: r["decisions"].get(m))
            kk, nn = int(k.sum()), int(n.sum())
            entry[f"{name}_held_back"] = [kk, nn, wilson(kk, nn)]
            entry[f"{name}_ci95_patients"] = _percentiles(boot(k, n))
        entry["leaking_ci95_exact"] = list(exact_interval(*entry["leaking_held_back"][:2]))
        out["methods"][m] = entry
    dk, dn = per_patient(pos, lambda r: float(r["decisions"][6]) - float(r["decisions"][1]))
    diff = float(dk.sum() / dn.sum() * 100) if dn.sum() else float("nan")
    diffs = boot(dk, dn) * 100
    lo, hi = _percentiles(diffs)
    c6 = out["methods"][6]["clean_held_back"]
    share = c6[0] / c6[1] if c6[1] else float("nan")
    out["primary"] = {"diff_points": diff, "ci95": [lo, hi], "clean_share_method6": share,
                      "clean_share_method6_ci95_patients": out["methods"][6]["clean_ci95_patients"],
                      "meets_X": bool(diff >= X_POINTS and lo > 0), "meets_C": bool(share <= C_MAX), "X": X_POINTS, "C": C_MAX}
    out["primary"]["method6_better"] = out["primary"]["meets_X"] and out["primary"]["meets_C"]
    out["intervals"] = {"ci95": "bootstrap over patients, percentile method", "resamples": BOOT_RESAMPLES, "seed": BOOT_SEED,
                        "patients": n_pat, "patients_with_leaking_files": len({str(r["patient"]) for r in pos}),
                        "resamples_without_leaking_files": int(np.isnan(diffs).sum()) if len(diffs) else 0,
                        "count_lists": "third item is a Wilson interval over files, for comparison only",
                        "leaking_ci95_exact": "Clopper-Pearson, from the count and the number of leaking files"}
    return out
