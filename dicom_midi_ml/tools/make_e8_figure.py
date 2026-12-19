"""E8 figure: share of files held back per method, on the synthetic set and on the clean files of MIDI-B Test.

Usage: python tools/make_e8_figure.py [results/e8_final] [output folder]

Every plotted value is read from a result file; nothing is typed in. The script stops if the Test result is missing,
if it is not the final run at v0.5.0, or if the two synthetic result files disagree with each other.
Output: e8_rates.svg and e8_rates_values.csv (each plotted value with its counts and source file).
A method that no run measured on a group of files has no bar there; the caption line in the figure says which. Nothing is filled in.
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINAL = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "e8_final"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "figures"
F_TUNE, F_SYN, F_TEST = "results/e8_rev1/tuning.json", "results/e8_synthetic_primary/e8_summary.json", "results/e8_final/e8_summary.json"

tune = json.loads((ROOT / F_TUNE).read_text(encoding="utf-8"))
syn = json.loads((ROOT / F_SYN).read_text(encoding="utf-8"))
test = json.loads((FINAL / "e8_summary.json").read_text(encoding="utf-8"))
assert test["run"]["final"] is True and test["run"]["tag"] == "v0.5.0", "not the final run at v0.5.0"
thr = test["run"]["config"]["confidence"]
assert syn["run"]["config"]["confidence"] == thr, "synthetic run used another threshold"
row = next(r for r in tune["table"] if abs(r["threshold"] - thr) < 1e-9)

METHODS = [("1", "1 header rule"), ("2", "2 any text"), ("3", "3 text matches header"), ("6", "6 rule, or any text in CR, DX, MG")]
GROUPS = ["Synthetic, leaking", "Synthetic, harmless text", "Synthetic, clean", "MIDI-B Test, clean"]
COLOURS = {"1": "#257de0", "2": "#f47230", "3": "#00b894", "6": "#f2a600"}  # fixed order; checked for colour-blind separation
INK, INK2, GRID = "#191919", "#666666", "#dddddd"

cells = {}  # (group, method) -> (held, total, source)
for m, _ in METHODS:
    k, n = syn["methods"][m]["leaking_held_back"][:2]
    cells[(GROUPS[0], m)] = (k, n, F_SYN)
    k, n = test["methods"][m]["clean_held_back"][:2]
    cells[(GROUPS[3], m)] = (k, n, F_TEST)
for m, key in (("2", "method2_any_text_held"), ("3", "method3_held")):
    for g, part in ((GROUPS[0], "leaking"), (GROUPS[1], "harmless"), (GROUPS[2], "clean")):
        got = (row[key][part], row["n"][part], F_TUNE)
        if (g, m) in cells:  # the same set scored in two runs: the counts must be equal
            assert cells[(g, m)][:2] == got[:2], f"synthetic result files disagree for method {m}: {cells[(g, m)][:2]} and {got[:2]}"
        else:
            cells[(g, m)] = got

OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "e8_rates_values.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["group", "method", "held_back", "files", "percent", "source_file"])
    for g in GROUPS:
        for m, name in METHODS:
            if (g, m) in cells:
                k, n, src = cells[(g, m)]
                w.writerow([g, name, k, n, f"{100 * k / n:.2f}", src])
            else:
                w.writerow([g, name, "", "", "not measured", ""])

W, H, L, R, T, B = 960, 470, 64, 16, 74, 64
pw, ph = W - L - R, H - T - B
gw = pw / len(GROUPS)
bw, gap = 34, 2
y = lambda pct: T + ph * (1 - pct / 100)
s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Arial, Helvetica, sans-serif" role="img" '
     f'aria-label="Share of files held back per method on synthetic and Test files">', f'<rect width="{W}" height="{H}" fill="#ffffff"/>']
x0 = L
for m, name in METHODS:  # legend, one row above the plot
    s.append(f'<rect x="{x0}" y="18" width="12" height="12" rx="2" fill="{COLOURS[m]}"/><text x="{x0 + 18}" y="28.5" font-size="13" fill="{INK}">{name}</text>')
    x0 += 30 + 7.1 * len(name)
for pct in (0, 25, 50, 75, 100):
    s.append(f'<line x1="{L}" x2="{W - R}" y1="{y(pct):.1f}" y2="{y(pct):.1f}" stroke="{GRID if pct else INK2}" stroke-width="1"/>'
             f'<text x="{L - 8}" y="{y(pct) + 4:.1f}" font-size="12" fill="{INK2}" text-anchor="end">{pct}%</text>')
s.append(f'<text transform="translate(16 {T + ph / 2:.0f}) rotate(-90)" font-size="12" fill="{INK2}" text-anchor="middle">Files held back</text>')
for gi, g in enumerate(GROUPS):
    cx = L + gw * gi + gw / 2
    here = [(m, name) for m, name in METHODS if (g, m) in cells]  # only what was measured; colour stays with the method
    start = cx - (len(here) * bw + (len(here) - 1) * gap) / 2
    for mi, (m, name) in enumerate(here):
        x = start + mi * (bw + gap)
        k, n, _ = cells[(g, m)]
        pct = 100 * k / n
        top, h = y(pct), max(y(0) - y(pct), 0)
        if h > 0:
            r = min(4, h)
            s.append(f'<path d="M{x:.1f} {y(0):.1f} V{top + r:.1f} Q{x:.1f} {top:.1f} {x + r:.1f} {top:.1f} H{x + bw - r:.1f} Q{x + bw:.1f} {top:.1f} {x + bw:.1f} {top + r:.1f} V{y(0):.1f} Z" fill="{COLOURS[m]}">'
                     f'<title>{name}; {g}: {k} of {n} ({pct:.1f}%)</title></path>')
        else:
            s.append(f'<rect x="{x:.1f}" y="{y(0) - 1.5:.1f}" width="{bw}" height="3" fill="{COLOURS[m]}"><title>{name}; {g}: {k} of {n} ({pct:.1f}%)</title></rect>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="{top - 5:.1f}" font-size="11" fill="{INK}" text-anchor="middle">{pct:.1f}</text>')
    n_here = sorted({cells[(g, m)][1] for m, _ in METHODS if (g, m) in cells})
    s.append(f'<text x="{cx:.1f}" y="{H - B + 20}" font-size="13" fill="{INK}" text-anchor="middle">{g}</text>'
             f'<text x="{cx:.1f}" y="{H - B + 38}" font-size="12" fill="{INK2}" text-anchor="middle">n = {", ".join(f"{v:,}" for v in n_here)} files</text>')
absent = {}
for g in GROUPS:
    for m, name in METHODS:
        if (g, m) not in cells:
            absent.setdefault(g, []).append(m)
note = "No bar where a method was not run: " + "; ".join(f"methods {' and '.join(ms)} on {g.lower()} files" for g, ms in absent.items()) + "." if absent else ""
s.append(f'<text x="{L}" y="56" font-size="12" fill="{INK2}">Detector confidence threshold {thr}. Numbers above the bars are percentages.</text>')
s.append(f'<text x="{L}" y="{H - 8}" font-size="12" fill="{INK2}">{note}</text></svg>')
(OUT / "e8_rates.svg").write_text("\n".join(s), encoding="utf-8")
print(f"written: {OUT / 'e8_rates.svg'} and e8_rates_values.csv; {len(cells)} measured cells, {len(GROUPS) * len(METHODS) - len(cells)} not measured")
