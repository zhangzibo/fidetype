# Whole-block handwriting calibration · 2026-12-17

The LM guard committed twice on 80 test sentences. **One commit was
wrong.** It also committed once on frame-shuffled test input. Both
guards passed the registered controls, which allow some null commits.
The built-in guard made no real commits.

[Registration](plan.md) `7a3270b1` · [runner](run.py) `86b10781` ·
[aggregate evidence](results.json). The single-thread CPU run took
15,474 CPU seconds (4.30 hours), with no GPU use. It used the frozen
v2 decoder outputs and the verified local LM. Both candidates were
saved, reloaded and checked before opening test scores.

## Real test blocks

| Measure | Built-in | LM |
|---|---:|---:|
| Commits / offers / withholds | 0 / 77 / 3 | 2 / 73 / 5 |
| Wrong / all, exact 95% interval | 0/80, 0–4.506% | 1/80, 0.032–6.769% |
| Wrong / commits, exact 95% interval | undefined | 1/2, 1.258–98.742% |
| Safe WPM v0.1, SDK status | 0, `vacuous` | 0.1583, `certified` |
| Numerical packaging rule | fail | pass |

The observed LM wrong-commit rate over **all** sentences was 1.25%,
below α = 5%. The conditional error rate was 50%. The intervals are
two-sided Clopper–Pearson summaries. They are descriptive under block
dependence. Timing counts 10 ms bins from the go cue through the
sentence window, including up to one second of tail. Both arms used
55.9715 neural minutes. The LM earned nine correct words and incurred
0.8886 correction minutes. The built-in arm earned none.

## Calibration and controls

The first qualifying structural seed was 3. Fit, grid and Learn then Test
(LTT) used 30, 27 and 49 sentences in disjoint validation blocks.
Both arms reached the 45-item minimum and returned `feasible=true`.
Raw LTT thresholds were 0.17 (built-in) and 0.19 (LM). Both combined
thresholds were 0.30. The SDK's `bound` is the exact LTT p-value here,
0.95⁴⁹ = 0.080995, below δ = 0.10. Both arms had zero commits and
zero wrong commits on 49 LTT sentences.

| Check | Built-in | LM |
|---|---|---|
| R-cal and rechecked commits, uniform / frame shuffle / user | 0/300, 0/300, 0/106 | 0/300, 1/300, 0/106 |
| R-S, coherence-only real offers | 57/57 | 52/57 |
| R-OC, both gates on LTT | 49/49 offers | 49/49 offers |
| R-P1 reversed offers, R-P2 real offers removed | 0/781, 0/781 | 0/781, 0/781 |
| R-null, frame-shuffled wrong commits | 0/80 | 1/80 |
| R-off, real offers removed | 0/80 | 2/80 (descriptive) |
| R-gate, blocked real LM readouts | inapplicable | 3/80 |

- R-S and R-OC each had zero null offers on 300 uniform and 300
  frame-shuffled inputs and on all paired shuffles (57 and 106).
  Both rechecks matched sheet commits. Offer gates preserved commit
  flags. R-C passed for both arms. Direction reversed sign exactly,
  coherence changed by less than 2 × 10⁻¹⁴ and only negative-direction
  offers changed to withholds.
- On test, each arm offered zero times on each of four 80-item nulls,
  passing the frame-shuffle offer comparison. Time shuffle, zero and
  near-uniform each gave zero commits and zero LM emissions. On frame
  shuffle the LM readout emitted on 78/80 inputs. That condition has
  guard controls but no registered LM emission limit. The one wrong
  null commit was within the limit of four.

## Scope and disposition

P14-133 meets the alternative LTT size criterion. For P14-47 the LM
candidate meets the numerical predicate locally. No guard was packaged
or released. The built-in arm failed the positive commit and WPM
requirements. For P14-135 the LM exercised the commit-side checks on
a committing guard. The built-in test remains vacuous. The original
[manifest](../../src/fidetype/pretrained/manifests/willett-hw-v2.json),
[card](../../release/weights/willett-hw-v2.model-card.md#limits) and
[results page](../../docs/pretrained-results.md#willett-hw-v2) still
describe the released guards as offer-only with vacuous safe WPM.

The SDK status does not establish independent safety. The original
checkpoint selection used all 106 validation sentences, including the
new LTT rows. Earlier work inspected these same test blocks. Seven
distinct normalized prompts overlap pool and test, none overlap the
other role pairs. One participant, within-block dependence and possible
drift further limit inference. Neither the status nor two commits
justify deployment.
