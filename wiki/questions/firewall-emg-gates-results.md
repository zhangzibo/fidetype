---
title: "Firewall EMG input checks: results (F6.2.10)"
type: question
tags: [firewall, emg, intent, input-checks, saturation, plausibility, no-signal, rest-detection, conformal-risk-control, results, internal]
sources: [conformal-risk-control]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall EMG input checks: results (F6.2.10)

These are the results of the [F6.2.9 prereg](../../experiments/2026-12-24-firewall-emg-gates/prereg.md) (frozen 2026-12-23, master 2026122455). Code, README and summary: [experiments/2026-12-24-firewall-emg-gates/](../../experiments/2026-12-24-firewall-emg-gates/README.md). Run 2026-12-23, CPU only, one thread, 34 min wall clock. [freeze.json](../../experiments/2026-12-24-firewall-emg-gates/freeze.json) has no rule deviation that changes a verdict. It holds process notes N1–N3: N1 smoke tests, N2 a CPU claim made after the job started, N3 bootstrap seed indices and gate timing that differ from the prereg text.

The card tests two new input checks for the F6.2.8 decoders ([F6.2.8 results](firewall-emg-intent-results.md)). The decoders X, P and X_G did not change.
- **Rail rule.** It replaces the `saturated` flag. It looks at the rail share, the rail run and the constant run per channel.
- **Plausibility gate.** It replaces the `bad` flag. It uses spectrum, channel correlation, envelope, amplitude and kurtosis features in a one-class score.
- **Conservative rest gate V1.** It is a person-bootstrap upper bound, next to the CRC rule V0.

**Data (both CC BY 4.0, attribution required).**
- **EMG-EPN-612** v2: Benalcázar et al., Escuela Politécnica Nacional, Zenodo 4243260. Myo armband, 8 channels, 200 Hz.
- **GRABMyo** v1.1.0: Jiang, Pradhan & He, PhysioNet, doi:10.13026/89dm-f662. 28 channels, 2048 Hz.

> **Contradiction:** the GRABMyo `readme.txt` inside the v1.1.0 zip names the Open Data Commons Attribution License v1.0. The `LICENSE.txt` in the same zip and the PhysioNet v1.1.0 page give CC BY 4.0. Both licences require attribution only and allow commercial use. We cite CC BY 4.0, because the licence file and the host page are the binding texts (F6.2.8 D4).

**GRABMyoFlow:** not run (not downloaded; weak for this card).

## Reuse and fresh data

| Set | People | Status | Lines |
|---|---|---|---|
| E-Q: testing group, block A | 304 | **Reused.** F6.2.8 scored it, including E1. | H1r, H1, H2, H4, S1, S2 |
| E-QB: testing group, block B (unlabelled) | same 304 | **Fresh signal.** No signal value was read before this run, except by the N1 smoke test (one person; it printed no metric). | H3 (with E-Q), H5 |
| GRABMyo Rg day 1, day 29 | 16 | reused | report |

## Verdicts

