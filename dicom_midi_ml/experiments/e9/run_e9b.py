"""E9b runner (addendum 3.4 and 3.11): a small 3D network trained from scratch on public IXI T1 volumes under three age-label types.

Written after the v0.4.0 freeze; it implements the rule fixed in 3.11 and changes no rule, value or threshold.

Order of work, one attempt only:
  1. exact-age labels, 5 folds by subject (seed 20261211); mean-age baseline in the same folds;
  2. the sanity check of 3.11 (pooled MAE at most 10.0 years, paired bootstrap 95% interval of the improvement over the baseline above 0);
  3. only if the check passes: the basic and utility label types, same folds, same inner split, same settings, and the comparison.
If the check fails the run stops after step 2 and the result file says so; the other label types are not trained.

Not written anywhere: model weights, per-subject predictions, per-subject ages. The result file holds aggregates only.
Refuses to start if the result file already exists (no second attempt), if --final is missing, or if the checkout has uncommitted changes.

Usage (GPU server only, after the no-objection window has closed and the founder has said yes):
  python run_e9b.py --volumes <dir of IXI###.npy from ixi_register_v2.py> --xls IXI.xls --t1-names t1_names.txt --dev-ids dev_ids.txt \
                    --out results/e9b_final.json --final [--instance-type g6.2xlarge --image-id ami-...]
"""
from __future__ import annotations

import os
import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from dicom_midi_ml import e9b

CHANNELS = (8, 16, 32, 64, 64)
SETTINGS = {"input_shape": list(e9b.INPUT_SHAPE), "voxel_mm": 2, "channels": list(CHANNELS), "dropout": 0.3, "optimizer": "AdamW", "learning_rate": 1e-3,
            "schedule": "cosine", "weight_decay": 1e-4, "batch_size": 8, "loss": "mean absolute error", "max_epochs": 100, "patience": 15,
            "inner_fraction": e9b.INNER_FRACTION, "mixed_precision": True, "augmentation": "shift up to 2 voxels per axis; left-right mirror p=0.5",
            "seed": e9b.SEED, "folds": e9b.K_FOLDS, "bootstrap_resamples": e9b.RESAMPLES, "mae_bar": e9b.MAE_BAR}
# Public IXI only. More words (a site's name, for example) can be added locally, without publishing them, as a
# comma-separated list in the environment variable E9B_EXTRA_BLOCKED_WORDS.
BLOCKED_WORDS = ("realdata", "real_data", "hospital") + tuple(w.strip().lower() for w in os.environ.get("E9B_EXTRA_BLOCKED_WORDS", "").split(",") if w.strip())


def build_net():
    import torch.nn as nn
    layers, c_in = [], 1
    for c in CHANNELS:
        layers += [nn.Conv3d(c_in, c, 3, padding=1), nn.BatchNorm3d(c), nn.ReLU(inplace=True), nn.MaxPool3d(2)]
        c_in = c
    return nn.Sequential(*layers, nn.AdaptiveAvgPool3d(1), nn.Flatten(), nn.Dropout(SETTINGS["dropout"]), nn.Linear(c_in, 1))


def train_fold(X: np.ndarray, y_train: np.ndarray, fit: np.ndarray, val: np.ndarray, test: np.ndarray, device: str,
               max_epochs: int | None = None, patience: int | None = None) -> tuple[np.ndarray, int]:
    """Train on `fit` with the labels in y_train, stop early on `val` (same label type), return predictions for `test` and the best epoch.
    The held-out fold is never used for stopping. The best weights are kept in memory only."""
    import torch
    max_epochs = max_epochs or SETTINGS["max_epochs"]; patience = patience or SETTINGS["patience"]
    torch.manual_seed(e9b.SEED); rng = np.random.default_rng(e9b.SEED)
    net = build_net().to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=SETTINGS["learning_rate"], weight_decay=SETTINGS["weight_decay"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max_epochs)
    amp = device == "cuda"
    scaler = torch.amp.GradScaler(enabled=amp)
    bs = SETTINGS["batch_size"]

    def predict(idx: np.ndarray) -> np.ndarray:
        net.eval(); out = []
        with torch.no_grad():
            for i in range(0, len(idx), bs):
                xb = torch.from_numpy(X[idx[i:i + bs]][:, None]).to(device)
                with torch.autocast(device_type=device, enabled=amp):
                    out.append(net(xb).float().squeeze(1).cpu().numpy())
        return np.concatenate(out)

    best, best_state, best_epoch, since = float("inf"), None, 0, 0
    for epoch in range(1, max_epochs + 1):
        net.train()
        order = rng.permutation(fit)
        for i in range(0, len(order) - (len(order) % bs == 1), bs):  # a last batch of one is skipped (batch normalisation needs two)
            b = order[i:i + bs]
            xb = torch.from_numpy(np.stack([e9b.augment(X[j], rng) for j in b])[:, None]).to(device)
            yb = torch.from_numpy(y_train[b].astype(np.float32)).to(device)
            opt.zero_grad()
            with torch.autocast(device_type=device, enabled=amp):
                loss = torch.nn.functional.l1_loss(net(xb).float().squeeze(1), yb)
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update()
        sched.step()
        v = float(np.mean(np.abs(predict(val) - y_train[val])))
        if v < best:
            best, best_epoch, since = v, epoch, 0
            best_state = {k: t.detach().clone() for k, t in net.state_dict().items()}
        else:
            since += 1
            if since >= patience:
                break
    net.load_state_dict(best_state)
    return predict(test), best_epoch


