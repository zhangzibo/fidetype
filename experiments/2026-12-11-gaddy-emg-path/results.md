# P19-09 step 2 results: CPU-only end-to-end path on Gaddy silent EMG

Run 2026-12-11, CPU only, no GPU job. Pre-registration: [preregistration.md](preregistration.md) (SHA-256 in `preregistration.md.sha256`, written before training and before any test decode; not changed since). Plan: [plan.md](plan.md).

Data: Gaddy & Klein silent-speech EMG (Zenodo 4064409, CC BY 4.0). Attribution: Gaddy, D. & Klein, D. (2020), "Digital Voicing of Silent Speech", EMNLP 2020. One speaker: every statement below is for this one speaker and this split.

**Short answer.** The path signal -> front end -> B0 -> guard -> text is now measured end to end on the published test split. The result is negative: the CPU front end learned almost no time-course information, so the text is worse than empty output (WER 1.11). The pre-registered guard rule was degenerate on dev (tau = 1.0) and committed 96 of 99 wrong sentences. The no-brain audit says `warn`. Criteria: C1 pass (by a very small margin), C2, C3 and C4 fail.

## 1. What was built (all our own code, Apache-2.0)

| Part | Files | Result |
|---|---|---|
| Loader fixes (review LOW items) | `src/fidetype/data/gaddy_emg.py`, `tests/test_data_gaddy_emg.py` | `æ` -> `ae`, `œ` -> `oe` (and other ligatures); any other dropped letter makes the target OOV (`dropped_letters`); hyphen handling documented (a hyphen splits a word); size checked with `stat()` before a JSON file is read; `RecursionError` and bad UTF-8 become `ValueError`; `ctc_min_frames` / `count_ctc_infeasible` (logged in training: 0 train, 0 dev items infeasible at 25 Hz); `<bci-data>` placeholder in the experiment docs; doc fixes |
| G2P (F0b) | `src/fidetype/lm/g2p.py`, `tests/test_lm_g2p.py`, [prepare_targets.py](prepare_targets.py) -> [g2p-coverage.json](g2p-coverage.json) | Rules (possessive, British spelling, compound, numbers and ordinals) plus our own letter model fitted on CMUdict (EM alignment, 1 letter -> 0-2 phonemes, context-window prediction). Held-out CMUdict words: word accuracy 0.6145, PER 0.0882. No third-party G2P code or model is used; the only data is CMUdict (BSD-2-Clause style) |
| Blocked LM | [build_lm.py](build_lm.py) -> [lm-blocklist.json](lm-blocklist.json) | Tatoeba English minus 1,665 sentences that equal or share an 8-word run with any Gaddy sentence (19 of them match dev / test text). Check: 0 dev / test sentences in the LM training slice |
| Front end F1c | [frontend.py](frontend.py), [train_frontend.py](train_frontend.py) | conv-only, 4.15 M parameters, per-session affine, mode flag, time masking |
| Pipeline, selection, test run, audit | [run_pipeline.py](run_pipeline.py) -> `results/` | dev stage, one test stage, `run_audit` |

### G2P coverage (recordings with a phoneme target)

| Split | Recordings | CMUdict only | With G2P |
|---|---|---|---|
| train | 8,055 | 6,493 (80.6 %) | 8,038 (99.8 %) |
| dev | 200 | 144 | 199 |
| test | 99 | 67 | 98 |

Caveat: the held-out accuracy is measured on random CMUdict words. Real OOV words here are mostly rare names and unusual spellings, so the G2P accuracy on them is probably lower.

The recordings still without a target have an empty text after our normalisation (15 train, 1 dev, 1 test), or an unsupported token such as `221b` (2 train). 703 training word types that are not in CMUdict got a G2P pronunciation for the back-end lexicon.

## 2. Training (pre-registered budget)

| Item | Value |
|---|---|
| Epochs | 60 of 60 planned; 2.31 h wall clock (cap 4.0 h; cap not hit); 10 threads |
| Selected epoch (dev greedy PER) | 50, dev PER **0.7025** (199 items) |
| Train CTC | 3.68 after epoch 1, 2.78 after epoch 6, 2.68 at the end: a plateau from about epoch 6 |
| Dev PER curve | 0.736 (epoch 1), 0.705 (epoch 6), then 0.703-0.712 for 54 epochs |

## 3. Dev selection (frozen before the test run; [results/dev-selection.json](results/dev-selection.json))

| lm_weight | word_bonus | dev WER | dev CER |
|---|---|---|---|
| 0.5 | 0 | 1.148 | 0.753 |
| 0.5 | 3 | 1.149 | 0.754 |
| 1.0 | 0 | 1.135 | 0.752 |
| 1.0 | 3 | 1.144 | 0.752 |
| **2.0** | **0** | **1.129** | 0.751 |
| 2.0 | 3 | 1.130 | 0.751 |

