"""Shared helpers for the noise-metrics, compare-conditions, noise-chart and noise-report scripts.

Not run directly. Imported by sibling scripts (the script directory is on sys.path).
Dependencies (numpy, scipy, soundfile) are declared by each calling script via `uv run --with`
or its inline script metadata.

Conventions
- Levels are dB re digital full scale (dBFS) plus an optional calibration offset. Without an
  offset they are RELATIVE and uncalibrated: compare recordings with each other, never with limits.
- A/C weighting: IEC 61672 analogue prototypes, bilinear transform, second-order sections.
- Fast time weighting: 125 ms exponential, first 0.5 s discarded (filter settling).
- L10 / L90: 90th / 10th percentile of 1-second Leq values (level exceeded 10% / 90% of the time).
- Impacts per minute: onsets of the 20 Hz-sampled LAF crossing LA90 + 6 dB, onsets closer than
  0.3 s merged into one.
"""
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

PROFILE_PATH = Path(os.environ.get("NPA_PROFILE", Path.home() / ".config/noise-pollution-analysis/profile.json"))
THIRD_OCTAVE_CENTRES = [16, 20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500,
                        630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000]
IMPACT_THRESHOLD_DB = 6.0
IMPACT_MERGE_S = 0.3


def load_profile():
    """User profile (mic, interface, default labels, Modal profile, cal offset). {} if absent."""
    try:
        return json.loads(PROFILE_PATH.read_text())
    except (OSError, ValueError):
        return {}


def db(x):
    return 10 * np.log10(np.maximum(x, 1e-20))


def weighting_sos(kind, fs):
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
    w = lambda f: 2 * np.pi * f
    if kind == "A":
        z = [0] * 4
        p = [-w(f1)] * 2 + [-w(f2), -w(f3)] + [-w(f4)] * 2
        k = w(f4) ** 2 * 10 ** (2.0 / 20)
    else:
        z = [0] * 2
        p = [-w(f1)] * 2 + [-w(f4)] * 2
        k = w(f4) ** 2 * 10 ** (0.062 / 20)
    return signal.zpk2sos(*signal.bilinear_zpk(z, p, k, fs))


def load_audio(path, channel="auto", start=None, end=None):
    """Return (mono float64 array, fs, info). channel: auto (louder channel), mix, or 0-based index."""
    x, fs = sf.read(str(path), always_2d=True, dtype="float64")
    info = {"channels_in_file": int(x.shape[1])}
    if start is not None or end is not None:
        a = int((start or 0) * fs)
        b = int(end * fs) if end is not None else x.shape[0]
        x = x[a:b]
        info["span_s"] = [start or 0, end]
    rms = np.sqrt((x ** 2).mean(0))
    info["channel_rms_dbfs"] = [round(float(20 * np.log10(r + 1e-12)), 1) for r in rms]
    if x.shape[1] == 1:
        info["channel_used"] = 0
        return x[:, 0], fs, info
    if channel == "mix":
        info["channel_used"] = "mix"
        return x.mean(1), fs, info
    idx = int(np.argmax(rms)) if channel == "auto" else int(channel)
    info["channel_used"] = idx
    return x[:, idx], fs, info


def fast_level_sq(sq, fs):
    a = 1 - np.exp(-1 / (0.125 * fs))
    return signal.lfilter([a], [1, a - 1], sq)[int(fs * 0.5):]


def per_second_db(sq, fs):
    n = len(sq) // fs
    return db(sq[: n * fs].reshape(n, fs).mean(1))


def count_impacts(fast_sq, fs, la90):
    """Impacts per minute from the fast level (see module docstring)."""
    step = max(int(fs / 20), 1)
    dec = fast_sq[::step]
    above = db(dec) > la90 + IMPACT_THRESHOLD_DB
    onsets = np.flatnonzero(above[1:] & ~above[:-1])
    merge = int(round(IMPACT_MERGE_S * 20))  # 0.3 s at the 20 Hz sampling = 6 samples
    ev = []
    for o in onsets:
        if not ev or o - ev[-1] > merge:
            ev.append(o)
    minutes = len(dec) / 20 / 60
    return len(ev), (len(ev) / minutes if minutes > 0 else 0.0)


def weighted_series(x, fs):
    """Per-weighting squared signal, fast level and 1 s levels (dBFS, uncalibrated)."""
    out = {}
    for k in "AC":
        sq = signal.sosfilt(weighting_sos(k, fs), x) ** 2
        out[k] = {"sq": sq, "fast": fast_level_sq(sq, fs), "per_s": per_second_db(sq, fs)}
    return out


