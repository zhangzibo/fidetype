# P11-30 · Timing-only inference on the frozen asynchronous MEG decoder

2026-12-16, before paired replay. Wait for registration, implementation review
and a coordinated CPU slot. No GPU work. Keep the local inputs read-only.

## Question and scope

Does the [medium M1-09 decoder](../2026-11-11-m1-09-async-full/results.md)
retain its greedy accuracy on synthetic continuous input with the original
segment clock? Use the existing seed-0 r4b best validation checkpoint once.
Keep the participant index, keyboard-derived segment edges, sample count,
100 Hz clock, output stride and right padding. No key times, key labels,
target text or other event features enter the network. No LM or guard.

Adapt the [timing control](../2026-12-07-p6-15-timing-only/plan.md) at
the cached 306-channel input. Use one virtual standard-normal float32 recording
per block, seed 0 and zero-based ordinal in sorted cache sidecar order.
Use absolute sample indices through `noise_samples` so overlapping segments
share samples. No scaling from the measured input. The only replaced input
is the unpadded signal. Use identical CPU float32 inference for both arms.
Do not refit or select on test. This extension is separate from the
synchronous baseline's required training control.

## Admission and reporting

Require 80 blocks, 637 distinct ordered test instances, 17 normalized
targets and 19 participants. Match cache membership to archived labels,
greedy rows, stream metadata, start times and output lengths. Reproduce
the [ordered historical CER vector](../2026-11-11-m1-09-async-full/results/beam-m1-09-r4b-full-medium/per_sentence_cer.json)
from archived hypotheses. Stop on mismatch. Record the checkpoint digest.
Historical stream metadata lacks a weight digest. Roster checks cannot
prove original signal or weight byte identity.

Primary metric is mean per-instance target CER, including insertions above
one. Report timing-only minus real, both participant means (equal person
weights), and exact-sentence counts. For the primary difference resample
whole paired participants with replacement 2,000 times, seed 0 in sorted
participant order, recomputing the instance mean. Flag ambiguity if the
percentile 95% lower endpoint is at most zero. Report the archived real
mean and CPU disagreements. If CPU real CER does not reproduce the
published 0.506 to three decimals, flag the historical comparison as
inconclusive and report the paired CPU diagnostic separately.

The interval conditions on this one noise draw and fixed prompts.
Independent noise also changes the input distribution. A gap does not
identify which measured features helped or exclude timing shortcuts
learned from auxiliary training labels. Resolving that question needs a
separate training intervention. Publish aggregates only.

## Procedure

Use the isolated CPU interpreter with both GPU masks set to -1 and OMP,
MKL and OpenBLAS threads set to 1. Insert the approved temporary CPU
package directory at the front of sys.path before running `run.py` via
`runpy.run_path` as main. Use `-I -B`. Keep stdout in private TEMP.
The runner reads cache, runs and streams beneath FIDETYPE_BCI_DATA or
the home bci-data folder. It prints aggregate JSON only. Interrupt to
stop and restart from the beginning. No training, cache creation or
publication by the runner.
