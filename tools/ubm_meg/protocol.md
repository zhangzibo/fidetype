# Frozen Universal Brain Model on SpanishBCBL

Prospective implementation supplement for P19-10, 2026-12-24. **Draft for independent review. No registration, run or result.** Keep the [December 18 draft](../../experiments/2026-12-18-p19-10-ubm-front-end/plan.md) at f38c12a2. This document specifies proposed answers to its open design questions. The [roadmap](../../wiki/questions/roadmap-standard.md#p19-10-frozen-ubm-front-end-on-spanishbcbl) and [D-53](../../wiki/questions/decision-queue.md#decided) govern. Research only. SpanishBCBL and the released weights have noncommercial terms. Keep inputs, manifests, embeddings and predictions private. Release aggregate results only.

## Study and controls

Use the original synchronous [M1-15 full-r1 configuration](../../experiments/2026-11-09-m1-15-sentence-context/config-full-r1.json) (blob 0374cd22f1b1) and [sentence decoder](../../src/fidetype/decoders/sentence_context.py) (a4603eed3037). Known keyboard onsets are required. One jointly trained decoder per arm gives two readouts, the auxiliary per-key head and the final noncausal sentence head.

| Arm | Input before fitting the decoder |
|---|---|
| Raw | The original full-r1 preprocessed MEG windows |
| Raw timing | A synthetic recording on that input clock, then identical windows |
| UBM | Frozen Base tokens pooled at each onset and the next patch |
| UBM timing | A synthetic recording on the processor clock, then the same frozen encoder and pooling |

**U1 primary.** Fit all four arms on the pooled train split. Select checkpoints on validation only. Compare paired target CER on the same test sentences. Retain both heads, greedy and beam decoding for each. The primary contrast is UBM minus raw for the sentence head with beam. Negative favors UBM. Report the corresponding timing-minus-real gaps in both representations. Timing controls require separate fits. A positive gap supports information beyond the timing control. Do not infer signal use from CER alone.

**U2 secondary.** Hold out one complete person at a time across all 19 people. Exclude every recording alias of the target from both source training and validation. Use every other person's train and validation items in the corresponding roles. Learn the source checkpoint anew in each arm and fold. Add an identity participant matrix with zero bias for the target after source training. At k = 0 evaluate without updates. At k = 5, 10, 20, 50 start independently from the same source state and fresh target layer. Use nested prefixes of eligible target train sentence instances, in frozen cache index then trial order. Repetitions count as instances. No replacement, label-based sorting, target validation, warm start across k or borrowing the pooled checkpoint. Score all target test instances at every k. Report each arm's curve and the paired UBM minus raw curve for both heads. A person held out of downstream fitting may have appeared in foundation-model pretraining. Check and disclose overlap before interpretation.

## Identity, splits and release

1. Have an independent publisher pin the original full-r1 cache index in original order, all 80 recording pairs, all 23 recording codes, their SDK mapping to 19 people, raw FIF parts and logs, preprocessing build, channel names/types/order, sensor geometry, sample counts, clocks and alignment evidence. Verify the original [SDK sentence split](../../src/fidetype/data/preprocess.py) by normalized target hash across all people. Preserve train/val/test, repeated trials and both sessions exactly. Do not apply the separate P11-02 cohort filters.
2. Reconcile the [SDK dataset](../../src/fidetype/decoders/dataset.py) and KeySentences eligibility with the original roster. Exclude practice, empty typed sequences, nonclass keys and trials with no class keys. Labels are the typed letters and space. Retain the actual filtered absolute key samples, including ties. Verify their block origin against trigger alignment and segment-relative offsets. Stop on ambiguous clocks, identity, manifests, split drift, incompatible counts, absent targets or fewer than 50 eligible target training instances. Never shorten the curve.
3. The publisher provides an independently verified, ordered private Block tuple with Trial entries containing indices, split, segment bounds and key times only. No text or labels in the planner. Bind it to the index with [folds](study.py). Use bind_role on each separately released KeySentences role, then use the returned order. The target training prefix alone may be presented for adaptation. Fix cache and roster digests outside this tool before use. The planner checks structure and coverage but cannot authenticate its inputs.
4. Keep test payloads sealed until independent review, registration, authorization and all training and selection decisions for the study are fixed. Use a separate scoring stage. Do not use a loader that scans test sidecar contents in the training process. Hash and verify each released role against its private receipt. The historical test split has been used previously. Disclose reuse and near-variant memorization risk. This is an exploratory comparison.

## Input and fitting contract

* **Raw.** As in KeySentences, use the SDK cache at 100 Hz and 306 sensors. Cut [onset - 20, onset + 30) in samples, clipping indices to recording edges. Use float32 K by 306 by 50. raw_windows supplies the unaugmented input and parity reference. Retain the original full-r1 training augmentations on raw and raw timing through KeySentences. Apply jitter before cutting. Validation and scoring use unaugmented inputs.
* **UBM.** Pin the [released Base checkpoint](https://huggingface.co/facebook/universal-brain-base), configuration, processor and exact dependency revisions before freeze. The public checkpoint differs from the paper model. The [official processor](https://github.com/facebookresearch/universal-brain/blob/main/universal_brain/processor.py) takes the original recording with device meg. The 100 Hz cache lacks the required bandwidth. Never upsample it as the processor input. Verify the unshifted sample origin, processed duration (within one 200 Hz sample of twice the cache length), and channel order independently. Keep 102 magnetometers and 204 gradiometers. Check the full 306 by 8 geometry and [mag/grad one-hot columns](https://github.com/facebookresearch/neuroai/blob/main/neuralset-repo/neuralset/extractors/channels.py). Freeze every encoder parameter, use evaluation and inference mode, and request tokens.
* **Alignment.** Use twice the full-r1 sample index on the 200 Hz clock. Start logical 1,600-sample windows every 1,500 samples from block zero. Assign an onset to its latest such start. Patch indices 0 through 14 always have a successor. Shift the physical read left at the recording end while keeping the logical grid. After processing, edge-repeat outside the current trial's half-open segment before encoding. Preserve simultaneous keys. Check for cross-split overlap of included event windows before release. Whole-recording filtering and scaling may couple trials. This design cannot establish trial independence or separate representation quality from context and preprocessing differences.
* **Pooling.** Verify the pinned [encoder layout](https://github.com/facebookresearch/neuroai/blob/main/neuraltrain-repo/neuraltrain/pretrain/encoder.py) with a known-order fixture before the pilot. Require 306 sensors by 16 time patches, time varying fastest, width 768. Reject registers or xtiny. Average sensors within each coil type in float32, current patch then next, mag then grad. Keep four 768-vectors per key as float16. decoder_input returns float32 K by 1,536 by 2 for the SDK collator. Set n_channels=1536, window_samples=2, time_bins=2 and have the dataset report window_samples()=2. Preserve both decoder heads and the four residual and four Transformer blocks. Use fixed features without raw-sensor augmentation in both UBM arms. This is a comparison of the two front-end recipes.
* **Timing.** Use [noise_samples](../../src/fidetype/benchmark/timing_only.py) (ec9da32169a3) with seed 0, original zero-based index ordinal and absolute sample offsets. Follow the [preprint adapter](../../experiments/2026-12-13-preprint1-lm-share-audit/adapters/sb_meg.py) (3e3434d6bc32) for raw. For UBM, replace the processor signal before the encoder with the corresponding 200 Hz noise, preserving geometry and the identical clipping rule. No real signal in the null. Overlaps reuse the same draws. Never shuffle keys, regenerate per key or renumber within a fold.
* **Fit.** Use the pinned full-r1 optimizer, seed 0, batch 16, smoothed validation typed-CER plateau rule, label smoothing 0.05 and auxiliary weight 0.3 in pooled and source fits. For positive k, propose ten fixed epochs of decoder-only AdamW at 0.00003, full-r1 betas, decay and clipping, batches of up to 16, seeded shuffle, no input augmentation or checkpoint choice. Update the shared decoder and target affine parameters. Keep other participant rows and the UBM encoder frozen.
* **Decode and summarize.** Freeze the full-r1 RETUNED CTC prefix beam (256), Spanish Tatoeba character 6-gram and LM weight 1.25 from the adapter. Verify the LM digest specified there. No LM search or LLM. Use SDK target CER per sentence, arithmetic mean within person and equal mean over people. Report paired 95% percentile intervals from 10,000 resamples of the same 19 person indices across all arms and budgets, seed 0. Intervals are descriptive given shared source training. Retain all arms and budgets or mark the study incomplete.

## Gates and cost

The December 18 setup used xtiny. A filename-only check found its configuration and weight pair in the default Hub cache and no Base pair there. The archived environment has a package entry. Filenames do not prove integrity or rule out other installations. No weights were obtained here.

The [model card](https://huggingface.co/facebook/universal-brain-base) lists about 85 million encoder parameters. Dense float32 encoder weights alone require about 340 MB before activations. One Base window has 4,896 by 768 values, 15,040,512 bytes in float32. Pooled storage is 6,144 bytes per key per representation. Measure peak memory and throughput in the sizing pilot.

Four U1 fits plus 19 times four source fits give 80 initial fits. Four positive budgets add 304 adaptation fits. With exactly five GPU hours, even ignoring adaptation and overhead, the 80 initial fits could average at most 225 seconds each. This necessary condition does not prove infeasibility. The historical xtiny setup time cannot estimate Base throughput. The roadmap's negative alternative remains unsupported.

Before any run, confirm the preprint 1 audit has written DONE, verify rights and local immutable artifacts, independently review and freeze this supplement and the actual runner. Obtain a separate CPU reservation and memory allowance for the draft's one-person Base sizing pass with training inputs only. Verify processor synchronization, token order, actual SDK batch/forward parity and peak memory. Size U1 first. Estimate U2 from its actual costs before any U2 work. Respect the shared D-53 envelope, one approved GPU queue job at a time. Stop for a prospective decision if capacity is insufficient. No direct launch path is provided.

## Generated checks only

From the repository root with the CPU SDK environment, run the focused tests.

~~~powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q tools/ubm_meg/test_study.py
~~~

The tests use synthetic manifests, arrays and processor/encoder doubles. No real weights, recordings, performance measurements, training loop or scored outputs are included.
