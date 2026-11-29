---
name: noise-report
description: Build a dated PDF noise report from stats JSON, comparison and chart PNGs - Typst compiled on Modal, never locally.
---

# Noise report

Assembles the numbers, comparison, charts and caveats into `<date>_noise-report.pdf`. The Typst
source is compiled on **Modal**, never on the laptop: no local `typst compile`.

## Inputs

- `stats.json` from `noise-metrics` (required).
- `charts/` from `noise-chart` (optional) and `compare.json` from `compare-conditions` (optional;
  adds the comparison table and its caveats).
- **Summary bullets**: write them yourself from the numbers, plainly, one per line in a text file
  (`--summary-file`). Say what was measured, what changed and by how much, with the unit. Do not
  claim more than the recordings show.
- **Notes** (`--notes-file`) and **setup lines** (`--setup-file`: microphone, interface, sample
  rate, room, position, one per line) are optional. The setup lines default to `setup_lines` in the
  user profile if present. Ask the user for anything the report should say about how it was recorded.
- Title and date: `--title`, `--date` (default today).
- Modal profile: `--modal-profile`, `$MODAL_PROFILE`, or `modal_profile` in the user profile. If
  none, stop and ask; do not fall back to compiling locally.

## Run

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/build_report.py" --stats <dir>/stats.json \
    --charts <dir>/charts --compare <dir>/compare.json --summary-file <dir>/summary.txt \
    --title "<title>" --out <dir>/reports
```

It stages `<out>/<date>_noise-report/` (`report.typ` from `templates/report.typ`, `report.json`,
the PNGs), runs `uvx modal run scripts/typst_modal.py`, and writes
`<out>/<date>_noise-report.pdf`. `--no-compile` stages only. A compile costs a fraction of a
cent; the first run builds the Modal image (about 20 s).

## Steps

1. Run `noise-metrics`, `noise-chart` and (for two or more conditions) `compare-conditions` first.
2. Write the summary file; confirm any statement that needs the user's knowledge (same gain,
   mic position, what the noise was).
3. Run the command, open page 1 of the PDF (and the figure pages) and check: units stated,
   caveats present, tables not clipped.
4. Tell the user where the PDF is.

## Customising

`templates/report.typ` reads `report.json`; to change layout, edit the template (or copy it and
pass a different one by replacing the staged `report.typ` before compiling). Fonts are Typst's
bundled ones. Do not add private details to the plugin template; they belong in the profile.

## Limits

- The report restates the caveats; it does not turn uncalibrated dBFS into dB SPL.
- It reports levels and comparisons, not health or legal conclusions.