| Rule | Line | Set | Result | Verdict |
|---|---|---|---|---|
| G-S, G-E0 | script hashes at each start; frozen files, 17 F6.2.8 stage files, zips | — | all equal | pass |
| G-R1 | the new reader reproduces F6.2.8 | E-Q | features 608 / 608 people, span starts and span statistics 434 / 434 sets, max \|ΔZ\| 0; temperatures equal; counts 96 / 6,992, saturated 4,787, gate 36, bad 9, E1 0.6897; NS old-flag counts 8 / 8 kinds equal | **pass** (bitwise) |
| G-R2 | P refit equals the cached logits | E-Q | max \|ΔZ\| 0, 304 / 304 | pass |
| G-OP | operating points hashed before any test score with a new flag | — | both files hashed in `run.log` | pass |
| G-I | integrity code checks | — | all true. They ran at scoring time (23:55:31), not before G-OP as the prereg orders (N3) | pass |
| **H1r** | accuracy cost of the new checks: lower ≥ −1.0 pp | E-Q (reused) | Δ **−0.03 pp** [−0.06, −0.01] | **pass** |
| **H2** | rest-as-active upper ≤ 2 % | E-Q (reused) | 85 / 6,992 = **1.22 %**, upper **1.57 %** | **pass** |
| **H3** | 0 calls on NS1–NS9 and NS-r | E-QB (fresh) and E-Q | NS1–NS4, NS8, NS9, NS-r: 0 calls. **NS5, NS6, NS7 leak** (table below) | **fail** |
| **H4** | ECE ≤ 0.05, HCE ≤ 0.10, HCE upper ≤ 0.15 | E-Q (reused) | 0.020 / 0.024 / 0.043 | **pass** |
| **H5** | real block share ≤ 1.5 %, upper ≤ 2.5 % | E-QB (fresh) | 144 / 38,464 = **0.37 %**, upper **0.49 %** | **pass** |
| Composite A (input checks fixed) | H1r ∧ H2 ∧ H3 ∧ H4 ∧ H5 | — | H3 fails | **not reached** |
| **H1** fitness line (known-fail, prereg 7.2) | X top-1 lower ≥ 0.70 | E-Q (reused) | 0.690 [0.670, 0.711] | **fail, as pre-stated** |
| Composite B (X fit for the replay) | A ∧ H1 | — | — | not reached |
| **S1** (Holm) V1 compliance | V1 rest-as-active < 1 % | E-Q (reused) | 71 / 6,992 = 1.02 %, upper 1.36 %, p = 0.54 | **not shown** |
| **S2** (Holm) V1 cost | Δ accuracy V1 − V0 > −2 pp | E-Q (reused) | −0.02 pp [−0.07, 0.00], p < 1e-4 | **pass** |

**Replay rule (prereg 7.2).** X fails composite B. P meets H1 (0.932, lower 0.922), H1r, H2 (upper 1.64 %) and H4 (0.009 / 0.008 / 0.014) on the S1 test half. But P **fails H3 on E-QB**: NS5 gives 10,470 calls (23 %), NS6 2,585, NS7 36,131. So the frozen rule gives "X with the below-the-H-lines note". P is better than X on every other line. The F7.2.9 card was frozen before these results and uses the F6.2.8 decoder P as frozen (its prereg §decoders), so no amendment is needed there; the gate fixes of this card enter F7.2.9 only as robustness row RS6, and only if this card froze results before that run started. A later replay card may choose P with the new checks and V1, with the NS5–NS7 leak stated.

## Rail rule: the clipping problem is fixed

The rail thresholds stay at their pre-stated floors: S_hi = 0.50, P_hi = 10 samples, K_hi = 20 samples. The raw 99.99th percentiles on 474,273 T segments were lower (0.14, 3, 14).

| E-Q, X at τ V0 | Accuracy | Lost | Rest-as-active |
|---|---|---|---|
| Old F6.2.7 flags (saturated, bad) | 0.564 | 15.9 % (railed 4,787) | 1.44 % (101 / 6,992) |
| Rail rule only | 0.691 | 0.11 % | 1.44 % |
| Plausibility gate only | 0.690 | 0.14 % | 1.22 % |
| Both (primary) | 0.690 | 0.14 % | 1.22 % |
| Reference (missing and flat only) | 0.691 | 0.11 % | 1.44 % |

- All 4,787 active trials that the old flag blocked pass the rail rule. 3,829 of them (80 %) now give a correct call (M-REC).
- No real active or rest trial in E-Q or R was flagged railed.
- All railed and stuck inputs are blocked on both sets: NS3 (rail on all channels), NS8 (constant rail), NS9 (one stuck channel) and NS-r (one railed channel).

## Plausibility gate: it blocks all no-signal kinds on GRABMyo, not on the Myo

The gate model was fit on 44,012 active-like T spans. θ = 66.3 is the 99.5 % keep point on K. The gate blocks 0.40 % of the T fit spans, 0.51 % of K, 0.33 % of E-Q and 0.37 % of E-QB, so real EMG passes (H5). It also flags 4,401 of the 6,992 E-Q rest trials, which removes 16 rest calls (101 → 85).

