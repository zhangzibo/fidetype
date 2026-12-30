# P14-14 · Refitting the T12 L2 prefix route

Engineering draft against `10cfa34a`. Only public split metadata was checked.
No registration, training, entry or certificate. [D-67](../../wiki/questions/decision-queue.md#L123)
does not authorize T12 training.

## Where the old fits overlap

The [SDK](../../src/fidetype/benchmark/tracks.py#L397) assigns 7,900 earlier
training trials to train, each session's last training block to calibration
(880), and the public test blocks to scoring (880). Exclude competition holdout.

* **Official calibration was v2 validation.** [Preparation](../../experiments/2026-11-13-confirmatory-t12-v2/prep.py#L45)
  sorted common sessions by date. The [GRU](../../experiments/2026-11-13-confirmatory-t12-v2/train_decoder.py#L207)
  updated on eligible train examples, but [checkpoint selection and patience](../../experiments/2026-11-13-confirmatory-t12-v2/train_decoder.py#L259)
  used validation phoneme error. [Pilot choices](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L67)
  included normalization, model size, patch and optimizer. The [word trigram weight](../../experiments/2026-11-13-confirmatory-t12-v2/lm_tune.py#L16)
  used validation across all sessions. Even a [trust dry run](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L114)
  used those blocks. Freezing the winning checkpoint now leaves selection on future LTT labels.
* **The old trust pool was official test.** [v2](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L33)
  assigned 240 trials from the first eight sessions to fit, 240 from the next
  six to calibration and 400 from the last ten to evaluation. [P15-26](../../experiments/2026-11-19-p15-26-replication/run.py#L584)
  reused [P15-05](../../experiments/2026-11-16-f2-e3-llm-grounding/run.py#L595)
  settings and caches. [Ungrouped calibration](../../experiments/2026-11-19-p15-26-replication/run.py#L274)
  split the first 480 into 120/180/180, but grounding and rescoring had
  already used all 480, including the threshold set. Never carry over that
  certificate. All 880 have prior exposure, including
  [earlier aggregate inspection](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L21).
  L2 was a [secondary arm](../../experiments/2026-11-19-p15-26-replication/plan.md#L21).
  Any full replay remains retrospective.

## Partition before tuning

Keep `tracks.load_split("b2t24-t12")["entries"]` in file order, filtered to
`s == "cal"` as in `full_track.py`. With `g` the ordered session groups, reproduce
[calibrate](../../src/fidetype/trust/dropin.py#L2219) using
`dropin._group_split(np.random.default_rng(0).permutation(880), g, 0)`.
Pass the **original** order, `groups=g, seed=0` to calibration once.

| SDK part | Trials | Sessions | Use |
|---|---:|---:|---|
| Fit | 200 | 6 | Only possible upstream tuning subset |
| Policy grid | 340 | 9 | SDK policy search |
| Learn then Test (LTT) | 340 | 9 | Final prefix threshold and checks |

Verified exact coverage and pairwise session disjointness. All 24 sessions
also occur in test. The [harness](../../src/fidetype/eval/harness.py#L240)
splits fit again into 100 trials from three sessions for frame and sentence
temperatures and 100 from three others for conformal scores. Keep the latter
untouched by upstream choices.

## What to rebuild

1. Select architecture, schedule and stopping inside train only. Retrain GRU,
   output and all session affines from scratch. Bind sorted dates to the
   [learned rows](../../experiments/2026-11-13-confirmatory-t12-v2/train_decoder.py#L62)
   independently of SDK group order. Recompute [normalization](../../experiments/2026-11-13-confirmatory-t12-v2/prep.py#L62)
   in file order within each date, train then test, before permutation.
   Use [512 channels](../../experiments/2026-11-13-confirmatory-t12-v2/t12.py#L83) (`tx1` then `spikePow`),
   previous 20 trials' pooled bins within session, first 20 train trials for
   startup, SD below 1e-6 replaced by one, clip at ±10 then round to float16.
   Earlier test features enter later windows. Disclose that dependence.
   Apply controls after normalization, before [padding and decoding](../../experiments/2026-11-13-confirmatory-t12-v2/decode.py#L45).
2. Freeze independently verified [CMUdict and Tatoeba resources](../../experiments/2026-11-10-b2t25-trust/run.py#L208),
   the B2T25 beam, LM weight, edit penalty and word bonus, and the Qwen
   scorer. Rebuild corpus statistics without T12 text. Reselect the weight
   combining the [character 6-gram and word trigram](../../experiments/2026-11-13-confirmatory-t12-v2/preregistration.md#L63).
   Discard old logits, candidates, LM scores, guards and thresholds.
3. Recompute frame temperature from the exact first 100 fit streams with
   [phoneme targets](../../experiments/2026-11-13-confirmatory-t12-v2/t12.py#L35)
   (first pronunciation, stress removed, SIL separators). Match the SDK
   temperature and temper once. For generated tuning restrict [P15-05](../../experiments/2026-11-16-f2-e3-llm-grounding/run.py#L391)
   to that subset. Refit grounding τ at 95% true deficit coverage and λ by
   ungrounded rescoring WER, smaller weight on ties. Omit the diagnostic
   fluency median. Freeze [B1](../../experiments/2026-11-16-f2-e3-llm-grounding/run.py#L302)
   with rescoring, no rewrite, grounding and [SDK score ordering](../../src/fidetype/trust/types.py#L74).
4. Refit the SDK guard with phoneme log probabilities, blank 0, 80 ms frames,
   `stream_texts`, learned confidence and prefix commits. The [prefix model](../../src/fidetype/trust/dropin.py#L2458)
   uses fit plus grid (540 trials), then tests the longest gated prefix on
   LTT alone. Run 300 uniform and 300 shuffled frame controls. Stop on
   refusal. A returned guard with no commits is vacuous. Never retune.

## Limits before real use

[Assumption A4](../../docs/trust-guarantee.md#L46) also bars decoder tuning on
calibration utterances. A fit-only prototype cannot claim that guarantee.
For that route settle all upstream settings on independent train data before
SDK calibration. Justify exchangeability and [trial independence](../../src/fidetype/trust/dropin.py#L1916)
despite rolling windows, shared sessions and prior selection. Grouping alone
does neither. A valid [prefix bound](../../docs/trust-guarantee.md#L307)
would limit wrong prefixes divided by **all** trials in the pool to 5%
with 90% confidence over calibration draws. A complete commit requires exact
agreement. This gives no bound on precision among commits, individual
sessions or speed.

Require separate approval, authenticated inputs and model lineage, declared
training and tuning, and independent review of calibration. Seal one frozen
policy's real, shuffled and zero outputs before test references. Run the
[track controls and session bootstrap](../../docs/benchmark-submission.md#L191)
separately. The generated bridge declares no guarantee.
