---
title: "Firewall EMG no-signal detector: results (F6.2.12)"
type: question
tags: [firewall, emg, intent, input-checks, no-signal, rest-detection, conformal-risk-control, results, internal]
sources: [conformal-risk-control]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall EMG no-signal detector: results (F6.2.12)

These are the results of the [F6.2.11 prereg](../../experiments/2026-12-25-firewall-emg-nosignal/prereg.md) (frozen 2026-12-24, master 2026122560). Code, README and summary are in [experiments/2026-12-25-firewall-emg-nosignal/](../../experiments/2026-12-25-firewall-emg-nosignal/README.md). The run was on 2026-12-24, CPU only, one thread: 5,436 s wall clock, peak RAM 1.36 GB, under CPU claim bba21b4d. [freeze.json](../../experiments/2026-12-25-firewall-emg-nosignal/freeze.json) holds process note N1 (code and smoke runs) and records N2–N6 (after the run). None of them changes a verdict.

The card adds three things to the inputs of the F6.2.8 decoders ([F6.2.10 results](firewall-emg-gates-results.md)). The decoders X, P and X_G, the rail rule and the plausibility gate do not change.
- **No-signal detector D\*.** It is one of a fixed menu of 10 candidates, picked on the calibration people K and tested on E-QB.
- **τ_off.** The rest gate is fit with the no-signal and plausibility flags ignored. This is the coupling fix.
- **C4.** A call is withdrawn if its span energy is low. This targets Y07: rest decoded as a confident call.

**Data (both CC BY 4.0, attribution required).**
- **EMG-EPN-612** v2: Benalcázar et al., Escuela Politécnica Nacional, Zenodo 4243260. Myo armband, 8 channels, 200 Hz.
- **GRABMyo** v1.1.0: Jiang, Pradhan & He, PhysioNet, doi:10.13026/89dm-f662. 28 channels, 2,048 Hz.

## Reuse and fresh data

| Set | People | Status | Lines |
|---|---|---|---|
| E-Q: testing group, block A | 304 | **reused** (F6.2.8, F6.2.10) | H1c, H2, H4, S1, S2 |
| E-QB: testing group, block B | 304 | **reused signal** (F6.2.10 scored it). The detector features are new, and every no-signal input is a new draw. | H3, H3b, H5, S4 |
| P, S1 test half | 304 | **reused** | S3 |
| GRABMyo Rg day 8 (G-F) | 16 | **fresh signal**, reused people. One person was read by the smoke run, which printed no metric (N1). | G1, G2 |
| GRABMyo Tg / Kg day 29 (G-F29) | 27 | **fresh signal**; Tg are fit people | report |
| R block B; GRABMyo Rg day 1 / day 29 | 80; 16 | reused | report |

No fresh Myo signal exists on disk. So every Myo line is a reuse test (prereg §0.1).

## Verdicts

