# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""PNG charts from recordings: level over time, 1/3-octave spectrum overlay, condition effect bars.

uv run scripts/noise_chart.py "closed=a.wav" "open=b.wav" --out charts/ [--baseline closed] \
    [--charts level_time,spectrum,condition_effect] [--cal-offset-db 0] [--title "..."]
Writes level_time.png, spectrum.png, condition_effect.png (the last needs two or more recordings).
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import npa_lib as L  # noqa: E402

COLOURS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e", "#8c564b", "#17becf", "#7f7f7f"]
TICKS = [20, 31.5, 50, 80, 125, 200, 315, 500, 1000, 2000, 4000, 8000]
TICK_LABELS = ["20", "31", "50", "80", "125", "200", "315", "500", "1k", "2k", "4k", "8k"]


def ylabel(cal):
    return "Level (dBFS, uncalibrated)" if not cal else "Level (dB, calibrated)"


def level_time(recs, out, cal, title):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for i, r in enumerate(recs):
        c = COLOURS[i % len(COLOURS)]
        sa, sc = r["_series"]["per_s_A"], r["_series"]["per_s_C"]
        ax.plot(np.arange(len(sa)), sa, color=c, lw=1.5, label=f"{r['label']} (A)")
        ax.plot(np.arange(len(sc)), sc, color=c, lw=0.9, alpha=0.45, ls=":", label=f"{r['label']} (C)")
    ax.set_xlabel("Seconds into recording (1 s Leq)")
    ax.set_ylabel(ylabel(cal))
    ax.set_title(title or "Level over time (solid: A-weighted, dotted: C-weighted)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def spectrum(recs, out, cal, title):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for i, r in enumerate(recs):
        tb = r["_series"]["third_octave"]
        ax.semilogx([c for c, _ in tb], [v for _, v in tb], color=COLOURS[i % len(COLOURS)], lw=2,
                    marker="o", ms=3, ls=["-", "--", "-.", ":"][(i // len(COLOURS)) % 4], label=r["label"])
    ax.set_xlabel("Frequency (Hz, 1/3-octave bands)")
    ax.set_ylabel(ylabel(cal))
    ax.set_title(title or "Spectrum overlay (unweighted 1/3-octave band levels)")
    ax.set_xticks(TICKS)
    ax.set_xticklabels(TICK_LABELS)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def condition_effect(recs, base, out, title):
    others = [r for r in recs if r is not base]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), gridspec_kw={"height_ratios": [1, 1.2]})
    metrics = ["LAeq", "LCeq", "LAFmax", "LCFmax"]
    w = 0.8 / len(others)
    for i, r in enumerate(others):
        d = [r[m] - base[m] for m in metrics]
        bars = ax1.bar(np.arange(len(metrics)) + i * w - 0.4 + w / 2, d, w, color=COLOURS[(i + 1) % len(COLOURS)], label=r["label"])
        ax1.bar_label(bars, fmt="%+.1f", fontsize=8)
    ax1.axhline(0, color="k", lw=0.8)
    ax1.set_xticks(np.arange(len(metrics)))
    ax1.set_xticklabels(["Leq A", "Leq C", "Fmax A", "Fmax C"])
    ax1.set_ylabel("dB vs baseline")
    ax1.set_title(title or f"Effect of condition on level, relative to '{base['label']}' (positive = louder)")
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8)
    bb = dict(base["_series"]["third_octave"])
    for i, r in enumerate(others):
        tb = [(c, v - bb[c]) for c, v in r["_series"]["third_octave"] if c in bb]
        xs = np.arange(len(tb))
        ax2.bar(xs + i * w - 0.4 + w / 2, [v for _, v in tb], w, color=COLOURS[(i + 1) % len(COLOURS)], label=r["label"])
        ax2.set_xticks(xs)
        ax2.set_xticklabels([f"{c:g}" if c < 1000 else f"{c / 1000:g}k" for c, _ in tb], fontsize=7, rotation=60)
    ax2.axhline(0, color="k", lw=0.8)
    ax2.set_xlabel("1/3-octave band centre (Hz)")
    ax2.set_ylabel("dB vs baseline")
    ax2.set_title("Effect by frequency band")
    ax2.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recordings", nargs="+", help="[label=]path[@ISO start]")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--baseline", help="label of the baseline for condition_effect (default: first)")
    ap.add_argument("--charts", default="level_time,spectrum,condition_effect")
    ap.add_argument("--cal-offset-db", type=float, default=None)
    ap.add_argument("--channel", default="auto")
    ap.add_argument("--title", help="override the title of every chart")
    a = ap.parse_args()
    cal = L.resolve_cal(a.cal_offset_db)
    recs = [L.analyse_file(s, a.channel, cal, with_series=True) for s in a.recordings]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    want = a.charts.split(",")
    base = next((r for r in recs if r["label"] == a.baseline), recs[0]) if a.baseline else recs[0]
    written = []
    if "level_time" in want:
        level_time(recs, out / "level_time.png", cal, a.title); written.append("level_time.png")
    if "spectrum" in want:
        spectrum(recs, out / "spectrum.png", cal, a.title); written.append("spectrum.png")
    if "condition_effect" in want:
        if len(recs) < 2:
            print("condition_effect needs two or more recordings; skipped", file=sys.stderr)
        else:
            condition_effect(recs, base, out / "condition_effect.png", a.title); written.append("condition_effect.png")
    print("wrote", ", ".join(str(out / w) for w in written))


if __name__ == "__main__":
    main()
