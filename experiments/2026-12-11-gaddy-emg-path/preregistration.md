# P19-09 step 2 pre-registration: CPU-only end-to-end path on Gaddy silent EMG

Written 2026-12-11, **before** any front-end training of this step and before any test recording is decoded. Plan: [plan.md](plan.md) (route "F1 conv-only + B0 + guard + audit", section 6). Roadmap: [P19-09](../../wiki/questions/roadmap-standard.md#p19-09-real-end-to-end-path-on-silent-speech-emg). Hash: `preregistration.md.sha256` (SHA-256 of this file with LF line ends).

State at writing: the loader fixes, the G2P step (F0b) and the leakage-blocked LM are done. They used test **text** only to count G2P coverage ([g2p-coverage.json](g2p-coverage.json)) and to block LM sentences ([lm-blocklist.json](lm-blocklist.json)). No test EMG has been read by any model. A timing run of 15 training batches (train items only) measured 0.70 s per batch, 196 batches per epoch, about 2.3 min per epoch on 10 threads.

One speaker. Every claim is "for this one speaker, on this split". No cross-person claim.

## 1. Data and split

| Part | Recordings | With a phoneme target | Use |
|---|---|---|---|
| train | 8,055 (silent + voiced, open vocabulary) | 8,038 | front-end training |
| dev | 200 silent (`testset_largedev.json` dev keys) | 199 | all selection and fitting |
| test | 99 silent (100 test entries, 99 distinct sentences) | 98 | scored once (section 7) |

- Targets: CMUdict first pronunciation per word; words not in CMUdict get `fidetype.lm.g2p.WordG2P` (rules + our own letter model fitted on CMUdict; held-out CMUdict words: word accuracy 0.6145, PER 0.0882). Files: `<bci-data>/derived/gaddy-emg/targets-v2.jsonl`.
- The one dev and the one test recording without a target have an empty text after our normalisation. They are left out of PER. They stay in WER and CER (their reference has 0 words, so any output word counts as an insertion).
- Features: the cached 112-column frames `feat-v1` (`emg_features`, 100 Hz), normalised per (group, session) with training recordings only.

## 2. Front end F1c (fixed before training)

| Item | Value |
|---|---|
| Code | [frontend.py](frontend.py), [train_frontend.py](train_frontend.py) |
| Architecture | per-session affine 112 -> 112 (identity start, 24 sessions); linear 112 -> 256 + mode embedding (silent / voiced); 2 convs k=5 stride 2 (100 -> 25 Hz); 8 residual dilated conv blocks (k=5, dilations 1,2,4,8,1,2,4,8, LayerNorm, GELU, dropout 0.2); LayerNorm; linear -> 41; 4,154,025 parameters |
| Loss | CTC, blank 0, `zero_infinity=True`. Items whose CTC target is longer than the output: train 0, dev 0 (logged) |
| Training data | all 8,038 train items with a target (silent and voiced, mode flag) |
| Optimiser | AdamW, lr 1.5e-3, weight decay 1e-2, warm-up 1 epoch, cosine decay over 60 epochs, gradient clip 1.0, batches of at most 32,000 padded frames, seed 0 |
| Augmentation | time masking: 2 spans per item, each up to 10 % of its length, set to 0 (the session mean) |
| Compute | CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`), 10 torch threads of 16 cores. Detached, checkpoint after each epoch, exact resume |
| **Budget cap** | **4.0 h wall clock** of training + dev evaluation (summed over restarts) = 40 CPU-core-hours. Expected: 60 epochs in about 2.5-3 h |
| Cap rule | If the cap is reached before 60 epochs, training stops. The pipeline then runs on the best dev epoch so far, and results.md says that the cap was hit |
| Selection | the epoch with the lowest **dev** greedy PER (199 items). No other front-end selection |

## 3. Back end B0 (phonemes -> words)

- Code: `fidetype.pretrained.textdec.make_phoneme_words_decode_fn` (CTC prefix beam over phonemes, `PhonemeWordDecoder`, character 6-gram rescoring), unchanged.
- Lexicon: CMUdict plus the G2P pronunciations of the 703 training-transcript word types that are not in CMUdict. No dev-only or test-only word is added.
- Character LM: `eng_tatoeba_6gram_mkn_noGaddy.npz`; word counts: `eng_tatoeba_word_counts_noGaddy.json` ([build_lm.py](build_lm.py)). Tatoeba English (CC BY 2.0 FR) minus every sentence that equals a Gaddy open-vocabulary sentence (train, dev or test, so both books as far as the data set holds them) or shares an 8-word run with one (whole sentence for 4-7 words). 1,665 sentences removed; check: 0 dev / test sentences in the LM training slice and 0 LM training sentences with a dev / test run. No LLM. No other text resource.
- Settings: the T15 manifest settings (`phoneme_beam`: vector search, beam 64, n-best 20, prune_logp -8; `word_decoder`: unigram_weight 1.0, per_slot 6, per_hyp 8, n_best 10, drop_penalty 15, oov_logp -20, edit_penalty 12; `fallback_min_count` 5), except a **dev-only grid**: `lm_weight` in {0.5, 1.0, 2.0} x `word_bonus` in {0, 3}. Selection: lowest dev WER (all 200 dev recordings); ties go to the smaller `lm_weight`, then the smaller `word_bonus`.

## 4. Commit guard

- Risk per sentence: `fidetype.trust.HallucinationGuard` with the default `GuardConfig` on the B0 n-best (posteriors = softmax of the n-best scores): `risk = max(low_evidence_frac, 1 - consistency)`.
- Rule: COMMIT if the top text is not empty and `risk <= tau`; otherwise WITHHOLD (no offer tier in this run).
- `tau` is fitted on **dev only** with a pre-set **coverage floor of 20 %**: `tau` = the smallest dev risk value at which at least 20 % of the 200 dev recordings commit. `tau` is then frozen for test and for the audit.

## 5. Pipeline for the audit

`decode(x, session)`: cleaned 1 kHz EMG (`clean_emg` of the raw file; this is the audited input) -> `emg_features(clean=False)` -> session normalisation (train statistics) -> front end -> B0 -> guard -> `{"text", "action"}`. The session id is the only context (it holds no text).

## 6. Metrics (test; the same on dev for the record)

| Metric | Definition |
|---|---|
| PER | greedy CTC phoneme edit distance / reference phonemes, word-boundary token included, 98 items |
| WER, CER | corpus word / character edit distance of the top B0 text against the normalised reference (`normalize_sentence`), all 99 recordings |
| Intervals | bootstrap 95 % over recordings, 1,000 draws, seed 0 |
| Coverage | committed recordings / 99 |
| Commit precision (primary) | share of committed recordings with WER = 0, with the one-sided 95 % Clopper-Pearson **lower** bound (and the upper bound of the wrong-commit rate) |
| Commit word precision (secondary) | matched words / output words over committed recordings, one-sided 95 % CP lower bound (words are not independent: descriptive only) |
| Front-end controls | greedy PER with time-shuffled feature frames (fixed permutation per item, seed 1234) and with zeroed (session-mean) features |
| No-brain audit | `fidetype.benchmark.no_brain.run_audit` (the engine of `fidetype audit no-brain`) on the 99 test recordings, conditions real, zeroed, noise, phase, shuffled, contextswap, timeshuffle; seed 0; 1,000 bootstrap draws; metric `char_accuracy` |

## 7. Pre-registered criteria (scored once)

| ID | Criterion | Pass if |
|---|---|---|
| C1 | front end reads the time course | test PER (real) is below the time-shuffled control, and the bootstrap 95 % interval of (shuffled - real) lies above 0 |
| C2 | end-to-end text better than nothing | test WER < 1.0 with the bootstrap 95 % upper bound < 1.0 |
| C3 | language model alone | audit `lm_share` < 0.25 |
| C4 | guard on signal-free input | guard WITHHOLD rate >= 95 % on **each** of `zeroed` and `noise` |
| C5 | commit precision | reported with its one-sided 95 % bound; no pass threshold (one speaker, about 20 commits expected, so the bound is wide) |

The overall audit verdict (`pass` / `warn`, with reasons) is reported as well. The done-when of P19-09 is met by reporting these numbers, whatever they are.

## 8. Test discipline

- Test EMG is decoded by one run of `run_pipeline.py --split test` after the front end, the back-end grid and `tau` are frozen on dev. The run writes all section-6 numbers at once.
- If the run crashes before it writes results, it may be restarted with unchanged code and frozen settings. If a bug is found after the test numbers exist, the first numbers stay in results.md next to any corrected numbers, labelled.
- Per-item rows (they hold sentence text) go to `<bci-data>/derived/2026-12-11-gaddy-emg-path/` only. The repo gets counts and scores only. No weights in the repo.

## 9. Expectations (stated before the run, not criteria)

Our guess: test PER 0.45-0.65; WER 0.65-0.95 (a weak front end, an n-gram back end, and 32 of 99 test sentences hold a word that is not in CMUdict; test-only names cannot be decoded). Literature WER on this split (about 12-28 %) uses much larger front ends and other back ends: we compare directions, not decimals.
