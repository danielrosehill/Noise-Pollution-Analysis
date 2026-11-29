# What the 0.3.0 skills were generalised from

Version 0.3.0 adds `noise-metrics`, `compare-conditions`, `noise-chart` and `noise-report`. They
were generalised on 2026-11-29 from a one-off analysis of several recordings of a noise nuisance
made in one room before and after closing a window. The one-off was a set of scripts:

| One-off piece | Became |
|---|---|
| A/C weighting, Leq, Fmax, L10/L90, impacts per minute, written to a stats file | `scripts/noise_metrics.py` and `scripts/npa_lib.py`; metric definitions unchanged |
| Spectrum, level-over-time and window-effect plots | `scripts/noise_chart.py` (`spectrum`, `level_time`, `condition_effect`) |
| Open-versus-closed difference by frequency band | `scripts/compare_conditions.py` (generic baseline, any number of conditions) |
| A Typst report compiled on Modal | `scripts/build_report.py`, `scripts/typst_modal.py`, `templates/report.typ` |

Changes made in generalising:

- Hard-coded recording folders, labels, colours, microphone and room names became arguments
  and a user profile file (README, "User profile").
- Levels are labelled uncalibrated dBFS unless `--cal-offset-db` (or the profile) supplies an offset.
- The report text is data-driven from `report.json`, so nothing about a particular case lives in
  the template.
- Comparison now states the time gap and whether the user confirmed identical gain and microphone
  position, as caveats written into the output.

Definitions (also in `noise-metrics`): fast weighting 125 ms, first 0.5 s discarded; L10/L90 are the
90th/10th percentiles of 1 s Leq; an impact is an onset of the 20 Hz-sampled fast A level crossing
LA90 plus 6 dB, with onsets within 0.3 s merged.

Validation (2026-11-29): on two real recordings the new scripts matched the earlier numbers to
0.1 dB (Leq, Fmax, L10, L90, peak). Impacts per minute differed by one event on one recording
(11.7 against 12.0): the one-off used the LA90 rounded to 0.1 dB as the threshold, the script uses
the unrounded value. The first Modal compile of `templates/report.typ` succeeded.
