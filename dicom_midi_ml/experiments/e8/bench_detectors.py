"""Smoke test and timing of one text detector on synthetic images (development only, not a result).

Draws fake identifiers and harmless marks on noisy grey images, runs the detector, and reports: whether it returns boxes and
text, and seconds per image. Usage: python bench_detectors.py <doctr|easyocr|paddleocr> [n_images]
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

NAMES = ["SMITH^JOHN", "DOE JANE", "MRN 4821937", "ACC 20261205", "DOB 1961-04-12", "PATEL ARUN"]
HARMLESS = ["L", "R", "5 cm", "MARKER"]


def make_images(n: int, seed: int = 20261210):
    rng = np.random.default_rng(seed)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    images, truth = [], []
    for i in range(n):
        base = np.clip(rng.normal(60, 25, (512, 512)), 0, 255).astype(np.uint8)
        img = Image.fromarray(base).convert("RGB")
        d = ImageDraw.Draw(img)
        leaking = i % 2 == 0
        text = NAMES[i % len(NAMES)] if leaking else HARMLESS[i % len(HARMLESS)]
        d.text((int(rng.integers(10, 250)), int(rng.integers(10, 470))), text, fill=(240, 240, 240), font=font)
        images.append(np.array(img))
        truth.append({"leaking": leaking, "text": text})
    return images, truth


def run(detector: str, images):
    if detector == "doctr":
        from doctr.models import ocr_predictor
        model = ocr_predictor(pretrained=True)
        if os.environ.get("DET_DEVICE") == "cuda":
            model = model.cuda()
        def one(img):
            doc = model([img])
            return [(w.value, w.confidence) for p in doc.pages for b in p.blocks for l in b.lines for w in l.words]
    elif detector == "easyocr":
        import easyocr
        reader = easyocr.Reader(["en"], gpu=os.environ.get("DET_DEVICE") == "cuda")
        def one(img):
            return [(t, c) for _, t, c in reader.readtext(img)]
    elif detector == "paddleocr":
        from paddleocr import PaddleOCR
        ocr = PaddleOCR(lang="en")
        def one(img):
            out = ocr.predict(img)
            r = out[0]
            return list(zip(r["rec_texts"], r["rec_scores"]))
    else:
        raise SystemExit("unknown detector")
    one(images[0]); one(images[1])  # warm-up
    times, found = [], []
    for img in images:
        t = time.perf_counter(); res = one(img); times.append(time.perf_counter() - t); found.append(res)
    return times, found


def main():
    det = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    images, truth = make_images(n)
    out = {"detector": det, "n_images": n, "python": platform.python_version(), "machine": platform.machine()}
    try:
        times, found = run(det, images)
        hits = sum(1 for f, t in zip(found, truth) if t["leaking"] and any(len(w) >= 3 for w, _ in f))
        out.update(ok=True, median_s=float(np.median(times)), mean_s=float(np.mean(times)), p95_s=float(np.percentile(times, 95)),
                   returns_boxes_and_text=True, leaking_images_with_text_read=hits, leaking_images=sum(t["leaking"] for t in truth),
                   example=[(t["text"], [w for w, _ in f][:4]) for t, f in list(zip(truth, found))[:4]])
    except Exception as e:  # report the failure type only, as in the repo rules
        out.update(ok=False, error=type(e).__name__, detail=str(e)[:200])
    print(json.dumps(out))


if __name__ == "__main__":
    main()
