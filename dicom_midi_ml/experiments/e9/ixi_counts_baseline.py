"""E9b pre-run facts from the IXI spreadsheet and the T1 file list only (no images, no predictions).
Usage: python ixi_counts_baseline.py <IXI.xls> <t1_names.txt> <dev_ids.txt> <out.json>
Reports scanner counts after removing development subjects, and the mean-age baseline inside the 5 subject folds (seed 20261211)."""
import json, sys, collections
import numpy as np, pandas as pd

xls, names, dev, out = sys.argv[1:5]
ages = pd.read_excel(xls).dropna(subset=["AGE"]).groupby("IXI_ID")["AGE"].first()
site = {}
for n in open(names).read().split():
    if n.endswith("T1.nii.gz"):
        p = n.split("-"); site[int(p[0][3:])] = p[1]
dev_ids = {int(x[3:]) for x in open(dev).read().split() if x.startswith("IXI")}
ids = sorted(i for i in ages.index if i in site and i not in dev_ids)
a = np.array([ages[i] for i in ids]); st = [site[i] for i in ids]
rng = np.random.default_rng(20261211); perm = rng.permutation(len(ids)); folds = np.array_split(perm, 5)
err = np.zeros(len(ids)); fold_mae = []
for k in range(5):
    te = folds[k]; tr = np.concatenate([folds[j] for j in range(5) if j != k])
    err[te] = np.abs(a[te] - a[tr].mean()); fold_mae.append(float(err[te].mean()))
# bootstrap over subjects for the standard error of the pooled baseline MAE
b = np.random.default_rng(20261211); boot = [err[b.integers(0, len(err), len(err))].mean() for _ in range(2000)]
# paired difference SE under a stated assumption: model errors independent of subject, normal, scaled to MAE 10.0
sim = np.random.default_rng(1); sd = 10.0 / np.sqrt(2 / np.pi); diffs = []
for _ in range(2000):
    idx = sim.integers(0, len(err), len(err)); m = np.abs(sim.normal(0, sd, len(err)))
    diffs.append(err[idx].mean() - m[idx].mean())
res = {"n_total_with_age_and_T1": len([i for i in ages.index if i in site]), "development_removed": len([i for i in ages.index if i in site and i in dev_ids]),
       "n_used": len(ids), "per_scanner": dict(collections.Counter(st)),
       "age_mean": round(float(a.mean()), 2), "age_sd": round(float(a.std()), 2),
       "baseline_pooled_mae": round(float(err.mean()), 2), "baseline_mae_bootstrap_se": round(float(np.std(boot)), 2),
       "baseline_fold_mae": [round(x, 2) for x in fold_mae],
       "paired_diff_se_if_model_mae_10_independent_errors": round(float(np.std(diffs)), 2)}
json.dump(res, open(out, "w"), indent=1); print(json.dumps(res))
