# Preparing the T15 joint replay candidate

The [registration](plan.md) at `0ffedd4494068cdf9d944d7208ea2c8d349bff75` fixes the cohort and scorer. The public files identify these source recipes. This preparation check used generated inputs only.

| Public source | What an authorized preparer must establish |
|---|---|
| [Learned guard and producer](../2026-11-18-p5-23-learned-confidence/run.py) | Use M4-13 long0 val_select and val_eval, the historical session order and numeric split index, the tuned B2T word decoder, original frame temperature and learned guard. The producer writes eval decisions with scalar scores. These rows alone cannot establish the 13 features or the action at cutoff zero. Its mixed label loader requires separate authorization. |
| [Joint-bound producer](../2026-11-16-p15-06-halluc-bound/run.py) and [LLM configuration](../2026-11-16-f2-e3-llm-grounding/config.json) | The older T15 joint run used M4-12. Its per-trial grounding, candidate decisions and threshold from 722 references cannot supply this replay. A historical Qwen cache value is usable only with independent verification of the identical text, prompt, tokenizer, model and per-whitespace-word reduction. Grounding needs the M4-13 candidate, its own calibrated frames and no-LLM anchor, and the registered pronunciation and word-separation rules. |
| [Learned-confidence registration](../2026-11-18-p5-23-learned-confidence/plan.md) and [SDK control generator](../../src/fidetype/trust/dropin.py) | Authenticate the original uniform and shuffled draws, including calibration inputs, frame lengths, RNG state and draw order. The two aggregate zero counts cannot recover them. Give each draw its own key even if a source utterance repeats. |

## Text-free source bundle

An independently authorized producer supplies a private UTF-8 JSON object. Its `metadata` has schema `t15-joint-sources/1`, the full registration commit, `checkpoint_sha256`, `guard_sha256`, `llm_sha256`, and `features` in frozen head order. The [preparer](prepare_t15.py) pins those identities. The source verifier must separately bind decoder and guard settings, feature extraction, Qwen scoring, grounding, candidate identity, draw provenance and release authority to the exact bundle bytes.

`roster` maps `val_select`, `val_eval`, `uniform` and `shuffled` to ordered arrays of 722, 701, 300 and 300 globally unique opaque 64-digit lowercase hex keys. Each evidence table below is an object indexed by roster key. Every record carries its source `partition` and integer `position`. Derive those fields from source records and check against the original roster. Candidate and truth identifiers use the same private equality-preserving encoding of whitespace-normalized text, including the empty string. Keep identifiers private.

| Table | Records and fields |
|---|---|
| `references` | Only the first 180 positions of the seed-zero val_select permutation. Supply finite `reference_logp_per_word`. |
| `decisions` | All other rows, including both original nulls. Supply `candidate`, the 13 `features` (null for missing), the native full-precision `native_score` and the frozen whole-sentence `zero_cutoff_action` with all non-score conditions active and word slots disabled. |
| `losses` | Only the middle 271 policy positions, last 271 LTT positions and 701 eval positions. Supply `candidate`, `truth`, `logp_per_word`, `sentence_deficit` and `max_word_deficit` for the identical top choice. Use null for unavailable statistics as registered. Preserve full precision. |

With purpose-specific release authority, use the independently supplied source digest and a new path in a private directory on a filesystem supporting hard links. The preparer verifies every row against the roster and every learned score against the pinned head. It writes the registered projection schema. It does not select policies or issue a certificate.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I experiments/learned-score-joint-replay/prepare_t15.py --sources <private-bundle> --sources-sha256 <independent-source-digest> --candidate <private-new-file>
```

Real replay still requires independent attestation of the exact projection SHA-256 against the source identities, split, feature order and producer semantics. The P5-25 projection, historical aggregate controls and a locally calculated digest cannot supply this attestation.
