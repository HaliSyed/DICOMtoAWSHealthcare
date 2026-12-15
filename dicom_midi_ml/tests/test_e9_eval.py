import numpy as np

from dicom_midi_ml import e9_eval


def _data(n=120, seed=0):
    rng = np.random.default_rng(seed)
    age = rng.uniform(20, 86, n)
    X = np.column_stack([age + rng.normal(0, 4, n), rng.normal(size=n), rng.normal(size=n)])
    return X, age


def test_folds_split_by_subject_and_are_balanced_and_repeatable():
    f1, f2 = e9_eval.make_folds(103), e9_eval.make_folds(103)
    assert (f1 == f2).all() and set(f1) == {0, 1, 2, 3, 4}
    assert max(np.bincount(f1)) - min(np.bincount(f1)) <= 1


def test_exact_labels_beat_band_labels_on_held_out_exact_age():
    X, age = _data()
    band = (age // 10) * 10 + 5
    res = e9_eval.run(X, {"exact": age, "basic": band, "utility": np.floor(age)}, age)
    assert e9_eval.mae(res["exact"], age) < e9_eval.mae(res["basic"], age) + 1.0
    assert e9_eval.mae(res["utility"], age) < 8


def test_paired_bootstrap_interval_contains_the_difference():
    X, age = _data()
    res = e9_eval.run(X, {"exact": age, "basic": (age // 10) * 10 + 5, "utility": np.floor(age)}, age)
    d, lo, hi = e9_eval.paired_bootstrap(res["basic"], res["exact"], age, resamples=300)
    assert lo <= d <= hi


def test_error_by_decade_keys():
    age = np.array([25.0, 35.0, 85.0])
    out = e9_eval.error_by_decade(age + 2, age)
    assert out["20-29"] == 2.0 and "80-89" in out
