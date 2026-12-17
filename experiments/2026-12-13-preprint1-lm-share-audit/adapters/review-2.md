> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../../README.md).

# Re-review of the preprint 1 audit adapters (2026-12-15)

Scope: check that the fixes for the findings of the [first review](notes-2026-12-13-adapters-review.md) (M1–M3, L1–L7) hold, and that the tests and smoke checks pass. Files: `common.py`, `t12.py`, `e2q.py`, `sb_meg.py`, `test_adapters.py`, `smoke.py`. No adapter file was changed by this review. No test item was read. CPU only, one thread (`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`).

**Verdict: pass.** All ten findings are fixed and tested. Two new LOW findings (N1, N2) and two notes for the pre-registration (N3, N4). None blocks the pilot. N1 and N2 should be fixed before the freeze.

## Tests and smoke checks

| Check | Result |
|---|---|
| `test_adapters.py`, repo env (`.venv`, `-I -B`) | 15 passed, 3 skipped (torch) in 1.9 s |
| `test_adapters.py`, torch env (`fidetype-rocm`, `-I -B`) | 18 passed in 7.0 s |
| `smoke.py t12` (6 `train` trials, decoder-seen, L0–L3) | exit 0, 165 s; pass ×4; `lm_share` 0.112 / 0.122 / 0.124 / 0.126; real char accuracy 0.914 / 0.981 / 0.965 / 0.975; floor 0.121 |
| `smoke.py e2q` (6 prompts of one `generic_val` session, L0, L1, L3 at w 0.5) | exit 0, 43 s; pass ×3; `lm_share` −0.938 / −0.789 / −0.811 |
| `smoke.py sb` (torch env; 6 `val` sentences, L0, L1) | exit 0, 12 s; pass ×2; `lm_share` −0.457 / −0.159; timing-only inputs built with the real shapes |
| `smoke.py sb-llm` (repo env; L3 from the provenance-checked cache, w 0.5) | exit 0, 290 s; pass; `lm_share` −0.095 |

Six items give no stable share; the numbers show only that every tier and condition runs. The E2Q and SB values equal the first smoke run of 2026-12-13 to three decimals (adapters README), so the fixes did not change those pipelines. The T12 L0 share moved from 0.128 to 0.112. This is the expected effect of the M3 fix (the lexicon fallback now searches every word, not only words with a Tatoeba count of 5 or more). L1–L3 are unchanged (0.122 / 0.124 / 0.126). Smoke JSON (aggregates only): `<bci-data>/derived/2026-12-13-preprint1-adapters/smoke-*.json`.

## Status of the first-review findings

