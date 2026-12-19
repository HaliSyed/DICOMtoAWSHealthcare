"""E9 dry run (development only): does the pinned SFCN give sensible ages on registered IXI scans?

Loads the pinned weights (SHA-256 checked, weights_only=True), runs the network on registered volumes (.npy from ixi_register.py), and prints
the predicted age next to the recorded IXI age. Usage: python sfcn_check.py <weights.p> <sfcn.py dir> <out.json> id=age=path ...
"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np
import torch

EXPECTED = "f9197c92486a8dba7fd87bb9f2ecc4f42f7c9628b9150d1b95c8a5ac10721ad3"


def main():
    w, mod_dir, out = sys.argv[1:4]
    sha = hashlib.sha256(open(w, "rb").read()).hexdigest()
    assert sha == EXPECTED, "weights checksum differs from the addendum"
    sys.path.insert(0, mod_dir)
    from sfcn import SFCN
    net = SFCN(channel_number=[32, 64, 128, 256, 256, 64], output_dim=40)
    sd = torch.load(w, map_location="cpu", weights_only=True)
    sd = {k.replace("module.", "", 1): v for k, v in sd.items()}
    net.load_state_dict(sd); net.eval()
    centres = np.arange(42, 82) + 0.5
    rows = []
    for spec in sys.argv[4:]:
        sid, age, path = spec.split("=")
        x = torch.from_numpy(np.load(path)).float()[None, None]
        with torch.no_grad():
            p = torch.exp(net(x)[0]).flatten().numpy()
        rows.append({"id": sid, "recorded_age": float(age), "predicted_age": float((p * centres).sum()), "prob_sum": float(p.sum())})
    json.dump({"weights_sha256": sha, "torch": torch.__version__, "rows": rows}, open(out, "w"))
    print(json.dumps(rows))


if __name__ == "__main__":
    main()