def compute_metrics(x, fs, cal_offset_db=0.0):
    """All stats for one mono signal. Levels include cal_offset_db."""
    ser = weighted_series(x, fs)
    r = {}
    for k in "AC":
        s = ser[k]
        r[f"L{k}eq"] = float(db(s["sq"].mean())) + cal_offset_db
        r[f"L{k}Fmax"] = float(db(s["fast"].max())) + cal_offset_db
        r[f"L{k}10"] = float(np.percentile(s["per_s"], 90)) + cal_offset_db
        r[f"L{k}90"] = float(np.percentile(s["per_s"], 10)) + cal_offset_db
    la90_raw = r["LA90"] - cal_offset_db
    n, per_min = count_impacts(ser["A"]["fast"], fs, la90_raw)
    r["impacts"] = n
    r["impacts_per_min_6dB"] = per_min
    r = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()}
    r["C_minus_A"] = r["LCeq"] - r["LAeq"]
    r["peak"] = float(20 * np.log10(np.abs(x).max() + 1e-12)) + cal_offset_db
    r["clipped_samples"] = int((np.abs(x) >= 0.999).sum())
    r["duration_s"] = len(x) / fs
    return {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()}, ser


def third_octave(x, fs, lo=16, hi=8000, cal_offset_db=0.0):
    """Unweighted 1/3-octave band levels from a Welch PSD (0.5 Hz resolution). List of (centre_hz, dB)."""
    f, pxx = signal.welch(x, fs, nperseg=min(len(x), int(fs * 2)), noverlap=None)
    df = f[1] - f[0]
    out = []
    for c in THIRD_OCTAVE_CENTRES:
        if c < lo or c > hi or c * 2 ** (1 / 6) > fs / 2:
            continue
        m = (f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))
        if m.any():
            out.append((c, float(db(pxx[m].sum() * df)) + cal_offset_db))
    return out


def parse_spec(spec):
    """'label=path[@ISO-start]' or 'path' -> (label, path, start_iso|None)."""
    start = None
    m = re.search(r"@(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?)$", spec)
    if m:
        start = m.group(1).replace(" ", "T")
        spec = spec[: m.start()]
    if "=" in spec and not Path(spec).exists():
        label, path = spec.split("=", 1)
    else:
        path = spec
        label = Path(path).parent.name if Path(path).stem in ("audio", "recording") else Path(path).stem
    return label, Path(path).expanduser(), start


def guess_start(path, duration_s, explicit=None):
    """(ISO start, source). Explicit @start, else sidecar recording.json start_local, else file mtime - duration."""
    if explicit:
        return explicit, "given"
    for side in (path.parent / "recording.json", path.with_suffix(".json")):
        try:
            v = json.loads(side.read_text()).get("start_local")
            if v:
                return str(v)[:19], f"sidecar {side.name}"
        except (OSError, ValueError, AttributeError):
            pass
    t = datetime.fromtimestamp(path.stat().st_mtime) - timedelta(seconds=duration_s)
    return t.isoformat(timespec="seconds"), "file mtime minus duration (approximate)"


def analyse_file(spec, channel="auto", cal_offset_db=0.0, start=None, end=None, with_series=False):
    label, path, start_iso = parse_spec(spec)
    x, fs, info = load_audio(path, channel, start, end)
    metrics, ser = compute_metrics(x, fs, cal_offset_db)
    st, src = guess_start(path, len(x) / fs, start_iso)
    rec = {
        "label": label,
        "file": str(path),
        "start_local": st,
        "start_source": src,
        "sample_rate": fs,
        **info,
        **metrics,
    }
    if with_series:
        rec["_series"] = {"per_s_A": ser["A"]["per_s"] + cal_offset_db, "per_s_C": ser["C"]["per_s"] + cal_offset_db,
                          "third_octave": third_octave(x, fs, cal_offset_db=cal_offset_db)}
    return rec


def unit_label(cal_offset_db):
    return "dBFS (uncalibrated, relative)" if not cal_offset_db else f"dB (calibration offset {cal_offset_db:+g} dB applied)"


def resolve_cal(arg):
    """CLI value, else profile cal_offset_db, else 0."""
    if arg is not None:
        return float(arg)
    return float(load_profile().get("cal_offset_db", 0.0) or 0.0)


def load_recordings(specs, channel, cal, with_series=False):
    """Specs may be audio specs or stats JSON files from noise-metrics (series unavailable for JSON)."""
    recs = []
    for s in specs:
        p = Path(s.split("@")[0].split("=", 1)[-1]).expanduser()
        if p.suffix == ".json" and p.exists():
            data = json.loads(p.read_text())
            recs.extend(data["recordings"])
        else:
            recs.append(analyse_file(s, channel, cal, with_series=with_series))
    return recs
