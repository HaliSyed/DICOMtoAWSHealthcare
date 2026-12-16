"""E9 preprocessing recipe, revision 2 (addendum 3.9, Deviation 13): FSL BET, FAST bias correction, FLIRT, SFCN scaling, centre crop.

Order: BET (-R -f 0.5); FAST (-B -b -t 1 -n 3) on the brain image, restored image used; FLIRT 12 parameters to MNI152_T1_1mm_brain
(corratio, trilinear); divide the full 182 x 218 x 182 volume by its mean; centre crop to 160 x 192 x 160 (the authors' crop_center).
Writes the .npy volume (not released, not committed) and a small JSON (tool versions, bias-field 5th and 95th percentile inside the brain; stays on the server).
Usage: python ixi_register_v2.py <in.nii.gz> <out.npy> <out.json>
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

import nibabel as nib
import numpy as np

FSLDIR = os.environ.get("FSLDIR", "/opt/fsl")


def crop_center(data: np.ndarray, out_sp=(160, 192, 160)) -> np.ndarray:
    starts = [int((i - o) / 2) for i, o in zip(data.shape, out_sp)]
    return data[tuple(slice(s, s + o) for s, o in zip(starts, out_sp))]


def run(*cmd: str) -> None:
    env = {**os.environ, "FSLDIR": FSLDIR, "FSLOUTPUTTYPE": "NIFTI_GZ", "PATH": f"{FSLDIR}/bin:" + os.environ["PATH"]}
    subprocess.run(cmd, check=True, env=env, capture_output=True)


def main():
    inp, out_npy, out_json = sys.argv[1:4]
    tmp = tempfile.mkdtemp()
    brain, reg = os.path.join(tmp, "brain.nii.gz"), os.path.join(tmp, "reg.nii.gz")
    pre = os.path.join(tmp, "fast")
    ref = f"{FSLDIR}/data/standard/MNI152_T1_1mm_brain.nii.gz"
    run(f"{FSLDIR}/bin/bet", inp, brain, "-R", "-f", "0.5")
    run(f"{FSLDIR}/bin/fast", "-B", "-b", "-t", "1", "-n", "3", "-o", pre, brain)
    restored, bias = pre + "_restore.nii.gz", pre + "_bias.nii.gz"
    b = np.asarray(nib.load(bias).dataobj, dtype=np.float32)
    m = np.asarray(nib.load(brain).dataobj, dtype=np.float32) > 0
    p5, p95 = (float(x) for x in np.percentile(b[m], [5, 95]))
    run(f"{FSLDIR}/bin/flirt", "-in", restored, "-ref", ref, "-out", reg, "-dof", "12", "-cost", "corratio", "-interp", "trilinear")
    arr = np.asarray(nib.load(reg).dataobj, dtype=np.float32)
    assert arr.shape == (182, 218, 182), arr.shape
    arr = crop_center(arr / max(float(arr.mean()), 1e-6))
    np.save(out_npy, arr)
    json.dump({"shape": list(arr.shape), "finite": bool(np.isfinite(arr).all()), "fsl": open(f"{FSLDIR}/etc/fslversion").read().strip(),
               "bias_p5": p5, "bias_p95": p95}, open(out_json, "w"))


if __name__ == "__main__":
    main()
