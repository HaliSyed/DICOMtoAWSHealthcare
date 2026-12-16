import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from dicom_midi_ml import e9b

RUNNER = Path(__file__).resolve().parent.parent / "experiments" / "e9" / "run_e9b.py"


def _runner():
    spec = importlib.util.spec_from_file_location("run_e9b", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_subject_list_drops_development_subjects_and_those_without_a_scan():
    ages = {2: 30.0, 12: 40.0, 13: 50.0, 14: 60.0}
    names = ["IXI002-Guys-0828-T1.nii.gz", "IXI012-HH-1211-T1.nii.gz", "IXI013-HH-1212-T1.nii.gz", "IXI099-IOP-1-T2.nii.gz"]
    ids, site = e9b.subject_ids(ages, names, dev_ids={13})
    assert ids == [2, 12] and site == {2: "Guys", 12: "HH"}


def test_outer_folds_match_the_pre_run_baseline_construction():
    n = 488
    folds = e9b.outer_folds(n)
    parts = np.array_split(np.random.default_rng(20261211).permutation(n), 5)
    assert all((folds[p] == k).all() for k, p in enumerate(parts))
    assert sorted(np.bincount(folds)) == [97, 97, 98, 98, 98]
    assert (folds == e9b.outer_folds(n)).all()


def test_inner_split_is_by_subject_about_15_percent_and_ignores_labels():
    folds = e9b.outer_folds(100)
    train = np.where(folds != 0)[0]
    fit, val = e9b.inner_split(train, 0)
    fit2, val2 = e9b.inner_split(train, 0)
    assert len(val) == 12 and len(fit) == 68
    assert not set(fit) & set(val) and set(fit) | set(val) == set(train)
    assert (fit == fit2).all() and (val == val2).all()   # the same split whatever labels are trained on
    assert not set(val) & set(np.where(folds == 0)[0])    # the held-out fold is never used for stopping


def test_baseline_predicts_the_mean_of_the_training_folds():
    age = np.arange(10, dtype=float)
    folds = np.array([0, 1] * 5)
    pred = e9b.baseline_predictions(age, folds)
    assert pred[0] == age[1::2].mean() and pred[1] == age[0::2].mean()


def test_prepare_volume_shape_and_scaling():
    rng = np.random.default_rng(0)
    vol = np.zeros((160, 192, 160), dtype=np.float32)
    vol[20:140, 20:170, 20:140] = rng.uniform(0.5, 2.0, (120, 150, 120))
    out = e9b.prepare_volume(vol)
    assert out.shape == (96, 112, 96) and np.isfinite(out).all()
    mask = out != 0
    assert abs(out[mask].mean()) < 1e-3 and abs(out[mask].std() - 1) < 1e-2
    assert out[0, 0, 0] == 0   # padding stays zero


def test_augment_keeps_shape_and_moves_at_most_two_voxels():
    x = np.zeros((8, 8, 8), dtype=np.float32); x[4, 4, 4] = 1
    rng = np.random.default_rng(1)
    for _ in range(20):
        y = e9b.augment(x, rng)
        assert y.shape == x.shape and y.sum() == 1
        i, j, k = (int(v[0]) for v in np.nonzero(y))
        assert min(abs(i - 4), abs(i - 3)) <= 2 and abs(j - 4) <= 2 and abs(k - 4) <= 2


def test_sanity_check_passes_only_with_both_conditions():
    rng = np.random.default_rng(2)
    age = rng.uniform(20, 86, 400)
    folds = e9b.outer_folds(len(age))
    base = e9b.baseline_predictions(age, folds)
    good = e9b.sanity_check(age + rng.normal(0, 6, 400), base, age)
    assert good["passed"] and good["meets_mae_bar"] and good["interval_above_zero"] and good["mae_bar"] == 10.0
    poor = e9b.sanity_check(age + rng.normal(0, 14.5, 400), base, age)   # better than the baseline but above the 10.0-year bar
    assert not poor["meets_mae_bar"] and not poor["passed"]
    same = e9b.sanity_check(base, base, age)                             # no improvement: interval is not above zero
    assert not same["interval_above_zero"] and not same["passed"]


def test_rule_has_no_per_fold_condition():
    """One fold worse than the baseline does not fail the check: the per-fold condition was not approved (addendum 3.11)."""
    rng = np.random.default_rng(3)
    age = rng.uniform(20, 86, 500)
    folds = e9b.outer_folds(len(age))
    base = e9b.baseline_predictions(age, folds)
    pred = age + rng.normal(0, 3, 500)
    pred[folds == 0] = age[folds == 0] + 30.0
    assert e9b.fold_maes(pred, age, folds)[0] > e9b.fold_maes(base, age, folds)[0]
    assert e9b.sanity_check(pred, base, age)["passed"]


def test_label_comparison_reports_three_types_and_marks_intervals_spanning_zero():
    rng = np.random.default_rng(4)
    age = rng.uniform(20, 86, 300)
    noise = rng.normal(0, 8, 300)
    out = e9b.label_comparison({"exact": age + noise, "basic": age + noise + rng.normal(0, 0.01, 300), "utility": age + noise + 6}, age)
    assert set(out["mae"]) == {"exact", "basic", "utility"}
    assert set(out["paired_differences"]) == {"basic_minus_exact", "utility_minus_exact", "basic_minus_utility"}
    assert out["paired_differences"]["basic_minus_exact"]["spans_zero"]
    assert "20-29" in out["signed_error_by_decade"]["exact"]


def test_runner_refuses_without_final_and_when_a_result_exists(tmp_path, monkeypatch):
    mod = _runner()
    base = ["run_e9b.py", "--volumes", str(tmp_path), "--xls", "x", "--t1-names", "t", "--dev-ids", "d", "--out", str(tmp_path / "r.json")]
    monkeypatch.setattr(sys, "argv", base)
    with pytest.raises(SystemExit, match="--final"):
        mod.main()
    (tmp_path / "r.json").write_text("{}")
    monkeypatch.setattr(sys, "argv", base + ["--final"])
    with pytest.raises(SystemExit, match="one attempt"):
        mod.main()


def test_runner_settings_are_the_confirmed_ones():
    s = _runner().SETTINGS
    assert (s["channels"], s["dropout"], s["learning_rate"], s["weight_decay"], s["batch_size"]) == ([8, 16, 32, 64, 64], 0.3, 1e-3, 1e-4, 8)
    assert (s["max_epochs"], s["patience"], s["inner_fraction"], s["seed"], s["folds"], s["mae_bar"]) == (100, 15, 0.15, 20261211, 5, 10.0)


def test_network_and_training_loop_on_random_noise():
    """Wiring check on made-up noise volumes (no IXI data): the network has the confirmed shape and a short loop returns one prediction per held-out item."""
    pytest.importorskip("torch")
    mod = _runner()
    net = mod.build_net()
    assert sum(p.numel() for p in net.parameters()) == 184_001
    rng = np.random.default_rng(5)
    X = rng.normal(size=(12, 32, 32, 32)).astype(np.float32)
    y = rng.uniform(20, 80, 12)
    pred, best = mod.train_fold(X, y, np.arange(0, 8), np.arange(8, 10), np.arange(10, 12), "cpu", max_epochs=2, patience=2)
    assert pred.shape == (2,) and np.isfinite(pred).all() and 1 <= best <= 2
