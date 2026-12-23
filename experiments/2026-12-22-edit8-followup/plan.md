---
title: T15 word-decoder sensitivity at edit penalties 12 and 8
type: experiment
task: P14-24
updated: 2026-12-22
---

# T15 edit penalty follow-up

Pre-registration dated 2026-12-22, based on `8bb91409`. This is a sensitivity analysis of the rows deferred by [P14-21](../2026-11-17-p14-21-edit8-rows/plan.md). Historical outcomes are known. This plan makes no independent replication, deployment, clinical safety or generalization claim. Run only after independent review, parent commit and parent approval. Amend before measurement if needed. Keep all historical plans and results intact.

## Question and reference gate

Does the word point obtained without the 16 evaluation tune items change any reported downstream metric by at least the P14-15 half-width? Use the original B2T '25 decoder. Fix LM weight 1.0 and word bonus 3.0. Instantiate a fresh decoder with edit 12, then a fresh decoder with edit 8. Leave the archived phoneme log probabilities, seeds, policies, controls, user simulations and all other parameters fixed. Repeat fitting where the original method fitted. Keep saved-guard consumers frozen.

For each family independently, finish the entire edit-12 reference first. Match the pinned committed T15 aggregates in [compare.py](compare.py). Require exact counts, row sets, schedule, flags and control results, with numeric rates at printed precision. The default is four decimals. The explicit exceptions in `_PLACES` cover thresholds, precision, exact sentences and resampling. Ignore timing, cache diagnostics and descriptive metadata. Record changed config IDs when the checked outcomes match. Historical aggregate agreement cannot certify per-item identity.

Any gate failure stops that invocation before opening or computing the family's edit-8 rows, including on resume. Other families can run separately. A refusal, missing arm, mismatched source, interrupted row or undefined denominator gives no positive or negative conclusion for the affected comparison. Preserve failures. Do not tune, substitute an archive, retrain, change cutoffs or fill gaps from published results.

## Inputs and exclusions

- Require both the preprint audit and P15-49 DONE markers. Keep E2 closed. The P5-25 and P5-26 projection holds and D-27 preparation pause remain in force. Use none of their projected inputs, scores or decisions.
- Use the [original prep](../2026-11-13-m4-01-02-lookahead/prep.py) roster and the validation-only member selection in [prepare_t15.py](../frozen-score-online-replay/prepare_t15.py). From the local Brain-to-Text '25 archive, open only named `data_val.hdf5` members for roster sessions with validation trials. Sort group names. Even positions give val_select, odd positions give val_eval. Keep the original within-part index before OOV filtering. Calibration has no exclusions. Reconstruct the three evaluation exclusions from the public [benchmark split](../../src/fidetype/benchmark/splits/halluc-v0.1/b2t25-t15-val-eval.json) with `ids_from_rule`. Require matching L0 decoder keys in both sources before reading a group's `sentence_label`. Normalize as in the original prep and regenerate symbols with its CMUdict rules. No neural feature dataset access, feature NPZs, train/test members, mixed text metadata, external downloads, historic sentence caches or transcript logs.
- Require 722 calibration and 701 evaluation items, session then index order. Check the 4,675 evaluation words and the committed benchmark's ordered IDs, reference hashes and seed-0 control definition, including its control digest. The [trust rerun sources](../2026-11-17-trust-reruns-m4-13/common.py) are M4-12 fixed0 and M4-13 long0 at L0, 41 symbols, 80 ms frames. Take only the matching split from each archive. Require the four original decode sidecars, counts and published checkpoint hashes, including dedicated held-out decodes. Disable M4-13 CPU fallback. Sidecars establish declared provenance. They do not independently authenticate historical matrix bytes.
- Reuse the original word-count cache, lexicon and character LM read-only. For F2 verify the local Qwen2.5-1.5B Q4_K_M SHA-256 from the original config. Keep its context, prompt, greedy rewrite and seed. Use one CPU thread for inference and batching. Recompute scores and rewrites locally. A difference due to library or thread settings must still pass the reference gate.

## Four comparisons

| Family | Fixed scope and procedure |
| --- | --- |
| `precision` | [M4-13 P5-02](../2026-11-17-p5-02-precision-m4-13/run.py) and the P14-03 decode function. Refit the base and all four targets 0.50, 0.80, 0.90, 0.95. Retain both 1,000-draw resampling checks, 175 items per half. |
| `updates` | [P15-03](../2026-11-17-p15-03-f1-m4-13/plan.md), all seven scheduled proposals, M4-12 initial champion, both decoders and the reversed challenger. Seeds 0 and 1, oracle and feedback-r0.3. Keep each 48-item check distinct from phase C. Verify each fresh in-memory ledger and rejection invariants. No neural training. |
| `m4-12` | All eight [P15-05](../2026-11-16-f2-e3-llm-grounding/plan.md) arms, all eight primary and two most_right [P15-06](../2026-11-16-p15-06-halluc-bound/plan.md) arms. Also the [P15-07](../2026-11-16-p15-07-halluc-bench/results.md) three saved systems, both table and conservative fluency, protocol 0.1 only. |
| `m4-13` | [M4-13 F2](../2026-11-17-f2-m4-13/plan.md), same 8 + 10 arms plus all eight V-single variants. Exclude T12 throughout. |

