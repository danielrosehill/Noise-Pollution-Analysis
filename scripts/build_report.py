# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Assemble a dated PDF report from stats JSON + chart PNGs. Typst is compiled on Modal.

uv run scripts/build_report.py --stats stats.json --charts charts/ --out reports/ \
    --title "Noise measurements" [--compare compare.json] [--summary-file summary.txt] \
    [--notes-file notes.txt] [--subtitle "..."] [--date 2026-11-29] [--no-compile]

Stages <out>/<date>_noise-report/ with report.typ (from templates/report.typ), report.json and the
PNGs, then runs scripts/typst_modal.py via `uvx modal run` and writes <out>/<date>_noise-report.pdf.
summary-file: one bullet per line. Modal profile: --modal-profile, else $MODAL_PROFILE, else the
`modal_profile` key of the user profile file. No Modal profile means: stop and ask.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE = Path(os.environ.get("NPA_PROFILE", Path.home() / ".config/noise-pollution-analysis/profile.json"))
CAPTIONS = {
    "level_time.png": "Level over time. Solid lines A-weighted, dotted C-weighted, 1 s Leq. Steady sources give flat lines, impulsive ones jump.",
    "spectrum.png": "Unweighted 1/3-octave band levels, one line per recording.",
    "condition_effect.png": "Effect of the condition against the baseline, overall (top) and by frequency band (bottom).",
}


def fmt(v, plus=False):
    if v is None or v == "":
        return ""
    return f"{v:+.1f}" if plus else f"{v:.1f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stats", required=True)
    ap.add_argument("--charts", help="folder with PNGs from noise_chart.py")
    ap.add_argument("--compare", help="compare.json from compare_conditions.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Noise measurements")
    ap.add_argument("--subtitle")
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--summary-file")
    ap.add_argument("--notes-file")
    ap.add_argument("--setup-file", help="one line per item: microphone, interface, sample rate, room, position")
    ap.add_argument("--modal-profile")
    ap.add_argument("--no-compile", action="store_true", help="stage the folder only")
    a = ap.parse_args()

    stats = json.loads(Path(a.stats).read_text())
    prof = {}
    try:
        prof = json.loads(PROFILE.read_text())
    except (OSError, ValueError):
        pass
    lines = lambda f: [l.strip() for l in Path(f).read_text().splitlines() if l.strip()] if f else []
    setup = lines(a.setup_file)
    if not setup and prof.get("setup_lines"):
        setup = list(prof["setup_lines"])

    header = ["Recording", "Start", "Length", "Leq A", "Leq C", "C - A", "Fmax A", "L10 A", "L90 A", "Impacts/min"]
    rows = []
    for r in stats["recordings"]:
        rows.append([r["label"], r["start_local"].replace("T", " ")[:16], f"{r['duration_s']:.0f} s",
                     fmt(r["LAeq"]), fmt(r["LCeq"]), fmt(r["C_minus_A"]), fmt(r["LAFmax"]), fmt(r["LA10"]),
                     fmt(r["LA90"]), fmt(r["impacts_per_min_6dB"])])
    cmp_header, cmp_rows, baseline, caveats = ["Condition", "Leq A", "Leq C", "Fmax A", "Impacts/min", "Gap"], [], "", []
    if a.compare:
        c = json.loads(Path(a.compare).read_text())
        baseline = c["baseline"]
        for row in c["comparisons"]:
            d = row["delta"]
            cmp_rows.append([row["label"], fmt(d.get("LAeq"), 1), fmt(d.get("LCeq"), 1), fmt(d.get("LAFmax"), 1),
                             fmt(d.get("impacts_per_min_6dB"), 1), row["time_gap"]])
        caveats = c["caveats"]
    elif not stats.get("calibrated"):
        caveats = ["Levels are uncalibrated dBFS: compare recordings with each other, not with legal limits."]

    stage = Path(a.out) / f"{a.date}_noise-report"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    charts = []
    if a.charts:
        for name in ("level_time.png", "spectrum.png", "condition_effect.png"):
            f = Path(a.charts) / name
            if f.exists():
                shutil.copy(f, stage / name)
                charts.append({"file": name, "caption": CAPTIONS[name]})
    doc = {
        "title": a.title,
        "subtitle": a.subtitle or f"Report date {a.date}. Levels: {stats['unit']}.",
        "summary": lines(a.summary_file),
        "unit_note": f"Levels are {stats['unit']}. A-weighting follows human hearing; C-weighting counts low frequencies almost in full, and a C minus A gap of 10 dB or more is a common sign of a low-frequency noise problem.",
        "definitions_note": "Leq: energy-average level. Fmax: highest 125 ms fast-weighted level. L10 / L90: level exceeded for 10% / 90% of the time (from 1 s levels). Impacts: onsets of the fast A level more than 6 dB above L90, merged within 0.3 s, per minute.",
        "header": header, "rows": rows, "charts": charts,
        "compare_header": cmp_header, "compare_rows": cmp_rows, "baseline": baseline,
        "caveats": caveats, "setup": setup,
        "notes": "\n".join(lines(a.notes_file)),
    }
    (stage / "report.json").write_text(json.dumps(doc, indent=1))
    shutil.copy(HERE.parent / "templates" / "report.typ", stage / "report.typ")
    print(f"staged {stage}", file=sys.stderr)
    if a.no_compile:
        return
    profile = a.modal_profile or os.environ.get("MODAL_PROFILE") or prof.get("modal_profile")
    if not profile:
        sys.exit("No Modal profile (--modal-profile, $MODAL_PROFILE or profile.json modal_profile). Staged only; ask the user.")
    pdf = Path(a.out) / f"{a.date}_noise-report.pdf"
    env = {**os.environ, "MODAL_PROFILE": profile}
    subprocess.run(["uvx", "modal", "run", str(HERE / "typst_modal.py"), "--src", str(stage / "report.typ"),
                    "--out", str(pdf)], check=True, env=env)
    print(pdf)


if __name__ == "__main__":
    main()