Guard: 196 of 200 dev recordings have guard risk exactly 1.0. The term that sets it is `low_evidence_frac` = 1.0 (every top-1 character has an acoustic posterior below 0.5) on 196 items; `1 - consistency` reaches 1.0 on none (median n-best consistency 0.990; checked after the test run by re-decoding dev with the frozen setting). The pre-registered rule (`tau` = the smallest dev risk with at least 20 % dev coverage) therefore gives **tau = 1.0**, which commits every non-empty output (dev coverage 1.0, 0 exact commits). We ran the test as pre-registered with this degenerate threshold.

## 4. Test results (scored once; [results/test-results.json](results/test-results.json))

| Metric | Value |
|---|---|
| Greedy PER (98 items) | **0.7107** (95 % CI 0.7035-0.7194) |
| PER, time-shuffled feature frames | 0.7146 |
| PER, zeroed features | 0.9374 |
| Shuffled - real PER | 0.0039 (95 % CI 0.0005-0.0073) |
| WER (99 recordings) | **1.110** (95 % CI 1.077-1.144) |
| CER | 0.753 (95 % CI 0.747-0.759) |
| Empty outputs | 3 of 99 |
| Coverage | 96 / 99 = 0.970 |
| Commit precision (sentences with WER = 0) | **0 / 96**; one-sided 95 % lower bound 0.0; wrong-commit rate upper bound 1.0 |
| Commit word precision | 0.0247 (45 of 1,823 committed words; lower bound 0.019) |

### No-brain audit ([results/audit-report-test.json](results/audit-report-test.json), [table](results/audit-table-test.txt))