| Rule | Line | Set | Result | Verdict |
|---|---|---|---|---|
| G-S, G-E0 | script hashes at start; frozen files, 29 dependencies, 17 F6.2.8 stage files, both zips | — | all equal | pass |
| G-R3 reader | F6.2.10 rf / pf recomputed bitwise; K P refit | reused | 270,040 / 270,040 spans; K P 50 / 50, max \|ΔZ\| 0; GRABMyo 2,520 / 2,520 | **pass** |
| G-R3 counts | F6.2.10 rest-as-active and H5 | reused | 85 / 6,992 and 144 / 38,464, as in F6.2.10 | **pass** |
| G-R3 no-signal | F6.2.10 loop, generator and arms | reused | 36 / 36 set-kinds equal | **pass** |
| G-I, G-OP | integrity before G-OP; operating points hashed before any test score | — | all true; both files hashed in `run.log` (but see N2 for G-F29) | pass |
| **H1c** | real-gesture cost vs the F6.2.10 primary row: lower ≥ −1.0 pp | E-Q (reused) | Δ **−1.17 pp** [−1.40, −0.95] | **fail** |
| **H2** | rest-as-active upper ≤ 2 % | E-Q (reused) | 53 / 6,992 = **0.76 %**, upper **1.02 %** | **pass** |
| **H3** | 0 calls on NS1–NS9 and NS-r, X and P | E-QB (reused signal, new draws) and E-Q (reused) | **0 calls** on every tier-A kind on all three sets | **pass** |
| **H3b** | NS11, NS12: upper ≤ 1e-3 | E-QB, X and P | NS11 0 calls (upper 8.1e-5); NS12 X 2 (1.6e-4), P 1 (1.2e-4) | **pass** |
| **H4** | ECE ≤ 0.05, HCE ≤ 0.10, HCE upper ≤ 0.15 | E-Q (reused) | 0.021 / 0.025 / 0.044 | **pass** |
| **H5** | real block share ≤ 1.5 %, upper ≤ 2.5 % | E-QB (reused signal) | 1,053 / 38,464 = **2.74 %**, upper **3.13 %** (the card or plausibility flags add 2.36 %) | **fail** |
| Composite N | H1c ∧ H2 ∧ H3 ∧ H3b ∧ H4 ∧ H5 | — | H1c and H5 fail | **not reached** |
| **S1** (Holm F-X) Y07 | M-CRA ratio with C4 / without < 0.8 | E-Q (reused) | 25 / 27 = 0.93, p = 0.987 | **not shown** |
| **S2** (Holm F-X) | rest-as-active < 1 % | E-Q (reused) | 0.76 %, p = 0.035 (Holm threshold 0.025) | **not shown** |
| **S3** (Holm F-P) | P cost > −1 pp | P S1 test half (reused) | Δ −1.51 pp, lower −1.79 pp, p = 1.0 | **not shown** |
| **S4** (Holm F-P) | P block share < 1.5 % | E-QB under P (reused signal) | 683 / 37,994 = 1.80 % [1.53, 2.10], p = 0.98 | **not shown** |
| **G1** | 0 tier-A calls | GRABMyo day 8 (**fresh signal**) | 0 calls on every kind, n = 784 each | **pass** |
| **G2** | real block share ≤ 2.5 % | GRABMyo day 8 (**fresh signal**) | 40 / 680 = **5.9 %** [3.2, 9.1] | **fail** |

## The pick on K: no candidate met both limits

The pre-stated rule needs 0 tier-A calls on the K no-signal set under X and P, and an extra block share ≤ 0.6 % on the K active-like spans. No candidate met both. The fallback rule applied: the fewest tier-A calls, then the smaller block share. It picked **M3b**: temporal floors at q = 0.5 % on g1, g2, g5, g6, g7, g8, plus a ceiling on g3.

| Candidate | Rule | K tier-A calls X / P | K extra block | E-QB tier-A calls X (report) | E-QB extra block (report) |
|---|---|---|---|---|---|
| M1a / M1b | f2, f4 floors | 5,090 / 3,190; 683 / 346 | 0.08 %; 0.39 % | 15,913; 2,060 | 0.09 %; 0.53 % |
| M2a / M2b | envelope floors | 4,911 / 2,545; 92 / 43 | 0.16 %; 0.55 % | 15,145; 254 | 0.16 %; 0.63 % |
| M3a / **M3b** | temporal floors | 17 / 7; **0 / 0** | 0.71 %; **2.80 %** | 55; **0** | 0.52 %; **2.36 %** |
| M4a / M4b | one-class on g1–g8 | 11,896 / 7,491; 3,638 / 2,724 | 0.10 %; 0.24 % | 36,867; 10,928 | 0.11 %; 0.24 % |
| M5a / M5b | M1 ∪ M3 | 6 / 2; 0 / 0 | 0.73 %; 2.87 % | 21; 0 | 0.55 %; 2.59 % |

The E-QB columns are report only; they did not inform the pick. Only the q = 0.5 % temporal sets give 0 calls, and they block 2.4–2.6 % of real spans. The q = 0.1 % sets (M3a, M5a) stay near 0.5 % but leak 21–55 inputs of 456,000.

