---
name: noise-chart
description: Make noise charts as PNGs from recordings - level over time (A and C weighted), 1/3-octave spectrum overlay and condition-effect bars against a baseline.
---

# Noise charts

Three standard charts, one script, consistent colours per recording. Output is PNG at 160 dpi,
ready for `noise-report` or a message.

## Inputs

- One or more recordings (`label=path`), same format as `noise-metrics`. `condition_effect` needs
  at least two and a baseline (`--baseline`, default the first).
- Optional `--charts level_time,spectrum,condition_effect` to pick a subset, `--title` to
  override titles, `--cal-offset-db` for a calibration offset.

## Run

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/noise_chart.py" "closed=<a>" "open=<b>" \
    --out "<dir>/charts" [--baseline closed] [--charts level_time,spectrum,condition_effect]
```

| File | Shows |
|---|---|
| `level_time.png` | 1 s Leq over the recording, A solid and C dotted: steady versus impulsive, and the C-A gap |
| `spectrum.png` | unweighted 1/3-octave band levels, 16 Hz to 8 kHz, one line per recording |
| `condition_effect.png` | top: overall dB change in Leq and Fmax (A and C) against the baseline; bottom: change per 1/3-octave band |

## Rules

- Axis labels say "dBFS, uncalibrated" unless an offset was applied; keep that when you caption
  the chart.
- Look at each PNG after drawing it (read the image) before handing it on; recheck labels and
  that the baseline is the one intended.
- Charts of recordings made with different gain or mic position are not comparable; see
  `compare-conditions` for the caveats.
- Add shaded bands or annotations (for example a band of interest from `spectral-analysis`) by
  editing a copy of the script, not by retouching the PNG.
