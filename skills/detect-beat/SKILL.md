---
name: detect-beat
description: Detect tempo (BPM), beat times and beat strength in a recording of nuisance music or a thumping bass heard through a wall - aubio, librosa and madmom plus an autocorrelation reference, run on Modal.
---

# Detect the beat in a noise recording

Reports tempo, beat times and how strong and regular the beat is, using established
music-information-retrieval tools cross-checked against each other and against a simple
autocorrelation reference. Built for a bar's dance music through a wall or window: a
kick drum at 110-135 BPM, energy 40-160 Hz, faint, under hiss. Accepts audio or video.

## When to use

- The user wants the BPM of the music, proof that it is a regular beat (rather than
  random thumps), or beat timestamps to line up against a log.
- After `spectral-analysis` shows periodicity of the level envelope at about 2 Hz.

## Run

Heavy work runs on Modal (CPU, about 1-2 minutes, a few cents), never on the laptop.

```bash
MODAL_PROFILE=<your profile> uvx modal run scripts/detect_beat_modal.py --path <file> \
    [--band 40-160|none] [--channel auto|left|right|mix] [--window 30] [--full-output]
```

- Uploads the file; ffmpeg decodes it (any audio or video container).
- `--channel auto` (default) picks the louder channel: a one-sided mic on a stereo
  recorder is common, and a plain mono mix would lose 6 dB. The choice and per-channel
  RMS are in `meta`.
- `--band` (default 40-160 Hz) adds a band-passed run of every method (`[band]`)
  next to the full-band run (`[full]`). `none` skips it.
- Prints JSON to stdout and writes `<file>.beats.json` (with all beat times) beside the
  input. The first run builds the Modal image (about 1 minute) and Modal prints build
  logs before the JSON; later runs are cached. Read the sidecar file, not stdout, if
  you need clean JSON.
- Spot check one more file only if asked; there is no need to run every take.

## Methods

| Key | Tool | Gives |
|---|---|---|
| `autocorr_ref` | band-pass 40-120 Hz, abs envelope at 200 Hz, autocorrelation over lags 0.35-0.8 s | BPM and `pulse` (autocorrelation peak / zero lag) per window |
| `aubio_tempo` | `aubio tempo` CLI | BPM only (the CLI prints no beats); per-window BPM from slices |
| `aubio_beat` | `aubio beat` CLI | beat times; BPM from the median inter-beat interval |
| `librosa_beat` | `librosa.beat.beat_track`, `librosa.feature.tempo` per window | beat times, BPM |
| `madmom_rnn` | madmom RNNBeatProcessor + DBN tracker | beat times, BPM (60-200 range) |

`regularity` = fraction of inter-beat intervals within 10% of the median.

## Reading the output

- **Pulse strength** (`autocorr_ref`, the only measure of how much beat there is):
  >= 0.3 clear, 0.15-0.3 weak, < 0.15 none. Judge it per window and by the median.
- **Agreement**: take the BPM as established when `autocorr_ref` and at least two of
  the other methods on the band-passed audio fall within about 3 BPM, and the per-window
  BPMs are stable. State the spread, not one number.
- **Beat trackers always answer.** aubio, librosa and madmom return a tempo and beats
  even on non-musical noise, and `regularity` can be high on nothing. Only `pulse`
  says whether a beat is present. A tracker BPM with `pulse` < 0.15 is not evidence.
- **Half/double tempo**: if a method reports about 65 or 260 instead of about 130,
  compare against the others and against the lag: the autocorrelation search window
  (0.35-0.8 s) covers 75-171 BPM, so it will not report outside that.
- **Method biases seen**: librosa quantises (129.2, 123.0 recur) and leans to its
  prior near 120; aubio on the full band read about 3-4 BPM high of the band-passed
  result; band-passing to 40-160 Hz made the methods agree more.
- Beat times from one tracker are for alignment and counting, not for sub-100 ms
  claims: the filter delay is zero (`sosfiltfilt`) but the trackers quantise to
  frames of about 6-12 ms and may lock to the off-beat.

## Limits

- A steady tempo is evidence of music or a machine, not of which venue or track.
- Levels are relative; this skill says nothing about loudness.
- Windows shorter than about 20 s give unstable BPM; very faint takes may give
  `pulse` < 0.15 everywhere, which is a finding in its own right (no detectable beat).
- Heavy tempo drift inside a window blurs the autocorrelation peak and lowers `pulse`.
- madmom 0.16.1 is old: the script patches Python 3.10 incompatibilities at import. If
  it still fails, its entry carries an `error` and the other methods are unaffected.
- Never run it locally; no Modal profile means stop and ask.

## Validated

2026-11-29, Modal CPU (2 cores), 30 s windows, band 40-160 Hz, mic on the left channel
of a stereo WAV (auto-selected: right channel RMS was about 1000x lower). Both are
bedroom takes of a bar's music, 48 kHz stereo. Reference (earlier, independent run of
the same autocorrelation method) gave 130-132 BPM, pulse 0.27-0.48 for take A.

Median BPM per method (pulse = median autocorrelation pulse strength):

| Method | A: window open, 179 s | B: window closed, faint, 119 s |
|---|---|---|
| autocorr_ref (40-120 Hz) | 129.7, pulse 0.37 (0.27-0.48) | 129.0, pulse 0.32 (0.17-0.38) |
| aubio_tempo full / band | 135.8 / 132.1 | 134.8 / 132.1 |
| aubio_beat full / band | 136.2 / 132.2 | 135.2 / 132.3 |
| librosa_beat full / band | 129.2 / 129.2 | 123.0 / 129.2 |
| madmom_rnn full / band | 130.4 / 65.2 (half tempo) | 130.4 / 127.7 |

Confirmed (observed in these runs):
- The reference method reproduced the case work on take A (about 130 BPM, pulse in the
  0.27-0.48 range) and found a clear pulse (>= 0.3, weakest window 0.17) on take B.
- All methods fall in 123-136 BPM on both takes, i.e. about 130; the band-passed
  results (129-132 for four of five methods) agree more tightly than the full-band ones.
- madmom on the band-passed take A locked to half tempo (65.2 BPM, 195 beats against
  about 390 for the others): the half/double check above is needed in practice.
- Trackers returned a tempo with regularity 0.83-1.0 on every run, including the faint
  take, so regularity alone does not show a beat is present.

Not established (inferred or not tested):
- Take B was said to show no clear pulse on the full band in earlier work. Here the
  reference method (which always band-passes to 40-120 Hz) reads a clear pulse on B, so
  that earlier statement is about a different (wider) band and is not contradicted or
  reproduced by this run.
- The true BPM is not known independently; "about 130" is the consensus, not ground truth.
- No synthetic known-tempo test was run, and no non-music negative control.
