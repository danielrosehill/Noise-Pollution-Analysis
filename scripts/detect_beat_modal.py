"""Beat / tempo detection for nuisance-noise recordings, run on Modal (CPU).

Usage:
    modal run scripts/detect_beat_modal.py --path recording.wav \
        [--band 40-160] [--channel auto|left|right|mix] [--window 30]

Uploads the file, runs every method in a Modal image (debian slim + ffmpeg +
aubio-tools + librosa [+ madmom if it installs]), prints JSON to stdout and writes
<path>.beats.json next to the input. Needs `modal` (uv tool install modal) and a
Modal profile; use `modal profile activate <name>` or MODAL_PROFILE=<name>.

Methods, each run on the full band ("full") and, unless --band none, on the band-passed
audio ("band"):
    aubio_tempo   `aubio tempo` CLI: BPM and beat times
    aubio_beat    `aubio beat` CLI: beat times, BPM from median inter-beat interval
    librosa_beat  librosa.beat.beat_track (beat times) + onset-envelope tempo
    madmom_rnn    madmom RNNBeatProcessor + DBNBeatTrackingProcessor (if available)
Reference method ("autocorr_ref", always on the raw audio): band-pass 40-120 Hz,
abs envelope at 200 Hz, autocorrelation over lags 0.35-0.8 s -> BPM; pulse strength =
autocorrelation peak / zero-lag; per window.
"""

import json
import subprocess
import tempfile
from pathlib import Path

import modal

app = modal.App("detect-beat")

image = (
    modal.Image.debian_slim(python_version="3.10")
    .apt_install("ffmpeg", "aubio-tools", "build-essential", "libsndfile1")
    .pip_install("numpy<2", "scipy", "librosa==0.10.2.post1", "soundfile", "cython<3")
    .run_commands("pip install madmom==0.16.1 || echo MADMOM_INSTALL_FAILED")
)


def _regularity(beats):
    """Fraction of inter-beat intervals within 10% of the median interval."""
    import numpy as np

    if len(beats) < 4:
        return 0.0
    ibi = np.diff(beats)
    med = float(np.median(ibi))
    return round(float(np.mean(np.abs(ibi - med) < 0.1 * med)), 3)


def _bpm_from_beats(beats):
    import numpy as np

    if len(beats) < 3:
        return None
    return round(60.0 / float(np.median(np.diff(beats))), 1)


def _summ(beats, window, dur, bpm=None):
    import numpy as np

    beats = [float(b) for b in beats]
    wins = []
    t = 0.0
    while t < dur - 1e-6:
        wb = [b for b in beats if t <= b < t + window]
        wins.append({"start": t, "bpm": _bpm_from_beats(wb), "beats": len(wb)})
        t += window
    return {
        "bpm": bpm if bpm is not None else _bpm_from_beats(beats),
        "bpm_from_intervals": _bpm_from_beats(beats),
        "beat_count": len(beats),
        "regularity": _regularity(beats),
        "per_window": wins,
        "beat_times": [round(b, 3) for b in beats],
    }


def _aubio(cmd, wav):
    out = subprocess.run(
        ["aubio", cmd, "-i", wav, "-r", "22050", "-B", "1024", "-H", "256"],
        capture_output=True, text=True,
    )
    return out.stdout, out.stderr


def _run_methods(wav, dur, window):
    import librosa
    import numpy as np

    res = {}
    # aubio tempo: the CLI prints only a final "<bpm> bpm" line, so per-window BPM is
    # obtained by running it on each window slice.
    try:
        import soundfile as sf

        def tempo_of(path):
            so, _ = _aubio("tempo", path)
            for ln in so.splitlines():
                p = ln.split()
                if len(p) == 2 and p[1] == "bpm":
                    return round(float(p[0]), 1)
            return None

        x, sr0 = sf.read(wav)
        wins, t = [], 0.0
        while t < dur - window / 2:
            seg = x[int(t * sr0): int((t + window) * sr0)]
            sp = wav + f".w{int(t)}.wav"
            sf.write(sp, seg, sr0, subtype="PCM_16")
            wins.append({"start": t, "bpm": tempo_of(sp)})
            t += window
        res["aubio_tempo"] = {"bpm": tempo_of(wav), "per_window": wins}
    except Exception as e:
        res["aubio_tempo"] = {"error": repr(e)}
    try:
        so, _ = _aubio("beat", wav)
        beats = [float(x.split()[0]) for x in so.splitlines() if x.split()]
        res["aubio_beat"] = _summ(beats, window, dur)
    except Exception as e:
        res["aubio_beat"] = {"error": repr(e)}
    # librosa
    try:
        y, sr = librosa.load(wav, sr=22050, mono=True)
        oenv = librosa.onset.onset_strength(y=y, sr=sr)
        tempo, bf = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, units="frames")
        bt = librosa.frames_to_time(bf, sr=sr)
        r = _summ(bt, window, dur, round(float(np.atleast_1d(tempo)[0]), 1))
        # per-window tempo from the onset envelope itself (not from sparse beats)
        hop = 512
        fw = int(window * sr / hop)
        wins = []
        for i in range(0, len(oenv), fw):
            seg = oenv[i:i + fw]
            if len(seg) < fw // 2:
                break
            tp = librosa.feature.tempo(onset_envelope=seg, sr=sr, hop_length=hop)
            wins.append({"start": i * hop / sr, "bpm": round(float(tp[0]), 1)})
        r["per_window"] = wins
        res["librosa_beat"] = r
    except Exception as e:
        res["librosa_beat"] = {"error": repr(e)}
    # madmom
    try:
        import collections
        import collections.abc

        for n in ("MutableSequence", "Iterable", "Mapping", "MutableMapping", "Callable"):
            if not hasattr(collections, n):
                setattr(collections, n, getattr(collections.abc, n))
        import numpy as np

        np.float, np.int = float, int  # madmom 0.16.1 uses removed numpy aliases
        from madmom.features.beats import DBNBeatTrackingProcessor, RNNBeatProcessor

        act = RNNBeatProcessor()(wav)
        bt = DBNBeatTrackingProcessor(fps=100, min_bpm=60, max_bpm=200)(act)
        r = _summ(bt, window, dur)
        r["activation_mean_at_beats"] = (
            round(float(np.mean(act[(np.array(bt) * 100).astype(int).clip(0, len(act) - 1)])), 3)
            if len(bt) else 0.0
        )
        res["madmom_rnn"] = r
    except Exception as e:
        res["madmom_rnn"] = {"error": repr(e)[:200]}
    return res


