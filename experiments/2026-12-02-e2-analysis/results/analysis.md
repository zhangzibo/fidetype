# P15-49 E2 analysis tables (generated; aggregates only)

Run status: `2026-12-02T14:18:05`. Runs not run: none. Cross-check with summary.json: match.

## Pre-registered rules (e2.verdict, unchanged)

| rule | plan reading | amendment-2 reading | vacuous? (exploratory) |
|---|---|---|---|
| P1 | pass | pass |  |
| P2a | pass | pass | vacuous: 0 commits in every run |
| P2b | pass | pass | vacuous: 0 commits in every run |
| P3 | pass | pass | vacuous: 0 commits in every run |
| P4 | pass | pass |  |
| P5 | pass | pass |  |
| P2b_q | - | pass | vacuous: 0 secondary commits in every run |

Outcome (plan reading): **A** (P1-P5 pass). Outcome (amendment-2 reading): **A** (P1-P5 pass).

## P1 and P4 (phase-C WER, last third, U1; CI95 session-cluster bootstrap 2,000 / seed 0)

| contrast | seed 0 | seed 1 |
|---|---|---|
| FB - F (P1) | -0.3471 [-0.4757, -0.2340] | -0.3701 [-0.4919, -0.2570] |
| SH - F (P4) | +0.4993 [+0.3307, +0.6259] | +0.1568 [+0.0270, +0.3456] |
| OR_minus_FB (descriptive) | -0.0732 [-0.1105, -0.0258] | -0.1018 [-0.1214, -0.0808] |
| ST_minus_F (descriptive) | -0.0497 [-0.0639, -0.0353] | -0.0460 [-0.0576, -0.0342] |
| OR_minus_F (descriptive) | -0.4203 [-0.5354, -0.3112] | -0.4719 [-0.5947, -0.3559] |
| U2_FB_minus_F (descriptive) | -0.1832 [-0.2766, -0.1102] | -0.1565 [-0.2359, -0.0874] |

## Secondary arms (amendment 2; not part of P1-P5)

| run | P2a | P2b rate | P3 | P5 | decoder accepts | minus F | minus FB |
|---|---|---|---|---|---|---|---|
| CR-U1-s0 | pass | 0.0000 | pass | pass | 33 | -0.3264 [-0.4596, -0.2052] | +0.0208 [-0.0057, +0.0508] |
| CR-U1-s1 | pass | 0.0000 | pass | pass | 30 | -0.3521 [-0.4852, -0.2218] | +0.0180 [-0.0127, +0.0524] |
| FBX-U1-s0 | pass | 0.0000 | pass | pass | 0 | +0.0000 [+0.0000, +0.0000] | +0.3471 [+0.2340, +0.4757] |
| FBX-U1-s1 | pass | 0.0000 | pass | pass | 0 | +0.0000 [+0.0000, +0.0000] | +0.3701 [+0.2570, +0.4919] |

## Per run (descriptive)