No-signal inputs, decoder X, rule V0:

| Kind | Input | E-QB calls (fresh, n = 45,600) | E-Q calls (n) | F6.2.8 E-Q calls | GRABMyo day 29 (n = 784) |
|---|---|---|---|---|---|
| NS1 | zeros | 0 | 0 | 0 | 0 |
| NS2 | NaN | 0 | 0 | 0 | 0 |
| NS3 | sign · rail | 0 | 0 | 0 | 0 |
| NS4 | white noise 1× | 0 (85 % implausible) | 0 | 0 | 0 |
| NS5 | white noise 3× | **1,456 (3.2 %)** | **1,427 (3.2 %)** | 516 (1.15 %) | 0 |
| NS6 | white noise 10× | **2,639 (5.8 %)** | **2,613 (5.8 %)** | 40,620 (90.3 %) | 0 |
| NS7 | time-shuffled | **35,851 (78.6 %)** | **35,788 (94.2 %, n = 38,000)** | 37,619 (99.0 %) | 0 (n = 672) |
| NS8 | constant rail | 0 | 0 | — | 0 |
| NS9 | one stuck channel | 0 | 0 | — | 0 |
| NS-r | one railed channel | 0 | 0 | 0 | 0 |
| NS11 | EMG-shaped noise 3× (report) | 25,235 (55 %) | 24,888 (55 %) | — | 0 |
| NS12 | common-mode noise 3× (report) | 173 (0.4 %) | 219 (0.5 %) | — | 0 |

- 10× noise drops from 90 % to 5.8 %. 2,639 of these inputs still look like real EMG to the gate.
- 3× noise rises from 1.15 % to 3.2 %. The mechanism:
  - The plausibility gate flags 1,570 of the 2,400 K rest trials (65 %).
  - A flagged rest trial counts as no loss in the CRC fit, so τ V0 drops from 0.99505 to 0.99362.
  - Noise that passes the gate then crosses the lower τ.
  - The independent reviewer recomputed NS5 at the F6.2.8 τ: 237 calls (0.53 %).
- Time-shuffled EMG passes 79–94 %. A per-channel sample shuffle whitens the spectrum and removes the cross-channel correlation, so f1–f3 should see it. Why the score still passes it was not tested (see Our take).
- With V1, NS5 falls to 0–1 calls. NS6 and NS7 stay nearly the same.
- On GRABMyo (2,048 Hz) the same gate design gives 0 calls on every no-signal kind, including the time shuffle and the EMG-shaped noise. It blocks 1.2 % (day 1) and 0.6 % (day 29) of real active-like spans. This result has limits:
  - It is only consistent with a 200 Hz device limit on the Myo side. Channel count (28 against 8), montage and decoder also differ.
  - The data are reused: 16 people, n = 784 per kind (zero-call upper bound 0.47 %).
  - Some GRABMyo noise inputs are blocked as railed only because the synthetic values are not clipped to the 16-bit ADC range: NS5 49, NS6 265, NS11 50.

## Rest gates V0 and V1

| Decoder | T | τ V0 (CRC) | τ V1 (person bound) | Rest-as-active on E-Q, V0 | Rest-as-active on E-Q, V1 |
|---|---|---|---|---|---|
| X | 0.538 | 0.9936 (23 of 2,400 above) | 0.9979 | 1.22 % [upper 1.57 %] | 1.02 % [upper 1.36 %] |
| P (S1 test half) | 0.264 | 5.1e-6 | 6.2e-4 | 1.18 % (43 / 3,648) [upper 1.64 %] | 0.69 % (25 / 3,648) |

Sensitivity at α 2 % and 5 % (X, E-Q): V0 gives 2.49 % and 4.82 %. V1 gives 1.73 % and 4.16 %. So V1 meets α at 2 % and 5 % in the point estimate. At 1 % it sits on the line (S1 not shown).

**V2 (within-K splits, 500 × 25 / 25 people).** rate_B / α has median 0.92, mean 1.05 and 90th percentile 1.83. 42 % of the splits overshoot. Person spread inside one study group gives overshoots of the size seen in F6.2.8 (about +30 %).

