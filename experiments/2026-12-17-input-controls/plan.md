# P6-06 · Neural input controls for two v0.2 entries

Prospective plan, 2026-12-17. Freeze this file and independently review the
implementation before inference. Source baseline `c3af4ac2`. This is a
retrospective benchmark audit. Only inventory, file hashes, metadata joins
and previously reported outcomes were available to this assessment.

## Question and existing evidence

Does either perturbation of the neural sequence worsen CER relative to
real input? How often does the unchanged policy commit on zeros?
The [original entries](../2026-11-16-p6-02-scorer/results.md) permuted
**output** frames and substituted uniform probabilities. Keep these
manifests, results and rankings intact. Write separately named aggregate
cards using the [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py).
Do not attribute one decoder's controls to another.

## T12, primary, all 880

- Local inventory includes 24 train and 24 test MAT files. The 24 v2
  session archives contain 880 validation and 880 pool feature arrays.
  Pool headers give 264,874 time bins, 512 float16 features per bin.
  Hashing the session, test partition and zero-based trial index via
  `tracks.id_hash` matched all 880 track truth keys. Both the validation
  and pool log-probability caches contain 880 entries. No raw rebuild.
- Before use pin a private ordered SHA-256 inventory of all session
  archives and verify it independently against the preparation source
  and available provenance. Require exact unique coverage and order by
  [track](../../src/fidetype/benchmark/tracks.py) key, matching checkpoint
  session, pool text, truth, payload hash, original submission and shape.
  Use the same track calibration guard, [tcfg-da682400ae229448](../2026-11-16-p6-02-scorer/results/guard-t12.json).
  The packaged T12 guard uses a different split. No recalibration.
- Follow [decode.py](../2026-11-13-confirmatory-t12-v2/decode.py) in
  memory. Load the verified checkpoint on CPU, eval mode, no gradients,
  one trial per forward. Take pool_X at the **network input**, after
  frozen rolling normalization and clipping. Convert to float32. Use
  real, shuffled and zeros. For shuffled, apply the original
  [shuffled_frames](../2026-11-16-p6-02-scorer/run.py) seed rule to the
  input instead of logits. Use NumPy default_rng seeded by the first
  eight hex digits of SHA-256 of the UTF-8 track unit hash, interpreted
  in base 16. Permute whole rows once within each trial, keeping channels
  together. For zeros use zeros_like on the same input. Perturb before
  short-trial padding, causal smoothing, session transform and patching.
  Preserve session, length, history used for normalization and decoder
  state initialization. No alternate shuffle draws.
- Apply the original log_softmax, 80 ms phoneme stream, tuned word
  decoder, word LM and callback in stage_t12. Use the saved guard with
  that callback and the same decide and guard_row conversion. Require
  exact action, candidate list and offer size replay of the archived
  real submission from cached real logits before pairing. Check the
  original stand-ins reproduce their card. Run CPU real as well as both
  controls. Report max absolute CPU versus stored log-probability
  difference, top-1, candidate-list and action disagreements and CER
  change. Use CPU real for paired scoring. Any real decision or candidate
  difference requires a distinct CPU variant and explicit review before
  attributing controls to the historical entry. Never combine mismatched
  real and control pipelines. Also derive the original always-commit
  comparator from the same top choices, with no guarantee.

## Willett, separate partial entry

The published RNN supplies probabilities for 81/254 test sentences.
There is no verified rerun of those weights here. Retain the original
stand-in note. The [word correction](../2026-12-16-willett-word-lm/results.md)
does not recover that network.

The ten sentence MAT files, v2 weights and built-in release guard are
local. Weight and guard hashes match the [manifest](../../src/fidetype/pretrained/manifests/willett-hw-v2.json).
The [v2 producer](../2026-11-29-p14-65-willett-hw-v2/run.py) already
ran a time permutation and zeros **before** model normalization.
All three frozen test archives contain 80 matrices. The original
[built-in test](../2026-11-29-p14-65-willett-hw-v2/results/test-builtin.json)
reported 0 commits and 77 offers on real, 0 commits and 0 offers on
either neural control. The [whole-block study](../2026-12-16-willett-calibration/results.md)
also used those 80 sentences with different policies.

Private metadata join using the original session and zero-based trial
index, never text, gives these counts. Independently verify disjointness,
role assignment and non-exclusion before scoring.

