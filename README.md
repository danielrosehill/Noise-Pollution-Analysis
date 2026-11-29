# Noise Pollution Analysis

Agent skills for documenting a noise nuisance at home and analysing recordings of it at
the frequency level: which frequencies make it bothersome, whether it is tonal, cyclic,
impulsive or low-frequency, and what the measurements suggest about its source.

Stage 1 (this release): workspace, sample logging, spectral analysis, sound-level metrics,
condition comparison, charts and PDF reports.
Stage 2 (planned): mitigation (masking, ANC, isolation) driven by the analysis.

## Skills

- `install-analysis-tools`: check and install the CLI toolchain (ffmpeg, sox, aubio, uv)
  and smoke-test it.
- `setup-noise-workspace`: create a workspace folder for noise sources, devices, samples
  and reports.
- `log-noise-sample`: add a recording with its metadata (device, app, audio source, room,
  mic position, conditions) and get advice on recording well.
- `spectral-analysis`: spectrograms (ffmpeg, sox), impact timing and hum/whine pitch
  tracking (aubio), measurements (analysis script), then a frequency-level report.
- `detect-beat`: tempo, beat times and beat strength of nuisance music (aubio, librosa,
  madmom and an autocorrelation reference, cross-checked) on Modal, via
  `scripts/detect_beat_modal.py`.
- `isolate-nuisance`: subtract the room background using a background take (sox
  `noiseprof`/`noisered`), extract a band, and make before/after spectrograms.
- `noise-metrics`: A- and C-weighted Leq, Fmax, L10, L90 and impacts per minute from a WAV
  or FLAC, to a stats JSON; uncalibrated dBFS unless a calibration offset is given.
- `compare-conditions`: window open vs closed, source A vs B, before vs after: delta table,
  per-band deltas and caveats (same gain and mic position, time gap between recordings).
- `noise-chart`: level over time, spectrum overlay and condition-effect bars as PNGs.
- `noise-report`: stats, comparison and charts into a dated PDF; Typst is compiled on Modal
  (never locally), template in `templates/report.typ`.

## Toolchain

| Tool | Used for |
|---|---|
| ffmpeg | decoding, full-range log-frequency spectrograms |
| sox (SoX_ng) | 0-1 kHz and 0-250 Hz zoom spectrograms, background subtraction, band extraction |
| aubio | impact onset times, pitch tracking of hums and whines |
| uv + `scripts/analyse_noise.py` | the numbers: spectrum, 1/3 octaves, tonal peaks, harmonic families, periodicity, excess over background |

Versions, install names per OS, verified commands and test results, and the tools
evaluated and rejected: `references/toolchain.md`. Friture (live spectrum) and REW
(calibrated measurement mic) are suggested for interactive use.

## Analysis script

`scripts/analyse_noise.py` runs standalone with `uv`:

```bash
uv run scripts/analyse_noise.py recording.wav --out analysis/ [--background quiet.wav] \
  [--start 5 --end 95] [--calibration-offset 94.0]
```

It writes `analysis.json` plus plots and reports:

- long-term average spectrum at ~0.5 Hz resolution;
- 1/3-octave band levels, unweighted and A-weighted;
- tonal peaks with prominence over the local spectral floor, grouped into harmonic
  families (mains hum, motors, fans);
- periodicity of the level envelope (compressor or pump cycling, music beat);
- L10/L50/L90, crest factor, clipping;
- per-band excess over a background recording, when one is supplied;
- warnings for lossy formats, low sample rates and phone low-frequency roll-off.

Levels are dBFS (relative) unless you pass a calibration offset.

## Metrics, charts and reports

```bash
uv run scripts/noise_metrics.py "closed=a.wav" "open=b.wav" --out out/stats.json
uv run scripts/compare_conditions.py "closed=a.wav" "open=b.wav" --baseline closed --out out/compare.json
uv run scripts/noise_chart.py "closed=a.wav" "open=b.wav" --out out/charts
uv run scripts/build_report.py --stats out/stats.json --charts out/charts --compare out/compare.json \
  --summary-file out/summary.txt --out out/reports        # compiles on Modal
```

Levels are uncalibrated dBFS unless `--cal-offset-db` (or the profile) is set. The report needs a
Modal account and profile; `--no-compile` stages the Typst folder without compiling. What these
were generalised from: `docs/generalisation.md`.

## User profile

Optional file `~/.config/noise-pollution-analysis/profile.json` (override the path with
`$NPA_PROFILE`). Scripts read it if present; the plugin never ships personal values.

```json
{
  "microphone": "your mic model",
  "interface": "your audio interface",
  "default_rooms": ["bedroom", "living room"],
  "default_conditions": ["window open", "window closed"],
  "cal_offset_db": 0,
  "modal_profile": "your-modal-profile",
  "setup_lines": ["Microphone: ...", "Interface and sample rate: ...", "Room and position: ..."]
}
```

`cal_offset_db` is used when `--cal-offset-db` is not given; `modal_profile` when
`--modal-profile` and `$MODAL_PROFILE` are not; `setup_lines` fill the report's "How it was
recorded" section. Skills may offer these labels as defaults and ask once to save new ones.

## Recording tips

Use an unprocessed audio source. On Android, ASR Voice Recorder with the audio source
set to **Unprocessed**, WAV at 48 kHz. Place the phone on a soft surface, keep quiet,
record 1 to 5 minutes, and if possible record a background take with the nuisance
absent. Full guide: `references/recording-guide.md`.

## Requirements

`ffmpeg`, `sox`, `uv`; `aubio` recommended. The `install-analysis-tools` skill installs them.

## Installation

```bash
claude plugins marketplace add danielrosehill/Claude-Code-Plugins
claude plugins install noise-pollution-analysis@danielrosehill
```

## Workspace layout

See `references/workspace-layout.md`. The workspace belongs to you and can live
anywhere; the plugin keeps only a pointer to it in
`${CLAUDE_USER_DATA:-~/.local/share/claude-plugins}/noise-pollution-analysis/config.json`.

## License

MIT
