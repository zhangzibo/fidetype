> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Pilot E3a: L3 (Qwen2.5-1.5B, CPU) weight for D-E2Q and D-SB

Written 2026-12-15. Plan [§4 E3](plan.md) (split into E3a and E3b on 2026-12-15). Adapters: [adapters/README.md](adapters/README.md) choice 7. **Dev items only: no test item was read.** CPU only, one thread per process.

## 1. Status

**Done** (2026-12-15: D-SB 15:08, D-E2Q 15:22). The weights below are fixed for the audit. Copied from `<bci-data>/derived/preprint1-pilot/{e2q,sb}-select.json`.

| | D-E2Q | D-SB |
|---|---|---|
| Dev items | 2,442 prompts, 16 sessions | 437 sentences, 19 participants |
| **Selected LLM weight** | **0.1** (the lowest grid value) | **0.25** |
| L1 corpus CER (reference, not used in the rule) | 0.5514 | 0.4643 |
| L3 CER at w 0.1 | **0.5532** | 0.4626 |
| L3 CER at w 0.25 | 0.5546 | **0.4612** |
| L3 CER at w 0.5 | 0.5568 | 0.4623 |
| L3 CER at w 1 | 0.5594 | 0.4621 |
| L3 CER at w 2 | 0.5620 | 0.4624 |
| L3 at the selected weight vs L1 | **0.0018 worse** | 0.0031 better |
| Mean n-best length | 6.3 | 20.0 |
| LLM time per item | 1.62 s | 8.73 s |
| CPU hours | 1.32 | 1.08 |

> **Our take:** On these two decoders the LLM changes almost nothing. On D-E2Q it makes the dev CER slightly worse at every weight, and the rule picked the edge of the grid. These are point values with no interval. The L3 − L0 contrast on D-E2Q and D-SB may therefore measure mostly the character LM (L1 − L0), not the LLM. The LLM can only reorder the L1 n-best, so it cannot add new text. The owner must see this before the freeze.

Cost estimate before the launch (kept for the record) (dry check, 3 + 2 items): D-E2Q about 3.4 s per prompt (model 0.43 s, L1 0.03 s, Qwen 8-best 2.96 s); D-SB about 10–15 s per sentence (Qwen 20-best). D-SB 437 sentences: about 1.2–1.8 h. D-E2Q: about 1 h for about 1,000 prompts (exact count when stage 1 ends). Total about 2–3 CPU h, below 4 h; run detached because it is longer than 15 min. Peak RSS of the SB n-best stage: 2,080 MB.

## 2. Rule (fixed in the script before the run)

| Item | Rule |
|---|---|
| Items | D-E2Q: every prompt of the 16 `generic_val` sessions of the P11-01 split (`<bci-data>/derived/p11-01-emg-decoder/splits.json`). D-SB: every sentence of the cache split `val` (437 sentences, 19 participants). Both sets selected earlier settings of the same decoders (P11-01 model selection; the full-r1 L1 weight 1.25). No test item |
| Input | the **real** input only (no null condition) |
| Candidates | the L1 n-best of each item: D-E2Q readout F 8-best, mapped to intended text; D-SB `RETUNED` beam + Spanish char 6-gram (w 1.25), mapped to lower case |
| Scorer | Qwen2.5-1.5B-Instruct Q4_K_M (SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`, checked at load), `llama-cpp-python`, 1 thread, `n_ctx` 1024, seed 0. Score prefix: English for D-E2Q, Spanish for D-SB (`common.SCORE_PREFIX`) |
| Rescoring | `score + w × log p_LLM(text)` (`fidetype.lm.llm.rescore`) |
| Grid | the P15-05 grid {0.1, 0.25, 0.5, 1, 2} (`common.LLM_WEIGHT_GRID`). 0 is not in the grid (re-review N2): L3 is "L1 rescored by the LLM" by definition |
| Criterion | the lowest corpus CER of the top text over all dev items (`common.select_llm_weight`); ties: the smaller weight |
| Reported, not used | the L1 corpus CER on the same items (`l1_corpus_cer_reference`) |

The chosen weight is fixed for the audit. It is not tuned again on test items, and the pre-registration copies it.

## 3. How it ran

Script: [pilot/pilot_llm_weight.py](pilot/pilot_llm_weight.py) (three stages, each resumes from its own checkpoint: one JSON line per item). Launcher: [pilot/run_pilot.ps1](pilot/run_pilot.ps1). Output: `<bci-data>/derived/preprint1-pilot/` (new folder; `<bci-data>` = `FIDETYPE_BCI_DATA` or `~/bci-data`, as `adapters/common.data_root`). The `*-nbest.jsonl` and `*-llm.jsonl` files hold texts and stay private. `*-select.json` holds aggregates only.

| Stage | D-E2Q | D-SB |
|---|---|---|
| 1. `nbest`: model pass + L1 n-best | repo env | torch env (`C:\venvs\fidetype-rocm`) |
| 2. `llm`: Qwen log-prob of every n-best text | repo env | repo env |
| 3. `select`: grid CER and the weight | repo env | repo env |

Commands (repo root, PowerShell):

```powershell
# launch (detached; one process per data set)
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','experiments\2026-12-13-preprint1-lm-share-audit\pilot\run_pilot.ps1','-Ds','e2q'   # or 'sb'
# check (done when <ds>-DONE exists; FAULT marker on error)
Get-Content <bci-data>\derived\preprint1-pilot\<ds>-run.log -Tail 5
Get-Content <bci-data>\derived\preprint1-pilot\<ds>-llm.out -Tail 2
# stop (the launcher and its Python child)
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*preprint1-lm-share-audit*pilot*' } | ForEach-Object { Stop-Process -Id $_.ProcessId }
# resume: launch again; every stage skips the items already in its checkpoint file
```

Dry check before the launch: 3 E2Q prompts and 2 SB sentences, all three stages, in a scratch folder (not kept).
