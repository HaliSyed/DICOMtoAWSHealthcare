"""
Figures and tables for the paper, rebuilt from the saved result files only (docs/results_schema.md).

Reads CSV and JSON files under a results folder (for example `<results>/E7/age_error.csv`). It never reads DICOM
files or a database, so any figure can be rebuilt without access to the data. It writes SVG charts and Markdown
tables with no timestamps, so the same inputs always give the same bytes, and it uses only the standard library.
No number is typed in by hand: every figure and table value comes from a result file.

An input that is not there is skipped and named in the printout, for example E2(b) before its official run.

Usage:
    python paper/figures/make_figures.py --results results --out results/figures
"""

import argparse
import csv
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from xml.sax.saxutils import escape

BASIC, UTILITY = "#0072B2", "#D55E00"           # blue and vermillion: distinguishable with common colour-vision deficiencies
INK, GRID, MUTED = "#222222", "#DDDDDD", "#555555"
AGE_GROUPS = {"child_under_2": "Under 2", "adult_under_90": "2 to 89", "age_90_and_over": "90 and over"}
LOCATIONS = {"top_level": "Top-level attribute", "nested_sequence": "Nested sequence", "private_tag": "Private tag",
             "free_text": "Free text", "overall": "Overall"}


# --- reading result files ----------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _num(value) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) else x


# --- number formats ----------------------------------------------------------------------------

def _round_half_up(x, digits: int, scale: int = 0) -> str:
    """Round the decimal as it is written in the result file (not its binary float), half up, after shifting by 10**scale."""
    value = Decimal(str(float(x))).scaleb(scale)
    return str(value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def years(x) -> str:
    return _round_half_up(x, 2)


def pct(x, digits: int = 1) -> str:
    return _round_half_up(x, digits, scale=2) + "%"


def pct_range(lo, hi, digits: int = 1) -> str:
    return f"{_round_half_up(lo, digits, scale=2)} to {_round_half_up(hi, digits, scale=2)}%"


# --- SVG charts --------------------------------------------------------------------------------

def _nice_max(value: float) -> float:
    if value <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(value))
    for step in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if value <= step * exp:
            return step * exp
    return 10 * exp