Single features at q = 0.1 % (E-QB X, report):
- The cross-channel feature g5 blocks the most shuffled inputs: NS7 calls fall to 1,082. (g3 has the highest real block: 0.54 % of E-QB spans in all, 0.17 % extra.)
- g1, g2, g4, g6 and f4 do not lower NS7 calls below the base rows (NS7 35,802, this card's new draws).

## τ_off, C4 and Y07

| Row | τ (X) | Rest-as-active E-Q | Tier-A calls (E-QB X) | Accuracy E-Q |
|---|---|---|---|---|
| F6.2.10 primary (coupled V0, no detector; F6.2.10's nosignal9 draws) | 0.99362 | 85 / 6,992 | NS5 1,456, NS6 2,639, NS7 35,851 | 0.690 |
| D\* with the coupled τ (report; this card's new draws, as all rows below) | 0.840 | 86 / 6,992 | 0 | 0.679 |
| **D\*, τ_off, C4 (primary)** | **0.99505** | **53 / 6,992** | **0** | **0.679** |
| D\*, τ_off, no C4 (report) | 0.99505 | 56 / 6,992 | 0 | 0.679 |

- τ_off for X is 0.99505 (23 of 2,400 K rest trials above it). It equals the F6.2.8 value, as expected. With D\* in the flag set, the coupled rule would drop τ to 0.840, because D\* flags many K rest trials; a flagged rest trial counts as no loss in the coupled fit. The decoupling removes 33 rest calls on E-Q (86 → 53, vs the coupled-τ report row) for −0.04 pp accuracy (0.6790 → 0.6786). For P, τ_off = 5.1e-6, the same as F6.2.10 V0.
- C4: e_min = 0.425 (log span RMS over baseline RMS, about 1.5×). It withdraws 3 rest calls (56 → 53). Of the confident rest calls (s ≥ 0.6) it withdraws 2 of 27, so S1 is not shown.
- **Y07 (confident rest-as-active, M-CRA).** X: 25 / 6,992 (0.36 %), against 35 for the F6.2.10 primary row. P: 7 / 3,648. False activations per hour at 60 rest proposals: X 0.45 (upper 0.61), P 0.49 (upper 0.71).

## Adversarial rows (report only, no verdict)

These surrogates keep part of the temporal structure on purpose. A pass here is not a fail of H3.

| Kind | Keeps | E-QB X calls (n = 45,600) | E-Q X | E-QB P | GRABMyo day 8 (n = 784) |
|---|---|---|---|---|---|
| NS13 per-channel block shuffle (250 ms) | within-block structure | 349 (0.8 %) | 333 | 338 | 0 |
| NS14 per-channel phase surrogate | each spectrum | 0 | 0 | 0 | 0 |
| NS15 multivariate phase surrogate | auto- and cross-spectra | 710 (1.6 %) | 719 | 729 | 558 (71 %) |
| NS16 common block shuffle | channel alignment, within-block structure | 34,953 (76.7 %) | 34,853 | 35,001 | 618 (79 %) |
| NS5q / NS6q quantised noise | — | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

## GRABMyo (fresh signal on day 8)

M3b was refit on Tg / Kg. τ_off = 0.9533, at the CRC floor (0 of 108 Kg rest trials above it).

| Row | Set | Result |
|---|---|---|
| G1 tier-A calls | day 8, **fresh signal** | 0 on every kind |
| G2 block share | day 8, **fresh signal** | 5.9 % (fail) |
| X_G on day 8 | **fresh signal** | accuracy 0.795, lost 9.6 % (24 to the card or plausibility flags, 19 to the gate), rest-as-active 0 / 112 |
| G-F29 tier-A calls; block share | day 29 (fresh signal, Tg fit people; report) | 0 on every kind; 5.7 % |
| Rg day 1 / day 29 accuracy | reused (report) | 0.809 / 0.804; F6.2.10: 0.881 / 0.859 |

## Other rows (report)

| Row | Accuracy | Rest-as-active | Lost |
|---|---|---|---|
| R block B, X (80 replay people, reused) | 0.657 | 12 / 2,000 (upper 1.2 %) | 2.4 % |
| R block B, P (reused) | 0.920 | 8 / 2,000 (upper 0.79 %) | 2.1 % |
| P S1 test half (reused) | 0.917 [0.907, 0.927] | 30 / 3,648 (upper 1.18 %) | 1.8 % |
| V1 on the τ_off loss | X τ 0.99809, P τ 6.2e-4 | — | — |

## Our take

> **Our take:**
> - The 200 Hz no-signal leak closes only for the pre-stated tier-A kinds (NS1–NS9, NS-r), on reused signal, and at a price. Each of them gets 0 calls on E-QB and E-Q under X and P, including 3× and 10× noise and time-shuffled EMG. NS16 is still called on 76.7 % of E-QB inputs, and NS15 on 71 % on GRABMyo. In F6.2.10, 79–94 % of shuffled inputs were called. But the only candidates that block everything also block 2.4 % of real active spans. That fails H5 and the cost line H1c (−1.17 pp); their P twins S3 and S4 are not shown. Composite N is not reached.
> - The pick shows a real trade-off, not a tuning slip. At q = 0.1 % the temporal floors cost about 0.5 % but leak tens of inputs in 456,000. At q = 0.5 % they leak none and cost about 2.5 %. No candidate sat in between, and the prereg did not offer one. A third quantile or a second-stage check for weak spans is the obvious next variant. It needs a new prereg, because these lines are now seen.
> - The F6.2.10 hypothesis on f2 / f4 is not supported. One-sided floors on them leak thousands of inputs. Lag-1 autocorrelation is weak at 200 Hz: the 0.5th-percentile floor on real Myo spans is −0.47 (M3b, g1), so a shuffle (about 0) stays above it. The single-feature rows agree: g1, g2, g4, g6 and f4 do not lower NS7 calls. Cross-channel coupling (g5) and the envelope features carry the separation. This fits "real Myo EMG is close to white at 200 Hz".
> - The coupling fix works as designed. τ_off does not move when the detector flags rest. It removes about a third of the rest calls that the coupled rule would allow (86 → 53) for −0.04 pp accuracy (0.6790 → 0.6786).
> - C4 does almost nothing for Y07: 2 of 27 confident rest calls. Rest calls that the decoder reads as confident gestures mostly have real energy. An energy check cannot see them. Y07 stays an open risk; it needs a different signal, such as a confirm step or the ErrP path.
> - The adversarial rows mark the limit. Surrogates that keep cross-channel alignment (NS16) or the cross-spectrum (NS15, on GRABMyo) pass at high rates. So D\* tells "independent per-channel structure lost" from real EMG; it does not prove that a signal is EMG.
> - On fresh GRABMyo signal, G1 passes but G2 fails (5.9 %). On 28-channel 2 kHz data, the same q = 0.5 % design costs more than on the Myo. It also lowers X_G accuracy on the reused days (day 1 0.881 → 0.809). So the method transfers for blocking, not for cost. This check is small: 16 people and 784 inputs per kind, so a zero-call result still allows a call rate up to 0.47 %; and NS15 / NS16 are called on 71 % / 79 % of GRABMyo inputs.
> - For the replay side (F7.2.9 E-NS): with D\*, time-shuffled inputs are expected to no longer reach T0 / T1 on this data. This is untested; it needs a replay rerun. The price is about 1.5 pp of P accuracy. That decision belongs to the orchestrator and the owner.

## Limits

- All Myo lines are on reused signal. They show that the pre-stated rule works on known people with new synthetic faults, not on a new person or a new Myo.
- The GRABMyo check is fresh signal on reused people: 16 people, 784 inputs per kind.
- The no-signal and adversarial sets are synthetic.
- The context window (2 s ending at the span end) stands in for a rolling buffer.
- The fallback pick was pre-stated, but the prereg expected it to cost H3, not H1c / H5. The cost lines failed instead.

## Related

[F6.2.11 prereg](../../experiments/2026-12-25-firewall-emg-nosignal/prereg.md) · [F6.2.10 results](firewall-emg-gates-results.md) · [F7.2.9 results](firewall-real-intent-results.md) · [stress results](firewall-stress-results.md) · [EMG-EPN-612](../entities/emg-epn-612.md) · [GRABMyo](../entities/grabmyo.md) · [roadmap F6](firewall-science-roadmap.md#f62-decoder-and-confidence)
