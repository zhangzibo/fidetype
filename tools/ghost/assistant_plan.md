# Which four items should an assistant ask someone to review?

2026-12-22. Freeze the plan, [study](assistant_study.py), [policy](../../src/fidetype/ghost/io/assistant.py)
and [source lock](assistant_lock.json) before replay. Require independent review
and commit before participant analysis. Any change needs a prospective amendment.
Prior analyses on these recordings are known. This is a new offline use of a
studied cohort. No tuning or selection on the held results.

## Outcome and scope

One request flags one item. A hit means the flagged item had a nonzero
cursor rotation. Compare hits per 20-item block against a fixed schedule at
exactly four requests. This measures how many recorded errors the assistant
surfaces for review. Nobody receives a request in this replay. It cannot
measure noticing, corrections, time saved, engagement or human benefit.
Explanations, pauses and reminders never add hits or requests. A reminder's
reference is context only. The assistant ranks a completed block. These are
post-action signals, with possible movement, feedback and eye effects.

## Frozen inputs and roles

Use [Zenodo 6415455](https://doi.org/10.5281/zenodo.6415455) under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit the
creators listed on the release. Derive aggregate review counts. Use the
[registered split and estimators](../../experiments/2026-12-22-ghost-spatial-adaptation/prereg.md)
through its read-only runner. Verify its freeze, source and data pins.
Load from the original archive and checked extracted files. No prior outputs,
external services, actions, model downloads or signal edits.

- Use all 16 people in the upstream order. S1 positions 1–320 of the other
  15 people give the generic basis and templates. For G, update the spatial
  filter on the recipient's S2 positions 1–40 and calibrate on 41–80.
  Leave 81–160 unused. Score positions 161–400 without filtering or reordering.
  Keep all upstream gates including both classes and 1,160 errors in 3,840
  held items. Held labels serve integrity and evaluation only.
- Use upstream G with eight EEG channels. Compare eyeG with three EOG leads
  and the same personal roles, and K with unchanged generic basis and
  calibration on all 80 personal labels. Also run a fully nonpersonalized
  comparator using the same generic fit as G with calibration on positions
  321–400 of those 15 donors' S1 only. Apply the upstream forecast unchanged
  with no personal update. This comparator uses a different calibration set.
  These controls are descriptive. None can rescue the primary decision.

## Paired policy replay

Divide each person's held sequence into 12 consecutive nonoverlapping blocks
of 20, continuing across run boundaries. No reshuffle, padding or drops.
Call the shared plan separately for every arm. Each input window contains
one nonabstained error StateEvent with the arm probability. Use logical
block-local times i, i+0.7, i+0.8 and good review-item provenance bound
to i. These generated timestamps and quality tags specify the replay
interface. They do not measure acquisition latency or signal quality.
Use the EEG recording source tag for these electrophysiology channels.
The eyeG arm uses only EOG and carries its own model label.

The fixed plan gets the same G windows and always returns zero-based
positions 2, 7, 12, 17 without adaptations. Adaptive plans select the four
largest probabilities, ties by smaller index. Require four distinct items
in chronological order, with the expected reasons, on every call. Reject
invalid probabilities or any budget or policy mismatch. No held labels,
feedback flags, outcomes or identifiers enter the policy. Form the choices
before scoring. Each arm has 192 blocks and 768 requests.

## Estimates, checks and decision

Report pooled hits, missed errors, wasted requests, recall (hits/errors)
and precision (hits/requests). Also report equal-person means for hits
per block, personal recall and precision. For each comparator report paired
G minus comparator changes. Use NumPy default_rng(2501) to draw 10,000
whole-person resamples with replacement, shape (10000,16), sharing draws
across arms and measures. Use linear 2.5 and 97.5 percentiles conditional
on the fitted scores. Donor sets overlap. Blocks are not independent units.

For 999 temporal controls use default_rng(2502) to draw offsets with
integers(1,20,size=(999,16,12)). Roll G probabilities forward within each
block, retain original labels and the fixed comparator, rerank with the
same tie rule and budget. Cache choices for the 19 possible shifts per
block. Compare group mean gains in hits per block. Report control mean,
central 95% range, exceedances including ties, and (1 + exceedances)/1000.
Compare integer total gains before division. Rotation retains score and
error counts but may disrupt time structure. No exchangeability claim.

**PASS** requires all three conditions for G versus fixed. Mean gain must
be at least 0.10 extra errors per block (one per ten blocks), the paired
lower bound must exceed zero, and the shift upper tail must be at most
0.05. Otherwise report FAIL on a valid comparison. The margin is an
operational choice for this fixture. No secondary pass or causal inference.

Release only group results. Require at least five contributing people and
ten items in each hit, missed, wasted and unqueried-correct cell. Withhold
a later arm if differences in personal hit counts from any released arm
are nonzero but involve fewer than five people or sum to fewer than ten
in absolute counts. Priority is G, fixed, eyeG, generic, K. Withhold all
dependent contrasts, shift summaries and decisions on a suppressed primary.
No per-person, per-block, per-event, weight or raw output.

## Reproduction

Use one masked CPU thread with OMP_NUM_THREADS, OPENBLAS_NUM_THREADS
and MKL_NUM_THREADS set to 1 and HIP_VISIBLE_DEVICES and CUDA_VISIBLE_DEVICES
set to -1. Run from the checkout with an unused tag.

```powershell
.venv\Scripts\python.exe -I -B tools/ghost/assistant_study.py --output g25-replay-01
```

Use a fresh private directory under `derived/ghost-assistant`. Write only
`aggregate.json`. Verify the repository-relative SHA-256 map (CRLF to LF)
and upstream pins before and after, and repeat the upstream input stamp
and inventory checks before writing. Fail closed on integrity errors.
Generated tests cover the policy boundary, donor isolation, counts, pairing,
temporal controls, disclosure, output confinement and changed pins.
