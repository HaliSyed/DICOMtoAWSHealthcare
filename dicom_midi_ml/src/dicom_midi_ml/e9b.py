"""E9b pieces that need no deep-learning library (addendum 3.4 and 3.11): subject list, folds, input preparation, the sanity rule, the report.

Written after the v0.4.0 freeze. It implements the rule fixed in addendum 3.11 and changes no rule, value or threshold.
The per-fold condition is not part of the rule and is not checked here. Nothing in this module writes per-subject values.
"""

from __future__ import annotations

import numpy as np

from . import e9_eval

SEED = 20261211           # folds, inner split, bootstrap and training seed (addendum 3.4 and 3.11)
K_FOLDS = 5
INNER_FRACTION = 0.15     # share of each training fold held out for early stopping
MAE_BAR = 10.0            # pooled MAE under exact labels must be at most this (years)
RESAMPLES = 2000
INPUT_SHAPE = (96, 112, 96)   # 2 mm grid
CONDITIONS = e9_eval.CONDITIONS


def subject_ids(ages_by_id: dict[int, float], t1_names: list[str], dev_ids: set[int]) -> tuple[list[int], dict[int, str]]:
    """Subjects with a recorded age and a T1 file, minus the development subjects, sorted by ID; and the scanner site of each.

    Same selection as `experiments/e9/ixi_counts_baseline.py`, so the counts in `results/e9_prerun_facts.json` can be checked against it.
    """
    site: dict[int, str] = {}
    for n in t1_names:
        if n.endswith("T1.nii.gz"):
            p = n.split("-")
            site[int(p[0][3:])] = p[1]
    ids = sorted(i for i in ages_by_id if i in site and i not in dev_ids)
    return ids, {i: site[i] for i in ids}


def outer_folds(n: int, k: int = K_FOLDS, seed: int = SEED) -> np.ndarray:
    """Fold index per subject. Built exactly as in the pre-run baseline (a seeded permutation cut into k parts), so the
    mean-age baseline of addendum 3.11 is computed in the same folds the network is scored in."""
    perm = np.random.default_rng(seed).permutation(n)
    folds = np.empty(n, dtype=int)
    for f, part in enumerate(np.array_split(perm, k)):
        folds[part] = f
    return folds


def inner_split(train_idx: np.ndarray, fold: int, seed: int = SEED, fraction: float = INNER_FRACTION) -> tuple[np.ndarray, np.ndarray]:
    """Split one training fold by subject into (fit, early-stopping) parts. Depends only on the seed and the fold number,
    never on the labels, so the three label conditions share it."""
    rng = np.random.default_rng([seed, fold])
    order = rng.permutation(len(train_idx))
    n_val = max(1, int(round(fraction * len(train_idx))))
    return np.sort(train_idx[order[n_val:]]), np.sort(train_idx[order[:n_val]])


def baseline_predictions(exact_age: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """'Always predict the mean age of the training folds': one value per held-out subject."""
    pred = np.empty(len(exact_age))
    for f in np.unique(folds):
        pred[folds == f] = exact_age[folds != f].mean()
    return pred


def prepare_volume(vol_1mm: np.ndarray) -> np.ndarray:
    """Registered 1 mm volume -> 2 mm grid (mean of each 2 x 2 x 2 block), centre crop or zero pad to 96 x 112 x 96,
    then zero mean and unit variance inside the head mask (voxels above 0); voxels outside the mask stay 0."""
    v = np.asarray(vol_1mm, dtype=np.float32)
    v = v[: v.shape[0] // 2 * 2, : v.shape[1] // 2 * 2, : v.shape[2] // 2 * 2]
    v = v.reshape(v.shape[0] // 2, 2, v.shape[1] // 2, 2, v.shape[2] // 2, 2).mean(axis=(1, 3, 5))
    out = np.zeros(INPUT_SHAPE, dtype=np.float32)
    src, dst = [], []
    for have, want in zip(v.shape, INPUT_SHAPE):
        if have >= want:
            s = (have - want) // 2
            src.append(slice(s, s + want)); dst.append(slice(0, want))
        else:
            s = (want - have) // 2
            src.append(slice(0, have)); dst.append(slice(s, s + have))
    out[tuple(dst)] = v[tuple(src)]
    mask = out > 0
    if mask.any():
        m, s = float(out[mask].mean()), float(out[mask].std())
        out[mask] = (out[mask] - m) / (s if s > 0 else 1.0)
    return out


def augment(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Training-time augmentation for one volume: shift of up to 2 voxels per axis (zero fill) and a left-right mirror with probability 0.5."""
    out = np.zeros_like(x)
    src, dst = [], []
    for n in x.shape:
        d = int(rng.integers(-2, 3))
        src.append(slice(max(0, -d), n - max(0, d))); dst.append(slice(max(0, d), n - max(0, -d)))
    out[tuple(dst)] = x[tuple(src)]
    return out[::-1].copy() if rng.random() < 0.5 else out


def sanity_check(pred_exact: np.ndarray, pred_baseline: np.ndarray, exact_age: np.ndarray) -> dict:
    """The rule of addendum 3.11: pooled MAE under exact labels at most 10.0 years, and the paired bootstrap 95% interval
    of the improvement over the mean-age baseline above 0. Nothing else is part of the rule."""
    mae_model, mae_base = e9_eval.mae(pred_exact, exact_age), e9_eval.mae(pred_baseline, exact_age)
    gain, lo, hi = e9_eval.paired_bootstrap(pred_baseline, pred_exact, exact_age, resamples=RESAMPLES, seed=SEED)
    meets_bar, meets_interval = bool(mae_model <= MAE_BAR), bool(lo > 0)
    return {"mae_exact_labels": mae_model, "mae_baseline": mae_base, "improvement_over_baseline": gain, "improvement_ci95": [lo, hi],
            "mae_bar": MAE_BAR, "meets_mae_bar": meets_bar, "interval_above_zero": meets_interval, "passed": meets_bar and meets_interval}


def fold_maes(pred: np.ndarray, exact_age: np.ndarray, folds: np.ndarray) -> list[float]:
    """MAE per held-out fold. Reported for information only; it is not part of the rule."""
    return [e9_eval.mae(pred[folds == f], exact_age[folds == f]) for f in np.unique(folds)]


def label_comparison(preds: dict[str, np.ndarray], exact_age: np.ndarray) -> dict:
    """Pooled MAE per label type and the paired differences against exact labels (and basic against utility, as in 3.4).
    An interval that spans zero is to be read as 'no detectable difference at this model quality'."""
    out: dict = {"mae": {c: e9_eval.mae(preds[c], exact_age) for c in CONDITIONS}, "paired_differences": {},
                 "signed_error_by_decade": {c: e9_eval.error_by_decade(preds[c], exact_age) for c in CONDITIONS}}
    for a, b in (("basic", "exact"), ("utility", "exact"), ("basic", "utility")):
        d, lo, hi = e9_eval.paired_bootstrap(preds[a], preds[b], exact_age, resamples=RESAMPLES, seed=SEED)
        out["paired_differences"][f"{a}_minus_{b}"] = {"difference": d, "ci95": [lo, hi], "spans_zero": bool(lo <= 0 <= hi)}
    return out
