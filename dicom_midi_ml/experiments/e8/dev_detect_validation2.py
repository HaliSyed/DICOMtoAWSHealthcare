"""Development only: run one text detector on MIDI-B Synthetic Validation images (the 35 pixel-text files and a seeded sample of the rest).

Method 2 = any text found. Method 3 = text read from the pixels matches an identifier in the file's own header, with the verifier's rule
(5 or more characters: case-insensitive substring; shorter: whole token). Writes counts and per-file rows. Test paths are refused.
Usage: python dev_detect_validation.py <doctr|easyocr> <source> <positives.csv> <n_negatives> <out.json>
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pydicom

from dicom_midi_ml.guard import check_source

MIN_LEN = 5  # same as dicom_deid.verify.MIN_SUBSTRING_LEN


def to_uint8_rgb(ds) -> np.ndarray | None:
    arr = ds.pixel_array
    if arr.ndim == 3 and ds.get("SamplesPerPixel", 1) == 1:
        arr = arr[arr.shape[0] // 2]
    if arr.ndim == 3 and arr.shape[-1] == 3:
        return arr.astype(np.uint8)
    if arr.ndim != 2:
        return None
    a = arr.astype(np.float32)
    lo, hi = np.percentile(a, 1), np.percentile(a, 99.5)
    a = np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1) * 255
    return np.stack([a.astype(np.uint8)] * 3, axis=-1)


def identifiers(ds) -> list[str]:
    out = set()
    for kw in ("PatientName", "PatientID", "PatientBirthDate", "AccessionNumber", "OtherPatientIDs"):
        v = str(ds.get(kw, "") or "")
        for part in re.split(r"[\^\s,]+", v):
            if part:
                out.add(part)
        if v:
            out.add(v)
    return sorted(i for i in out if len(i) >= 3)


def matches(texts: list[str], ids: list[str]) -> bool:
    blob = " ".join(texts).lower()
    for i in ids:
        il = i.lower()
        if len(il) >= MIN_LEN:
            if il in blob:
                return True
        elif re.search(rf"(?<![a-z0-9]){re.escape(il)}(?![a-z0-9])", blob):
            return True
    return False


def make_detector(name: str):
    if name == "doctr":
        from doctr.models import ocr_predictor
        m = ocr_predictor(pretrained=True)
        return lambda img: [w.value for p in m([img]).pages for b in p.blocks for l in b.lines for w in l.words if w.confidence >= 0.3]
    import easyocr
    r = easyocr.Reader(["en"], gpu=False)
    return lambda img: [t for _, t, c in r.readtext(img) if c >= 0.3]


def main():
    det_name, source, positives, n_neg, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    check_source(source, final=False)
    pos = {r["SOPInstanceUID"] for r in csv.DictReader(open(positives))}
    files = sorted(Path(source).rglob("*.dcm"))
    pos_files, neg_files = [], []
    for p in files:
        uid = str(pydicom.dcmread(p, stop_before_pixels=True).get("SOPInstanceUID", ""))
        (pos_files if uid in pos else neg_files).append(p)
    rng = np.random.default_rng(20261210)
    by_mod: dict[str, list] = {}
    for p in neg_files:
        by_mod.setdefault(str(pydicom.dcmread(p, stop_before_pixels=True).get("Modality", "?")), []).append(p)
    per = {"CR": 30, "DX": 30, "MG": 30, "US": 40, "SR": 0, "CT": 30, "MR": 30, "PT": 30}  # stratified sample, seed 20261210
    neg_files = []
    for m, lst in sorted(by_mod.items()):
        k = min(per.get(m, 20), len(lst))
        neg_files += [lst[i] for i in rng.choice(len(lst), size=k, replace=False)]
    detect = make_detector(det_name)
    rows = []
    for label, group in (("positive", pos_files), ("negative", neg_files)):
        for p in group:
            ds = pydicom.dcmread(p)
            try:
                img = to_uint8_rgb(ds)
            except Exception as e:  # type only, never the value
                rows.append({"label": label, "modality": str(ds.get("Modality")), "skipped": True, "error": type(e).__name__}); continue
            if img is None:
                rows.append({"label": label, "modality": str(ds.get("Modality")), "skipped": True}); continue
            t = time.perf_counter(); texts = detect(img); dt = time.perf_counter() - t
            rows.append({"label": label, "modality": str(ds.get("Modality")), "n_words": len(texts), "any_text": bool(texts),
                         "header_match": matches(texts, identifiers(ds)), "seconds": dt,
                         "texts": texts[:40] if label == "positive" else texts[:10], "n_header_ids": len(identifiers(ds)),
                         "header_ids": identifiers(ds) if label == "positive" else []})
    ok = [r for r in rows if not r.get("skipped")]
    summ = {"detector": det_name, "positives": sum(r["label"] == "positive" for r in ok), "negatives_sampled": sum(r["label"] == "negative" for r in ok), "skipped": len(rows) - len(ok)}
    for lab in ("positive", "negative"):
        g = [r for r in ok if r["label"] == lab]
        summ[lab] = {"any_text": sum(r["any_text"] for r in g), "header_match": sum(r["header_match"] for r in g),
                     "median_s": float(np.median([r["seconds"] for r in g])) if g else None}
    Path(out).write_text(json.dumps({"summary": summ, "rows": rows}, indent=1))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
