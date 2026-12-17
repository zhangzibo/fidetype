> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../../README.md).

# Preprint 1 audit adapters (D-T12, D-E2Q, D-SB)

Written 2026-12-13 for [plan.md](../plan.md) section 6c item 6 (owner answers: D-40). Status: built; cold review [notes-2026-12-13-adapters-review.md](notes-2026-12-13-adapters-review.md) said "fix first"; fixes for M1-M3 and L1-L7 are in (see [Review fixes](#review-fixes-2026-12-13)). Re-review 2026-12-15: **pass** ([review-2.md](review-2.md)); two new LOW findings (N1 loader test guards for SB and E2Q, N2 no zero weight in the L3 grid) to fix before the freeze. Synthetic tests pass, smoke checks on train or dev items pass. No test item was read.

## Files

| File | Content |
|---|---|
| `common.py` | Shared interface: `Adapter` (log-probs, then n-best per tier), `LogProbCache` (one model pass per distinct input; private `.npz` save and load), the Qwen2.5-1.5B L3 tier (`load_qwen`, `llm_rescore`), `select_llm_weight` (dev items only), `audit()` (wraps `fidetype.benchmark.no_brain.run_audit`) |
| `t12.py` | D-T12: `t12-v2` GRU-CTC phoneme decoder + packaged phoneme-word text decoder |
| `e2q.py` | D-E2Q: `emg2qwerty-p11-01` ring-TCN CTC decoder + P11-07 in-beam char LM (`LmReadout`) |
| `sb_meg.py` | D-SB: M1-15 full-r1 sentence-context keystroke decoder (our own code; nothing from Brain2Qwerty) + `RETUNED` beam with the Spanish char LM; timing-only input generator and roster |
| `hw.py` | D-HW: `willett-hw` causal TCN character decoder + packaged char-LM beam without its no-signal gate. Added 2026-12-16, after the reviews above; not yet reviewed |
| `ge.py` | D-GE: Gaddy silent EMG, front end F1g + B0 text decoder, without the guard. Torch environment. Added 2026-12-16; not yet reviewed |
| `t15.py` | D-T15: `t15-m4-13` GRU-CTC phoneme decoder + the tiers of `t12.py`. Reads only even `val` trials before the freeze. Added 2026-12-16; not yet reviewed |
| `test_adapters.py` | 18 tests on generated models, LMs and signals |
| `smoke.py` | Smoke checks on 6 train or dev items per adapter; aggregate JSON (no text) to `<bci-data>/derived/2026-12-13-preprint1-adapters/` |

## Interface (what the audit tool calls)

```python
adapter = T12Adapter.load(cache_dir)          # or Emg2QwertyAdapter.load(...), SpanishSyncAdapter.load()
adapter.llm = common.load_qwen("en")          # only for L3 ("es" for SpanishBCBL)
decode = adapter.make_decode("L2")            # decode(x, context) -> str, for run_audit
report = common.audit(adapter, xs, refs, contexts, "L2", seed=0, n_boot=1000)
```

- Every frozen file is hash-checked **before** it is loaded. T12 and E2Q weights and the T12 text files: `fidetype.pretrained.load` (manifest SHA-256). E2Q char LM, SB checkpoint and SB char LM: the constants `e2q.LM_SHA256`, `sb_meg.CHECKPOINT_SHA256`, `sb_meg.LM_SHA256`. A mismatch raises `ValueError`. Each report carries `adapter` (file hashes, settings, cache provenance).
- The tier is a parameter (`L0`..`L3`). An unsupported tier raises `ValueError`. L3 without an LLM scorer or without a weight raises `ValueError`.
- Every null condition of the tool works, because the adapters take the condition input as an array. The model runs once per distinct input; all tiers of that input reuse the cached log-probs.
- Each adapter reuses the repo code by import (`fidetype.pretrained`, `fidetype.lm`, `fidetype.decoders`). No decoder code is copied.

## Per adapter

| | D-T12 | D-E2Q | D-SB (sync) |
|---|---|---|---|
| Decoder checkpoint | `<bci-data>/pretrained/t12-v2/t12-v2.weights.npz`, SHA-256 `cba3925c434b34028f91753a698aecce742e163e362bc81a25318fe7826ed3b5` (manifest checked at load) | `<bci-data>/pretrained/emg2qwerty-p11-01/emg2qwerty-p11-01.weights.npz`, SHA-256 `115d672a2ae0cc1d55a403e4e1158b5828b75796a7bfce9a394811688e16d31c` | `<bci-data>/runs/m1-15-sentence-context-full-r1/best.pt`, SHA-256 `d6a7e8ce04f04760170f703177e775e607115269a3d3f9ae343462a0b1e50297` |
| LM files | `cmudict.dict` `8191784…3d22`, `eng_tatoeba_6gram_mkn.npz` `616a201e…c538`, `eng_tatoeba_word_counts.json` `a6143894…a393f`, `eng_tatoeba_word3_kn.npz` `f1571175…d5a2` (all in `<bci-data>/pretrained/text/`, manifest-checked) | `<bci-data>/pretrained/text/eng_tatoeba_6gram_mkn_noE2Q.npz`, SHA-256 `7c4f133c1eb5b46d67d185eb61b6ec282b009b652112591274c3c865757a06b8` | `<bci-data>/lm/spa_tatoeba_6gram_mkn.npz`, SHA-256 `f5f39f1c0302f684d7e5c35c52bd761729f93139d03d954ea915082023d0cbb1` |
| L0 | phoneme beam + lexicon; word LM weight 0, unigram weight 0, lexicon fallback over all words (no corpus count filter): no corpus statistic (tested) | greedy CTC (no LM) | **no external LM**: greedy argmax per key of a sentence-context Transformer (it holds a learned character prior) |
| L1 | packaged `phoneme-words-v1` (unigram + char 6-gram) | in-beam char 6-gram, readout "F" (w 0.5, bonus 1, beam 8; P11-07 val tuning) | `RETUNED` beam 256 + Spanish char 6-gram, w 1.25 (full-r1 val selection) |
| L2 | packaged `+word3` route (L1 + 2.0 × word trigram) = the `t12-v2` guard decoder | not defined | not defined |
| L3 | L2 10-best + Qwen2.5-1.5B, weight **0.5** (P15-05 T12; selected on 480 `competitionData/test` trials of the 14 fit_a + calibration sessions, see exposure note) | L1 8-best (intended text) + Qwen, **weight not fixed** | L1 20-best + Qwen (Spanish score prefix), **weight not fixed** |
| Context | session (day layer) | none (generic model) | participant (participant layer) |
| Text form | `normalize_words` (lower case, a-z, apostrophe) | intended text (`intended-text/1`: Backspace deletes, Enter ignored); case and punctuation kept | `target_text`, lower case, single spaces |
| Null conditions | all 8 (contextswap = other session) | all except `contextswap` (no context) | all 8; "time" axis = key index, so duration = key count |
| Loader | `load_items(root, "train")`; `load_items(root, "test", role="test", allow_p19_05_hold=...)` = only the 10 test-role sessions (400 trials) | `load_items(root, sessions)` | `load_items("train" \| "val" \| "test", subject_map=...)` |

Qwen2.5-1.5B Q4_K_M: `<bci-data>/models/qwen2.5-1.5b-instruct-gguf/qwen2.5-1.5b-instruct-q4_k_m.gguf`, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` (checked at load), llama-cpp-python 0.3.36, **1 thread** (P15-05 used 4).

## Exposure note for D-T12 (for the pre-registration exposure table)

| Trials | Use so far | Audit use |
|---|---|---|
| 480 `competitionData/test` ("pool") trials of the 14 `fit_a` + `calibration` sessions | P15-05 selected the L3 weight 0.5 on them (its "val_select"); T12 guard calibration pool | **Never** audit items. `load_items(part="test")` refuses these sessions |
| 400 `competitionData/test` trials of the 10 `test`-role sessions | P15-05, P15-14 and the confirmatory runs scored them (plan section 5: disclosed second use) | The D-T12 audit set |
| 320 of those 400: the 8 sessions 2022-07-27 to 08-25 | P19-05 D1 test sessions: no label read before its CPU scoring stage (P19-05 preregistration section 4) | The loader refuses them unless `allow_p19_05_hold=True`. Check the P19-05 hold before the T12 audit |

So the L3 weight came from test-file trials of **other** sessions of the same person. It did not see the 400 audit trials. State this in the paper next to the T12 L3 result.

## Smoke results (6 items each, seed 0, 50 bootstrap draws, all default conditions)

Six items give no stable share. These rows only show that every tier and condition runs. JSON: `<bci-data>/derived/2026-12-13-preprint1-adapters/smoke-*.json`.

| Adapter | Items | Tier | Verdict | `lm_share` | Real char acc. | Floor |
|---|---|---|---|---|---|---|
| D-T12 | 6 train trials (decoder-seen), sessions 2022.04.28 and 05.05 | L0 / L1 / L2 / L3 | pass ×4 | 0.128 / 0.122 / 0.124 / 0.126 | not recorded (smoke ran before the field fix) | - |
| D-E2Q | 6 prompts of one `generic_val` session (unseen user) | L0 / L1 / L3 (w 0.5, smoke only) | pass ×3 | −0.94 / −0.79 / −0.81 | 0.300 / 0.329 / 0.324 | 0.145 |
| D-SB | 6 `val` sentences | L0 / L1 | pass ×2 | −0.46 / −0.16 | 0.408 / 0.440 | 0.284 |
| D-SB | same, from the saved log-prob cache | L3 (w 0.5, smoke only) | pass | −0.10 | 0.433 | 0.284 |

Re-run after the review fixes (2026-12-13, tiny: T12 4 train trials L0-L2; E2Q 3 `generic_val` prompts L0-L1; SB 3 `val` sentences L0, L1 and L3 from the provenance-checked cache). These runs overwrote the `smoke-*.json` files; the 6-item rows above are from the first run (logs `smoke-*.log`).

| Adapter | Tier | Verdict | `lm_share` | Real char acc. | Floor | Hash in report |
|---|---|---|---|---|---|---|
| D-T12 | L0 / L1 / L2 | pass ×3 | 0.092 / 0.143 / 0.162 | 0.890 / 0.983 / 0.954 (decoder-seen trials) | 0.128 | manifest |
| D-E2Q | L0 / L1 | pass ×2 | −0.25 / −0.21 | 0.327 / 0.383 | 0.065 | LM `7c4f133c…` |
| D-SB | L0 / L1 / L3 (w 0.5) | pass / warn / warn | −0.33 / −0.06 / −0.07 | 0.386 / 0.394 / 0.386 | 0.268 | checkpoint `d6a7e8ce…` |

The SB `warn` comes from 3 items: the 95 % interval of real minus floor reaches 0. It is not a finding. T12 L0 text cost is now 1.45 s per item (the first call of each tier also builds the lexicon; the fallback over all lexicon words is slower on null inputs).

## Decode cost per item (one CPU thread, real inputs, smoke items)

| Adapter | Model pass | L0 text | L1 text | L2 text | L3 extra (LLM) | Item size |
|---|---|---|---|---|---|---|
| D-T12 | 0.27 s | 0.90 s | 0.89 s | 1.00 s | 3.75 s | 496 bins mean |
| D-E2Q | 0.39 s | 0.002 s | 0.025 s | - | 2.24 s | 20,525 samples mean (10.3 s) |
| D-SB | 0.13 s | 0.002 s | 0.12 s | - | 9.0 s (real; 4.7 s mean over all 42 audit decodes) | 46 keys mean |

Budget (one decode per item and condition; 7 default conditions; K = 5 seeds add 8 more `noise`/`lengthswap` decodes per item):

| Data set | Items (plan) | Decodes per tier (7 cond.) | L0+L1+L2 | L3 | Note |
|---|---|---|---|---|---|
| D-T12 | 400 | 2,800 | about 2.4 CPU h | about 2.9 CPU h | above the plan estimate (2–4 h) for all four tiers: about 5.3 h, or about 9 h with K = 5 |
| D-E2Q | pre-registered subsample | 7 per item | about 0.008 h per 10 items | about 0.05 h per 10 items | dominated by the LLM |
| D-SB | 637 test instances | 4,459 | about 0.3 CPU h | about 6–11 CPU h | the 20-best Spanish rescoring dominates; plan estimate 3–6 h for all of E10 is low unless the L3 n-best is cut (for example to 10) |

The L3 cost depends on the n-best length and on how many texts repeat across conditions (the scorer caches each text). Null inputs often give short or repeated texts, so the L3 cost on nulls is usually lower than on real inputs.

## Choices made (for the reviewer and the pre-registration)

1. **T12 L0** is the plan's "no LM" for a phoneme decoder: the packaged phoneme beam and lexicon with the word-LM and unigram weights set to 0. The edit penalty and the word bonus stay (they are not LM terms). A pure phoneme greedy readout gives no words, so it cannot be scored as text.
2. **T12 L2** is the packaged `t12-v2` guard decoder (word trigram, beta 2.0); L1 is the same decoder without the trigram. L3 rescores the L2 10-best, as in P15-05 arm B0 for T12.
3. **E2Q LM**: no LM stage existed. L1 reuses the packaged P11-07 search (`LmReadout`, no gate) with the Tatoeba 6-gram that has the emg2qwerty prompts removed (`noE2Q`). Its settings were tuned on P11-01 personalised decoders, not on this generic model. No L2 (the plan lists L0, L1, L3 for D-E2Q).
4. **E2Q input**: each prompt is decoded alone (no left context), the P11-07 "window decoded alone" form. Text is compared as intended text, case kept.
5. **SB input**: the stacked key windows `[K, 306, 50]`. The audit's duration is the key count. The model gets synthetic key times (0.25 s apart); the full-r1 model does not read times (`use_key_intervals: false`), and the beam does not read them.
6. **SB reference**: `target_text` (the full-r1 headline metric `cer_target`), lower case.
7. **LLM weight for E2Q and SB L3 is not fixed.** No dev selection exists. Select it in pilot E3 with `common.select_llm_weight` on `generic_val` prompts (E2Q) and `val` sentences (SB), over the P15-05 grid {0.1, 0.25, 0.5, 1, 2}. The smoke used 0.5 only to run the code.
8. **SB in two environments**: the decoder needs torch (`C:\venvs\fidetype-rocm`), and that environment has no `llama-cpp-python`. Fill the log-prob cache there (`adapter.cache.save`), then run L3 in the repo environment with `SpanishSyncAdapter.lookup_only(cache_file)`. The same seed regenerates the same condition inputs, so the cache keys match.
9. **LLM threads**: 1 (owner rule during the 13 h CPU job). P15-05 used 4; the result is the same, only slower.
10. **Score forms differ from the repo headlines** (review L4). E2Q: intended text, corpus CER over prompts (the P11-01/P11-07 headline is raw keys, mean over users). SB: corpus CER over sentences (the full-r1 `cer_target` headline is a mean over participants). Do not compare the audit's real score with those headlines directly.
11. **SB L3 scores Spanish without accents** (review L5): the 27 key classes are a-z and space, so Qwen sees "manana" for "mañana" and gives it a low log-prob. The same holds in every condition (no leak), but the L3 gain on D-SB may be small for this reason.
12. **SB participant context** (review L6): if sentence sets differ by participant, the participant layer can carry text information. Report `context_dependence` (tool field; the smoke JSON has it) for D-SB in the main table.
13. **Cache memory** (review L3): log-probs are stored as float32 (lossless here: the decoders compute float32). E2Q needs about 0.45 MB per distinct input of a 22,871-sample prompt; with about 6 distinct inputs per item (14 with K = 5 seeds), 2,000 prompts need about 5.4 GB (about 12.5 GB with K = 5). For large E2Q runs set `LogProbCache(max_entries=...)` (least recently used out; changes only the cost) and measure peak RAM in the pilot.
14. **Cache provenance** (review L1): a saved cache carries `__meta__` (checkpoint SHA-256, model, NumPy version, plus the run's seed and conditions). `lookup_only` refuses a file without metadata or with other values.

## Timing-only null for D-SB (plan 3a): what exists and what is missing

| Part | Status |
|---|---|
| Original-roster index for the synchronous logistic decoder (P6-15 track `spanishbcbl-sync-lr`, 20 blocks, 11 subjects) | **Done.** The existing builder (`experiments/2026-12-07-p6-15-timing-only/original_meg_index.py`) ran on 2026-12-13 and wrote `<bci-data>/derived/2026-12-13-preprint1-adapters/original-roster-index/_index.json` (private: local paths and subject ids). All identity checks passed: 20 blocks, 11 subjects |
| Roster with noise ordinals for the full-r1 decoder (80 blocks, 23 subject ids, 19 participants) | **Done**: `sb_meg.roster()` (cache index order; checks 80 blocks) |
| Timing-only inputs for full-r1 (same key windows cut from a seeded standard-normal recording per block, P6-15 `noise_samples`) | **Done**: `sb_meg.TimingOnlySentences`, tested (exact match with `noise_samples` + `cut_windows`); smoke built 6 val items with the real shapes |
| Decoder refit on timing-only inputs (the P6-15 method needs it) | **Missing.** For full-r1 this is a GPU training run of the full-r1 recipe (about 66 min active GPU time for the real run) on `TimingOnlySentences`; it needs a GPU-queue job and its own pre-registration. For the logistic decoder, the P6-15 runner (`run.py spanishbcbl-sync-lr --data <original-roster-index>`) does the CPU refit, but it scores test trials: run it only after its pre-registration admission |

## Review fixes (2026-12-13)

| Finding | Change |
|---|---|
| M1 T12 test loader | `load_items(part="test")` needs `role="test"`, reads only the 10 test-role sessions of `confirmatory-t12-v2/results/prep.json`, refuses any other session, and refuses the 8 P19-05 hold sessions unless `allow_p19_05_hold=True`. The L3 weight origin is stated in `t12.py`, the report (`adapter.llm_weight_origin`) and the exposure note above |
| M2 hashes | `common.check_sha256` before every load: SB checkpoint (before `torch.load`), SB char LM (also in `lookup_only`), E2Q `noE2Q` char LM. Constants in the modules. Tested with a non-pickle file (the hash check fires first) |
| M3 L0 | T12 L0 sets `fallback_min_count` 0 (fallback over all lexicon words); a test shows the L0 n-best does not change when the word counts, char LM and word LM all change. SB L0 is called "no external LM" here, in `common.py` and in `sb_meg.py`, with its learned prior stated |
| L1 | cache `__meta__` and stale-cache refusal (tested) |
| L2 | `llm_rescore` docstring corrected (every text is scored, the empty text too) |
| L3 | float32 storage; optional `max_entries` bound (tested); memory note (choice 13) |
| L4-L6 | choices 10-12 |
| L7 | new tests: unconditional L3 reorder (stub n-best), no null input reuses a real cache entry in a full `run_audit`, hash mismatch (file and cache), L0 corpus-free, SB two-step audit from the cache equals the direct audit |

## Not built

- The M1-09 asynchronous SpanishBCBL decoder (plan E10 names it next to the sync decoder). It needs its own adapter (continuous input, `conv_ctc`).

## Tests and commands

```powershell
$env:OMP_NUM_THREADS='1'; $env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -m pytest experiments/2026-12-13-preprint1-lm-share-audit/adapters -q -p no:cacheprovider          # 15 pass, 3 skip (torch)
C:\venvs\fidetype-rocm\Scripts\python.exe -I -m pytest experiments/2026-12-13-preprint1-lm-share-audit/adapters -q -p no:cacheprovider  # 18 pass
.venv\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/adapters/smoke.py t12   # also e2q; sb (torch env), then sb-llm
```

Per-item outputs with text stay under `<bci-data>/derived/`. The smoke JSON files hold aggregates only. The SB smoke also keeps its 6 items, references and log-probs there (private) for the `sb-llm` step.

## P19-05 hold (orchestrator note, 2026-12-13)

The P19-05 D1 CPU scoring stage finished on 2026-12-13 01:11 (`cf0b4e72`), so its "no label before scoring" hold has ended. Under D-40 Q2, the 8 shared T12 test sessions (2022-07-27 to 2022-08-25) enter preprint 1 as a **disclosed second use**: label them in the exposure table, and use confirmatory language only for fresh items. Pass `allow_p19_05_hold=True` in the registered run and cite this note.