def cross_validate(X: np.ndarray, y_train: np.ndarray, folds: np.ndarray, device: str, **kw) -> tuple[np.ndarray, list[int]]:
    pred, epochs = np.empty(len(y_train)), []
    for f in range(e9b.K_FOLDS):
        train, test = np.where(folds != f)[0], np.where(folds == f)[0]
        fit, val = e9b.inner_split(train, f)
        pred[test], ep = train_fold(X, y_train, fit, val, test, device, **kw)
        epochs.append(ep)
    return pred, epochs


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=Path(__file__).parent, capture_output=True, text=True).stdout.strip()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_subjects(xls: str, t1_names: str, dev_ids: str):
    """IDs, scanner sites and the three label arrays, from the IXI spreadsheet and the study's own label code (addendum 3.2)."""
    import pandas as pd
    from dicom_midi_ml.labels import labels
    table = pd.read_excel(xls).dropna(subset=["AGE"]).groupby("IXI_ID").first()
    dev = {int(x[3:]) for x in open(dev_ids).read().split() if x.startswith("IXI")}
    ids, site = e9b.subject_ids(table["AGE"].to_dict(), open(t1_names).read().split(), dev)
    lab = {c: [] for c in e9b.CONDITIONS}
    disagree = 0
    for i in ids:
        birth, study = pd.to_datetime(table.loc[i, "DOB"]).date(), pd.to_datetime(table.loc[i, "STUDY_DATE"]).date()
        one = labels(birth, study)
        disagree += int(abs(one["exact"] - float(table.loc[i, "AGE"])) >= 1.0)
        for c in e9b.CONDITIONS:
            lab[c].append(one[c])
    recorded = np.array([float(table.loc[i, "AGE"]) for i in ids])
    return ids, site, {c: np.array(v) for c, v in lab.items()}, recorded, disagree


def main():
    ap = argparse.ArgumentParser()
    for name in ("--volumes", "--xls", "--t1-names", "--dev-ids", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--instance-type", default=""); ap.add_argument("--image-id", default="")
    a = ap.parse_args()
    out = Path(a.out)
    if not a.final:
        sys.exit("refused: E9b runs once, with --final, after the no-objection window has closed and the founder has said yes")
    if out.exists():
        sys.exit(f"refused: {out} already exists; E9b has one attempt (addendum 3.11)")
    if any(w in str(Path(a.volumes).resolve()).lower() for w in BLOCKED_WORDS):
        sys.exit("refused: public IXI volumes only")
    commit, dirty = _git("rev-parse", "HEAD"), _git("status", "--porcelain")
    if not commit or dirty:
        sys.exit("refused: needs a git checkout with no uncommitted changes, so the result records the exact code")

    import torch
    ids, site, lab, recorded, disagree = load_subjects(a.xls, a.t1_names, a.dev_ids)
    files = [Path(a.volumes) / f"IXI{i:03d}.npy" for i in ids]
    missing = sum(not f.exists() for f in files)
    if missing:
        sys.exit(f"refused: {missing} of {len(ids)} subjects have no prepared volume; nothing was trained")
    manifest = hashlib.sha256("\n".join(f"{f.name} {_sha256(f)}" for f in files).encode()).hexdigest()
    X = np.stack([e9b.prepare_volume(np.load(f)) for f in files])
    exact, folds = lab["exact"], e9b.outer_folds(len(ids))
    baseline = e9b.baseline_predictions(exact, folds)
    t0 = time.perf_counter()
    preds, epochs = {}, {}
    preds["exact"], epochs["exact"] = cross_validate(X, lab["exact"], folds, a.device)
    check = e9b.sanity_check(preds["exact"], baseline, exact)
    result = {
        "experiment": "E9b", "sanity_check": check,
        "for_information_not_in_the_rule": {"fold_mae_exact_labels": e9b.fold_maes(preds["exact"], exact, folds),
                                            "fold_mae_baseline": e9b.fold_maes(baseline, exact, folds)},
        "label_comparison": None,
        "data": {"n_subjects": len(ids), "per_scanner": {s: list(site.values()).count(s) for s in sorted(set(site.values()))},
                 "age_mean": float(exact.mean()), "age_sd": float(exact.std()),
                 "recorded_age_differs_from_date_age_by_a_year_or_more": disagree,
                 "baseline_mae_on_recorded_ages_same_folds": float(np.mean(np.abs(recorded - e9b.baseline_predictions(recorded, folds)))),
                 "volume_manifest_sha256": manifest, "spreadsheet_sha256": _sha256(Path(a.xls)),
                 "t1_names_sha256": _sha256(Path(a.t1_names)), "dev_ids_sha256": _sha256(Path(a.dev_ids))},
        "settings": SETTINGS, "parameters": int(sum(p.numel() for p in build_net().parameters())),
    }
    if check["passed"]:
        for c in ("basic", "utility"):
            preds[c], epochs[c] = cross_validate(X, lab[c], folds, a.device)
        result["label_comparison"] = e9b.label_comparison(preds, exact)
    else:
        result["note"] = "The sanity check of addendum 3.11 was not met. The other label types were not trained and E9b is not used for the label comparison."
    result["best_epochs"] = epochs
    result["run"] = {"commit": commit, "tag": _git("describe", "--tags", "--always"), "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "seconds": time.perf_counter() - t0, "device": a.device,
                     "gpu": torch.cuda.get_device_name(0) if a.device == "cuda" else "", "instance_type": a.instance_type, "image_id": a.image_id,
                     "python": platform.python_version(), "torch": torch.__version__, "numpy": np.__version__}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps({"sanity_check": check, "label_comparison_done": check["passed"]}))


if __name__ == "__main__":
    main()
