"""E9 development check, attempt 2 (addendum 3.8): aggregate result only; per-subject numbers are never written to disk or printed.
Usage: python sfcn_check2.py <weights.p> <sfcn dir> <ages.json> <npy dir> <out.json>
"""
from __future__ import annotations

import hashlib
import json
import sys
import numpy as np
import torch

EXPECTED = "f9197c92486a8dba7fd87bb9f2ecc4f42f7c9628b9150d1b95c8a5ac10721ad3"


def main():
    w, mod_dir, ages_path, npy_dir, out = sys.argv[1:6]
    sha_ok = hashlib.sha256(open(w, "rb").read()).hexdigest() == EXPECTED
    sys.path.insert(0, mod_dir)
    from sfcn import SFCN
    net = SFCN(channel_number=[32, 64, 128, 256, 256, 64], output_dim=40)
    sd = torch.load(w, map_location="cpu", weights_only=True)
    net.load_state_dict({k.replace("module.", "", 1): v for k, v in sd.items()}); net.eval()
    centres = np.arange(42, 82) + 0.5
    ages = json.load(open(ages_path))
    pred, rec = [], []
    for sid, age in ages.items():
        x = torch.from_numpy(np.load(f"{npy_dir}/{sid}.npy")).float()[None, None]
        with torch.no_grad():
            p = torch.exp(net(x)[0]).flatten().numpy()
        pred.append(float((p * centres).sum())); rec.append(float(age))
    pred, rec = np.array(pred), np.array(rec)
    err = np.abs(pred - rec)
    r = float(np.corrcoef(pred, rec)[0, 1]); mae = float(err.mean()); mx = float(err.max())
    res = {"n": len(rec), "weights_sha256_ok": sha_ok, "weights_only_load_ok": True, "pearson_r": r, "mae_years": mae, "max_abs_error_years": mx,
           "pass_c_r_ge_0.80": r >= 0.80, "pass_d_mae_le_4.0": mae <= 4.0, "pass_e_max_le_8": mx <= 8.0}
    res["PASS"] = bool(sha_ok and res["pass_c_r_ge_0.80"] and res["pass_d_mae_le_4.0"] and res["pass_e_max_le_8"])
    json.dump(res, open(out, "w")); print(json.dumps(res))


if __name__ == "__main__":
    main()
