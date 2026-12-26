# P14-12 · Writing-only handwriting decoder for all 254 test trials

**Prospective draft only.** No registration, resource allocation, run permission or benchmark change. Keep the published entry partial.

## Why a new decoder

The [failed audit](boundaries.md) found 478 training-tail overlaps with pre-go delays (461 train, six validation, 11 excluded). Writing alone had none. Omit all 100 trailing bins uniformly, accepting possible loss of late characters. The original cuts remain blocked.

The [known RNN result](../../experiments/2026-12-16-willett-word-lm/results.md) motivates retaining the unigram (3 to 10 exact matches on 81 trials). Calibration refused after 256/300 near-uniform and 123/300 shuffled commits. V2 fit and validation overlap track test. Reuse no weights, statistics or calibration. This single-participant follow-up is descriptive.

## Freeze the inputs and roles

1. An independent verifier checks the [ten MAT, truth and corpus pins](../../experiments/2026-12-16-willett-word-lm/plan.md#inputs-and-checks), source permissions and [SDK v0.2 roster](README.md). Require all 967 non-excluded [SDK units](../../src/fidetype/benchmark/tracks.py#L423-L446) in split order, exact role, group, fingerprint and salted hash of `session|original_zero_based_index`. Never use the pretrained reader's longer key. Isolate verification from fitting. Release only the current role.
2. Verify a separate writing-only manifest before use. For every role set `start = goCueOnsetTimeBin − 1`. Take `[start, start + numTimeBinsPerSentence)`. Require writing length equal to SDK end minus go in 10 ms bins. Verify integer bounds, one block, channel order and matrix extent. Check each cut against every other trial's delay through sentence end in that session, including same-role trials and all 33 excluded positions. Stop on any intersection or unknown boundary. Never trim or drop trials.
3. Pin cut bytes independently within each release. Require finite, real, integral threshold counts in [0, 255], shape (writing bins, 192). Use uint8 without rescaling. Require `frames == n_write` before [prepare](prepare.py). Compute channel population moments over training frames alone, SD floor 0.1. Fit seven session rows. Pool all training frames for each remaining row. Use float32 buffers and explicit session indices.
4. Use [SDK text](../../src/fidetype/adapters/willett_handwriting.py#L145-L147) for targets and references. Convert `>` to space and `~` to period. Preserve `#`, unlike [E1](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L54-L60). Require exact [track truth](../../src/fidetype/benchmark/scorecard.py#L584-L587). Only [whitespace](../../src/fidetype/benchmark/registry.py#L276-L291) changes at scoring.

## One proposed fit

Use [E1](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py) and its [update loop](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L392-L414) at `f3ad0230` as references. Fit scratch R on 527 train trials, seed 0. Use default Willett XBody, ten sessions, width 512, eight causal blocks, dropout 0.1, 98-token mean CTC, blank 0. Require nonempty encodable targets and sufficient frames including repeated characters.

Use E1 `budget_subset` all-budget order (salt `fidetype-p15-08-2026-11-19`), step RNG `[0,999999,0,step]` from zero, original generator draw order and 24,000-frame packing. Normalize once before default `augment_w`. Use E1 AdamW groups, decay 0.01, clip 1, 100-step warmup to 0.0005 then cosine toward 0.000001. Freeze step 3,000. Use 62 validation trials once for diagnostics only. No selection or tuning.

## Word readout

Freeze the [prior parser and unigram](../../experiments/2026-12-16-willett-word-lm/run.py#L39-L85) before fitting. Retain 50,000 Tatoeba words, first-seen ties, no study additions. Retain attribution and licence. [Corpus overlap](../../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/results.md) remains possible.

Use all 98-column CTC rows instead of RNN even rows. Collapse consecutive argmax repeats then remove blanks. For each nonblank run select the earliest frame maximizing its winning log probability. Break character ties by E1 index. Fix greedy word boundaries and join words with single spaces. Keep each greedy word plus known one-character substitutions from the next two nonblank, nonspace alternatives at each peak. Rank by summed peak-row log probabilities of chosen nonspace characters plus 0.4 times summed log unigram scores. Use (count + 1)/(retained total + 50,002), unknown numerator 2. Keep ten distinct prefixes after each word, lexical ties. Return descending `(text, score)` pairs or an empty list for no words.

## Guard

Call `trust.calibrate` once on **124 cal only** in track order. Use [SDK 0.2](../../src/fidetype/trust/dropin.py#L1774-L1812) sentence defaults, this callback, E1 vocabulary, blank 0, float32 log probabilities, 0.01 s, seed 0, alpha 0.05, delta 0.10, audit text off, no stream texts. Require [fit/policy/learn-then-test](../../src/fidetype/trust/dropin.py#L1734-L1740) 31/47/46. At 46, [binomial](../../src/fidetype/trust/risk_control.py#L225-L263) p is 0.0945 with zero wrong commits and 0.3232 with one. The target is marginal wrong-commit risk. Within-session dependence and drift undermine exchangeability. No precision or safety claim.

Record threshold, feasibility, LTT commits/errors and both built-in control counts and limits (15/300 each). Follow the [refusal branch](../../experiments/2026-12-16-willett-word-lm/run.py#L174-L196) with the new partition. On `NullControlError` require cause, report and sheet. Discard the candidate. Score decoder only at temperature 1. Actions and null-commit status stay unavailable. A returned infeasible or infinite-threshold guard is vacuous. A finite feasible guard can still make zero test commits.

## Locked replay and gates

Freeze decoder and guard status before test release. For each of 254 IDs run real, [hash-seeded time shuffle and zeros](../../experiments/2026-12-17-input-controls/run.py#L177-L186) on raw rows before normalization. Use the unit hash as shuffle key. Seal all outputs before joining test truth.

Per condition score greedy and actual callback top text even when withheld (empty if absent). Report exact counts/254, rates, paired gains/losses and total edits/reference characters. For returned guards report actions, coverage, actual wrong commits/254 and errors per commit (undefined at zero). Apply [SDK controls](../../src/fidetype/benchmark/scoring.py#L316-L351) to corrected top text. Pass only if both control-minus-real CER gaps have positive lower 95% bounds (2,000 paired session bootstrap draws, SDK seed 0) and a returned guard commits on ≤12/254 zeros. Report failures. Three test sessions limit bootstrap inference.

## Before execution

Require independent review, synthetic parity and resource limits before registration. The 2,574,450 training bins imply about 471 MiB of uint8 counts alone. Budget peak memory and cumulative time for one fit, validation, calibration, 600 control decisions and 762 test decodes. Require registration, authorized inputs, owner approval for safety work and separate queue admission before fitting. Stop on mismatch, nonfinite values, skipped updates, missing evidence, interruption or cap. The nonfinite stop exempts only the positive-infinity commit threshold that the SDK uses to mark a vacuous guard. No replacement run or partial comparison. Retain private evidence and report aggregates only.
