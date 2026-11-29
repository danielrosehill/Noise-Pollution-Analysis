# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile"]
# ///
"""Compare two or more recordings: delta table against a baseline, per-band deltas, caveats.

uv run scripts/compare_conditions.py "closed=a.wav@2026-11-29T08:03:57" "open=b.wav@2026-11-29T08:12:30" \
    --baseline closed --out compare.json [--md compare.md] [--setup-confirmed] [--cal-offset-db 0]
Inputs may also be stats JSON files written by noise_metrics.py (no per-band deltas then).
Delta = condition minus baseline, so a positive number means louder than the baseline.
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import npa_lib as L  # noqa: E402

METRICS = ["LAeq", "LCeq", "C_minus_A", "LAFmax", "LCFmax", "LA10", "LA90", "impacts_per_min_6dB", "peak"]


def gap_text(a, b):
    try:
        s = abs((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
    except ValueError:
        return None, "unknown"
    h, rem = divmod(int(s), 3600)
    m = rem // 60
    return s, (f"{h} h {m} min" if h else f"{m} min")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("recordings", nargs="+", help="[label=]path[@ISO start] or stats JSON; at least two recordings in total")
    ap.add_argument("--baseline", help="label of the baseline (default: the first)")
    ap.add_argument("--out", help="compare JSON path")
    ap.add_argument("--md", help="also write a Markdown table here")
    ap.add_argument("--cal-offset-db", type=float, default=None)
    ap.add_argument("--channel", default="auto")
    ap.add_argument("--setup-confirmed", action="store_true",
                    help="the user confirmed same gain, same mic position and same room for all recordings")
    a = ap.parse_args()
    cal = L.resolve_cal(a.cal_offset_db)
    recs = L.load_recordings(a.recordings, a.channel, cal, with_series=True)
    if len(recs) < 2:
        sys.exit("need at least two recordings")
    labels = [r["label"] for r in recs]
    if len(set(labels)) != len(labels):
        sys.exit(f"labels must be unique: {labels}")
    base = next((r for r in recs if r["label"] == a.baseline), recs[0]) if a.baseline else recs[0]

    rows = []
    for r in recs:
        if r is base:
            continue
        d = {m: round(r[m] - base[m], 1) for m in METRICS if m in r and m in base}
        bands = None
        if "_series" in r and "_series" in base:
            bb = dict(base["_series"]["third_octave"])
            bands = {str(c): round(v - bb[c], 1) for c, v in r["_series"]["third_octave"] if c in bb}
        secs, txt = gap_text(base["start_local"], r["start_local"])
        rows.append({"label": r["label"], "vs": base["label"], "delta": d, "band_delta_db": bands,
                     "time_gap_s": secs, "time_gap": txt})

    caveats = []
    if not cal:
        caveats.append("Levels are uncalibrated dBFS: differences between these recordings are meaningful, absolute levels are not and cannot be compared with limits.")
    if a.setup_confirmed:
        caveats.append("The user confirmed the same recording gain, microphone position and room for all recordings.")
    else:
        caveats.append("NOT CONFIRMED: same recording gain, microphone position and room for all recordings. Deltas are only valid if they were identical; ask the user.")
    for row in rows:
        if row["time_gap_s"] is None:
            caveats.append(f"Time gap between '{row['vs']}' and '{row['label']}' unknown.")
        else:
            caveats.append(f"'{row['label']}' was recorded {row['time_gap']} apart from '{row['vs']}' (start times: {base['start_local']} and {next(x for x in recs if x['label']==row['label'])['start_local']}); the source level can drift in that time, so treat the delta as approximate to that degree.")
    if any("approximate" in r["start_source"] for r in recs):
        caveats.append("Some start times come from file modification times and are approximate; pass @ISO start times for exact gaps.")
    if len({r["sample_rate"] for r in recs}) > 1:
        caveats.append("Sample rates differ between recordings.")
    for r in recs:
        if r.get("clipped_samples"):
            caveats.append(f"'{r['label']}' has {r['clipped_samples']} clipped samples: its levels and peak are understated.")
        elif r["peak"] - cal > -1:
            caveats.append(f"'{r['label']}' peaks within 1 dB of full scale; check for clipping.")
        if r["duration_s"] < 30:
            caveats.append(f"'{r['label']}' is only {r['duration_s']:.0f} s long: L10/L90 and impacts per minute are unstable.")
    caveats.append("One recording per condition shows what happened in that sample, not the typical effect; the noise itself varies from minute to minute.")

    doc = {
        "schema": "noise-pollution-analysis/compare/1",
        "unit": L.unit_label(cal),
        "baseline": base["label"],
        "recordings": [{k: v for k, v in r.items() if k != "_series"} for r in recs],
        "comparisons": rows,
        "setup_confirmed": a.setup_confirmed,
        "caveats": caveats,
    }
    head = ["Condition", "vs"] + [m.replace("_per_min_6dB", "/min") for m in METRICS] + ["Gap"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for row in rows:
        lines.append("| " + " | ".join([row["label"], row["vs"]] + [f"{row['delta'].get(m, ''):+}" if m in row["delta"] else "" for m in METRICS] + [row["time_gap"]]) + " |")
    md = "\n".join(lines) + f"\n\nDelta = condition minus baseline, dB (impacts: per minute). Unit: {doc['unit']}.\n\nCaveats:\n" + "\n".join(f"- {c}" for c in caveats) + "\n"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(doc, indent=1))
        print(f"wrote {a.out}", file=sys.stderr)
    if a.md:
        Path(a.md).write_text(md)
    print(md)


if __name__ == "__main__":
    main()
