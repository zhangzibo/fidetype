# P15-19 | Conditional P15-06 ceiling for P11-09 arm P

**Zero commits on the same 1,221 held prompts if the joint guard only
restricts the frozen whole-prompt rule.** This is a set inclusion argument
from tracked evidence at `10cfa34a`, with no new replay or certificate.
Research only (CC BY-NC-SA 4.0).

## Which threshold applies?

The [arm P sheet](../../experiments/2026-11-19-p11-09-emg-trust/results/guard-P.json#L6-L24)
reports `lambda_hat = 0` but the effective cutoff was **0.30** after the
policy maximum. The [offline counts](../../experiments/2026-11-19-p11-09-emg-trust/results/results.json#L55-L69)
are 0 commits and 1,221 offers. The [producer](../../experiments/2026-11-19-p11-09-emg-trust/run.py#L393-L427)
counted final actions on real windows. The 240-prompt online replay is separate.

The [P15-06 rule](../../experiments/2026-11-16-p15-06-halluc-bound/plan.md#L34-L42)
floors **selection**, including `most_right`. At `7abbff14`, the original
`run.py:343` called SDK calibration. `src/fidetype/trust/dropin.py:1221-1224`
passed the frozen arm's `commit_p` as `min_commit_p` and used infinity if
selection failed. The [current wrapper](../../src/fidetype/trust/dropin.py#L2744-L2747)
uses the [same posterior cutoff](../../src/fidetype/trust/dropin.py#L2308-L2309)
for P. The floor belongs to the particular arm being extended. Of the
[4,284 points](../../experiments/2026-11-16-p15-06-halluc-bound/config.json#L6-L15),
72 cutoffs including infinity times 42 gate pairs give 3,024 that meet
P's floor before certification. Lower points may still be tested.

## Why the ceiling follows

Let [`can`](../../src/fidetype/trust/dropin.py#L2709-L2735) mean a commit at cutoff zero with all other conditions intact.
It requires a candidate, passing risk and conformal-set checks, and the
[content gate](../../src/fidetype/trust/content.py#L87-L98) (here at least
one nonspace character and risk strictly below 1). For a finite posterior
`p`, the [policy](../../src/fidetype/trust/policy.py#L202-L211) thus gives
`P = can AND p >= 0.30`. Zero commits alone cannot identify which check failed.

The [joint counts](../../src/fidetype/trust/halluc_bound.py#L391-L396)
require `can AND p >= c` and both deficit limits. At inference the
[wrapper](../../src/fidetype/trust/dropin.py#L1135-L1164) checks grounding
only after a commit and falls back to the
[infinite cutoff](../../src/fidetype/trust/dropin.py#L803-L809).
Thus if joint eligibility implies P eligibility and scores stay fixed,
`joint commit => can AND p >= c >= 0.30 => P commit`. No held prompt
satisfies the last condition. Precision is undefined.
Wrong fallback word offers can still enter calibration loss. This says
nothing about joint feasibility and uses none of the [P5-02](README.md)
precision tests on 459 calibration items.

## What breaks the argument?

- [Bare joint_ltt](../../src/fidetype/trust/halluc_bound.py#L461-L515)
  defaults to `-inf`. As a mathematical counterexample, give both 459-item
  ordering and test blocks eligible, correct items at 0.29 with zero
  deficits and no fallback errors. Every point has zero losses, so the
  larger [p-value](../../src/fidetype/trust/risk_control.py#L202-L205)
  is `0.99^459 < 0.1`. Fewest fluent errors then most right
  commits selects 0.29 without the floor. An identical held item commits
  there and fails at 0.30.
- Require the [same prompts and clipped tails](../../experiments/2026-11-19-p11-09-emg-trust/plan.md#L39-L50),
  personal decoder outputs, 33-column key mapping, beam, calibrated features,
  [posterior, set and risk](../../src/fidetype/trust/streaming.py#L947-L966),
  gates and offline final-attempt context. Changing representation, rescoring
  with an LM, refitting, relaxing gates or adapting online can change the
  decision even at 0.30. The [adapter](../../experiments/2026-11-16-p15-06-halluc-bound/p11_bound.py#L133-L147)
  checks the base configuration ID. That alone cannot verify inputs.
- The original [grounding anchor](../../experiments/2026-11-16-p15-06-halluc-bound/run.py#L409-L412)
  is the no-LLM top choice on the same frames. It supplies a deficit,
  separate from the selection floor. The [generated P11 adapter](../../experiments/2026-11-16-p15-06-halluc-bound/p11-bound.md#L32-L51)
  cannot establish exact window parity or a measured key-to-word alignment,
  anchor and fluency rule. Those and authenticated controls remain open.
