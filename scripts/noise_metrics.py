# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile"]
# ///
"""A/C-weighted Leq, Fmax, L10, L90 and impacts per minute from WAV/FLAC files.

uv run scripts/noise_metrics.py [label=]file.wav[@2026-11-29T08:12:30] ... --out stats.json \
    [--cal-offset-db 0] [--channel auto|mix|0|1] [--start S --end S]
Levels are uncalibrated dBFS unless a calibration offset is given (flag, or profile cal_offset_db).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import npa_lib as L  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="[label=]path[@ISO start time]")
    ap.add_argument("--out", help="stats JSON path (default: print only)")
    ap.add_argument("--cal-offset-db", type=float, default=None,
                    help="dB added to every level (94 dB calibrator reading minus its dBFS reading). Default: profile or 0 = uncalibrated")
    ap.add_argument("--channel", default="auto", help="auto (louder channel), mix, or 0-based index")
    ap.add_argument("--start", type=float, help="analyse from this second")
    ap.add_argument("--end", type=float, help="analyse to this second")
    a = ap.parse_args()
    cal = L.resolve_cal(a.cal_offset_db)
    recs = [L.analyse_file(s, a.channel, cal, a.start, a.end) for s in a.files]
    for r in recs:
        r["unit"] = "dB" if cal else "dBFS"
    doc = {
        "schema": "noise-pollution-analysis/stats/1",
        "unit": L.unit_label(cal),
        "calibrated": bool(cal),
        "cal_offset_db": cal,
        "definitions": {
            "Leq": "energy-average level over the recording",
            "Fmax": "maximum of the 125 ms fast-weighted level (first 0.5 s discarded)",
            "L10/L90": "level exceeded for 10% / 90% of 1 s Leq values",
            "impacts_per_min_6dB": "onsets of fast A level above LA90 + 6 dB, onsets within 0.3 s merged, per minute",
            "peak": "maximum absolute sample level, unweighted",
        },
        "recordings": recs,
    }
    text = json.dumps(doc, indent=1)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text)
        print(f"wrote {a.out}", file=sys.stderr)
    print(text)


if __name__ == "__main__":
    main()
