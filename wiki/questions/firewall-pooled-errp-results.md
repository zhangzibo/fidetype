---
title: Firewall pooled cross-person ErrP detector, results (F5.4.3)
type: question
tags: [firewall, errp, error-detection, eeg, cross-subject, leave-one-person-out, calibration, public-data, cc-by]
sources: [al-kork-2026-observer-errp-unseen-people]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Pooled cross-person ErrP detector (F5.4.3)

> **Public data.** All numbers on this page come from [Iwane 2023](../entities/iwane-2023-errp-multisession.md) (Zenodo 6415455) and [Kueper 2024](../entities/kueper-2024-orthosis-errp.md) (Zenodo 8345429). Both are **CC BY 4.0**: commercial use is allowed with attribution. No weights are saved. Per-person values and per-trial scores stay in `<bci-data>/derived/2026-12-23-firewall-pooled-errp/`. Prereg: [prereg.md](../../experiments/2026-12-23-firewall-pooled-errp/prereg.md) (SHA-256 `2fba8530…20dd74`, frozen before any Kueper EEG was read and before any cross-person score). Aggregate numbers: [summary.json](../../experiments/2026-12-23-firewall-pooled-errp/results/summary.json), [run.log](../../experiments/2026-12-23-firewall-pooled-errp/results/run.log). `run.py` SHA-256 `ec0ad738…284a2f`.

## Question

The [firewall](firewall-science-roadmap.md) needs an ErrP veto for a new person on day one, with no labelled data from that person. Can a detector fitted only on other people do this? How much does it lose against the personal detector (AUC 0.898, [Iwane fresh test](ghost-iwane-fresh-results.md))?

## Verdict

| Line (prereg §6d) | Iwane cursor (arm A, held-out S2) | Kueper orthosis (arm K) |
|---|---|---|
| Usable: CI lower bound > 0.70 | **PASS** (0.850) | **PASS** (0.776) |
| Real: above every null | **PASS** | **PASS** |
| **Works for new people** (usable and real) | **yes** | **yes** |
| Calibrated: ECE ≤ 0.05, HCE ≤ 0.10, HCE upper CI ≤ 0.15 | **FAIL** (HCE upper 0.163) | **FAIL** (HCE upper 0.188) |
| Gap to the personal detector | **close to within-person** (Δ −0.011 [−0.018, −0.003]) | — |
| Squeeze control (KSQ) mark | — | not marked |

Integrity I0–I6 all pass. I5 reproduces the parent number exactly: 0.898 [0.888, 0.907]. I6 only confirms the FCz construction (true by design). Data check (Kueper channel order): no person flagged (ρ 0.74–0.86).

## Detector AUC

Mean of per-person AUC. CI = 95 % person-level bootstrap (2,000 reps, seed 0), unless marked.

| Arm | Train → test | Window | Trials (errors) | AUC [CI] |
|---|---|---|---|---|
| W (reference) | same person S1 → S2 | 0–0.70 s | 6,400 (1,915) | 0.898 [0.862, 0.930]; parent-style CI [0.888, 0.907] |
| **A** (primary) | 15 other Iwane people → held-out S2 | 0–0.70 s | 6,400 (1,915) | **0.887 [0.850, 0.922]**; parent-style CI [0.878, 0.896] |
| A-S1 | 15 other Iwane people → held-out S1 | 0–0.70 s | 6,400 (1,980) | 0.833 [0.784, 0.878] |
| **K** (second display) | 7 other Kueper people → held-out person | 0–0.50 s | 2,400 (480) | **0.818 [0.776, 0.860]** |
| KW70 (reported) | as K | 0–0.70 s | 2,400 (480) | 0.885 [0.836, 0.930] |
| KSQ (control) | as K, 125 errors with squeeze < 0.65 s removed | 0–0.50 s | — | 0.800 [0.753, 0.847] |

**Nulls** (same folds, same bootstrap):

| Arm | N1 shuffled labels | N2 eye | N3 pre-marker | N4 accelerometer |
|---|---|---|---|---|
| A | 0.691 [0.637, 0.745] | 0.631 [0.582, 0.686] | 0.489 [0.466, 0.512] | — |
| A-S1 | 0.665 [0.616, 0.718] | 0.582 [0.542, 0.625] | 0.504 [0.484, 0.524] | — |
| K | 0.550 [0.489, 0.612] | 0.566 [0.509, 0.623] | 0.502 [0.483, 0.520] | 0.618 [0.576, 0.658] |

