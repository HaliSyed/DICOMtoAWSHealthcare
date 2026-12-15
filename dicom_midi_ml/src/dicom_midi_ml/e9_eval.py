"""E9 evaluation (addendum 3.3 and 3.4): ridge regression on fixed features, trained on one of three label conditions,
scored against exact age on held-out subjects. 5 outer folds by subject, same folds for every condition.
"""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import RidgeCV

FOLD_SEED = 20261211
ALPHAS = np.logspace(-2, 4, 13)  # fixed grid; the penalty is chosen by inner cross-validation inside each training fold
CONDITIONS = ("exact", "basic", "utility")


def make_folds(n: int, k: int = 5, seed: int = FOLD_SEED) -> np.ndarray:
    """Fold index (0..k-1) for each of n subjects; one row per subject, so the split is by subject."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(n)
    folds = np.empty(n, dtype=int)
    folds[order] = np.arange(n) % k
    return folds


def cross_val_predict(X: np.ndarray, y_train: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """Out-of-fold predictions: train on the other folds with the labels in y_train, predict the held-out fold."""
    pred = np.empty(len(y_train))
    for f in np.unique(folds):
        tr, te = folds != f, folds == f
        model = RidgeCV(alphas=ALPHAS, cv=5).fit(X[tr], y_train[tr])
        pred[te] = model.predict(X[te])
    return pred


def run(X: np.ndarray, labels: dict[str, np.ndarray], exact_age: np.ndarray, seed: int = FOLD_SEED) -> dict[str, np.ndarray]:
    """Predictions per condition; every model is scored against exact_age, whatever label it was trained on."""
    folds = make_folds(len(exact_age), seed=seed)
    return {c: cross_val_predict(X, labels[c], folds) for c in CONDITIONS}


def mae(pred: np.ndarray, exact_age: np.ndarray) -> float:
    return float(np.mean(np.abs(pred - exact_age)))


def paired_bootstrap(pred_a: np.ndarray, pred_b: np.ndarray, exact_age: np.ndarray, resamples: int = 2000, seed: int = FOLD_SEED):
    """MAE(a) - MAE(b) with a 95% percentile interval, resampling subjects."""
    rng = np.random.default_rng(seed)
    ea, eb = np.abs(pred_a - exact_age), np.abs(pred_b - exact_age)
    n = len(exact_age)
    diffs = np.empty(resamples)
    for i in range(resamples):
        idx = rng.integers(0, n, n)
        diffs[i] = ea[idx].mean() - eb[idx].mean()
    return float(ea.mean() - eb.mean()), float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def error_by_decade(pred: np.ndarray, exact_age: np.ndarray) -> dict[str, float]:
    """Mean signed error (prediction minus exact) per age decade."""
    out = {}
    for d in range(10, 100, 10):
        m = (exact_age >= d) & (exact_age < d + 10)
        if m.any():
            out[f"{d}-{d+9}"] = float(np.mean(pred[m] - exact_age[m]))
    return out
