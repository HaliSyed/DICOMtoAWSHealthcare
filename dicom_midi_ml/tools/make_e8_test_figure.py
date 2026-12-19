"""E8 figure on MIDI-B Test: share of files held back by methods 1, 2, 3 and 6, with exact 95% intervals as error bars.

Usage: python tools/make_e8_test_figure.py [results/e8_final] [output folder]
Needs matplotlib (see tools/requirements-figures.txt); the study code itself does not.

Groups: the 27 pixel-text files, the clean files of every modality, and the clean CR, DX and MG files.
Every value and interval is read from results/e8_final/e8_exact_intervals.json (Clopper-Pearson, files as units),
written by tools/derive_e8_final_intervals.py from the single Test run. Nothing is typed in and Test is not read.
A method and group with no measured value gets no bar, and the caption names it. Methods 4 and 5 were not run on
Test (Deviation 17), so they are not drawn.
Output: e8_test_rates.png and e8_test_rates.tif (300 dpi), e8_test_rates.pdf, e8_test_rates_values.csv and e8_test_rates_caption.txt.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FINAL = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "e8_final"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "figures"
SRC = "results/e8_final/e8_exact_intervals.json"

ex = json.loads((FINAL / "e8_exact_intervals.json").read_text(encoding="utf-8"))
summ = json.loads((FINAL / "e8_summary.json").read_text(encoding="utf-8"))
assert summ["run"]["final"] is True and summ["run"]["tag"] == "v0.5.0", "not the final run at v0.5.0"
assert ex["run"]["commit"] == summ["run"]["commit"], "intervals and summary come from different runs"

METHODS = [("1", "1 header rule"), ("2", "2 any text"), ("3", "3 text matches header"), ("6", "6 rule, or any text in CR, DX, MG")]
GROUPS = [("all", "positives", "Pixel-text files"), ("all", "clean", "Clean files, all modalities"), ("cr_dx_mg", "clean", "Clean files, CR, DX and MG")]
COLOURS = {"1": "#257de0", "2": "#f47230", "3": "#00b894", "6": "#f2a600"}  # same fixed order and colours as the synthetic figure
INK, INK2, GRID = "#191919", "#666666", "#dddddd"

cells, missing = {}, []
for gi, (scope, part, _) in enumerate(GROUPS):
    for m, name in METHODS:
        c = ex.get("methods", {}).get(m, {}).get(scope, {}).get(part)
        if not c or not c.get("files"):
            missing.append((gi, m)); continue
        assert abs(c["held_back"] / c["files"] - c["share"]) < 1e-12
        lo, hi = c["ci95_exact"]
        assert lo <= c["share"] <= hi
        cells[(gi, m)] = c
# the files in each group must agree across methods and with the summary
for gi in range(len(GROUPS)):
    assert len({c["files"] for (g, _), c in cells.items() if g == gi}) == 1
for m, _ in METHODS:
    if (0, m) in cells:
        assert cells[(0, m)]["held_back"] == summ["methods"][m]["leaking_held_back"][0]
    if (1, m) in cells:
        assert cells[(1, m)]["held_back"] == summ["methods"][m]["clean_held_back"][0]
n_of = {gi: next(c["files"] for (g, _), c in cells.items() if g == gi) for gi in range(len(GROUPS)) if any(g == gi for g, _ in cells)}


def fmt(share, files):
    d = 1 if files < 1000 else 2
    return f"{100 * share:.{d}f}%"


OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "e8_test_rates_values.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["group", "method", "held_back", "files", "percent", "ci95_low_percent", "ci95_high_percent", "source_file"])
    for gi, (_, _, gname) in enumerate(GROUPS):
        for m, name in METHODS:
            c = cells.get((gi, m))
            if c:
                w.writerow([gname, name, c["held_back"], c["files"], f"{100 * c['share']:.4f}", f"{100 * c['ci95_exact'][0]:.4f}", f"{100 * c['ci95_exact'][1]:.4f}", SRC])
            else:
                w.writerow([gname, name, "", "", "not measured", "", "", ""])

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(7.2, 3.9))
bw, gap = 0.19, 0.012
for gi in range(len(GROUPS)):
    here = [(m, name) for m, name in METHODS if (gi, m) in cells]
    start = gi - (len(here) * bw + (len(here) - 1) * gap) / 2 + bw / 2
    for k, (m, name) in enumerate(here):
        c = cells[(gi, m)]
        x, v = start + k * (bw + gap), 100 * c["share"]
        lo, hi = 100 * c["ci95_exact"][0], 100 * c["ci95_exact"][1]
        ax.bar(x, v, bw, color=COLOURS[m], edgecolor="white", linewidth=0.8, zorder=2, label=name if gi == 0 else None)
        ax.errorbar(x, v, yerr=[[v - lo], [hi - v]], fmt="none", ecolor=INK, elinewidth=1, capsize=2.5, zorder=3)
        ax.text(x, hi + 1.5, fmt(c["share"], c["files"]), ha="center", va="bottom", fontsize=7, color=INK)
ax.set_xticks(range(len(GROUPS)))
ax.set_xticklabels([f"{g[2]}\n(n = {n_of[gi]:,})" if gi in n_of else g[2] for gi, g in enumerate(GROUPS)], color=INK)
ax.set_ylim(0, 112)
ax.set_yticks([0, 25, 50, 75, 100])
ax.set_yticklabels([f"{t}%" for t in (0, 25, 50, 75, 100)], color=INK2)
ax.set_ylabel("Files held back", color=INK2)
ax.yaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
ax.set_axisbelow(True)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(INK2)
ax.tick_params(axis="y", length=0)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.13), ncol=4, frameon=False, fontsize=8, handlelength=1.2, columnspacing=1.2)
fig.tight_layout()
fig.savefig(OUT / "e8_test_rates.png", dpi=300)
fig.savefig(OUT / "e8_test_rates.pdf")
import io  # noqa: E402
from PIL import Image  # noqa: E402  (matplotlib needs Pillow; the TIFF is written as RGB with no alpha channel, as journals ask)
buf = io.BytesIO()
fig.savefig(buf, format="png", dpi=300)
Image.open(buf).convert("RGB").save(OUT / "e8_test_rates.tif", dpi=(300, 300), compression="tiff_lzw")

r = summ["run"]
gone = "; ".join(f"method {m}, {GROUPS[gi][2].lower()}" for gi, m in missing)
caption = ("Figure. E8 on MIDI-B Test: share of files held back by methods 1, 2, 3 and 6, for the 27 files with identifying text "
           f"in the pixels, the {n_of.get(1, 0):,} clean files of all modalities and the {n_of.get(2, 0)} clean CR, DX and MG files. "
           "Error bars are exact (Clopper-Pearson) 95% intervals with files as units. "
           f"One run, commit {r['commit'][:7]}, tag {r['tag']}, threshold {r['config']['confidence']}. "
           "All 27 pixel-text files are CR, DX or MG, so their bars are the same in both scopes and are drawn once. "
           + (f"No bar is drawn where a value was never measured: {gone}. " if missing else "Every method shown was measured on every group, so no bar is left out. ")
           + "Methods 4 and 5 were never run on Test (Deviation 17) and have no bars. "
           "Values: e8_exact_intervals.json, derived from the run's per-file output by tools/derive_e8_final_intervals.py.")
(OUT / "e8_test_rates_caption.txt").write_text(caption + "\n", encoding="utf-8")
print(caption)
print("missing cells:", missing or "none")