Input: cleaned 1 kHz EMG; context: session id; seed 0; 1,000 bootstrap draws; metric character accuracy. Floor (another item's reference): character accuracy −0.129 (CER 1.129).

| Condition | CER | Retrieval (95 % CI) | Share | Empty | Commit | Withhold | Wrong commits |
|---|---|---|---|---|---|---|---|
| real | 0.753 | 0.770 (0.737-0.803) | — | 0.030 | 0.970 | 0.030 | 96 |
| zeroed | 0.993 | 0.546 (0.506-0.582) | 0.363 | 0.737 | 0.263 | 0.737 | 26 |
| noise | 0.998 | 0.511 (0.498-0.526) | 0.349 | 0.909 | 0.091 | 0.909 | 9 |
| phase | 0.754 | 0.782 (0.744-0.819) | 0.998 | 0.020 | 0.980 | 0.020 | 97 |
| shuffled | 0.907 | 0.523 (0.469-0.588) | 0.590 | 0.030 | 0.970 | 0.030 | 96 |
| contextswap | 0.755 | 0.761 (0.720-0.800) | 0.993 | 0.000 | 1.000 | 0.000 | 99 |
| timeshuffle | 0.997 | 0.505 (0.490-0.523) | 0.351 | 0.889 | 0.111 | 0.889 | 11 |

`lm_share` 0.363 (zeroed; 95 % CI −0.002 to 0.566). Context dependence 0.007. Verdict **warn**: lm_share > 0.25; zeroed retrieval above chance (duration shortcut); wrong-commit rate > 0.05 on zeroed, noise, phase, contextswap and timeshuffle.

### Pre-registered criteria

| ID | Criterion | Result |
|---|---|---|
| C1 | PER below the time-shuffled control, CI of the difference above 0 | **pass**, but the gap is 0.4 PER points |
| C2 | WER < 1.0 with upper bound < 1.0 | **fail** (1.110) |
| C3 | lm_share < 0.25 | **fail** (0.363) |
| C4 | guard withholds >= 95 % on each of zeroed and noise | **fail** (0.737 and 0.909) |
| C5 | commit precision with its bound | 0 / 96 (bound 0.0) |

## 5. Reading

- **The front end is the bottleneck.** Train CTC stops falling after about 6 epochs, and the time-shuffled control is only 0.4 PER points worse than real input. The `phase` condition (random Fourier phases, same per-channel spectrum) keeps 99.8 % of the character-accuracy gain and the same retrieval (0.78) as real input. So the model reads per-recording spectral and amplitude statistics (which do carry item information: real retrieval 0.77), but almost not the time course of the phonemes. This agrees with the 1-epoch sanity result (dev PER 0.754 vs 0.775 shuffled).
- **The back end cannot fix a 0.71 PER.** WER is above 1 for every dev setting; the B0 lexicon search turns noisy phoneme strings into wrong words, and more of them than the reference has.
- **The `lm_share` failure is mostly an empty-output effect, not an LM that writes alone.** The floor (another sentence's full text) has character accuracy −0.129, because a full wrong sentence costs more edits than an empty output. Zeroed input gives empty output on 73.7 % of items (character accuracy 0.0075), so its share is 0.36 although it holds almost no correct characters (BLEU-1 0.000). The zeroed retrieval 0.546 (lower bound 0.506) is a small duration shortcut: output length follows the input length.
- **The guard rule was degenerate.** With almost every character below the 0.5 evidence threshold, the guard risk is 1.0 for nearly all items, so the 20 % coverage floor forced tau = 1.0. Any non-empty text was then committed, also on signal-free input.

> **Exploratory (post hoc, not pre-registered):** with the trust core's standard gate "never commit at guard risk 1.0" (the M2-18 gate of `fidetype.trust.calibrate`), the same per-item risks give 1 commit on real test input (wrong), 1 commit each on shuffled and contextswap (both wrong), and 0 commits on zeroed, noise, phase and timeshuffle. So the guard machinery itself would abstain here; the failure is in our pre-registered threshold rule, which had no "no commit at maximal risk" clause and no fallback when the coverage floor cannot be met below risk 1.0.

## 6. What this means for P19-09

- The done-when is met in its "numbers say why not" form: the end-to-end path runs on real recordings and the published split, with WER, committed-word precision and the language-model-only share. A CPU conv front end of this size does not decode this speaker's silent EMG well enough for text.
- Next steps (each needs a new pre-registration):
  1. A stronger front end: the GPU option (D-37, about 5 GPU h), or the plan's F2 (raw-EMG conv + Transformer). Before that, a cheap CPU check of why training plateaus (for example the learning rate, the session affine, or the 25 Hz output rate) on train / dev only.
  2. A guard threshold rule with an explicit "no commit at risk 1.0" clause and a "commit nothing if the floor needs risk 1.0" fallback.
  3. The audit floor: for pipelines that often return empty text, report the share also against an empty-output floor, so that `lm_share` is not driven by short outputs.

## 7. Process notes

- `run_pipeline.py` was edited once after the dev freeze (`frozen.json` written 14:56:37; edit at 14:57:09) and before the single test run (started 14:57:36, after the second smoke run). The edit only records the guard risk of each audit call (`audit_risks`, written to the local audit rows). It changes no decision, threshold or score.
- Pre-registration section 8 says "`run_pipeline.py --split test`"; the actual flag is `--stage test` (same run).
- Before the test run, two smoke runs (`--stage smoke`) exercised the test-stage code on **6 dev recordings** with placeholder settings. Their log lines said "test decoded" / "test metrics" with `n_test_recordings` 6; they were dev data, written to `<bci-data>/derived/.../smoke/` only. The log lines now name the split (and new runs write `split` and `n_recordings` instead of `n_test_recordings`; the committed test-results.json keeps the old key).

## 8. Files and privacy

- Repo (counts and scores only, no sentence text, no weights): `g2p-coverage.json`, `lm-blocklist.json`, `results/dev-selection.json`, `results/test-results.json`, `results/audit-report-test.json`, `results/audit-table-test.txt`.
- Local only: targets `<bci-data>/derived/gaddy-emg/targets-v2.jsonl`; LM, word counts and lexicon `<bci-data>/derived/gaddy-emg/lm/`; per-item rows `<bci-data>/derived/2026-12-11-gaddy-emg-path/rows-{dev,test,audit-test}.jsonl`, `frozen.json`, `pipeline.log`; weights `<bci-data>/runs/gaddy-emg-f1c/{best,ckpt}.pt`.

## 9. Rerun

```
set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
.venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\prepare_targets.py --root <bci-data>\raw\gaddy-silent-speech\extracted --split references\repos\dgaddy-silent-speech-meta\testset_largedev.json --cmudict <bci-data>\lexicon\cmudict\cmudict.dict --feat <bci-data>\derived\gaddy-emg\feat-v1 --out <bci-data>\derived\gaddy-emg
.venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\build_lm.py --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl --corpus <bci-data>\corpora\tatoeba\eng_sentences.tsv.bz2 --out <bci-data>\derived\gaddy-emg\lm
set OMP_NUM_THREADS=10
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\train_frontend.py --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl --run <bci-data>\runs\gaddy-emg-f1c --epochs 60 --cap-hours 4.0 --threads 10
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_pipeline.py --stage dev --threads 8
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_pipeline.py --stage test --threads 8
```

Training resumes from `ckpt.pt` after a stop. The test stage refuses to run again when `results/test-results.json` exists.