| Finding | Fix (where) | Test | Status |
|---|---|---|---|
| M1 T12 test loader read the L3 tuning trials | `t12.load_items(part="test")` needs `role="test"`; reads only the 10 test-role sessions of `confirmatory-t12-v2/results/prep.json`; refuses other sessions; the 8 P19-05 hold sessions need `allow_p19_05_hold=True` (`t12.py` `load_items`). L3 weight origin in the module docstring and in `provenance()["llm_weight_origin"]` | `test_t12_test_loader_refuses_tuning_sessions` (no role; a `fit_a` session; hold not acknowledged; 10 test sessions disjoint from `fit_a` + `calibration`) | **holds** |
| M2 frozen files not hash-checked | `common.check_sha256` runs before `torch.load` (SB checkpoint), before `CharNgramLM.load` (SB LM, also in `lookup_only`; E2Q `noE2Q` LM). Constants `sb_meg.CHECKPOINT_SHA256`, `sb_meg.LM_SHA256`, `e2q.LM_SHA256`. T12 and E2Q weights via `pretrained.load` (manifest); Qwen via `load_qwen(verify=True)` | `test_check_sha256`; `test_sb_load_checks_hashes_before_loading` (a non-pickle file fails on the hash, not on the load); `test_sb_tiers_and_lookup_only` (toy LM refused) | **holds**. The smoke reports carry the frozen hashes (`d6a7e8ce…`, `f5f39f1c…`, `7c4f133c…`) |
| M3 L0 not "no LM" | T12: `tier_settings(..., "L0")` sets `fallback_min_count` 0 and drops `word_lm`. SB: L0 named "no external LM", with the learned prior stated (`common.py`, `sb_meg.py`, README) | `test_t12_l0_uses_no_corpus_statistic` (L0 n-best identical after changing the word counts, char LM and word LM) | **holds** |
| L1 cache provenance | `LogProbCache.save` writes `__meta__` (+ NumPy version); `load(expect=...)` refuses a file without metadata or with other values; `lookup_only` expects the checkpoint SHA-256 and model name | `test_cache_runs_model_once_and_round_trips`; `test_sb_two_step_audit_from_cache` (seed mismatch refused) | **holds** |
| L2 `llm_rescore` docstring | now says every text is scored, the empty text too | — (docstring) | **holds** (matches `fidetype.lm.llm.rescore`: weight 0 returns the list unchanged and does not call the scorer) |
| L3 cache memory | float32 storage in `_put`; optional `max_entries` (least recently used out) | `test_cache_bound_keeps_recent_entries` | **holds** |
| L4 score forms | README choice 10 | — | **holds** (stated) |
| L5 SB Spanish without accents | README choice 11 | — | **holds** (stated) |
| L6 SB participant context | README choice 12 (report `context_dependence`) | smoke JSON carries `context_dependence` | **holds** |
| L7 test gaps | unconditional L3 reorder (`StubAdapter`); no null reuses a real cache entry in a full `run_audit` (`test_nulls_never_reuse_a_real_cache_entry`: 5 fresh inputs × 5 items, exactly 5 cache hits = `shuffled`); hash mismatch; L0 corpus-free; SB two-step audit equals the direct audit | the five tests named | **holds** |

## New findings

### LOW

**N1. The SpanishBCBL and emg2qwerty loaders have no test guard.** `sb_meg.load_items("test", ...)` reads the test split with no flag, and `e2q.load_items(root, sessions)` reads any session list, including `generic_train` (decoder training) or `generic_test`. Only the T12 loader refuses test reads without an explicit argument (fix M1).
- Failure: a pilot or smoke script passes `"test"` or a test session by mistake, and a test item is read before the freeze. Nothing in the code stops it.
- Fix: as for T12. SB: `split="test"` needs `allow_test=True`. E2Q: refuse `generic_train` sessions in an audit call (decoder-seen), and require `allow_test=True` for `generic_test` or personal `test` sessions. Add one test per loader.

**N2. `select_llm_weight` cannot choose "no LLM".** The P15-05 grid {0.1, 0.25, 0.5, 1, 2} has no 0. If Qwen makes every dev CER worse than L1, the rule still picks a positive weight, and L3 then measures a harmful LLM stage.
- This is a defensible definition (L3 = "the L1 n-best rescored by the LLM at its best dev weight"), and it matches P15-05. But it must be stated.
- Fix: no code change. The pilot reports the L1 dev CER next to the grid (`l1_corpus_cer_reference`), and the pre-registration states that L3 runs at the selected weight even when it is worse than L1 on dev.

### Notes for the pre-registration

**N3. T12 L0 is slower on null inputs.** The fallback over all lexicon words costs 1.13 s per item on real smoke inputs (0.90 s before M3). The README already says null inputs are slower. The E3b pilot must measure L0 time on `noise` and `lengthswap` inputs before the T12 budget is frozen.

**N4. The two-environment SpanishBCBL path is not needed for the L3 pilot.** The pilot (`../pilot/pilot_llm_weight.py`) builds the L1 n-best in the torch environment and scores only the texts in the repo environment. This gives the same L3 output as `lookup_only` (the n-best comes from the same log-probs) and moves no MEG data between environments. The registered audit still uses the cache path, which has the provenance check.

## What I did not check

- The M1-09 asynchronous SpanishBCBL adapter (not built).
- Any test item, and the T15 adapter (out of scope).
- Peak RAM of a full-size audit run (E3b).

## Update 2026-12-16

N1 is fixed: both loaders refuse test reads without `allow_test=True`, and the E2Q loader refuses every session outside `generic_val` and `generic_test`. Each loader has a test. N2 is stated in prereg.md section 3c.