def grouped_bar_chart(title: str, description: str, groups: list[str], series: list[dict], y_label: str,
                      y_max: float | None = None, value_format=lambda v: _round_half_up(v, 2),
                      axis_format=lambda v: f"{v:g}") -> str:
    """A grouped bar chart as SVG text. Each series is {name, color, values, low, high}; low and high may be None.

    value_format labels the bars and must round the same way as the tables, so a figure and its table never
    disagree. The legend is drawn only when there are two or more series (a single series is named by the title)."""
    width, height = 760, 440
    left, right, top, bottom = 76, 24, 70, 84
    plot_w, plot_h = width - left - right, height - top - bottom
    highest = max([v for s in series for v in s["values"] if v is not None] +
                  [h for s in series for h in (s.get("high") or []) if h is not None] + [0])
    top_value = y_max if y_max is not None else _nice_max(highest * 1.08)

    def y(v):
        return top + plot_h - (v / top_value) * plot_h

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'font-family="Helvetica, Arial, sans-serif" role="img">',
           f"<title>{escape(title)}</title>", f"<desc>{escape(description)}</desc>",
           f'<rect width="{width}" height="{height}" fill="#FFFFFF"/>',
           f'<text x="{left}" y="30" font-size="17" font-weight="bold" fill="{INK}">{escape(title)}</text>']
    for i in range(6):                                           # grid and y axis
        v = top_value * i / 5
        out.append(f'<line x1="{left}" y1="{y(v):.1f}" x2="{width - right}" y2="{y(v):.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{left - 8}" y="{y(v) + 4:.1f}" font-size="12" text-anchor="end" fill="{MUTED}">{escape(axis_format(v))}</text>')
    out.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<text transform="translate(20 {top + plot_h / 2:.1f}) rotate(-90)" font-size="13" text-anchor="middle" fill="{INK}">{escape(y_label)}</text>')

    group_w = plot_w / max(len(groups), 1)
    bar_w = min(group_w * 0.72 / max(len(series), 1), 96)      # capped so a single group does not become two slabs
    for gi, group in enumerate(groups):
        gx = left + gi * group_w + (group_w - bar_w * len(series)) / 2
        out.append(f'<text x="{left + gi * group_w + group_w / 2:.1f}" y="{top + plot_h + 24}" font-size="13" text-anchor="middle" fill="{INK}">{escape(group)}</text>')
        for si, s in enumerate(series):
            v = s["values"][gi]
            if v is None:
                continue
            x = gx + si * bar_w
            out.append(f'<rect class="bar" data-series="{escape(s["name"])}" data-group="{escape(group)}" data-value="{v}" '
                       f'x="{x:.1f}" y="{y(v):.2f}" width="{bar_w * 0.92:.1f}" height="{max(top + plot_h - y(v), 0):.2f}" fill="{s["color"]}"/>')
            low, high = (s.get("low") or [None] * len(groups))[gi], (s.get("high") or [None] * len(groups))[gi]
            label_y = y(v) - 6
            if low is not None and high is not None:
                cx = x + bar_w * 0.46
                out.append(f'<line class="whisker" x1="{cx:.1f}" y1="{y(low):.1f}" x2="{cx:.1f}" y2="{y(high):.1f}" stroke="{INK}" stroke-width="1.4"/>')
                for edge in (low, high):
                    out.append(f'<line x1="{cx - 4:.1f}" y1="{y(edge):.1f}" x2="{cx + 4:.1f}" y2="{y(edge):.1f}" stroke="{INK}" stroke-width="1.4"/>')
                label_y = y(high) - 6
            out.append(f'<text x="{x + bar_w * 0.46:.1f}" y="{label_y:.1f}" font-size="11" text-anchor="middle" fill="{INK}">{escape(value_format(v))}</text>')
    if len(series) >= 2:                                         # legend, centred under the axis labels
        entry_w = 150
        lx = left + (plot_w - entry_w * len(series)) / 2
        for si, s in enumerate(series):
            x0 = lx + si * entry_w
            out.append(f'<rect x="{x0:.1f}" y="{height - 34}" width="12" height="12" fill="{s["color"]}"/>')
            out.append(f'<text x="{x0 + 18:.1f}" y="{height - 24}" font-size="12" fill="{INK}">{escape(s["name"])}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# --- E7 ----------------------------------------------------------------------------------------

def _by(rows, key1, key2):
    return {(r[key1], r[key2]): r for r in rows}


def e7_age_error_chart(rows: list[dict]) -> str:
    idx = _by(rows, "profile", "age_group")
    groups = [AGE_GROUPS[g] for g in AGE_GROUPS]
    series = []
    for profile, name, color in (("basic", "Basic profile", BASIC), ("utility", "Utility profile", UTILITY)):
        pick = lambda col: [_num(idx[(profile, g)][col]) for g in AGE_GROUPS]   # noqa: E731
        series.append({"name": name, "color": color, "values": pick("median_abs_error_years"),
                       "low": pick("median_ci_low"), "high": pick("median_ci_high")})
    return grouped_bar_chart(
        "Age error by age group (E7)", "Median absolute difference in years between the true age and the age the output allows, "
        "with a 95% bootstrap interval, for the basic and utility profiles in three age groups.",
        groups, series, "Median absolute age error (years)")


def e7_uniqueness_chart(rows: list[dict]) -> str:
    idx = {r["profile"]: r for r in rows}
    series = []
    for profile, name, color in (("basic", "Basic profile", BASIC), ("utility", "Utility profile", UTILITY)):
        r = idx[profile]
        series.append({"name": name, "color": color, "values": [_num(r["unique_k1_rate"]) * 100],
                       "low": [_num(r["unique_k1_ci_low"]) * 100], "high": [_num(r["unique_k1_ci_high"]) * 100]})
    return grouped_bar_chart(
        "Studies that are unique (E7)", "Share of studies that are alone (k = 1) over age as kept, sex, modality and study month, "
        "with a 95% Wilson interval, for the basic and utility profiles.",
        ["Studies with k = 1"], series, "Unique studies (%)", y_max=100,
        value_format=lambda v: _round_half_up(v, 1), axis_format=lambda v: f"{v:.0f}")


def e7_age_error_table(rows: list[dict]) -> str:
    idx = _by(rows, "profile", "age_group")
    lines = ["| Age group | n | Basic median (95% interval) | Basic 95th | Utility median (95% interval) | Utility 95th |",
             "|---|---|---|---|---|---|"]
    for g, label in AGE_GROUPS.items():
        b, u = idx[("basic", g)], idx[("utility", g)]
        lines.append(f"| {label} | {b['n']} | {years(b['median_abs_error_years'])} ({years(b['median_ci_low'])} to {years(b['median_ci_high'])}) "
                     f"| {years(b['p95_abs_error_years'])} | {years(u['median_abs_error_years'])} "
                     f"({years(u['median_ci_low'])} to {years(u['median_ci_high'])}) | {years(u['p95_abs_error_years'])} |")
    return "\n".join(lines) + "\n"


def e7_uniqueness_table(rows: list[dict]) -> str:
    lines = ["| Profile | Unique studies (k = 1) | 95% interval | Studies with k < 5 | Patients with a unique study |",
             "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['profile'].capitalize()} | {r['unique_k1']} ({pct(r['unique_k1_rate'])}) | "
                     f"{pct_range(r['unique_k1_ci_low'], r['unique_k1_ci_high'])} | {r['k_lt_5']} ({pct(r['k_lt_5_rate'], 0)}) | "
                     f"{r['patients_with_unique_study']} of {r['patients']} |")
    return "\n".join(lines) + "\n"


# --- E3 ----------------------------------------------------------------------------------------

def e3_table(data: dict) -> str:
    lines = ["| Profile | Patients with one pseudonym | Pseudonym collisions | Gaps unchanged | Largest gap error (days) |",
             "|---|---|---|---|---|"]
    for profile, s in data.items():
        lines.append(f"| {profile.capitalize()} | {s['patients_with_one_token']} of {s['patients']} "
                     f"({pct_range(s['linkage_ci_low'], s['linkage_ci_high'])}) | {s['token_collisions']} | "
                     f"{s['intervals_checked'] - s['intervals_changed']} of {s['intervals_checked']} | {s['max_interval_error_days']} |")
    return "\n".join(lines) + "\n"


# --- E2(b), E2(a), E5 (drawn when their result files exist) --------------------------------------

def e2b_chart(rows: list[dict]) -> str:
    wanted = [r for r in rows if r["location"] in LOCATIONS]
    groups = [LOCATIONS[r["location"]] for r in wanted]
    series = [{"name": "Verifier sensitivity", "color": BASIC, "values": [_num(r["sensitivity"]) * 100 for r in wanted],
               "low": [_num(r["ci_low"]) * 100 for r in wanted], "high": [_num(r["ci_high"]) * 100 for r in wanted]}]
    return grouped_bar_chart("Planted identifiers caught by the verifier (E2(b))",
                             "Share of planted identifiers that the verifier flagged, by location, with a 95% Wilson interval.",
                             groups, series, "Detected (%)", y_max=100,
                             value_format=lambda v: _round_half_up(v, 1), axis_format=lambda v: f"{v:.0f}")


def e2b_table(rows: list[dict]) -> str:
    lines = ["| Location | Detected | Planted | Share (95% interval) |", "|---|---|---|---|"]
    for r in rows:
        if r["location"] in LOCATIONS:
            lines.append(f"| {LOCATIONS[r['location']]} | {r['detected']} | {r['planted']} | {pct(r['sensitivity'])} "
                         f"({pct_range(r['ci_low'], r['ci_high'])}) |")
    fp = next((r for r in rows if r["location"].startswith("false_positive")), None)
    if fp:
        lines.append(f"| Files with nothing planted that were flagged | {fp['detected']} | {fp['planted']} | {pct(fp['sensitivity'])} "
                     f"({pct_range(fp['ci_low'], fp['ci_high'])}) |")
    return "\n".join(lines) + "\n"


def e2a_table(rows: list[dict], detail: dict | None = None) -> str:
    lines = ["| Category | Leaking files | Quarantined (95% interval) | By residual-identifier check | Only by burned-in flag |",
             "|---|---|---|---|---|"]
    for r in rows:
        rate = f"{r['quarantined']} ({pct(r['rate'])}; {pct_range(r['ci_low'], r['ci_high'])})" if r["rate"] != "" else r["quarantined"]
        lines.append(f"| {r['category']} | {r['leaking_files']} | {rate} | {r['quarantined_by_residual_check']} | {r['quarantined_by_burned_in_only']} |")
    out = "\n".join(lines) + "\n"
    if detail:
        c = detail["not_leaking_but_quarantined"]
        out += (f"\nFiles with no failed HIPAA check: {c['files']}; quarantined anyway: {c['quarantined']} ({pct(c['rate'])}; "
                f"{pct_range(c['ci_low'], c['ci_high'])}); specificity {pct(c['specificity'])}.\n")
    return out


def e5_table(data: dict) -> str:
    lines = ["| Analysis | Raters | Agree | Kappa (95% interval) | Weighted kappa (95% interval) |", "|---|---|---|---|---|"]

    def k(d):
        e = d["estimate"]
        if e is None:
            return "undefined"
        if d["ci_low"] is None or d["ci_high"] is None:
            return f"{e:.2f} (interval undefined)"
        return f"{e:.2f} ({d['ci_low']:.2f} to {d['ci_high']:.2f})"

    for name, key in (("Primary", "primary"), ("Sensitivity", "sensitivity")):
        p = data[key]
        lines.append(f"| {name} | {data['rater_1']} and {p['rater_2']} | {p['agree']} of {p['items']} | {k(p['kappa'])} | {k(p['weighted_kappa'])} |")
    return "\n".join(lines) + "\n"


# --- build -------------------------------------------------------------------------------------

def build(results: Path, out: Path, e2a_split: str = "test") -> tuple[list[str], list[str]]:
    """Write every figure and table whose inputs exist. Returns (files written, inputs skipped).

    E2(a) is read from `E2a/<e2a_split>/`. The split defaults to "test" because the protocol makes the
    Validation split development only; a table built from it carries "validation" in its file name."""
    results, out = Path(results), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written, skipped = [], []

    def put(name: str, text: str) -> None:
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        written.append(name)

    def need(relative: str):
        path = results / relative
        if path.exists():
            return path
        skipped.append(relative)
        return None

    if p := need("E7/age_error.csv"):
        rows = read_csv(p)
        put("fig_e7_age_error.svg", e7_age_error_chart(rows))
        put("table_e7_age_error.md", e7_age_error_table(rows))
    if p := need("E7/uniqueness.csv"):
        rows = read_csv(p)
        put("fig_e7_uniqueness.svg", e7_uniqueness_chart(rows))
        put("table_e7_uniqueness.md", e7_uniqueness_table(rows))
    if p := need("E3/linkage.json"):
        put("table_e3_linkage.md", e3_table(read_json(p)))
    if p := need("E2b/sensitivity.csv"):
        rows = read_csv(p)
        put("fig_e2b_sensitivity.svg", e2b_chart(rows))
        put("table_e2b_sensitivity.md", e2b_table(rows))
    if p := need(f"E2a/{e2a_split}/leak_capture.csv"):
        detail_path = results / f"E2a/{e2a_split}/leak_capture_detail.json"
        put(f"table_e2a_leak_capture_{e2a_split}.md",
            e2a_table(read_csv(p), read_json(detail_path) if detail_path.exists() else None))
    if p := need("E5/agreement.json"):
        put("table_e5_agreement.md", e5_table(read_json(p)))
    return written, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--out", type=Path, default=Path("results/figures"))
    parser.add_argument("--e2a-split", choices=("test", "validation"), default="test",
                        help="which MIDI-B split to tabulate for E2(a); validation is development only")
    args = parser.parse_args(argv)
    written, skipped = build(args.results, args.out, args.e2a_split)
    print(f"wrote {len(written)} files to {args.out}: {', '.join(written) or 'none'}")
    if skipped:
        print("skipped (input not found): " + ", ".join(skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