Fit F2's fluency threshold, temperature, grounding threshold and LM weight using val_select only per original recipe. Seed 0, 300 null trials per null control. Reuse a RAM n-best, score and rewrite cache across arms within a decoder and edit setting. Refill misses through the same model. P15-07 uses the three original saved guards, historical grounding parameters, LM weight and fluency threshold for both edits. Check their identities and require full score coverage. Never refit a benchmark guard or publish a new card.

Preserve the historical first list item before the [grounding sort correction](../2026-11-17-f2-m4-13/results.md) for reference reporting only. Observe the corrected sorted pipeline output on the same calls for both effects. A fully rejected list stays empty. Guards always receive the normal sorted list. Verify all available published corrected counts and identify rows without corrected references.

## Analysis

For each defined metric use edit 8 minus edit 12. Flag a nonzero absolute change at least as large as the edit-12 95% interval half-width (numerical tolerance 1e-12). A family has an effect if any decided metric qualifies. Report all denominators, undefined comparisons and individual effects. This descriptive rule has no family-wise error guarantee. The arms share trials.

- Use Wilson half-widths for rates with their actual denominators. Precision and conditional error require commits on both sides. Use a trial bootstrap for pooled sorted WER, 2,000 resamples, seed 0, half the 97.5th minus 2.5th percentile difference. For protocol 0.1 use the committed card's real-track CP95 half-width, Wilson if zero width.
- Precision compares base top-1-right and can-commit rates, then target commit, wrong-commit and conditional precision. Updates compares those three decision rates in phase C and proposal acceptance for each seed and user. Report checks, resampling and selections separately.
- F2 compares sorted WER and exact sentences, commits, wrong commits, conditional error, offers, fluent wrong commits, unsupported words per shown word, and joint guard blocks where applicable. For each benchmark card compare real commit, wrong, fluent-wrong, conditional error and fluent-among-wrong rates. Keep controls separate. Report all pass-to-fail changes, including uniform and shuffled counts above 1/300 or unsupported swaps above 2/701 on F2, and the original protocol 0.1 rule on cards.
- This follow-up does not redefine the original success criteria. After the run and result review, the records owner can add dated notes to the original pages. No individual rows, data, text, weights or private paths go in Git.

## Operation

From the repository root, set the environment and run only the generated checks before approval.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$dir='experiments/2026-12-22-edit8-followup'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider --noconftest "$dir/test_run.py" "$dir/test_compare.py"
```

After approval only, use one detached Windows process. The same command resumes. Replace `all` with one family name to run only that pair. Do not launch a second run while active.

```powershell
Start-Process -WindowStyle Hidden -FilePath .venv\Scripts\python.exe -ArgumentList '-I','-B',"$dir/run.py",'run','all'
.venv\Scripts\python.exe -I -B "$dir/run.py" status
.venv\Scripts\python.exe -I -B "$dir/run.py" stop
```

Status and stop are separate operator commands. Under `<bci-data>/derived/2026-12-22-edit8-followup/`, check `status.json` and the family comparison files. A stop targets the current process token. Heartbeat every 15 seconds, stale after 60. The OS releases the exclusive file lock on exit. Exit 2 signals a failed gate or error and 3 a watchdog stop. Check the stage and preserve the last complete checkpoint before investigating any failure.

Start with at least 8 GiB or 25% available RAM, whichever is higher. Stop below 4 GiB or 12.5%, at 6 GiB private memory, below 2 GiB free disk, or after 36 hours per invocation. Probe failures stop work. Estimates based on previous four-thread runs are about 7 min for precision, 74 min for updates and 2 h for M4-13 F2 per setting. Budget substantially longer for single-thread fresh scoring, roughly 12–36+ hours total and 2.5–4.5 GB RAM for F2. No automatic retries.

Use atomic, checksummed private aggregate checkpoints per complete setting, update seed/user, F2 preparation and arm, cards and family comparison. Bind them to the method and asset hashes, library versions and ordered validation projection digest. Keep only text-free guard configurations for dependencies. Scratch guards belong to this run alone. Retain no trial-level checkpoints. An interrupted unit restarts from its beginning and rebuilds RAM caches. A changed identity blocks reuse. Do not delete or overwrite evidence to force a restart.