> **Our take:** the shuffled-label null on Iwane is high (0.69). Within person it was 0.52. With random labels the pooled xDAWN filters still pick up the evoked response, and on Iwane the response is larger after an error. All 16 folds share most training people and one shuffle, so one random direction repeats. The detector is still far above it (0.850 > 0.745).

> **Post-hoc reviewer check (not pre-registered; the pre-registered A-real PASS stays):**
> - The pooled N1 is one shared random direction: the fold weight vectors have cosines 0.88–0.94. So N1 depends on the seed. With 8 seeds, N1 on arm A is 0.42–0.72 (mean 0.59, SD 0.12).
> - Error epochs separate on label-free amplitude. Per-person S2 AUC: epoch variance 0.764; Cz peak-to-peak 0.749; projection on the grand-average ERP about 0.81. The last one uses the fit trials of all 16 people, so it is an illustration only.
> - A-real still passes against all 8 seeds (max 0.716 < 0.850).
> - The margin that supervision buys is about 0.08 over label-free structure, not 0.39 over 0.5. For a pooled model, "beats the shuffled null" is a weaker check than it looks. A follow-up task (F5.4.6) adds several seeds and a label-free baseline null to the next preregs.

## Calibration on held-out people (Platt map fitted on the training people's held-out runs)

| Arm | ECE [CI] | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | Bal. acc. at τ | Abstain |
|---|---|---|---|---|---|---|---|
| A | 0.035 [0.020, 0.065] | 0.071 [0.025, **0.163**] | 1,410 | 0.1222 | −0.044 [−0.140, +0.033] | 0.800 | 0.157 |
| A-S1 | 0.019 [0.017, 0.061] | 0.027 [0.018, 0.134] | 1,488 | 0.1508 | +0.008 [−0.092, +0.087] | 0.751 | 0.182 |
| K | 0.028 [0.017, 0.074] | 0.083 [0.025, **0.188**] | 243 | 0.1285 | +0.040 [−0.095, +0.130] | 0.727 | 0.223 |
| KW70 | 0.019 [0.018, 0.061] | 0.033 [0.026, 0.141] | 334 | 0.1048 | +0.004 [−0.102, +0.082] | 0.778 | 0.228 |

The beta map (B) does not change the picture (A: HCE 0.079 [0.027, 0.170]; K: 0.070 [0.037, 0.183]).

- **Arm A, p ≥ 0.5:** the map is **underconfident**. Observed error rate − mean p is +0.05 to +0.10 in bins 0.5–0.9 (for example bin 0.5–0.6: mean p 0.550, observed 0.653). The personal M0 map on S2 showed the same pattern (+0.04 to +0.10, [Iwane fresh](ghost-iwane-fresh-results.md)).
- **Arm K, p ≥ 0.5:** **overconfident** in bins 0.5–0.7 (mean p 0.552 / 0.649, observed 0.465 / 0.522), but only 243 trials are above 0.5.
- The point values pass the limits. The fail comes from the upper CI bound: with 16 or 8 people, the high-p range is wide between people. **Calibration claim: none.** A per-person top-up (F5.4.4) or conformal check (F5.4.5) is needed before the firewall uses p as a probability.

## Comparison with Al Kork et al. 2026

| Display | Ours (unseen person) | Al Kork (unseen person) | Inside our CI? |
|---|---|---|---|
| Orthosis (Kueper), window 0–0.50 s | 0.818 [0.776, 0.860] | 0.934 [0.888, 0.973] | **no** |
| Orthosis, window 0–0.70 s (KW70, reported) | 0.885 [0.836, 0.930] | 0.934 | yes (not a prereg line) |
| Iwane 20° (S1, our detector trained on all sizes) | 0.752 [0.697, 0.804] | 0.73 | yes |
| Iwane 40° | 0.852 [0.799, 0.900] | 0.82 | yes |
| Iwane 60° | 0.896 [0.849, 0.935] | 0.88 | yes |

