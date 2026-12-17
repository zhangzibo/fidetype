# P4-33 · MEG prefix regression · 2026-12-17

Prospective protocol for review before public-data measurement. The
[prior validation](results.md) checked flags, units, spectra and scaling.
This check asks whether changing a later input changes earlier outputs or
completed flag reports from the public causal preset.

## Fixed inputs

Use [the original MEG selection](validate.py) on the local research-only
SpanishBCBL FIF tree. Sort participant directories excluding names with
`__`, take every max(1, floor(count / 3)) starting at zero and keep the
first three. In each, take the first sorted recursive FIF excluding tapping
and stems with a hyphen. No substitutions. Read seconds [30, 34) once
without preloading. Use all 306 MEG columns including marked bad channels,
at the recorded 1000 or 2048 Hz. Use float32 in T for magnetometers and
T/m for gradiometers, in picked order. Use recorded line frequency or
50 Hz if absent. No logs, labels, cached transforms or Maxwell filtering.

## Paired check

For each recording use two fresh default `preset("meg", ...)` pipelines
with those units and line frequency. Replay the real four seconds and a
copy with the fourth second replaced by zeros. Require distinct input
tails. Both use two successive two-second calls with no reset. Drain
flags after each call. The common prefix ends **inside** call two.

Require 200 finite output rows at 100 Hz and two complete one-second
reports per call at the expected offsets. Compare the first 300 output
rows per pair across all channels, checking the cut against `src_index`.
Compare the first three reports in order, including all fields and
per-channel arrays. Use exact equality with identical array shapes,
dtypes and bytes. Count differing output rows and differing reports.
Report the output and report differences in the fourth second separately
as a perturbation check. They do not enter the prefix result.

Pass only with zero prefix differences across all three pairs (900 rows
and nine reports). Report any mismatch. Missing, short, nonfinite,
unsupported or incomplete input or output stops the check as incomplete.
No tuning, exclusions or replacement recordings. This tests these fixed
chunks during startup only. It cannot establish general causality, steady
state behavior, noise removal quality or equivalence to offline tSSS.

## Execution

Review [the script](meg_prefix.py) and [generated tests](test_meg_prefix.py)
first. After clearance use the isolated project CPU Python with `-I -B`
and `meg_prefix.py --public-meg`. Set both GPU masks to -1 and OpenMP,
MKL, OpenBLAS and NumExpr thread counts to 1 before startup. Read one
short excerpt at a time. Emit only pooled counts and status to stdout.
Exit 0 for pass, 1 for mismatch, 2 for incomplete. No file output.
