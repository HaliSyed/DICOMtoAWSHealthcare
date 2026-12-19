"""Synthetic burned-in set for E8 (protocol addendum 2.2).

Takes real benchmark DICOM files (MIDI-B Validation only), and for each writes a copy whose pixels carry either a fake identifier
(group "leaking"), harmless text such as L, R or a scale bar (group "harmless"), or nothing (group "clean"). Leaking copies also get the same
fake identifiers in the header, so a verifier that matches pixel text against header identifiers has something to match.
The answer is known for every file by construction. Output files are never committed.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image, ImageDraw, ImageFont
from pydicom.uid import ExplicitVRLittleEndian

SEED = 20261210
GROUPS = ("leaking", "harmless", "clean")
FIRST = ["JOHN", "JANE", "ARUN", "MARIA", "OMAR", "LIN", "ANNA", "SAMIR"]
LAST = ["SMITH", "DOE", "PATEL", "KHAN", "GARCIA", "WONG", "BROWN", "ALI"]
HARMLESS = ["L", "R", "5 cm", "MARKER", "10 mm", "AP", "PA", "SUPINE"]
SIZES = (18, 26, 36)


@dataclass
class Manifest:
    file: str
    group: str
    text: str
    kind: str
    source_sha256: str
    output_sha256: str
    size_px: int
    contrast: str


def _font(size: int):
    return ImageFont.load_default(size=size)


def fake_identifiers(rng: np.random.Generator) -> dict[str, str]:
    name = f"{LAST[rng.integers(len(LAST))]}^{FIRST[rng.integers(len(FIRST))]}"
    return {
        "name": name,
        "patient_id": f"MRN{int(rng.integers(1_000_000, 9_999_999))}",
        "birth_date": f"19{int(rng.integers(30, 99)):02d}{int(rng.integers(1, 13)):02d}{int(rng.integers(1, 29)):02d}",
        "accession": f"ACC{int(rng.integers(10_000_000, 99_999_999))}",
    }


def draw_text(arr: np.ndarray, text: str, rng: np.random.Generator, size: int, contrast: str) -> np.ndarray:
    """Return a copy of a 2-D image with `text` drawn at a random position, bright or dark relative to the image range."""
    lo, hi = float(arr.min()), float(arr.max())
    value = hi if contrast == "bright" else lo
    canvas = Image.fromarray(arr.astype(np.float32))  # same pixels as putdata, without the slow per-pixel list
    font = _font(size)
    draw = ImageDraw.Draw(canvas)
    box = draw.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    x = int(rng.integers(0, max(1, arr.shape[1] - w)))
    y = int(rng.integers(0, max(1, arr.shape[0] - h)))
    draw.text((x, y), text, fill=value, font=font)
    return np.array(canvas).astype(arr.dtype)


def _first_frame(ds: pydicom.Dataset) -> np.ndarray | None:
    arr = ds.pixel_array
    if arr.ndim == 3 and ds.get("SamplesPerPixel", 1) == 1:
        arr = arr[0]
    return arr if arr.ndim == 2 else None  # colour images are skipped


def _write(ds: pydicom.Dataset, arr: np.ndarray, path: Path) -> None:
    ds.PixelData = arr.tobytes()
    ds.Rows, ds.Columns = arr.shape
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = arr.dtype.itemsize * 8
    ds.BitsStored = ds.BitsAllocated if arr.dtype.kind == "u" else min(int(ds.get("BitsStored", ds.BitsAllocated)), ds.BitsAllocated)
    ds.HighBit = ds.BitsStored - 1
    ds.PixelRepresentation = 0 if arr.dtype.kind == "u" else 1
    if "NumberOfFrames" in ds:
        del ds["NumberOfFrames"]
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.save_as(path)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(sources: list[Path], out_dir: Path, per_group: int = 600, seed: int = SEED) -> list[Manifest]:
    """Write per_group files to each of the three groups, cycling through `sources`; return the manifest rows."""
    rng = np.random.default_rng(seed)
    usable = []
    for p in sorted(sources):
        ds = pydicom.dcmread(p)
        if "PixelData" in ds and _first_frame(ds) is not None:
            usable.append(p)
    if not usable:
        raise ValueError("no usable single-channel image among the sources")
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[Manifest] = []
    for group in GROUPS:
        for i in range(per_group):
            src = usable[(i + GROUPS.index(group)) % len(usable)]
            ds = pydicom.dcmread(src)
            arr = _first_frame(ds)
            text, kind, size, contrast = "", "none", 0, "none"
            if group == "leaking":
                ids = fake_identifiers(rng)
                kind = ["name", "patient_id", "birth_date", "accession"][int(rng.integers(4))]
                text = ids[kind]
                size, contrast = int(rng.choice(SIZES)), str(rng.choice(["bright", "dark"]))
                arr = draw_text(arr, text, rng, size, contrast)
                ds.PatientName, ds.PatientID, ds.PatientBirthDate, ds.AccessionNumber = ids["name"], ids["patient_id"], ids["birth_date"], ids["accession"]
            elif group == "harmless":
                kind, text = "harmless", HARMLESS[int(rng.integers(len(HARMLESS)))]
                size, contrast = int(rng.choice(SIZES)), str(rng.choice(["bright", "dark"]))
                arr = draw_text(arr, text, rng, size, contrast)
            path = out_dir / f"{group}_{i:04d}.dcm"
            _write(ds, arr, path)
            rows.append(Manifest(path.name, group, text, kind, sha256(src), sha256(path), size, contrast))
    (out_dir / "manifest.json").write_text(json.dumps({"seed": seed, "per_group": per_group, "rows": [asdict(r) for r in rows]}, indent=1))
    return rows
