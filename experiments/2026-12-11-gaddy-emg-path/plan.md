# P19-09 plan: one real end-to-end path on silent-speech EMG (Gaddy)

Roadmap: [P19-09](../../wiki/questions/roadmap-standard.md#p19-09-real-end-to-end-path-on-silent-speech-emg) (gap 527), under P19-04.
Data card: [Gaddy silent-speech dataset](../../wiki/entities/gaddy-silent-speech-dataset.md).
Status: step 1 done (2026-12-11): download verified, extracted, inventory, loader, tests, CPU sanity run. Step 2 done (2026-12-11): G2P (F0b), blocked LM, the CPU route F1c + B0 + guard + audit, pre-registered in [preregistration.md](preregistration.md); result in [results.md](results.md) (negative: test WER 1.11, audit `warn`). This page stays the plan for the later steps. Each run below that makes a claim gets a pre-registration and a critique before it starts.

## 1. Goal and done-when

```
silent EMG (8 ch, 1 kHz)
  -> features (100 Hz)              fidetype.data.gaddy_emg.emg_features
  -> EMG -> phoneme CTC front end   our own model (F1 CPU / F2 GPU)
  -> phoneme -> text back end       B0 lexicon + n-gram / B1 small seq2seq / B2 LLM (EPGA style)
  -> commit guard                   fidetype.trust (commit or withhold per sentence)
  -> typed text
```

Done when (roadmap): on real Gaddy silent recordings, signal -> decoder -> guard -> text is measured end to end on the published split, with WER, precision of committed words and the language-model-only share; or numbers say why not. One speaker: no cross-person claim.

## 2. Data and split (fixed by step 1)

| Part | Recordings | Hours | Rule |
|---|---|---|---|
| train | 8,055 | 16.93 | all open-vocabulary sentence recordings (silent + voiced) whose sentence is not in dev or test |
| dev | 200 | 0.43 | silent, 200 dev keys of `testset_largedev.json` (`dgaddy/silent_speech`, MIT) |
| test | 99 | 0.19 | silent, 100 test entries = 99 distinct sentences |
| held-out voiced | 299 | — | voiced twins of dev / test: never used |

- **Test discipline.** Model selection and all tuning on dev only. The test set is scored once per pre-registered configuration. The sanity run below scored dev only.
- **Comparison with the literature.** Report WER on the 99 test recordings and say that the list has 100 entries. Literature numbers (Gaddy 2022 thesis about 28 %, [MONA LISA](../../wiki/sources/mona-lisa.md) 12.2 %, PhonoBridge 24.77 %) use other front ends, LMs and possibly other text normalisation. Our WER uses our normalisation (lower case, a-z, digits, inner apostrophes). We compare directions, not decimals.
- **Leakage guard for every LM corpus.** The test text is public (*War of the Worlds*). Remove both source books from any LM corpus. Also block every dev / test sentence by 8-gram word overlap (the `spanishbcbl_blocklist.txt` pattern). Report the check.

## 3. Front end (EMG -> phonemes)

Targets: CMUdict pronunciations in the 41-token `phoneme.arpabet-39-sil.sym1` vocabulary (blank, word boundary, 39 phonemes). This is the vocabulary of the T15 path, so the phoneme -> word decoder `fidetype.lm.phoneme_words` and the trust core read the output without change.

| Step | What | Compute | Approval |
|---|---|---|---|
| F0 (done) | sanity: 112-dim TD + STFT features, 1 strided conv + 3-layer BiGRU (2.2 M parameters), greedy CTC. After 1 epoch: dev PER 0.754, time-shuffled control 0.775, zeroed 1.000 (pipeline works; no evidence yet of time-course decoding) | CPU, 4 threads, **35 min per epoch**; see [results-sanity.md](results-sanity.md) | none |
| F0b | G2P for out-of-dictionary words (19 % of train recordings, 32 of 99 test recordings have one). Our own small G2P trained on CMUdict (CPU, < 1 h), or a rule set for possessives and British spellings plus a letter fallback. Without it, PER is on the full-pronunciation subset | CPU < 1 h | none |
| F1 | front end: the F0 design with session embeddings (one learned affine per session, as Gaddy & Klein use for electrode shifts), time masking, silent + voiced training with a mode flag, 40-80 epochs | CPU with the F0 BiGRU: 35 min per epoch -> **23-47 h** (too slow to iterate). Options: a conv-only CPU model with stride 4 (our guess: 4-6x faster, so 5-10 h), or the GPU (10-15x faster than the CPU here, compute-setup page): **2-5 GPU h** | CPU: none. GPU: pre-registered queue job or owner approval |
| F2 | GPU front end: our own conv + Transformer on raw EMG (the 2021 idea, about 40 M parameters), plus the vocalised-to-silent alignment idea (DTW in latent space) for a frame-level auxiliary loss | Gaddy & Klein 2021: "approximately 12 hours" per run on one Quadro RTX 6000. Our RX 7800 XT estimate: 12-24 GPU h per seed; 3 seeds = 36-72 GPU h | **owner approval** (GPU, long), pre-registration |

Reference points for the front end: PhonoBridge reports a phoneme error rate of 13.65 % (theirs) and 14.12 % (Gaddy & Klein) with greedy CTC. Our F1 target is "clearly better than empty output and than a time-shuffled control", not a SOTA number.

## 4. Back end (phonemes -> text)

| Step | What | Training data | Compute | Approval |
|---|---|---|---|---|
| B0 | existing `PhonemeWordDecoder`: CTC phoneme n-best -> lexicon (CMUdict + G2P of **training** words only) -> Tatoeba 6-gram char LM rescoring. No training | none new | CPU, minutes for 299 items | none |
| B1 | our own small phoneme -> character seq2seq Transformer (about 10-20 M parameters), PhonoBridge style: clean phase on phoneme strings from text, then an "error-aware" phase on strings corrupted with the front end's measured error profile (per-phoneme substitution, deletion and insertion rates from greedy CTC on a held-out part of train, aligned by edit distance) | about 1 M sentences of licence-clean text with both books removed: Tatoeba (local, CC BY 2.0 FR) + LibriSpeech transcripts (CC BY 4.0, about 280 k sentences; download needs a check) | CPU: about 15-30 h (too slow for iteration); GPU: about 1-3 h | GPU: pre-registered queue job (non-safety) or owner approval |
| B2 | PhonoBridge as published: Qwen3-8B, LoRA rank 16, two phases (1 M clean pairs; then 1 M error-augmented + 200 k clean replay), one epoch each, greedy decoding | as B1 | 8 B in bf16 needs about 16 GB for weights alone: does **not** fit the 16 GiB RX 7800 XT with LoRA. Options: 4-bit QLoRA (ROCm on Windows support unproven), a rented GPU (`tools/rental/`, about 10-20 GPU h on one A100 class card, our estimate), or a 1.5-1.7 B model (Qwen2.5-1.5B / Qwen3-1.7B, Apache-2.0) with LoRA on the local GPU, about 3-6 GPU h | **owner approval** (GPU hours or rental cost) |

- PhonoBridge's own ablation (Table 3): zero-shot Qwen3-8B gives 188.22 % WER, clean-only fine-tune 66.53 %, error-augmented 24.77 %. So a back end without the error-profile phase is not worth testing; the local Qwen2.5-1.5B GGUF (inference only, llama.cpp) can only serve as a rescorer, not as a PhonoBridge back end.
- Recommended order: B0 now (CPU), B1 next. B2 only if B1 shows that the error-aware phase helps and the owner approves the GPU or rental.
- An LLM back end is the case where the no-brain audit matters most (the motivating papers show high scores without signal). B1 and B2 must pass it.

## 5. Guard, audit and metrics

**Guard.** Sentence-level commit / withhold from `fidetype.trust` (guard risk from per-character confidences, n-best consistency, and the LM-acoustic gap; the readout form of the earlier T15 and Willett runs). Thresholds are fitted on dev only, with a pre-registered coverage floor (for example: commit at least 20 % of dev sentences), so the commit-precision result is not vacuous. (The Willett no-brain run committed 0 of 80 real items: that says nothing about wrong commits.)

**No-brain audit (required check).** `fidetype audit no-brain --pipeline <gaddy pipeline>:decode --inputs test_items.npz --texts test_texts.json` on the full pipeline (front end + back end + guard), conditions real / zeroed / noise / phase / shuffled (no context). The pipeline passes when the language-model-only share stays below the tool's limit (0.25) and the guard withholds on at least 95 % of signal-free items. Inputs are the cleaned 1 kHz EMG (the feature step is part of the pipeline). Texts stay local.

**Metrics (test, 99 recordings; the same on dev).**

| Metric | Definition |
|---|---|
| PER | phoneme edit distance / reference phonemes, greedy and beam (full-pronunciation subset until F0b) |
| WER, CER | word / character edit distance after our normalisation, all 99 recordings |
| Commit precision | among committed sentences: share of words correct (word precision) and share of sentences with WER = 0; one-sided 95 % bound |
| Coverage | committed sentences / all |
| LM-only share | from the no-brain audit (zeroed and noise conditions) |
| Controls | time-shuffled features, and a "train on voiced only" variant (the silent / voiced gap of the 2020 paper) |

Reporting uses bootstrap 95 % intervals over recordings. One speaker: every claim is "for this one speaker".

## 6. Compute summary

| Item | Where | Estimate | Needs owner approval |
|---|---|---|---|
| Step 1 (done): hash, extract, inventory, feature cache (10 min), sanity (35 min) | CPU | about 1.5 h wall | no |
| F0b G2P | CPU | < 1 h | no |
| F1 front end | CPU (conv-only) or GPU | 5-10 h CPU (conv-only, estimate) / 23-47 h CPU (BiGRU, measured epoch) / 2-5 GPU h | CPU no; **GPU yes** |
| B0 back end + guard + no-brain audit | CPU | < 1 h | no |
| F2 GPU front end, 3 seeds | GPU | 36-72 GPU h | **yes** |
| B1 small seq2seq back end | GPU (CPU fallback 15-30 h) | 1-3 GPU h | **yes** (or a pre-registered non-safety queue job) |
| B2 LLM back end (PhonoBridge style) | rental or local small LLM | 10-20 GPU h rented, or 3-6 GPU h local with a 1.5 B model | **yes** (cost) |
| LibriSpeech transcripts download (text only, CC BY 4.0) | network | small | check licence row first |

A CPU-only end-to-end result (F1 conv-only + B0 + guard + audit) is possible without any approval, in about one day of detached CPU time. It answers the done-when with a weaker front end and an n-gram back end. The fastest useful path asks the owner for about 5 GPU h (F1 on GPU) first.

## 7. Licences and hygiene

- Data CC BY 4.0: attribution in every results page and model card. Commercial use allowed.
- `dgaddy/silent_speech` (MIT): we read only the README and the two split files; no code read or copied. The paper ideas (TD features, session embeddings, DTW alignment, phoneme auxiliary loss) are reimplemented by us.
- Never commit raw data, features, transcripts, `manifest.jsonl` or weights. Caches live in `<bci-data>/derived/gaddy-emg/`, runs in `<bci-data>/runs/`.
- CPU runs: `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`; `OMP_NUM_THREADS=1` except training (4 threads, 16-core machine, stated in the run record) and the feature cache (4 worker processes of 1 thread).

## 8. Files of step 1

- `src/fidetype/data/gaddy_emg.py`: discovery, split, features, phoneme targets (our own code).
- `tests/test_data_gaddy_emg.py`: synthetic fixtures only.
- `inventory.py` -> `inventory.json` (counts only).
- `cache_features.py`: resumable feature cache (outside the repo).
- `baseline_sanity.py` -> `results-sanity.md`.