| Benchmark set | v2 pool | v2 validation | v2 held out |
|---|---:|---:|---:|
| All 254 | 193 | 34 | 27 |
| Published 81 | 49 | 5 | 27 |

Use **all 27** intersecting held-out sentences across three sessions
(7, 10, 10 in sorted size order). Declare partial coverage 27/254 and
regime other. Exclude all training and validation overlap. A full card
needs a separately registered track-clean retrain. No ranking or
generalization claim from three sessions.

Use the pinned v2 test arrays at their original indices. Verify on the
27 by regenerating all three inputs with the original reader, go cue
through sentence end plus up to 100 same-block tail bins, original
item_rng(test, original index, timeshuf) and zeros_like on raw counts.
Use the same v2 model and session. Require equal finite shapes and
allclose to frozen float32 log-probabilities (absolute tolerance
1e-5, relative 0). Do not apply log_softmax twice. Retain the original
track truth and duration, disclose the extra context and make no
real-time speed claim. Reproduce the released built-in guard with both
manifest offer gates on the frozen arrays. Verify its full 80-item
action counts above before extracting the 27. Use guard_row as for
T12, with the handwriting vocabulary and native frame period. No new
LM, fit, policy selection or threshold changes.

## Scoring and stopping

Use scorecard.score, B=2,000, seed 0, paired session cluster resampling
(the scorer uses seed + 11 for gaps). For each card show counts,
coverage, real and both control CERs, control minus real gaps with
95% intervals, commits, offers and abstentions for each condition,
the zeros commit fraction, control basis and actual scorer status.
Each lower gap endpoint must exceed zero and zeros commits must be
at most 5%. Report every failure including the expected always-commit
failure. No multiplicity-adjusted inference, safety certification from
these controls, or claim that timing, session or LM information was
removed. Never silently drop a unit. Stop the affected arm on missing
pins, inconsistent joins, nonfinite values, replay failure or unsafe
resource pressure. Report discrepancies separately.

Use only the isolated project CPU interpreter after coordination,
one thread for BLAS, OpenMP and torch, HIP and CUDA hidden with -1.
The project environment lacks torch. A separate existing TEMP runtime
reports 2.9.1+cpu in its version file. Verify import, CPU build and
pins before use. No installation or download. Keep all sources read-only,
use new private TEMP scratch only, checkpoint by completed session with
input and code hashes, and resume only matching work. No concurrent
timing work. Publish only reviewed aggregates and file hashes. No
private rows, identifiers, predictions, prompts or weights in Git.

## Local SHA-256 pins

Code and committed manifests use the baseline above. Check each private
artifact before deserialization. Resolve paths from local configuration.
Keep both truth digests in a separate private TEMP file. Require an
independent check of each truth file against the track and verify its
private digest before reading it. Never publish the truth pins.

| File | SHA-256 |
|---|---|
| T12 best.pt | 5317b0600a5cbfc6679116d2c47f4da1007a1544a63962d8dbdf9308f1063787 |
| T12 logprobs.npz | db858561bc5cce1d671b8ef75b4cc9b18dec882ed463f341830b98cb801b1cbe |
| T12 word LM | ebfba4cf2da1e356cab51e4d80e50d33ba8dc17f061bfdfac72beed3dcabb7cf |
| Word counts | a6143894c6b64d13852656774c63f492547ec17e684ac4be8fd5cd2dfa8c393f |
| Character LM | 616a201e4c846490f99849aad0eaa98877d19ac05380f2c180f4d25fbcc3c538 |
| Pronunciation dictionary | 81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22 |
| T12 guard units | 0c8b72309e8ffae108313437ec7839c7608cd2f0961e78ce9b7531220d7e914c |
| Willett splits | 903b7feba47981efeba08d99200137be5c199aba5ef7b31d05e07bcbc9dc8eb8 |
| Willett items | aac9078cb46d9ae6b0fa9520a7525eb02f655a86acf56789bd81dd157faed1ac |
| Willett lp_test_real | a9c59ba21593a853492af267af06284b3589716cc5270ea0a7f70e29623c34bf |
| Willett lp_test_timeshuf | 2ecab08b4b3e2636a256ae485d117f46c0bb921d71f43017dfded91cf1731e85 |
| Willett lp_test_zero | d9dab623b3be053a89ec05ae0ccb33ff89ddaa688f2c296f75a42f19c6246f31 |
