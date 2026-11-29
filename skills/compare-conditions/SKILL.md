---
name: compare-conditions
description: Compare two or more noise recordings (window open vs closed, source A vs B, before vs after) - delta table against a baseline, per-band deltas and explicit caveats about gain, mic position and the time gap.
---

# Compare conditions

Quantifies the effect of a condition by differencing recordings made under different conditions:
window open against closed, one noise source against another, before against after a
mitigation. Delta = condition minus baseline, so positive means louder.

## Inputs

- Two or more recordings (`label=path@ISO-start`), or stats JSON files from `noise-metrics`.
- **Baseline**: `--baseline <label>` (default: the first). For a mitigation, the baseline is the
  unmitigated take; for open vs closed, usually open.
- **Setup confirmation**: ask the user whether gain, microphone position and room were identical
  for every recording. Pass `--setup-confirmed` only if they say yes. If they do not know, leave
  it off: the output then carries a prominent NOT CONFIRMED caveat.
- **Time gap**: give exact start times with `@ISO` where the file has no sidecar `recording.json`;
  the script states the gap between each condition and the baseline.

## Run

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/compare_conditions.py" "closed=<a>@<iso>" "open=<b>@<iso>" \
    --baseline closed --out "<dir>/compare.json" --md "<dir>/compare.md" [--setup-confirmed] \
    [--cal-offset-db 0]
```

Output: delta of `LAeq LCeq C_minus_A LAFmax LCFmax LA10 LA90 impacts_per_min_6dB peak`,
per-1/3-octave-band deltas (when audio is given, not stats JSON), the time gap, and caveats.

## Reading the result

- A-weighted Leq delta is the headline; per-band deltas show where the condition acts (for a
  window, usually little at low frequencies, a lot at high ones). Quote bands, not just one number.
- A change in impacts per minute with little change in Leq means the character changed (steadier
  or hit-driven), not only the loudness.
- Fmax and impacts depend on the exact moments captured; treat them as indicative.

## Caveats to carry into whatever you write

The script writes them; do not drop them.

1. Same gain, microphone position and room are required; state whether the user confirmed it.
2. State the time gap between recordings: the source itself drifts (music level, machinery duty
   cycle), so the delta mixes the condition effect with that drift.
3. Levels are uncalibrated dBFS unless an offset was given: differences are valid, absolutes are not.
4. One recording per condition is one sample. Say "in these two recordings", not "always".
5. Clipping or very short recordings (under 30 s) weaken the numbers; the script flags both.

## Next

`noise-chart` makes the condition-effect bars from the same inputs; `noise-report` puts the
table and caveats into the PDF.
