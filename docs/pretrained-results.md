# Pretrained decoder results

One result section for each pretrained decoder, and one for the safe-WPM numbers. Each section gives the metric per dataset, the controls, the limits, the exact configuration and the command that reruns it.

**Status:** Development: results of offline replays on public recordings ([status levels](glossary.md#status-levels)). These are write-ups, not papers. They have no peer review.

The model cards (`fidetype decoders info <name>`) link to these sections. How to load the models: [Pretrained decoders](pretrained-decoders.md). The licence check of each model: [Licence audit of the pretrained weights](weights-licence-audit.md).

## Read this first

- Every number is an **offline replay** of a public dataset. None is a user study or a clinical result.
- Each model is trained on one dataset. Most are for **one participant**. They do not transfer to a new person or a new device without new calibration.
- Only `willett-hw-v2` and `toronto-semg-cnn` have hosted weights ([Hugging Face](https://huggingface.co/fidetype); `ftp.load(name, download=True)` gets them). For the other models, the reruns work only on a machine with the weights and the public dataset. Each rerun script names its local paths at the top.
- "Rerun" means: the packaged NumPy runtime (`fidetype.pretrained`) reads the public data files and recomputes the number of the model card. It does not use the training code.

| Model | Signal | Main metric (set) | Value | Rerun with the package | Trust guard |
|---|---|---|---|---|---|
| [`t15-m4-13`](#t15-m4-13) | implant, attempted speech | greedy phoneme error rate (701 validation trials) | 0.1210 | 0.1210 | packaged: 104 commits, 17 wrong |
| [`t12-v2`](#t12-v2) | implant, attempted speech | greedy phoneme error rate (400 test trials) | 0.269 | 0.2695 | packaged: 25 commits, 15 wrong (400 / 400 decisions equal) |
| [`willett-hw`](#willett-hw) | implant, handwriting | greedy character error rate (80 test sentences) | 0.3051 | 0.3051 | offer only (never commits) |
| [`willett-hw-v2`](#willett-hw-v2) | implant, handwriting | greedy character error rate (80 test sentences) | 0.1798 | 0.1798 (NumPy runtime) | offer only (never commits) |
| [`kt-semg-lda`](#kt-semg-lda) | forearm EMG, typing | key accuracy (run 28) | 0.248 | 0.242 | offer only on this data |
| [`emg2qwerty-p11-01`](#emg2qwerty-p11-01) | wrist EMG, typing (research only) | prompt character error rate (2,445 prompts) | 0.5832 | 0.5831 | none |
| [`toronto-semg-cnn`](#toronto-semg-cnn) | forearm EMG, key presses | key accuracy, new day (14,929 presses) | 0.168 | 0.168 | none |

Safe WPM of the guards: [Safe WPM results](#safe-wpm-results).

## `t15-m4-13`

Causal GRU-CTC phoneme decoder for participant T15 of Brain-to-Text '25 (Card et al. 2024, CC0 1.0).

| Item | Value |
|---|---|
| Training | dataset "train" trials of all 45 sessions; checkpoint chosen on the even validation trials |
| Test set | the odd validation trials (701), never used for a choice |
| Greedy phoneme error rate | **0.1210** (2,392 / 19,765); rerun 0.1210, log-probabilities within 6.9e-5 of the training run |
| Guard (alpha 0.05, delta 0.1, LTT) | 104 commits of 701, 17 wrong: wrong-commit rate 0.0243 (95 % upper bound 0.0385 < alpha). The rerun gives the same action and text on 701 / 701 trials |
| Commit controls | frame-shuffled 0 / 300 and uniform 0 / 300 commits (pass) |
| Offer control | with the packaged offer gate: uniform 0 / 300 and frame-shuffled 0 / 300 offers, real 212 / 271 (pass). Without the gate: fail (300 / 300 each) |
| Configuration | manifest `src/fidetype/pretrained/manifests/t15-m4-13.json`; guard `src/fidetype/pretrained/guards/t15-m4-13.guard.json`; text decoder "phoneme-words-v1" (CMU dictionary + Tatoeba character 6-gram) |
| Limits | one participant; only the 45 sessions of the dataset; phoneme output (words need the packaged text decoder); 15 % of trials commit and 1 commit in 6 is wrong |

Rerun (CPU, about 7 minutes): `.venv\Scripts\python.exe -I experiments/2026-11-19-p14-01-pretrained/run.py t15`. Details: [rerun record](../experiments/2026-11-19-p14-01-pretrained/results.md), [training record](../experiments/2026-11-15-m4-13-long-train/results.md), [guard record](../experiments/2026-11-16-p14-05-safe-wpm/results.md).

## `t12-v2`

Causal GRU-CTC phoneme decoder for participant T12 of Brain-to-Text '24 (Willett et al. 2023, CC0 1.0).

| Item | Value |
|---|---|
| Training | the train blocks of all 24 sessions (the last train block of each session for validation) |
| Test set | the test blocks of the 10 test sessions (400 trials), never used in training |
| Greedy phoneme error rate | **0.269**; rerun 0.2695 (2,641 / 9,800), log-probabilities within 1.3e-3 of the training run |
| Guard (alpha 0.05, delta 0.1, LTT) | calibrated on 480 trials of 14 earlier sessions, tested on the 400 trials of 10 later sessions: 25 commits, 15 wrong. Wrong-commit rate 0.0375 (95 % interval [0.0211, 0.0611]). The upper bound is **above** alpha: the data drift between days, so the guarantee does not fully hold on new days |
| Commit controls | uniform 0 / 300 and frame-shuffled 0 / 300 commits (pass) |
| Configuration | manifest `src/fidetype/pretrained/manifests/t12-v2.json`; guard file `src/fidetype/pretrained/guards/t12-v2.guard.json` (the committed guard, unchanged); text decoder "phoneme-words-v1+word3" (the T15 text decoder plus a Tatoeba word trigram LM, weight 2.0) |
| Status of the guard | in the package. The word trigram LM is a pickle-free release file, `eng_tatoeba_word3_kn.npz` (exported from the training LM; scores equal on 20,002 sentences). Check of 2026-12-02: `load("t12-v2")` decodes the 10 test `.mat` files with the NumPy runtime, and `m.decide(stream)` gives the same action, raw action and text as the calibration run on 400 / 400 trials (25 commits, 15 wrong; max top-1 probability difference 1.7e-7) |
| Limits | one participant; only the 24 sessions of the dataset; the rolling normalisation needs the earlier trials of the same session; weaker than `t15-m4-13` |

Rerun of the error rate: `.venv\Scripts\python.exe -I experiments/2026-11-19-p14-01-pretrained/run.py t12`. Guard check (export the LM, then compare the decisions on the 400 test trials): `.venv\Scripts\python.exe -I experiments/2026-11-29-p14-31-t12-guard/run.py export patch decide-a decide-b`. Details: [training record](../experiments/2026-11-13-confirmatory-t12-v2/results.md), [guard record](../experiments/2026-11-16-p14-03-replay-validation/results.md).

## `willett-hw`

Causal handwriting decoder for participant T5 of the Willett handwriting dataset (Willett et al. 2021, CC0 1.0). Our own model, random initialisation, these data only.

| Item | Value |
|---|---|
| Test set | the last block of each of the 10 sessions (80 sentences, 3,448 characters) |
| Greedy character error rate (no LM) | **0.3051** (1,052 / 3,448); rerun 0.3051 (0 edits different from PyTorch on 80 / 80 sentences) |
| Opt-in LM readout | character error rate 0.177 with its no-signal gate (3 of 80 real inputs stopped) |
| Weak and unstable | the same recipe on a second seed gives 0.920 (training failed) |
| Guard | offer only: 40 calibration items are fewer than the 45 that alpha 0.05 needs, so no commit threshold is certified. Test: 0 commits, 77 offers, 3 withholds; safe WPM 0 (vacuous) |
| Controls | commits 0 on every null input (uniform, frame-shuffled, time-shuffled). Offers with the packaged offer gates (guard without LM): frame-shuffled 0 / 80, time-shuffled 1 / 80, real 77 / 80 (76 with the direction gate) |
| Configuration | manifest `src/fidetype/pretrained/manifests/willett-hw.json`; guards `willett-hw.guard.json` and `willett-hw.lm3.guard.json` (release files) |
| Limits | one participant, 10 sessions; a different split from the benchmark track `willett-hw` (score it only on its own test blocks); the guards need the local LM file (see the [licence audit](weights-licence-audit.md#willett-hw-the-language-model-file-option-c-done)) |

Rerun (CPU): `.venv\Scripts\python.exe -I experiments/2026-11-19-p14-33-willett-hw/run.py numpy`. Details: [record](../experiments/2026-11-19-p14-33-willett-hw/results.md), [guard record](../experiments/2026-11-20-p14-41-willett-guard/results.md), [LM readout record](../experiments/2026-11-22-p14-59-ship-lo/results.md).

## `willett-hw-v2`

Version 2 of the `willett-hw` decoder: the same model and data split, a tuned training recipe (random initialisation, learning rate 5e-4, 6,000 steps), a new language model and two new guards. `willett-hw` (version 1) stays available and unchanged.

| Item | Value |
|---|---|
| Checkpoint choice | the lowest validation character error rate among 10 stored checkpoints of 5 seeds; no test number was read for the choice. Validation: **0.1363** (106 sentences); the NumPy runtime gives the same value |
| Greedy character error rate, test (no LM) | **0.1798** (620 / 3,448); version 1: 0.3051. Difference v1 - v2: 0.125, paired bootstrap 95 % interval [0.109, 0.142] |
| Unstable recipe | with the same recipe, only 2 of 5 seeds trained; this is the best one by validation |
| Language model | `eng_tatoeba_6gram_mkn_noWillett.npz`: Tatoeba English 6-gram (CC BY 2.0 FR), every Willett text removed, no emg2qwerty input (option C of the [licence audit](weights-licence-audit.md#willett-hw-the-language-model-file-option-c-done)). 0 exact and 0 containment matches with Willett texts |
| Opt-in LM readout | character error rate 0.0821 with its no-signal gate (3 of 80 real inputs stopped), 0.0780 without the gate |
| Guards | two guards (without LM, and on the LM readout), each with the offer gates `coherence` and `lm_beam_direction >= 0`. Offer only: 40 calibration items are fewer than the 45 that alpha 0.05 needs, so no commit threshold is certified. Test: 0 commits; offers 77 / 80 (guard without LM) and 75 / 80 (LM guard); safe WPM 0 (vacuous) |
| Controls | commits 0 on every null input, so the commit-side checks pass trivially and show nothing yet. Offers with the gates: time-shuffled, zero, uniform, frame-shuffled and time-reversed input 0 / 80 each, for both guards. Offer null control (validation): **pass only with the offer gates**. Each guard file's own sheet (no offer gate) says **FAILED**: frame-shuffled frames get an offer on 297 / 300 (guard without LM) and 296 / 300 (LM guard), real 40 / 40. So use a guard with its offer gates on (the default); with `offer_gate=False` its offers do not depend on the signal |
| Bare LM readout | The no-signal gate stopped 3 / 80 inputs in each condition. The readout emitted text on 77 / 80 real inputs and 77 / 80 frame-shuffled inputs. The gate did not reliably detect this shuffle. The LM guard with offer gates enabled offered choices on 75 / 80 real inputs and 0 / 80 frame-shuffled inputs. |
| Configuration | manifest `src/fidetype/pretrained/manifests/willett-hw-v2.json`; guards `willett-hw-v2.guard.json` and `willett-hw-v2.lm.guard.json` (release files) |
| Limits | one participant, 10 sessions; the split of version 1 (score it only on its own test blocks); the guards need the local LM file |

**Frame order matters.** The readout returned no text on time-shuffled, zero or uniform input (0 / 80 each). Those controls and real input formed the pre-registered readout check. Shuffling the decoder frames was a separate test. Passing the readout check gives no assurance that the frames are in order.

Equal totals do not show that the gate made the same decision on each pair. Shuffling can split or join runs of the same predicted token. This can change three of the five [gate features](../src/fidetype/pretrained/lmreadout.py) (`peak`, `kps` and `log_n_keys`).

See the [readout guide](pretrained-decoders.md#using-the-language-model-with-willett-hw-v2), [model card limits](../release/weights/willett-hw-v2.model-card.md#limits), [pre-registration](../experiments/2026-11-29-p14-65-willett-hw-v2/plan.md), [results](../experiments/2026-11-29-p14-65-willett-hw-v2/results/results.json), [LM test counts](../experiments/2026-11-29-p14-65-willett-hw-v2/results/test-lm.json) and [review notes](../experiments/2026-11-29-p14-65-willett-hw-v2/results/notes-2026-12-02-review.md).

## `kt-semg-lda`

The `fidetype live` key-window model (LDA) for the KT-sEMG dataset (Nokia, one typist, CC BY 4.0).

| Item | Value |
|---|---|
| Training | runs 1-11 and 13 (model); runs 14, 15, 16, 19, 22, 23 (guard). The test runs are not used |
| Key accuracy, run 28 | **0.248** (799 keys, live loop); rerun 0.242 (786 keys, key-log path; majority class 0.137) |
| Guard | 22 offers, 0 commits on run 28 (correct for a decoder this weak) |
| Offer control | **fail** (warn mode): uniform n-best lists 300 / 300 and random key windows 173 / 173 offers. The offer list is not evidence that the signal was read |
| Configuration | manifest `src/fidetype/pretrained/manifests/kt-semg-lda.json`; release files `kt-semg-lda.model.json`, `.weights.json`, `.guard.json` |
| Limits | one typist; needs key onset times (from the key log or a live onset detector); about one key in four is right |

Rerun: `.venv\Scripts\python.exe -I experiments/2026-11-19-p14-01-pretrained/run.py kt`. Details: [rerun record](../experiments/2026-11-19-p14-01-pretrained/results.md), [training record](../experiments/2026-11-16-p14-04-live/results.md).

## `emg2qwerty-p11-01`

Generic causal wristband decoder for emg2qwerty (Meta, CC BY-NC-SA 4.0). **Research only**: it loads only with `accept_research_only=True`, and its weights are never hosted.

| Item | Value |
|---|---|
| Test set | the test sessions of 8 users who are not in training |
| Session character error rate (no LM) | 0.5375 (pooled over 71,476 keys) |
| Prompt character error rate | **0.5832**; rerun 0.5831 (41,598 / 71,342, 2,445 prompts, 16 sessions) |
| Guard | none |
| Limits | non-commercial, share-alike; a new user gets about 0.54 error without personal calibration |

Rerun: `.venv\Scripts\python.exe -I experiments/2026-11-19-p14-01-pretrained/run.py e2q`. Details: [rerun record](../experiments/2026-11-19-p14-01-pretrained/results.md), [training record](../experiments/2026-11-16-p11-01-emg-decoder/results.md).

## `toronto-semg-cnn`

Our small key-press CNN for the Toronto sEMG typing dataset (Achituve et al. 2025, CC BY 4.0), the cross-session model: trained on day 1 of all 19 participants, tested on day 2.

| Item | Value |
|---|---|
| Key accuracy, day 2 (14,929 presses, 27 classes) | **0.168** (letters 0.249, space 0.010; chance: majority class 0.338, uniform 0.037) |
| Control | the same training with permuted labels: 0.022 (chance) |
| Rerun with the package | **0.168** (2026-12-02): `decode_file` on the raw day-2 files of the 19 participants gives 14,929 presses and the same accuracy as the training run (difference 0.0); every stream reaches `provenance`. On the cached training windows, the NumPy runtime equals PyTorch (argmax equal on 14,929 / 14,929, max log-probability difference 2.3e-5) |
| Weights | on [Hugging Face](https://huggingface.co/fidetype) since 2026-12-19 (`fidetype/toronto-semg-cnn`). The owner added the model to the weights release under CC-BY-4.0 (2026-11-29; [licence audit](weights-licence-audit.md#toronto-semg-cnn)) |
| Guard | none in the package (the experiment calibrated its guards on composed sentences) |
| Limits | oracle key timing (keylogger), not causal (zero-phase filters, window to +0.25 s), isolated metronome-paced presses, not free typing |

Rerun (export, compare with PyTorch, then the full day-2 accuracy from the raw files): `C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py export`, then `.venv\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py patch torch rerun`. Details: [training record](../experiments/2026-11-11-emg-toronto/results.md).

## Safe WPM results

[Safe WPM](safe-wpm.md) counts only the words that the system types right by itself, at a certified wrong-commit rate. Values at alpha 0.05 (delta 0.1), version `safe-wpm/0.1`:

| Set | Decoder + guard | Safe WPM | Wrong-commit rate [95 % interval] | Commits (wrong) | No-BCI reference |
|---|---|---|---|---|---|
| T15 validation (701) | `t15-m4-13` + packaged guard (LTT) | 2.23 | 0.0243 [0.0142, 0.0385] | 104 (17) | 4.02 |
| T12 test sessions (400) | `t12-v2` + its guard (LTT) | 1.27 | 0.0375 [0.0211, 0.0611] | 25 (15) | 4.11 |
| Brain-to-Text '25 copy track | published sentences + CRC | 13.42 [11.72, 15.08] | 0.049 [0.035, 0.066] | 405 (40) | 4.08 |
| Brain-to-Text '25 copy track | our decoder + LTT | 4.05 [3.22, 4.77] | 0.047 [0.033, 0.063] | 159 (38) | 4.08 |
| Toronto sEMG, composed sentences | CNN, new day + CRC | 0.27 | 0.004 [0.000, 0.013] | 10 (2) | 4.27 |
| Willett test blocks (80) | `willett-hw` + its guard | 0.00 (vacuous: no commits) | 0 | 0 | none |

- Every guard commits rarely. The value comes from the few right commits; a wrong commit costs correction time.
- No guarded decoder of ours beats typing without a BCI yet on these sets. The published Brain-to-Text '25 sentences do.

Rerun: `.venv\Scripts\python.exe -I experiments/2026-11-16-p14-05-safe-wpm/run.py tracks t15-m4-12 t12`, and for the `t15-m4-13` row `... run.py t15-m4-13`. Details: [record](../experiments/2026-11-16-p14-05-safe-wpm/results.md), the [leaderboard](../benchmark/site/leaderboard.md).
