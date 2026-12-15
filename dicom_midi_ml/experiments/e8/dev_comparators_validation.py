"""Development only: the two comparison arms of E8 on about 200 MIDI-B Validation images (public data only, never Test).

aws:      Rekognition DetectText, then Comprehend Medical DetectPHI on the text read; flagged if any PHI entity is found.
presidio: Presidio image analyser (Tesseract OCR plus the PII recogniser); flagged if any PII box is found.
Sample: all 91 CR, DX and MG files, plus a seeded sample (seed 20261210) of 109 other files with pixels.
Usage: python dev_comparators_validation.py <aws|presidio> <source_dir> <list91.json> <out.json>
Writes counts and per-file rows (no text values for clean files). Account and region are recorded for the AWS arm.
"""
from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pydicom
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from dev_detect_validation2 import to_uint8_rgb  # noqa: E402
from dicom_midi_ml.guard import check_source  # noqa: E402

SEED = 20261210
OTHER = {"US": 45, "CT": 22, "MR": 21, "PT": 21}  # 109 files


def sample(source: Path, lst: list[dict]) -> list[dict]:
    rng = np.random.default_rng(SEED)
    out = list(lst)
    have = {i["rel"] for i in lst}
    by: dict[str, list[Path]] = {}
    for p in sorted(source.rglob("*.dcm")):
        rel = str(p.relative_to(source))
        if rel in have:
            continue
        m = str(pydicom.dcmread(p, stop_before_pixels=True, specific_tags=["Modality"]).get("Modality"))
        if m in OTHER:
            by.setdefault(m, []).append(p)
    for m, k in OTHER.items():
        for i in rng.choice(len(by[m]), size=min(k, len(by[m])), replace=False):
            out.append({"rel": str(by[m][i].relative_to(source)), "modality": m, "label": "negative"})
    return out


def png_bytes(img: np.ndarray) -> bytes:
    im = Image.fromarray(img)
    b = io.BytesIO(); im.save(b, "PNG")
    if b.tell() > 4_900_000:
        b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=92)
    return b.getvalue()


def aws_detector():
    import boto3
    rek = boto3.client("rekognition", region_name="us-east-1")
    cm = boto3.client("comprehendmedical", region_name="us-east-1")
    acct = boto3.client("sts", region_name="us-east-1").get_caller_identity()["Account"]

    def run(img):
        lines = [d["DetectedText"] for d in rek.detect_text(Image={"Bytes": png_bytes(img)})["TextDetections"] if d["Type"] == "LINE"]
        text = " ".join(lines)
        n_ent, units = 0, 0
        if text.strip():
            units = max(1, -(-len(text) // 100))
            n_ent = len(cm.detect_phi(Text=text[:20000])["Entities"])
        return {"any_text": bool(lines), "flagged": n_ent > 0, "n_phi_entities": n_ent, "units": units}
    return run, {"account": acct, "region": "us-east-1", "services": ["rekognition:DetectText", "comprehendmedical:DetectPHI"]}


def presidio_detector():
    from presidio_image_redactor import ImageAnalyzerEngine
    eng = ImageAnalyzerEngine()

    def run(img):
        boxes = eng.analyze(Image.fromarray(img))
        return {"any_text": None, "flagged": len(boxes) > 0, "n_phi_entities": len(boxes), "units": 0}
    import importlib.metadata as md
    return run, {"presidio_image_redactor": md.version("presidio-image-redactor"), "region": "local CPU"}


def main():
    arm, source, lst, out = sys.argv[1:5]
    check_source(source, final=False)
    items = sample(Path(source), json.load(open(lst)))
    run, meta = aws_detector() if arm == "aws" else presidio_detector()
    rows = []
    for it in items:
        ds = pydicom.dcmread(os.path.join(source, it["rel"]))
        try:
            img = to_uint8_rgb(ds)
        except Exception as e:
            rows.append({**it, "skipped": True, "error": type(e).__name__}); continue
        if img is None:
            rows.append({**it, "skipped": True}); continue
        t = time.perf_counter()
        try:
            r = run(img)
        except Exception as e:
            rows.append({**it, "skipped": True, "error": type(e).__name__}); continue
        rows.append({"label": it["label"], "modality": it["modality"], "seconds": time.perf_counter() - t, **r})
    ok = [r for r in rows if not r.get("skipped")]
    summ = {"arm": arm, "meta": meta, "n_files": len(items), "n_scored": len(ok), "skipped": len(rows) - len(ok), "total_units": sum(r["units"] for r in ok),
            "n_images": len(ok)}
    for lab in ("positive", "negative"):
        g = [r for r in ok if r["label"] == lab]
        summ[lab] = {"n": len(g), "flagged": sum(r["flagged"] for r in g)}
    summ["negative_flagged_by_modality"] = {m: [sum(r["flagged"] for r in ok if r["label"] == "negative" and r["modality"] == m), sum(1 for r in ok if r["label"] == "negative" and r["modality"] == m)] for m in sorted({r["modality"] for r in ok})}
    json.dump({"summary": summ, "rows": rows}, open(out, "w"))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