Al Kork within-person per size (Iwane): 0.758 / 0.853 / 0.898. Our unseen-person per-size AUCs are at the same level.

> **Our take:** on the cursor set we match Al Kork. On the orthosis our short window gives 0.818, 0.12 below Al Kork. A 0–0.70 s window gives 0.885, but a squeeze can start in that window. The squeeze control (fast-squeeze errors removed) changes the 0–0.50 s result by only −0.018, so the 0–0.50 s number depends little on the fast squeezes. We cannot tell how much of Al Kork's 0.934 comes from the late window (their methods text is not public), from 64 channels or from the 3 extra sets. We do not claim the KW70 number.

## Cross-display arms (reported only, no pass rule)

Window 0–0.50 s, both sets at 512 Hz, the same 8 channels.

| Arm | Train → test | AUC [CI] | ECE | HCE [CI] |
|---|---|---|---|---|
| X-IK | all 16 Iwane → each Kueper person | 0.837 [0.803, 0.869] | 0.099 | 0.165 [0.047, 0.271] |
| X-KI | all 8 Kueper → each Iwane person, S1 | 0.750 [0.705, 0.791] | 0.080 | 0.129 [0.027, 0.205] |
| X-KI | all 8 Kueper → each Iwane person, S2 | 0.815 [0.769, 0.859] | 0.076 | 0.038 [0.021, 0.142] |
| XB | 23 other people of both sets → each person | 0.851 [0.820, 0.881] | 0.022 | 0.072 [0.037, 0.155] |
| XB, by set | Iwane S2 / Kueper | 0.852 [0.808, 0.893] / 0.849 [0.813, 0.882] | — | — |

- The ranking transfers across displays: a cursor-trained detector scores 0.837 on felt orthosis errors. That is higher than K (0.818), which has only 7 training people.
- The calibration does not transfer: Iwane → Kueper is strongly overconfident (G_0.3 +0.170 [+0.005, +0.264]). The error rate differs (30 % vs 20 %) and so does the score scale.
- Pooling both sets helps Kueper (0.849 vs 0.818) and costs Iwane (0.852 vs 0.887 for A; note the shorter window in XB).

> **Our take:** a detector does not need data from the display to rank errors above chance on a new display. But it needs data to be calibrated on it. For an agent-action preview (a new display), plan for "pooled ranking, local calibration". These are two lab displays with the same 8 channels. They do not show that the transfer reaches an agent preview.

## What this means for the firewall

- **Day one:** a pooled detector gives AUC about 0.82–0.89 on a new person, close to a personal detector on the cursor task. F5.3.4 can use 0.887 (cursor) and 0.818 (felt) as the measured cross-person levels.
- **Probability:** do not treat the pooled p as calibrated. Route it through the per-person top-up (F5.4.4) and the conformal check (F5.4.5).
- **Unchanged:** the always-on false-alarm result ([F5.2](firewall-errp-false-alarms-results.md)) still holds. Read the ErrP only after a preview.

## Limits

- 16 + 8 people; person-level CIs are wide, mostly for Kueper.
- Both displays are lab tasks with a time-locked marker. Neither one is an agent preview.
- Iwane S2 has online decoder feedback from 0.76 s; the 0–0.70 s window ends before it (parent §3b).
- Kueper error trials include a real arm movement change. The accelerometer null (0.618) shows some head-motion signal. The detector is well above it, but a muscle or electrode-motion share in the EEG cannot be excluded. EMG was not used.
- The Kueper reference (TP9 / TP10 with FCz restored) is our choice; it differs from the earlobe reference of Iwane.
- Amendments A1–A6 (dated in `freeze.json`): clarifications made before any Kueper EEG was read (A1–A5), and the eye-null feature count of 13, not 15 (A6, after a crash and before any score was seen). The run started a second time after that crash; a second start did not change any rule.

Related: [prereg](../../experiments/2026-12-23-firewall-pooled-errp/prereg.md) · [Al Kork 2026](../sources/al-kork-2026-observer-errp-unseen-people.md) · [pool datasets](../entities/observation-errp-pool-datasets.md) · [Iwane fresh test](ghost-iwane-fresh-results.md) · [error-related potentials](../concepts/error-related-potentials.md) · [firewall roadmap](firewall-science-roadmap.md)