## Other rows (report)

| Row | Accuracy | Rest-as-active | ECE / HCE |
|---|---|---|---|
| R block B, X (80 replay people) | 0.671 | 21 / 2,000 (upper 2.0 %) | 0.021 / 0.019 |
| R block B, P | 0.939 | 20 / 2,000 (upper 1.7 %) | 0.015 / 0.014 |
| GRABMyo day 1, X_G | 0.881 | 0 / 80 | 0.035 |
| GRABMyo day 29, X_G (day-1 baseline) | 0.859 | 3 / 112 | 0.041 |

- GRABMyo day 29 − day 1: accuracy −2.2 pp [−9.4, +4.2], rest-as-active +2.7 pp [0.0, +5.4].
- The GRABMyo rail thresholds also stay at their floors. τ V0 = τ V1 = 0.9533, at the CRC floor with 9 Kg people.
- The per-feature rule (report) blocks 2.2 % of real E-QB spans. It costs more than the one-class score.

## Our take

> **Our take:**
> - The clipping fix is done. A rule on rail share, rail run and constant run tells 8-bit Myo clipping from a railed or stuck sensor. It keeps every real trial and blocks every railed or stuck input. Cross-person X goes from 0.564 to 0.690 at no cost. This rule can go into the product check as specified.
> - The noise and shuffle problem is only half fixed on the Myo. Loud noise drops from 90 % to 6 % of inputs called. Time-shuffled EMG still passes. On GRABMyo the same design blocks everything. That fits a 200 Hz device limit, but channel count, montage and decoder are confounded, and the GRABMyo test is small and reused. A Myo-class device probably needs more than these signal features: for example a check over several seconds of context, a per-person model of the envelope, or a confirmation step for calls with a weak score.
> - Why NS7 passes is an untested hypothesis. One candidate: the one-class score is two-sided, and the active-like fit set is wide on f1–f3, so a whitened, uncorrelated span can still fall inside θ. A per-feature one-sided floor on f2 and f4 would test this.
> - **Design risk: the gate and the rest gate are coupled.** A gate that flags real rest trials removes them from the CRC loss. The CRC threshold then drops, and every input that passes the gate gets an easier rest gate (3× noise 0.53 % → 3.2 %). The next card should fit τ on rest trials with the gate off, or count flagged rest trials as a loss.
> - The rest-gate overshoot is consistent with person spread among only 50 calibration people. V2 shows overshoots up to 1.8× inside one study group. So a group shift from K to Q is not needed to explain it. V1 trims the rate (1.22 % → 1.02 % for X, 1.18 % → 0.69 % for P) at almost no accuracy cost (S2). More calibration people would narrow it more than a wider margin would.
> - For F7.2.9: P is the better decoder on accuracy (0.93), rest (V1 0.69 %) and calibration. The frozen rule picks X because P leaks loud noise (23 % at 3×). The replay card should take P with V1 and state the NS5–NS7 leak as an open intent-side risk. That needs a dated amendment, and the orchestrator should decide.

## Limits

- The labelled lines (H1r, H1, H2, H4, S1, S2) use reused data. They show that the rules behave as planned on known data, not that they generalise.
- E-QB is fresh signal from the same people, not fresh people.
- The plausibility features f4 and f6 use the whole 5 s cued trial.
- The no-signal set is synthetic. The EMG-EPN-612 noise inputs are not rounded to 8-bit values and not clipped at ±127, so they differ from what a real Myo would store.
- GRABMyo has 16 test people. Its CRC threshold sits at the floor.

## Related

[F6.2.9 prereg](../../experiments/2026-12-24-firewall-emg-gates/prereg.md) · [F6.2.8 results](firewall-emg-intent-results.md) · [stress results](firewall-stress-results.md) · [EMG-EPN-612](../entities/emg-epn-612.md) · [GRABMyo](../entities/grabmyo.md) · [roadmap F6](firewall-science-roadmap.md#f62-decoder-and-confidence)
