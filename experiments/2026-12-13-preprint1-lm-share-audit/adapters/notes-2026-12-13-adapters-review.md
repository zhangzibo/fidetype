> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../../README.md).

# Cold review of the preprint 1 audit adapters (2026-12-13)

Reviewer: independent cold review (plan.md section 6c item 6). Review only: no file other than this one was changed. No test item was read. CPU only, one thread.

## What I ran

| Check | Result |
|---|---|
| Tests, repo env (`.venv`, `-I -B`) | 8 passed, 2 skipped (torch) |
| Tests, torch env (`fidetype-rocm`, `-I -B`) | 10 passed |
| NumPy in both envs | 2.5.4 and 2.5.4 (same: the two-step SB cache keys can match) |
| Scratch smoke (my own script in `%TEMP%`; train/dev items only; L0-L2, no LLM) | T12: 4 `train` trials, sessions 2022.05.17 and 05.19, L0/L1/L2 run, 20 model passes = 5 distinct inputs x 4 items (`shuffled` and same-session `contextswap` hit the real cache, as they must). E2Q: 3 prompts of `generic_val[1]`, L0/L1 run, no `contextswap`. SB: 4 `val` sentences, L0/L1 run |
| SB checkpoint | SHA-256 `d6a7e8ce…0297` = README value; `use_key_intervals: false`; model output identical with synthetic and random key times; model pass deterministic; data config `window_s [-0.2, 0.3]`, `blocks null` = loader defaults |
| SB references | only `a-z` and space (no accents), same form as the full-r1 `cer_target` |
| Cache keys per condition (T12, 4 items) | every null input has its own key; no null key equals a real key except `shuffled` (= the donor's real input and context, correct) and `contextswap` with an equal context (correct) |
| Meta code | adapters import nothing from Brain2Qwerty; no class or function name of `references/repos/brain2qwerty` appears in the adapters, `sentence_context.py` or `conv_ctc.py` (only `def main` in `smoke.py`) |
| Repo writes | `git status`: only the 7 adapter files are new; no data, cache or `__pycache__` in the repo |

## Findings

### HIGH

None.

### MEDIUM

**M1. The T12 test loader includes the trials that selected the L3 weight.** `t12.py:121`: with `part="test"` and `sessions=None`, `load_items` reads the `competitionData/test` trials of **all 24** sessions. The L3 weight 0.5 (`summary-t12.json`, `ground_prep.llm_weight_grid_wer`) was selected on the 480 "pool" trials of the 14 `fit_a` + `calibration` sessions. These pool trials are `competitionData/test` trials (`experiments/2026-11-13-confirmatory-t12-v2/prep.py:46,89`). The README calls this set "val_select", which hides that it is test-file data.
- Failure: the pilot or E6 calls `load_items(root, "test")`. The audit then scores 880 trials, 480 of them the L3 tuning set (also the guard calibration set). The L3 real score and the L3 − L0 contrast are biased upward.
- Fix: add a `role` argument (or a fixed session list) that loads only the 10 `test`-role sessions of `confirmatory-t12-v2/results/prep.json` (the 400 trials the plan names). Raise on `part="test"` without it. In the README and the exposure table, say that the L3 weight came from `competitionData/test` trials of other sessions.

**M2. Three of the frozen files are not hash-checked at load.** The README lists SHA-256 values for them, but the code does not compare.
- `sb_meg.py:86-92`: `load_checkpoint` runs `torch.load(..., weights_only=False)` (`infer_sentence.py:65`) **before** the hash. The hash goes into `checkpoint_sha256`, but it is never compared with `d6a7e8ce…0297`.
- `sb_meg.py:89` and `:101`: the Spanish char LM is not checked.
- `e2q.py:215`: the `noE2Q` char LM is not checked. (`pretrained.load` does check the E2Q and T12 weights and the T12 text files: `pretrained/__init__.py:148`.)
- Failure: a retrained `best.pt` or a rebuilt LM file with the same name enters the audit silently. The frozen SHA-256 of plan 6c item 4 is then not what ran. Also, an unchecked pickle is loaded first.
- Fix: add constants `CHECKPOINT_SHA256`, `LM_SHA256` (SB) and `LM_SHA256` (E2Q). Hash the file and compare **before** `torch.load` / `CharNgramLM.load`; raise on mismatch (a `verify=True` default, as `load_qwen`). Do the LM check in `lookup_only` too.

**M3. L0 is not fully "no LM" on two adapters.** The plan reads L0 as the no-LM baseline of the primary contrast (plan 3b).
- T12 (`t12.py:46-48`): L0 sets `lm_weight` and `unigram_weight` to 0, but `fallback_min_count: 5` stays. The lexicon fallback (`textdec.py:65`, `PronLexicon.nearest`) then searches only words with a Tatoeba count of 5 or more. This is a corpus-frequency prior. It acts most on null inputs, where phoneme segments often have no lexicon match. The README choice 1 names the edit penalty and word bonus, but not this filter.
- SB (`sb_meg.py:132-133`): L0 is the argmax of a sentence-context Transformer across keys. That model learned a character prior from the training sentences, and SpanishBCBL repeats sentences. The key count equals the reference length or nearly so (smoke: 45/45, 45/42, 42/40 keys/chars). So L0 can carry a learned LM plus a length cue.
- Failure: the L3 − L0 contrast is read as "LM effect vs no LM", but L0 already holds part of an LM. The contrast is then biased toward 0 (conservative), and the paper text overstates what L0 is.
- Fix: T12: for L0, either set `fallback_min_count` to 0 (all lexicon words) or keep it and state it. Add one test that the L0 output does not change when `word_counts` changes. SB: name L0 "no external LM" in the README, `common.py` docstring and the pre-registration, and state the in-model context prior.

### LOW

**L1. The SB log-prob cache file has no provenance** (`common.py:228-240`, `sb_meg.py:96-103`). Keys hash only the input and the context. A cache filled with another checkpoint (or another seed set) loads without a warning, and `lookup_only` sets no `checkpoint_sha256`. Fix: save a `__meta__` entry (checkpoint SHA-256, audit seed, conditions, NumPy version) and check it in `lookup_only`; copy the SHA into the report.

**L2. The `llm_rescore` docstring is wrong** (`common.py:264`). "Empty texts keep their score" is false: `fidetype.lm.llm.rescore` scores every text, and `LlamaCppLLM.score("")` returns log p(end-of-text). Fix the docstring. The behaviour is the P15-05 behaviour, so keep it.

**L3. The log-prob cache has no bound** (`common.py:208-226`). E2Q log-probs are float64 (1141 x 98, about 0.9 MB for a 22,871-sample prompt). With about 6 distinct inputs per item, plus 8 more with K = 5 seeds, 2,000 prompts need about 25 GB. Fix: store float32, or clear the cache per item after all tiers (run the tiers item by item), and measure peak RAM in the pilot.

**L4. Score forms differ from the existing repo headlines.** This is correct for the audit but must be stated. E2Q: intended text, corpus CER (P11-01/P11-07 headline: raw keys, mean over users). SB: corpus CER over sentences (full-r1 `cer_target`: mean over participants). Fix: one line in the README and the pre-registration; do not compare the audit's real score with those headlines directly.

**L5. SB L3 scores Spanish without accents** (the 27 key classes are `a-z` and space). Qwen gives unaccented Spanish a low log-prob. This is the same in every condition, so no leak, but the L3 gain may be small for this reason. State it.

**L6. Participant context may carry text information on SB.** If sentence sets differ by participant, the participant layer can carry text. The tool's `contextswap` / `context_dependence` measures this. Report `context_dependence` for D-SB in the main table.

**L7. Test gaps** (`test_adapters.py`).
- `:135-136`: the L3 check is conditional (`if any("green" …)`), so it can pass with no rescoring effect. Build log-probs that put "green" in the n-best for certain.
- No test that a null input never reuses the real cache under a full `run_audit` (count model passes per condition, as my scratch check did).
- No test of a hash mismatch (after M2).
- No test of the L0 "no LM" property (M3).
- The SB lookup test decodes `x` directly. It does not rerun `C.audit` from the cache, which is the real two-step path (the smoke did this once).

## Checks with no finding

| # | Item | Result |
|---|---|---|
| 1 | Null inputs | Each adapter reads only `x` and the context. No adapter sees the reference or its length. Duration reaches the model only through `x.shape[0]`, as the tool defines. `lengthswap` gets new keys. The session or participant context goes with zeroed, noise and lengthswap, as the tool defines (context = recording side information) |
| 2 | Tier settings | T12 L1/L2 = manifest `decoder_settings` (L2 = `+word3`, beta 2.0, the P15-05 T12 base decoder). E2Q L1 = readout F (w 0.5, bonus 1, beam 8, prune −8; P11-07 tuning on track-val prompts). SB L1 = `RETUNED` + w 1.25 (full-r1 `lm_weight_val_scores`, min at 1.25). E2Q/SB L3 weights are not fixed, and the code refuses L3 without a weight. Nothing is tuned on test items in the code |
| 3 | Cache reuse | Key = dtype, shape, bytes and context. Equal keys mean equal inputs, and the models are deterministic (eval mode; checked for SB). A null cannot get a real entry unless its input is byte-equal |
| 4 | Text forms | Each adapter maps every condition's hypotheses and references with the same function (`normalize_words` lexicon words; `intended_text` for both hypothesis and reference; `norm_text` lower case). Consistent with `registry.keycodes_to_intended_text` (intended-text/1) and with the full-r1 `target_text` |
| 6 | Licence | The SB decoder is our own (`sentence_context.py` header; no name overlap with the Meta repo) |
| 7 | Two-step SB | Keys include the item bytes and the participant. Inputs regenerate byte-equal (same seed, same NumPy). A miss raises `KeyError`; it never falls back to another entry |
| 8 | Data in repo | None. Smoke outputs with text go to `<bci-data>/derived/` |

## Verdict

Fix first: M1 (test loader), M2 (hash checks) and M3 (L0 wording, and the T12 fallback choice) are small, but they must be fixed before the pilot numbers are frozen. The LOW items can go in with the pilot.
