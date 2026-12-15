"""Make the E8 synthetic burned-in set from MIDI-B Validation files (addendum 2.2). Output is never committed.
Usage: python make_synthetic_set.py <validation dir> <out dir> [per_group] [seed]
"""
from __future__ import annotations

import sys
from pathlib import Path

from dicom_midi_ml.guard import check_source
from dicom_midi_ml.synthetic import generate


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 600
    check_source(src, final=False)
    files = [p for p in sorted(src.rglob("*.dcm"))]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else None
    rows = generate(files, out, per_group=per, **({'seed': seed} if seed else {}))
    print(f"wrote {len(rows)} files to {out}")


if __name__ == "__main__":
    main()
