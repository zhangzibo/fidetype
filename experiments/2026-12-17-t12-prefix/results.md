# P5-29 · Earlier prefix commits on T12

2026-12-17 · [Registration](plan.md) and [runner](run.py) committed together at
`a5f8c8b0`. The hybrid midpoint was fixed at 0.99 before the T12 replay.

**The hybrid did not reproduce the [T15 gain](../2026-11-19-p5-28-hybrid-prefix/results.md).**
It reached 4.499 reading-adjusted safe WPM against 4.507 for a single
end decision. The paired difference was −0.0082 WPM (95% interval
−0.0153 to −0.0031). The registered rule favors single, though the
hybrid also clears the separate −0.25 WPM non-inferiority margin.
The median delay for words correct through their position fell from
3.42 to 3.24 seconds. Stream had the shortest median delay (1.16 s)
and the highest point estimate (4.739 WPM). Both speed comparisons
involving stream were unclear.

## Speed and reading cost

All three policies used the same 400 test trials (2,192.22 s). Safe WPM
v0.2 credits correct final committed words and includes prefix correction
costs. The primary score adds 0.5 s per commit event and 0.3 s per word
committed once. Hybrid issued nine more events than single. With reading
costs removed, their aggregate scores were equal.

| Policy | Safe WPM (95% interval) | Without reading cost (95% interval) |
|---|---:|---:|
| Single | 4.507 (3.657–5.422) | 4.761 (3.843–5.785) |
| Stream | 4.739 (3.967–5.585) | 5.053 (4.187–6.008) |
| Hybrid | 4.499 (3.652–5.410) | 4.761 (3.843–5.785) |

| First minus second | Primary Δ WPM (95% interval) | Half-width | Registered verdict | Δ without reading cost (95% interval) |
|---|---:|---:|---|---:|
| Hybrid − single (primary) | −0.0082 (−0.0153, −0.0031) | 0.0061 | Single | 0 (0, 0) |
| Stream − single | +0.2319 (−0.3582, +0.8465) | 0.6024 | Unclear | +0.2918 (−0.3588, +0.9668) |
| Hybrid − stream | −0.2401 (−0.8565, +0.3486) | 0.6026 | Unclear | −0.2918 (−0.9668, +0.3588) |

Intervals come from the paired percentile trial bootstrap (2,000 draws,
seed 0), holding calibration and decisions fixed. The rule favors an arm
only if the absolute primary difference exceeds its interval half-width
and both arms pass the safety and certification checks.

## Calibration, controls and errors

The 480 calibration trials split into 120 fit, 180 policy and 180 Learn
then Test (LTT) trials. The streaming score used the first 300 trials
(16,620 feature rows). Hybrid reused that score and jointly certified
its end threshold with the fixed midpoint on the full trajectory.
All three thresholds were feasible. Each policy passed both controls
with 0/300 committing trials on near-uniform inputs and 0/300 on
frame-shuffled inputs (limit 15 each).

| Policy | Threshold | LTT committing / 180 | LTT wrong / 180 | SDK status | Test wrong / all (exact 95% interval) | Test wrong / committing |
|---|---|---:|---:|---|---:|---:|
| Single | End 0.87 | 41 | 4 | Certified | 19/400 = 4.75% (2.88–7.32%) | 19/133 = 14.29% |
| Stream | All times 0.94 | 43 | 4 | Certified | 11/400 = 2.75% (1.38–4.87%) | 11/130 = 8.46% |
| Hybrid | Mid 0.99, end 0.87 | 42 | 4 | Certified | 19/400 = 4.75% (2.88–7.32%) | 19/133 = 14.29% |

Any wrong prefix or incorrect complete commit makes the trial wrong.
Offers and withholds count as zero loss. All marginal point estimates
met 5%. No Clopper–Pearson lower endpoint exceeded 5%. The single and
hybrid intervals extend above it. The LTT claim (α = 0.05, δ = 0.10)
applies separately to each policy under exchangeability. It gives no
joint guarantee or 5% bound conditional on committing.

The refitted single guard matched historical P5-24 actions and normalized
text on 400/400 trials. Disabling midpoint commits gave an end-only LTT
threshold of 0.87. The end-only reference matched single on 400/400
commit decisions and normalized texts, including completeness on commits.

## Commit timing

| Policy | Committing trials | Events | Conflicts | Mid trials | End trials | Timed words before end |
|---|---:|---:|---:|---:|---:|---:|
| Single | 133 | 133 | 0 | 0 | 133 | 0/217 (0%) |
| Stream | 130 | 176 | 1 | 130 | 0 | 208/208 (100%) |
| Hybrid | 133 | 142 | 0 | 12 | 130 | 13/217 (5.99%) |

Mid and end counts overlap on nine hybrid trials. Commits only append.
All 400 trials aligned. Delay is commit time minus the estimated true
word end, in seconds. Positions without a corresponding true word are
skipped. “Right” requires a correct prefix through that word. “First”
uses word one when correct.

| Policy | Words | n | Mean | Median | p10 | p90 |
|---|---|---:|---:|---:|---:|---:|
| Single | All timed | 217 | 3.505 | 3.320 | 1.792 | 5.448 |
| Stream | All timed | 208 | 1.120 | 1.120 | 0.400 | 1.808 |
| Hybrid | All timed | 217 | 3.322 | 3.120 | 1.712 | 5.248 |
| Single | Right | 191 | 3.614 | 3.420 | 1.860 | 5.520 |
| Stream | Right | 192 | 1.125 | 1.160 | 0.328 | 1.760 |
| Hybrid | Right | 191 | 3.406 | 3.240 | 1.760 | 5.300 |
| Single | First | 118 | 4.156 | 3.940 | 2.500 | 5.932 |
| Stream | First | 120 | 1.379 | 1.280 | 0.560 | 2.240 |
| Hybrid | First | 118 | 3.849 | 3.650 | 2.034 | 5.754 |

## Scope and execution

One participant contributed repeated sessions on a reused benchmark.
Prior model selection, dependence and drift limit generalization.
Arms can commit different words. Forced alignment estimates word ends
from cached frames, without audio timing. The replay knows trial end
and excludes compute time from latency. It cannot establish live speed.

The runner used the SDK and historical helpers at `9ad24b81` and checked
eight input pins. It decoded truncated causal T12 v2 outputs on the
32-bin patch, 4-bin stride, 20 ms bin clock. Six-frame steps began at
1.04 s and repeated every 0.48 s with the final decision at measured
trial end. Checkpoints totaled 6,079 calibration, 3,961 per control
and 4,245 test. Cached provenance does not establish online equivalence.

An earlier launch stopped before loading with no study output. A reviewed
process-local guard kept legacy imports at one thread for the coordinated
restart. The registered runner was unchanged. The monitor recorded exit
0 and completion at 14:20:50 PST. The run used 1,338.83 CPU seconds,
1,402.31 wall seconds and 2,431,365,120 peak working-set bytes.
Private aggregate JSON SHA-256
`0c4b64d0e13193e8d87fd4c6b532ef66e9f39b2e2a184477704e113232c740d2`.
