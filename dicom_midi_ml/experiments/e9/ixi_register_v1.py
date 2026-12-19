"""E9 preprocessing recipe, revision 1 (addendum 3.8, Deviation 12): FSL BET and FLIRT, SFCN scaling as in the authors' example notebook.

Steps: BET (-R -f 0.5); FLIRT 12 parameters to MNI152_T1_1mm_brain (corratio, trilinear, defaults); divide the full 182 x 218 x 182 volume by its mean;
centre crop to 160 x 192 x 160. Writes a .npy volume (not released, not committed) and a small JSON with tool versions.
Usage: python ixi_register_v1.py <in.nii.gz> <out.npy> <out.json>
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
    in_sp = data.shape
    starts = [(i - o) // 2 for i, o in zip(in_sp, out_sp)]
    return data[tuple(slice(s, s + o) for s, o in zip(starts, out_sp))]


def run(*cmd: str) -> None:
    env = {**os.environ, "FSLDIR": FSLDIR, "FSLOUTPUTTYPE": "NIFTI_GZ", "PATH": f"{FSLDIR}/bin:" + os.environ["PATH"]}
    subprocess.run(cmd, check=True, env=env, capture_output=True)


def main():
    inp, out_npy, out_json = sys.argv[1:4]
    tmp = tempfile.mkdtemp()
    brain, reg = os.path.join(tmp, "brain.nii.gz"), os.path.join(tmp, "reg.nii.gz")
    ref = f"{FSLDIR}/data/standard/MNI152_T1_1mm_brain.nii.gz"
    run(f"{FSLDIR}/bin/bet", inp, brain, "-R", "-f", "0.5")
    run(f"{FSLDIR}/bin/flirt", "-in", brain, "-ref", ref, "-out", reg, "-dof", "12", "-cost", "corratio", "-interp", "trilinear")
    arr = np.asarray(nib.load(reg).dataobj, dtype=np.float32)
    assert arr.shape == (182, 218, 182), arr.shape
    arr = arr / max(float(arr.mean()), 1e-6)
    arr = crop_center(arr)
    np.save(out_npy, arr)
    ver = open(f"{FSLDIR}/etc/fslversion").read().strip()
    json.dump({"shape": list(arr.shape), "finite": bool(np.isfinite(arr).all()), "fsl": ver, "nibabel": nib.__version__, "numpy": np.__version__}, open(out_json, "w"))


if __name__ == "__main__":
    main()