def _autocorr_ref(x, sr, window):
    import numpy as np
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, [40, 120], btype="band", fs=sr, output="sos")
    env = np.abs(sosfiltfilt(sos, x))
    fr = 200
    hop = sr // fr
    n = len(env) // hop
    env = env[: n * hop].reshape(n, hop).mean(1)
    out = []
    wlen = window * fr
    for i in range(0, n - wlen // 2, wlen):
        seg = env[i:i + wlen]
        if len(seg) < wlen // 2:
            break
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
        if ac[0] <= 0:
            out.append({"start": i / fr, "bpm": None, "pulse": 0.0})
            continue
        lo, hi = int(0.35 * fr), int(0.8 * fr)
        k = lo + int(np.argmax(ac[lo:hi]))
        out.append({"start": i / fr, "bpm": round(60.0 * fr / k, 1),
                    "pulse": round(float(ac[k] / ac[0]), 3)})
    pulses = [w["pulse"] for w in out]
    bpms = [w["bpm"] for w in out if w["bpm"] and w["pulse"] >= 0.15]
    return {
        "bpm": round(float(np.median(bpms)), 1) if bpms else None,
        "pulse_strength_median": round(float(np.median(pulses)), 3) if pulses else 0.0,
        "pulse_strength_max": round(float(np.max(pulses)), 3) if pulses else 0.0,
        "per_window": out,
    }


@app.function(image=image, cpu=2, memory=4096, timeout=900)
def analyse(data: bytes, filename: str, band: str, channel: str, window: int) -> dict:
    import numpy as np
    import soundfile as sf
    from scipy.signal import butter, sosfiltfilt

    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / ("in" + Path(filename).suffix)
        src.write_bytes(data)
        # decode to float WAV, keep channels so a one-sided mic can be selected
        full = Path(td) / "dec.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ar", "44100",
                        str(full)], check=True)
        x, sr = sf.read(str(full), always_2d=True)
        rms = [float(np.sqrt(np.mean(c ** 2))) for c in x.T]
        if channel == "auto":
            ch = int(np.argmax(rms))
            mono = x[:, ch]
            chosen = f"auto->{['left', 'right'][ch] if x.shape[1] == 2 else ch}"
        elif channel == "left":
            mono, chosen = x[:, 0], "left"
        elif channel == "right":
            mono, chosen = x[:, -1], "right"
        else:
            mono, chosen = x.mean(1), "mix"
        dur = len(mono) / sr
        meta = {"file": filename, "duration_s": round(dur, 2), "sample_rate": sr,
                "channels": int(x.shape[1]), "channel_rms": [round(r, 6) for r in rms],
                "channel_used": chosen, "window_s": window}
        variants = {"full": mono}
        if band.lower() != "none":
            lo, hi = (float(v) for v in band.split("-"))
            sos = butter(4, [lo, hi], btype="band", fs=sr, output="sos")
            y = sosfiltfilt(sos, mono)
            variants["band"] = y / (np.max(np.abs(y)) + 1e-12) * 0.9
            meta["band_hz"] = [lo, hi]
        results = {"autocorr_ref": _autocorr_ref(mono, sr, window)}
        for name, sig in variants.items():
            p = Path(td) / f"{name}.wav"
            sf.write(str(p), sig, sr, subtype="PCM_16")
            for m, v in _run_methods(str(p), dur, window).items():
                results[f"{m}[{name}]"] = v
        return {"meta": meta, "methods": results}


@app.local_entrypoint()
def main(path: str, band: str = "40-160", channel: str = "auto", window: int = 30,
         full_output: bool = False):
    p = Path(path)
    out = analyse.remote(p.read_bytes(), p.name, band, channel, window)
    # beat_times go to the file; stdout stays compact unless --full-output
    Path(str(p) + ".beats.json").write_text(json.dumps(out, indent=1))
    if not full_output:
        for v in out["methods"].values():
            v.pop("beat_times", None)
    print(json.dumps(out, indent=1))