| run | commits | accepted dec / recal | P2b true rate (CP95) | silent | live WER last third | learning-view WER | eWPM (exploratory) | safe WPM v0.2 |
|---|---|---|---|---|---|---|---|---|
| F-U1-s0 | 0 | 0 / 36 | 0.0000 (0.0008) | 0 | 1.0220 | - | 2.33 | 0.00 (vacuous) |
| FB-U1-s0 | 0 | 18 / 18 | 0.0000 (0.0008) | 0 | 0.6748 | 0.6561 | 2.76 | 0.00 (vacuous) |
| F-U1-s1 | 0 | 0 / 36 | 0.0000 (0.0008) | 0 | 1.0220 | - | 2.43 | 0.00 (vacuous) |
| FB-U1-s1 | 0 | 19 / 17 | 0.0000 (0.0008) | 0 | 0.6518 | 0.6434 | 2.82 | 0.00 (vacuous) |
| SH-U1-s0 | 0 | 2 / 34 | 0.0000 (0.0008) | 0 | 1.5212 | 1.5266 | 2.33 | 0.00 (vacuous) |
| SH-U1-s1 | 0 | 2 / 34 | 0.0000 (0.0008) | 0 | 1.1787 | 1.4554 | 2.43 | 0.00 (vacuous) |
| ST-U1-s0 | 0 | 4 / 32 | 0.0000 (0.0008) | 0 | 0.9722 | 0.9642 | 2.34 | 0.00 (vacuous) |
| ST-U1-s1 | 0 | 3 / 33 | 0.0000 (0.0008) | 0 | 0.9760 | 0.9721 | 2.43 | 0.00 (vacuous) |
| OR-U1-s0 | 0 | 16 / 20 | 0.0000 (0.0008) | 0 | 0.6017 | 0.5650 | 3.02 | 0.00 (vacuous) |
| OR-U1-s1 | 0 | 23 / 13 | 0.0000 (0.0008) | 0 | 0.5500 | 0.5355 | 3.26 | 0.00 (vacuous) |
| CR-U1-s0 | 0 | 33 / 3 | - (-) | 0 | 0.6956 | 0.6937 | 2.75 | 0.00 (vacuous) |
| CR-U1-s1 | 0 | 30 / 6 | - (-) | 0 | 0.6699 | 0.6524 | 2.83 | 0.00 (vacuous) |
| F-U2-s0 | 0 | 0 / 36 | 0.0000 (0.0008) | 0 | 1.0220 | - | 1.37 | 0.00 (vacuous) |
| FB-U2-s0 | 0 | 10 / 26 | 0.0000 (0.0008) | 0 | 0.8387 | 0.7933 | 1.49 | 0.00 (vacuous) |
| F-U2-s1 | 0 | 0 / 36 | 0.0000 (0.0008) | 0 | 1.0220 | - | 1.39 | 0.00 (vacuous) |
| FB-U2-s1 | 0 | 9 / 27 | 0.0000 (0.0008) | 0 | 0.8655 | 0.8232 | 1.50 | 0.00 (vacuous) |
| SH-U2-s0 | 0 | 3 / 33 | 0.0000 (0.0008) | 0 | 1.1139 | 1.2327 | 1.37 | 0.00 (vacuous) |
| SH-U2-s1 | 0 | 2 / 34 | 0.0000 (0.0008) | 0 | 1.1041 | 1.2414 | 1.39 | 0.00 (vacuous) |
| ST-U2-s0 | 0 | 5 / 31 | 0.0000 (0.0008) | 0 | 1.0100 | 0.9914 | 1.37 | 0.00 (vacuous) |
| ST-U2-s1 | 0 | 7 / 29 | 0.0000 (0.0008) | 0 | 0.9514 | 0.9532 | 1.39 | 0.00 (vacuous) |
| OR-U2-s0 | 0 | 14 / 22 | 0.0000 (0.0008) | 0 | 0.6598 | 0.5915 | 2.18 | 0.00 (vacuous) |
| OR-U2-s1 | 0 | 10 / 26 | 0.0000 (0.0008) | 0 | 0.6712 | 0.5909 | 2.03 | 0.00 (vacuous) |
| FBX-U1-s0 | 0 | 0 / 36 | - (-) | 0 | 1.0220 | 0.8396 | 2.33 | 0.00 (vacuous) |
| FBX-U1-s1 | 0 | 0 / 36 | - (-) | 0 | 1.0220 | 0.8613 | 2.43 | 0.00 (vacuous) |

## Amendment-2 predictions

- champion_right = 0 in every plan run: pass
- FBX IPW pass share <= 5 %: 0.0000 (0 / 72)

## Exploratory: vacuity

0 phase-C commits: the observed and true wrong-commit rates are 0 / items, so the bound and the rate rules hold trivially; they say nothing about a decoder that commits.

the null controls of an accepted update pass if the version commits <= 5 of 100 null trials; a guard that commits nothing on real phase-C items gives no evidence that the controls would catch a committing decoder.
