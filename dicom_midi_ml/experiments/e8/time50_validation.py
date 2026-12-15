"""Development only: time docTR and EasyOCR on 50 MIDI-B Validation images (seeded sample of the 91 CR, DX and MG files).

Selection rule from the addendum: the detector that returns boxes and text, runs on the L4 and is fastest; ties go to docTR.
Records seconds per image (first image of each detector is a warm-up and is timed separately), whether text was found,
instance type and disk image. Test paths are refused. Usage: python time50_validation.py <source_dir> <list91.json> <out.json>
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
import urllib.request

import numpy as np
import pydicom

sys.path.insert(0, os.path.dirname(__file__))
from dev_detect_validation2 import to_uint8_rgb  # noqa: E402
from dicom_midi_ml.guard import check_source  # noqa: E402

SEED = 20261210


def imds(path: str) -> str:
    try:
        tok = urllib.request.urlopen(urllib.request.Request("http://169.254.169.254/latest/api/token", method="PUT",
                                     headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"}), timeout=2).read().decode()
        return urllib.request.urlopen(urllib.request.Request("http://169.254.169.254/latest/meta-data/" + path,
                                      headers={"X-aws-ec2-metadata-token": tok}), timeout=2).read().decode()
    except Exception:
        return "unknown"


def detector(name: str):
    if name == "doctr":
        from doctr.models import ocr_predictor
        m = ocr_predictor(pretrained=True).cuda()
        return lambda img: [w.value for p in m([img]).pages for b in p.blocks for l in b.lines for w in l.words if w.confidence >= 0.3]
    import easyocr
    r = easyocr.Reader(["en"], gpu=True)
    return lambda img: [t for _, t, c in r.readtext(img) if c >= 0.3]


def main():
    source, lst, out = sys.argv[1:4]
    check_source(source, final=False)
    items = json.load(open(lst))
    rng = np.random.default_rng(SEED)
    sample = [items[i] for i in sorted(rng.choice(len(items), size=50, replace=False))]
    res = {"instance_type": imds("instance-type"), "image_id": imds("ami-id"), "n_images": 50, "seed": SEED,
           "n_positive": sum(s["label"] == "positive" for s in sample), "python": platform.python_version(), "detectors": {}}
    imgs = []
    for s in sample:
        ds = pydicom.dcmread(os.path.join(source, s["rel"]))
        try:
            img = to_uint8_rgb(ds)
        except Exception as e:
            imgs.append((s, None, type(e).__name__)); continue
        imgs.append((s, img, None))
    for name in sys.argv[4:]:
        det = detector(name)
        ok = [(s, i) for s, i, e in imgs if i is not None]
        t = time.perf_counter(); det(ok[0][1]); warm = time.perf_counter() - t
        rows = []
        for s, img in ok:
            t = time.perf_counter(); texts = det(img); dt = time.perf_counter() - t
            rows.append({"label": s["label"], "modality": s["modality"], "seconds": dt, "any_text": bool(texts), "n_words": len(texts)})
        secs = np.array([r["seconds"] for r in rows])
        res["detectors"][name] = {"warmup_s": warm, "n_timed": len(rows), "skipped": sum(e is not None for _, _, e in imgs),
                                  "median_s": float(np.median(secs)), "mean_s": float(secs.mean()), "p95_s": float(np.percentile(secs, 95)),
                                  "positives_with_text": sum(r["any_text"] for r in rows if r["label"] == "positive"),
                                  "positives": sum(r["label"] == "positive" for r in rows),
                                  "negatives_with_text": sum(r["any_text"] for r in rows if r["label"] == "negative"),
                                  "negatives": sum(r["label"] == "negative" for r in rows), "rows": rows}
    json.dump(res, open(out, "w"))
    print("done")


if __name__ == "__main__":
    main()
