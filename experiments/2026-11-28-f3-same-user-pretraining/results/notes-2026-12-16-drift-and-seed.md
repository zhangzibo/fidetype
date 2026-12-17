# Plan A follow-up | Drift trigger and pretraining seed

Post hoc, 2026-12-16. This note applies the [registered rules](../plan.md)
(`d7b699b`, §§7–9, 13) and [amendment 1](../amendment-1.md) to the
[committed summary](summary.json) at `3ec9f211`. It changes no verdict.

## P15-74 · The drift trigger did not fire

Plan A calls for a drift study to explain **harm from correctly labelled
pretraining**. For a trained cell, `P-neg` requires the 95% interval for
CER(R) − CER(P) wholly below zero and negative differences on at least
four of five target seeds. R starts from scratch. P uses the participant's
earlier labelled sessions.

**Zero of five cells qualified.** All five P vs R comparisons were `WIN`.
The primary fresh track at 12 sentences per session (F/12) gained 0.3910
CER [0.3551, 0.4251], positive on five of five seeds. F/12, O/12 and O/24
were `P-own-labels`. F/3 and O/3 were `P-invalid-win` because the pipeline
label control failed. The negative PD vs R comparisons concern deranged
source labels. Neither those comparisons nor the failed low-budget controls
meet the trigger.

The table pairs differences of unrounded F/12 session means in
`table.F` with the lags in `days_since_last_source.F`.

| Days after last source session | 2 | 7 | 9 | 44 | 126 |
|---|---:|---:|---:|---:|---:|
| CER(R) − CER(P) | 0.3872 | 0.3775 | 0.3922 | 0.4169 | 0.3796 |

Each lag identifies one session. The same model within each target run
trained jointly on all five sessions, including labelled examples from
the session being evaluated. Session differences and elapsed time cannot
be separated here. The primary metric pools sentences within seed, so
these session differences need not average to the primary gain. There is
no observed primary harm to diagnose. A study of decay with time would
need its own registration even though all five observed gains are positive.

## P15-75 · Keep one seed for the fixed-checkpoint result only

The decision supported here is whether to retain **this checkpoint** as
a candidate for the tested F/12 setup. Plan A fixed source seed 0 before
training. The [pretraining gate](pretrain.json) fixes one P and one PD
checkpoint per track before target evaluation. Amendment 1 §8 pairs their
initialization and batch randomness. No source seed was selected by test
performance. For reuse of those weights, retraining the source model would
change the object being evaluated.

At F/12 the five target seeds 30–34 gave gains of 0.3347 to 0.4386.
P also beat PD by 0.6537 CER. P passed the time shuffle (C1), pipeline
derangement (C2*, PD with deranged target labels against normal P) and
target-only derangement (C2, P with deranged target labels against normal
P). These checks support the registered interpretation for this checkpoint.
They do not test sensitivity to source initialization.

Let g(s) be the mean paired F/12 gain over the same five target seeds if P
starts from a checkpoint pretrained with seed s. Only g(0) was observed. The five target
seeds share it, leaving **one source realization and zero degrees of
freedom for between-seed sample variance**. The 10,000 paired bootstrap
draws resample target seeds and sentences while holding s fixed. Neither
PD (changed labels) nor O (changed sessions and source pool) replicates
P-F. Even the sign of the average over three seeds is undetermined.
With g(0) ≈ 0.390951, two other gains averaging below −0.195476 would
reverse it. This arithmetic illustrates sensitivity only.

One source seed suffices for the conditional result. **Repeatability after
retraining remains unknown.** A claim about the recipe across seeds would
require a separately registered comparison with at least three pretraining
seeds, matched target runs and C2 controls for each, reporting P vs R by
source seed and across seeds. Plan A supplies no such estimate.
