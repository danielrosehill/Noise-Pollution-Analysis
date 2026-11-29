// Noise report template. Data comes from report.json beside this file (written by
// scripts/build_report.py); chart PNGs are referenced by file name from the same folder.
// Compiled on Modal by scripts/typst_modal.py, never locally.
#let d = json("report.json")
#set page(paper: "a4", margin: 1.9cm, numbering: "1")
#set text(font: "Libertinus Serif", size: 10.5pt)
#set par(leading: 0.62em, justify: false)
#show heading.where(level: 1): set text(size: 17pt)
#show heading.where(level: 2): set text(size: 12.5pt)

= #d.title

#d.subtitle

#if d.summary.len() > 0 [
  == Summary
  #list(..d.summary)
]

== Measurements

#d.unit_note

#table(
  columns: d.header.len(), inset: 5pt, stroke: 0.4pt + gray,
  ..d.header.map(h => strong(h)),
  ..d.rows.flatten(),
)

#d.definitions_note

#for c in d.charts [
  #figure(image(c.file, width: 100%), caption: c.caption)
]

#if d.compare_rows.len() > 0 [
  == Comparison of conditions

  Differences against the baseline (#d.baseline); positive means louder. Impacts are per minute.

  #table(
    columns: d.compare_header.len(), inset: 5pt, stroke: 0.4pt + gray,
    ..d.compare_header.map(h => strong(h)),
    ..d.compare_rows.flatten(),
  )
]

#if d.caveats.len() > 0 [
  == Caveats
  #list(..d.caveats)
]

#if d.setup.len() > 0 [
  == How it was recorded
  #list(..d.setup)
]

#if d.notes != "" [
  == Notes
  #d.notes
]
