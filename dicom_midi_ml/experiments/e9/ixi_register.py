"""E9 preprocessing recipe: one IXI T1 volume to the input the SFCN brain-age network expects.

Steps (every setting is part of the method; versions are recorded in the output JSON):
1. Read the NIfTI T1 volume.
2. N4 bias-field correction (ANTsPy, default settings).
3. Affine registration (12 degrees of freedom, mutual information) to the MNI152 1 mm T1 template from nilearn, ANTsPy `Affine` preset, fixed seed.
4. Resample to 1 mm in MNI space, multiply by the MNI152 1 mm brain mask (a simple skull strip; a documented simplification).
5. Centre-crop or zero-pad to 160 x 192 x 160 voxels.
6. Divide by the mean of the cropped volume (the SFCN input scaling).
Registered images and any derived volumes are NOT released and NOT committed; only this script is. Usage: python ixi_register.py <in.nii.gz> <out.npy> <out.json>
"""
from __future__ import annotations

import json
import sys
import time
from importlib import metadata

import numpy as np

SHAPE = (160, 192, 160)


def centre_fit(a: np.ndarray, shape=SHAPE) -> np.ndarray:
    out = np.zeros(shape, dtype=a.dtype)
    src, dst = [], []
    for n, m in zip(a.shape, shape):
        if n >= m:
            s = (n - m) // 2; src.append(slice(s, s + m)); dst.append(slice(0, m))
        else:
            d = (m - n) // 2; src.append(slice(0, n)); dst.append(slice(d, d + n))
    out[tuple(dst)] = a[tuple(src)]
    return out


def main():
    import ants
    from nilearn import datasets
    inp, out_npy, out_json = sys.argv[1:4]
    t0 = time.perf_counter()
    import os, tempfile
    import nibabel as nib
    tmp = tempfile.mkdtemp()
    nib.save(datasets.load_mni152_template(resolution=1), os.path.join(tmp, 't.nii.gz'))
    nib.save(datasets.load_mni152_brain_mask(resolution=1), os.path.join(tmp, 'm.nii.gz'))
    tmpl = ants.image_read(os.path.join(tmp, 't.nii.gz'))
    mask = ants.image_read(os.path.join(tmp, 'm.nii.gz'))
    img = ants.image_read(inp)
    img = ants.n4_bias_field_correction(img)
    reg = ants.registration(fixed=tmpl, moving=img, type_of_transform="Affine", random_seed=20261211)
    warped = reg["warpedmovout"] * mask
    arr = centre_fit(warped.numpy().astype(np.float32))
    arr = arr / max(float(arr.mean()), 1e-6)
    np.save(out_npy, arr)
    json.dump({"shape": list(arr.shape), "finite": bool(np.isfinite(arr).all()), "mean": float(arr.mean()), "nonzero_fraction": float((arr > 0).mean()),
               "seconds": time.perf_counter() - t0,
               "versions": {p: metadata.version(p) for p in ("antspyx", "nilearn", "numpy", "nibabel")}}, open(out_json, "w"))


if __name__ == "__main__":
    main()
