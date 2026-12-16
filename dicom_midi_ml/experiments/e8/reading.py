"""Text reading for E8 after revision 1 (Deviation 15): native-resolution tiles plus an inverted second pass.

docTR shrinks an input to its detection size before looking for text, so small text on a large radiograph is lost, and dark text on a light
background is found less often than bright text. Each image is cut into overlapping 1024 x 1024 tiles at native resolution (stride 768, so 256 px
overlap, with a last tile that reaches the edge), and every tile is read twice, as it is and inverted (255 minus value). All words from all
passes are returned with their confidence; the threshold is applied by the caller. Settings are fixed here and are not tuned.
"""
from __future__ import annotations

import numpy as np

TILE = 1024
STRIDE = 768
BATCH = 8


def _starts(n: int) -> list[int]:
    if n <= TILE:
        return [0]
    s = list(range(0, n - TILE + 1, STRIDE))
    if s[-1] != n - TILE:
        s.append(n - TILE)
    return s


def tiles(img: np.ndarray) -> list[np.ndarray]:
    h, w = img.shape[:2]
    return [img[y:y + TILE, x:x + TILE] for y in _starts(h) for x in _starts(w)]


def read_text(model, img: np.ndarray, invert: bool = True) -> list[tuple[str, float]]:
    """All (word, confidence) pairs found in the tiles of `img` (uint8, H x W x 3), as is and (if `invert`) inverted."""
    crops = tiles(img)
    if invert:
        crops = crops + [255 - c for c in crops]
    out: list[tuple[str, float]] = []
    for i in range(0, len(crops), BATCH):
        res = model(crops[i:i + BATCH])
        out += [(w.value, float(w.confidence)) for p in res.pages for b in p.blocks for l in b.lines for w in l.words]
    return out
