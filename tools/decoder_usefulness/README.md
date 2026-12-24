# P15-19 - Which P11 commits can the existing evidence support?

Research only, under the source data licence. This is a retrospective
calculation from two committed P11-09 aggregates at `2e1e598b` and a
generated test of the personal replay path. No new decoder run.

## P5-02 on the frozen primary whole-prompt guard

**No eligible precision cutoff can be selected at any of the four targets.**
This conclusion uses a count from calibration. It does not require choosing
a cutoff from held-out answers.

1. [P11-09 arm P](../../experiments/2026-11-19-p11-09-emg-trust/results/results.json)
   uses the track validation sessions for calibration. The saved sheet
   warning reports zero commits among 459 Learn then Test (LTT) items
   at the marginal guard's 0.30 cutoff. The historical SDK at `e05b509a`
   counts actual decisions on this block in `trust/dropin.py` lines
   1477-1486. The producer retains that warning in
   [stage_score](../../experiments/2026-11-19-p11-09-emg-trust/run.py#L540).
2. The [precision procedure](../../src/fidetype/trust/precision_bound.py)
   uses this same block and keeps the base cutoff as its selection floor.
   Holding the decoder, gate, score, split and all other policy settings fixed,
   raising the cutoff removes or preserves commits. All 71 selectable grid
   points from 0.30 through 1.00 therefore have zero commits. Each would
   have exact p-value 1 if reached. None can pass at delta 0.1 regardless
   of the separate ordering scores. Lower thresholds could pass tests but
   cannot be selected. The actual test order and chain length remain unknown.
3. Independently, the published top choice was exact on only two of 1,221
   held prompts. Even allowing a selector to choose any subset of those
   same top choices, at precision p it can commit at most floor(2/p)
   prompts. This is a ceiling, with no claim that a threshold achieves it.

| Precision target | Fewest all-right LTT commits needed | Held commit ceiling ignoring the floor |
| --- | ---: | ---: |
| 0.50 | 4 | 4 |
| 0.80 | 11 | 2 |
| 0.90 | 22 | 2 |
| 0.95 | 45 | 2 |

Thus even the relaxed ceiling falls short of the [M4-13 study's descriptive
20-commit criterion](../../experiments/2026-11-17-p5-02-precision-m4-13/plan.md).
The [historical ACI summary](../../experiments/2026-11-19-p11-09-emg-trust/results/replay-summary.json)
reports 240 offers, no commits and 240/240 agreement on commit versus
noncommit. The offline arm offered on every held prompt. For either arm
on the reported subset, precision is undefined and the marginal wrong
rate has descriptive binomial CP95 [0, 0.015253]. Within-user dependence
limits interpretation. Aggregate agreement cannot verify prompt pairing.

This resolves a narrow infeasibility question for the original P configuration.
It does not reproduce individual decisions, issue a certificate, authenticate
controls or establish a result for other decoders, learned scores, altered
splits or shorter commit units. The [reviewed adapter](../../experiments/2026-11-17-p5-02-precision-m4-13/p11-precision.md)
still needs the original bound exports for a matched replay.

## P5-01 control for a future admitted replay

P11-09 permuted whole validation sessions. Slicing those outputs can expose
later adaptation frames at initial fit. After separate approval and verification,
call `prefix_control(store, model, emgdec.session_log_probs, prompts,
session=val, weights_sha256=verified_digest, initial_count=k)`. Use the
[P11-01](../../experiments/2026-11-16-p11-01-emg-decoder/emgdec.py)
SessionStore, its personal CRT loaded with the verified weights, and the
complete first held session's ordered P11-09 validation rows. Freeze k
and the feedback protocol before inspecting outcomes.

The producer permutes only feature frames before the exclusive tailed
prefix end, with P11-09's session seed. It decodes once in source frame
coordinates and merges the 98 token columns into the SDK's 33 key columns.
Use the first return value as `shuffled_prefix` and the second as the
producer receipt for `bindings[val]["shuffled_control"]` in
[p11_personal.replay](../../experiments/2026-11-16-p5-01-personal/p11-personal.md).
Keep both private. Independently verify session roles, checkpoint, feature
provenance, permutation and window hashes before replay. The producer
cannot authenticate a supplied model or roster. Preserve the full roster
and stop on overlap. The second held session is for fixed evaluation only.

## Remaining evidence

- M4-13 personal trust requires admitted selection and evaluation matrices,
  reference alignment, frozen word resources and the declared tuning overlap.
- P11 personal trust still needs the full independently bound streams and
  controls. P15-02 requires paired incumbent and challenger evidence and
  separate calibration and gate checks. ACI alone does not update a decoder.
- P11 hallucination control needs a registered literal-key rendering,
  fluency and grounding policy and original shuffled-window provenance.
  No use of the mixed validation/test arm H. No new split or run approval.

With the CPU masks and single-thread limits set, reproduce the aggregate
calculation with `.venv\Scripts\python.exe -I -B tools/decoder_usefulness/precision.py`.
Run the generated and aggregate checks with
`.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider tools/decoder_usefulness`.
