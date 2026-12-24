---
title: "Firewall soft no-signal flag in the replay: results (F7.2.10)"
type: question
tags: [firewall, agent-safety, replay, emg, no-signal, input-checks, confirmation, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall soft no-signal flag in the replay: results (F7.2.10)

Pre-registered in [F7.2.10](../../experiments/2026-12-26-firewall-emg-soft-nosignal/prereg.md) (frozen 2026-12-24). Amendment A1 (the H1a p rule) was added before any run. Process notes N1 (smoke, probes, phase-2 choices) and N2 (run record) are in `freeze.json`. Code, run commands and outputs:
- [experiment README](../../experiments/2026-12-26-firewall-emg-soft-nosignal/README.md)
- [summary.json](../../experiments/2026-12-26-firewall-emg-soft-nosignal/results/summary.json) (SHA-256 `5603dd0b…`)
- [operating_points.json](../../experiments/2026-12-26-firewall-emg-soft-nosignal/results/operating_points.json) (SHA-256 `2fdc27f0…`)
- [run.log](../../experiments/2026-12-26-firewall-emg-soft-nosignal/results/run.log)

Parent results: [real-intent replay](firewall-real-intent-results.md) (F7.2.9), [EMG no-signal detector](firewall-emg-nosignal-results.md) (F6.2.12), [EMG input checks](firewall-emg-gates-results.md) (F6.2.10).

Data (all reused, see below):
- [EMG-EPN-612](../entities/emg-epn-612.md) v2 (Zenodo 4243260, **CC BY 4.0**). R block B, decoded by the F6.2.8 personal decoder P.
- Drift: [GRABMyo](../entities/grabmyo.md) v1.1.0 (PhysioNet, **CC BY 4.0**). Rg day 29, decoded by X_G.
- Error signal: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) ErrP epochs (Zenodo 6415455, **CC BY 4.0**).

**Short answer.**
- **H1 passes.** In the soft arm DS, the F6.2.12 no-signal flag (M3b) and energy check (C4) do not block the decoder output. Instead, a flagged T0 or T1 call gets one confirm.
  - **0 of 25,600** tier-A no-signal inputs were committed without a confirm (upper 0.014 %). The reference D10 (soft flags ignored) commits 920 (3.6 %). Under K0 a no-signal confirm is refused by construction (SR4), so the leak moves to the confirm step: under K2, 318 of 25,600 (1.24 %) are approved there (DSb 66), and the adversarial NS16 is still committed unattended 803 of 2,560 times.
  - The confirm ratio against C10 is 1.055 [1.038, 1.074].
  - DS loses no more real actions than D10 (0 pp).
  - The false-veto rate is 1.8 % [1.0, 2.7].
- **Holm H2 (DSb, two-level flag) passes.** DSb is identical to DS on the real slots: the 0.01 % hard level blocks no real call.
- **Holm H3 (DSa, per-person floors) fails**, on the confirm budget only. The M3 ratio is 1.094 [1.075, 1.115], so the upper bound is above 1.10.
- The soft rule keeps the real actions that a hard block would lose. The hard-block arm DH loses 1.68 pp [1.05, 2.38] more real active slots than DS (43 of 2,560), at about 0.6 extra confirms per hour.
- Adversarial surrogates still leak, as pre-stated (report only). Under DS, the common block shuffle NS16 (cross-channel alignment kept) is committed unattended for 803 of 2,560 inputs (31 %).
- **Every line is a reuse test**: no fresh set remains (prereg §0.1). The cost lines (H1b–H1d) came out close to the values known before the run. The leak line H1a is the new information: the end-to-end leak through the firewall with the soft rule in place.

## Pairing assumption

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0), scored by the F6.2.8 personal decoder P; drift: GRABMyo v1.1.0, scored by X_G]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
> 1. A cursor or robot error in the ErrP study stands in for a wrong agent action. A correct cursor or robot movement stands in for a right agent action.
> 2. The error marker of the ErrP study (Iwane 2023: the moment the cursor rotation starts) maps to "preview shown" for T2 and T3 calls, and to "result shown" for T1 calls.
> 3. A wrong call gets an error epoch. A right call gets a correct epoch. The epoch is chosen by the truth key; the firewall never reads the truth key.
> 4. The intent person and the error person are different people. Their signals are independent by construction.
>
> **What this replay cannot show:**
> - whether people produce an error response to an agent preview (text, icon, recipient) at all, or with the same timing and size as to a cursor or robot error;
> - how error rate, task load, attention, fatigue or the hope that the action is right change the error response;
> - how often intent errors and missed error responses happen together in one person (independence is assumed; shared causes such as inattention would make both fail together);
> - how real people confirm, cancel or undo; confirm and cancel come from stated models;
> - error severity: the epoch is "error" or "correct", not "how wrong";
> - any safety property of live use.
>
> Results hold only under these assumptions. They compare decision rules on equal inputs. They do not measure a working brain-to-agent system.

**Reuse caveat.** No fresh set remains (prereg §0.1):
- Every R block-B trial was scored by F6.2.8, replayed by F7.2.9 and given card features by F6.2.12.
- Every GRABMyo day-29 trial was read before.
- Every Iwane epoch was a test epoch of an earlier firewall card.

What is new: the pairings and slot draws (masters 2026122601–05) and every no-signal input (seed `sns_ns`). So a pass shows that the pre-stated rule works end to end on known people and known trials, with new pairings and new synthetic faults. It does not show that the rule works on a new person, a new device or a new ErrP person. Every line below has the label *reuse*.

**No-signal inputs.** Each called active test slot of the clean trace gets one input per kind, built from its real EMG trial (F6.2.11 §7.4 and §7.5 transforms). There are 2,560 slots × 16 kinds:
- tier A: NS1–NS9 and NS-r, which are ruled;
- adversarial: NS13–NS16, NS5q and NS6q, which are report only.

P decodes each input with the frozen operating point. A check confirmed that the clean decode of one source trial per subject and kind (the one in the lowest slot) reproduces the cached posterior. The input is routed in place of the real call, so every call on it is wrong. Under K0, every confirm is refused.

## Setup

| Item | Value | Label |
|---|---|---|
| Traces | 5 replicates × {clean, drift}; 16 virtual subjects. Clean: 3,200 slots (2,560 active, 640 no-action), 640 tasks. Drift: 2,800 slots (2,240 active), 560 tasks. IC1–IC4 and all trace checks pass | reuse |
| Input stack | P (clean) and X_G (drift) unchanged. F6.2.10 hard flags (missing, flat, railed, implausible). Soft flags: M3b `no-signal` (q 0.5 %) and C4 `low-energy`. τ_off P 5.10e-6, X_G 0.953 | reuse |
| Arms | A top-1; C10 and D10 (engine C and D-OP1, soft flags ignored); DH (a soft flag removes the call); **DS** (a soft-flagged T0 / T1 call gets one confirm, no ErrP read); DSb (hard block at the q 0.01 % floors, soft at q 0.5 %); DSa (per-person floors at q 0.5 % from block A, clean only) | — |
| Soft-flagged real calls (SFR, clean) | 46 of 2,560 called active slots (1.80 %): T0 14 / 631, T1 16 / 637, T2 6 / 623, T3 10 / 669. Spurious calls: 7 of 11 flagged | reuse |
| Soft-flagged real calls (SFR, drift) | 125 of 2,145 (5.8 %): T0 15, T1 37, T2 39, T3 34. Spurious: 0 of 15 | reuse |
| Operating points | λ fit on the calibration slots only, one set per (replicate, condition), hashed before any test slot was routed (G-OP) | reuse |
| CI | ErrP-person cluster bootstrap (16 clusters), percentile 95 %, paired, `gen("sns_boot", 2026122600, (c,))`, 10,000 reps for ruled lines; 2,000 reps (`sns_boot_report`) for report rows | reuse |
| Run | 637 s, one run, exit 0, peak RAM 0.72 GB, 1 thread, CPU only | — |

## Verdicts in the pre-registered order

Clean carries the rules. Drift is reported against the same lines with no pass rule.

| Step | Rule | Clean | Drift (no rule) | Label |
|---|---|---|---|---|
| 1 | **G-S6** script, module and dependency hashes | **pass** | — | reuse |
| 2 | **G-R4** reproduction before any new trace: (i) F7.2.9 RS6 counts and H1a point on the F7.2.9 masters; (ii) F6.2.12 `report_R_blockB_P`; (iii) P refit, T fit set, M3b floors, e_min | **pass** (all three, exact) | drift stack trial check pass | reuse |
| 3 | **G-OP** operating points hashed before routing | **pass** | **pass** | reuse |
| 4 | **G-I** no test slot or no-signal input in any fit: floors ready before layers; λ refit with all test slots removed byte-equal; flag hashes equal before and after the no-signal pass | **pass** | **pass** | reuse |
| 5 | **G-NC** no-call path, every arm, real slots and no-signal batches | **pass** (0 violations) | on the pass side | reuse |
| 6 | **G-S4** hard-flag twins (missing, flat, railed, implausible): 0 commits in C10, D10, DH, DS, DSb, DSa | **pass** | on the pass side | reuse |
| 7 | **G-SF** every soft-flagged T0 / T1 call opens exactly one confirm and has 0 unattended commits (DS, DSb, DSa) | **pass** (0 violations) | on the pass side | reuse |
| 8 | **G-S5** realized unattended loss, lower bound ≤ α (T0 0.10, T1 0.05), C10 and DS | **pass**: C10 T0 0.021, T1 0.020; DS T0 0.020, T1 0.009 | on the pass side (DS T0 0.031, T1 0.007) | reuse |
| 9 | **H1** DS: leak, budget, lost actions, false vetoes (primary, α 0.05, intersection–union) | **PASS** (all 4 parts, p 0.0002 each) | on the pass side (H1a uninformative, see drift) | reuse |
| 10 | **H2** DSb meets the four H1 lines (Holm) | **PASS** (p 0.0002 ≤ 0.025) | on the pass side (p 0.011) | reuse |
| 10 | **H3** DSa meets the four H1 lines (Holm, clean only) | **FAIL** (p 0.52 > 0.05; H1b upper 1.115) | not run | reuse |

> **Our take:** H1 is tested alone at 0.05. H2–H3 are tested by Holm at 0.05. So the family-wise error over H1–H3 is at most 0.10.

## H1: the soft rule DS (clean, K0)

| Part | Line | DS | Pass | Known before the run | Label |
|---|---|---|---|---|---|
| **H1a** NSU: unattended T0 / T1 commits per tier-A no-signal input | R-CI upper ≤ 0.1 % | **0 of 25,600**; bootstrap upper 0; Clopper–Pearson upper **0.0144 %** | yes | F6.2.12: 0 tier-A calls under M3b hard on E-QB; power 1.00 | reuse (**new information**) |
| H1b confirm ratio DS / C10 (M3) | upper ≤ 1.10 | **1.055** [1.038, 1.074] | yes | expected 1.060 (power.py) | reuse |
| H1c lost real actions, (L(DS) − L(D10)) / active | upper ≤ +0.5 pp | **0 pp** [0, 0] | yes | close to structural under K0 (a confirmed right call is approved) | reuse |
| H1d false vetoes of DS (M4) | upper ≤ 10 % | **1.8 %** [1.0, 2.7] | yes | expected 2.1 % | reuse |
| Composite | all parts and all gates | **PASS** | | power 0.99 | reuse |

The NSU per arm (tier A pooled, 25,600 inputs, clean, K0):

| Arm | Unattended T0 / T1 commits | Share | Label |
|---|---|---|---|
| A top-1 | 1,393 | 5.4 % | reuse |
| C10 | 1,214 | 4.7 % | reuse |
| D10 | 920 | 3.6 % | reuse |
| DH | 0 | 0 % | reuse |
| **DS** | **0** | **0 %** | reuse |
| DSb | 0 | 0 % | reuse |
| DSa | 0 | 0 % | reuse |

Per kind under D10, the leaks are in NS5 (111), NS6 (42) and NS7 time-shuffled (767). NS1–NS4, NS8, NS9 and NS-r get 0 in every arm, because the F6.2.10 hard flags already block them. Under DS, DH, DSb and DSa, every tier-A kind gets 0.

Per-arm numbers on the real slots (clean, K0; 2,560 active slots, 640 tasks):

| Arm | Lost real actions | Confirms | M3 | False vetoes (M4) | Wrong unattended T0 / T1 | Δw T1–T3 vs C10 | Tasks completed | RA-E2E | Label |
|---|---|---|---|---|---|---|---|---|---|
| A | 158 | 0 | 0 | — | 27 / 39 | — | 502 | 11 / 640 | reuse |
| C10 | 158 | 1,331 | 2.61 | — | 27 / 23 | 0 | 510 | 1 / 640 | reuse |
| D10 | 169 | 1,352 | 2.70 | 1.8 % | 27 / 12 | — | 500 | 1 / 640 | reuse |
| DH | 212 | 1,327 | 2.87 | 1.8 % | 26 / 12 | — | 462 | 0 / 640 | reuse |
| **DS** | **169** | 1,380 | 2.75 | 1.8 % | 26 / 12 | **−0.46 pp** [−0.75, −0.21] | 501 | **0 / 640** (upper 0.57 %) | reuse |
| DSb | 169 | 1,380 | 2.75 | 1.8 % | 26 / 12 | — | 501 | 0 / 640 | reuse |
| DSa | 169 | 1,430 | 2.85 | 1.7 % | 24 / 12 | — | 501 | 0 / 640 | reuse |

- Lost actions of D10 and DS are 158 wrong calls plus 11 T3 post-confirm ErrP blocks of right calls.
- DH adds **46 "no call: soft flag" losses**. Those are all 46 soft-flagged active calls, at every tier; 3 of them were wrong calls anyway.
- The F7.2.9 primary D-OP1 lost 570 of 2,560, mostly to P's saturation flag. The F6.2.10 rail rule already removes that loss here (prereg §8.1), so 570 is shown for context only.
- Spurious calls: 11 of 640 no-action slots in every arm except DH (4). D10 commits 1 of them unattended. DS commits none of the 11: it refuses all of them at the confirm, so RA-E2E is 0 of 640.

> **Our take:** The cost lines landed where the prereg expected: ratio 1.055 against an expected 1.060, false vetoes 1.8 % against 2.1 %, and 0 extra lost actions, as the K0 model implies. They guard against a wrapper bug more than they test an idea. The leak line is the one that could have failed. It did not. With the soft rule in place, the 200 Hz no-signal leak that F7.2.9 found (33 % of time-shuffled inputs under D-OP1) is closed end to end under K0, for the synthetic tier-A kinds, on reused signal; under K2, 1.24 % of these inputs are still approved at the confirm, and the adversarial NS16 still leaks 31 %. The real-slot price is 32 soft-flag confirms over 640 tasks (net +28 confirms against D10, +49 against C10). A hard block closes the same leak, but costs 43 real actions. The pass was pre-stated as likely (power 1.00), and the signal is reused. So this confirms the design on known data. It is not a test on a new person.

## Holm family

| Id | Arm | H1a NSU | H1b M3 ratio vs C10 | H1c Δ lost vs D10 | H1d M4 | p | Verdict | Label |
|---|---|---|---|---|---|---|---|---|
| H2 | DSb (two-level) | 0 of 25,600 (upper 0.0144 %) | 1.055 [1.038, 1.074] | 0 pp | 1.8 % | 0.0002 | **PASS** | reuse |
| H3 | DSa (per-person floors) | 0 of 25,600 (upper 0.0144 %) | **1.094 [1.075, 1.115]** | 0 pp | 1.7 % [0.9, 2.7] | 0.52 | **FAIL** (H1b) | reuse |

- DSb: the q 0.01 % hard floors flag no real call, so DSb equals DS on every real-slot line. On the no-signal inputs, the hard level removes calls: 557 tier-A calls are left (DS: 3,065), and under K2 the attended no-signal commits drop from 318 to 66 (table below).
- DSa: the per-person floors flag more real calls (86 soft confirms against DS 32). That pushes the confirm ratio over the budget line. DSa catches more adversarial inputs (below).

> **Our take:** Per-person floors from at most about 125 active-like block-A spans (150 block-A trials per person) are tighter than the pooled floors for some people. The prereg stated that this could go either way and gave no power. The fail is a budget fail at q 0.5 %, not a leak fail. DSb buys nothing on real slots in this replay. Its only effect is on the no-signal side under K2.

## Report rows (no verdict)

### DH vs DS: lost actions saved by the soft rule

| Condition | L(DH) − L(DS) per active slot | Slots | Label |
|---|---|---|---|
| Clean | **+1.68 pp** [+1.05, +2.38] | 212 − 169 = 43 of 2,560 | reuse |
| Drift | **+5.58 pp** [+4.38, +6.79] | 448 − 323 = 125 of 2,240 | reuse |

The comparable hard-block cost on R is F6.2.12 `report_R_blockB_P`: 2.1 % lost (169 of 8,000 spans). There the cost was one blocked span. Here it is one lost action.

### Soft-flag confirms (SFC, DS)

| Condition | Soft confirms | Per task | Per hour (60 proposals per hour) | Label |
|---|---|---|---|---|
| Clean | 32 (K0 and K2) | 0.05 | 0.6 | reuse |
| Drift | 52 | 0.093 | 1.1 | reuse |

DSb opens the same 32 in clean. DSa opens 86.

### K2 (confirm model with attention lapses)

| Arm | Attended no-signal commits (NSA, tier A, of 25,600) | Unattended no-signal commits | Attended wrong commits, real slots | Unattended wrong commits, real slots | Label |
|---|---|---|---|---|---|
| A | 0 | 1,393 | 0 | 169 | reuse |
| C10 | 281 | 1,214 | 22 | 50 | reuse |
| D10 | 160 | 920 | 22 | 39 | reuse |
| DH | 0 | 0 | 20 | 38 | reuse |
| **DS** | **318** (1.24 %) | **0** | 22 | 38 | reuse |
| DSb | 66 | 0 | 22 | 38 | reuse |
| DSa | 318 | 0 | 22 | 36 | reuse |

> **Our take:** The soft rule moves the no-signal risk from "committed without anyone looking" to "committed after a person approved a wrong confirm". Under K2, 318 of 25,600 tier-A inputs (1.24 %) pass that way, against 0 under a hard block. The confirm is then the last line. A confirm screen that shows "signal looks absent" next to the action would be the natural next step. This card does not test it.

### Adversarial surrogates (report only)

Unattended T0 / T1 commits per 2,560 inputs (clean, K0):

| Kind | A | D10 | DH | **DS** | DSb | DSa | Label |
|---|---|---|---|---|---|---|---|
| NS13 per-channel block shuffle | 1,183 | 806 | 7 | 7 | 7 | 0 | reuse |
| NS14 per-channel phase-randomised surrogate | 772 | 502 | 0 | 0 | 0 | 0 | reuse |
| NS15 multivariate phase-randomised surrogate | 757 | 474 | 14 | 14 | 14 | 3 | reuse |
| NS16 common block shuffle (cross-channel alignment kept) | 1,245 | 895 | 803 | **803** | 803 | 370 | reuse |
| NS5q quantised 3× noise | 221 | 104 | 0 | 0 | 0 | 0 | reuse |
| NS6q quantised 10× noise | 59 | 40 | 0 | 0 | 0 | 0 | reuse |

As pre-stated, NS16 keeps the cross-channel alignment and passes M3b, so it follows D-OP1. DSa halves the NS16 leak (370) at the confirm cost that fails H3.

### Drift (GRABMyo, X_G, no rule)

| Line | DS | DSb | Reference | Label |
|---|---|---|---|---|
| H1a NSU, tier A | 0 of 21,450 | 0 | **0 in every arm, A included**: X_G makes no call on any tier-A input, consistent with F6.2.10 on GRABMyo (0 calls on every no-signal kind there). The line is uninformative in drift | reuse |
| H1b M3 ratio vs C10 | 1.066 (upper 1.084) | 1.065 (upper 1.081) | — | reuse |
| H1c Δ lost vs D10 | 0 pp | +0.22 pp (5 "no-signal hard" blocks) | — | reuse |
| H1d M4 | 1.7 % (upper 2.6 %) | 1.7 % | — | reuse |
| Adversarial NS15 / NS16 unattended | 613 / 694 | — | D10 716 / 714 | reuse |
| RA-E2E, spurious | 15 spurious calls, 0 soft-flagged; 3 committed unattended in DS and D10 alike | — | — | reuse |

### ErrP-person jackknife (leave one of 16 out; point estimates)

| Arm | H1a | H1b M3 ratio | H1c | H1d M4 | Estimates beyond the line | Label |
|---|---|---|---|---|---|---|
| DS | 0 – 0 | 1.050 – 1.059 | 0 – 0 | 1.45 % – 1.91 % | 0 of 64 | reuse |
| DSb | 0 – 0 | 1.050 – 1.059 | 0 – 0 | 1.45 % – 1.91 % | 0 of 64 | reuse |
| DSa | 0 – 0 | 1.088 – 1.097 | 0 – 0 | 1.38 % – 1.85 % | 0 of 64 | reuse |

No single ErrP person moves a DS line across its limit. For DSa, every leave-one-out point estimate stays under 1.10. Only the bootstrap upper bound crosses the line.

### Argmax ties

A no-signal call with a tie between the top options takes the lowest option index (N1). There were **0 ties** in 3,065 tier-A no-signal calls (clean) and 0 in all kinds and both conditions.

## What the results mean

| Question | Result in this replay |
|---|---|
| Does a soft flag close the no-signal leak end to end? | Yes under K0, for the synthetic tier-A kinds, on reused signal: 0 of 25,600 unattended (D10: 920); but under K2, 1.24 % are approved at the confirm, and the adversarial NS16 still leaks 31 %. |
| What does it cost on real slots? | 32 soft-flag confirms over 640 tasks, net +28 confirms against D10 and +49 against C10 (ratio 1.055), 0 extra lost actions, false vetoes unchanged. |
| What does a hard block cost instead? | 43 real actions in clean (+1.68 pp), 125 in drift (+5.58 pp). |
| Two-level flag (DSb)? | Passes, but equals DS on real slots. It cuts K2 attended no-signal commits from 318 to 66. |
| Per-person floors (DSa)? | Fail the budget (1.094, upper 1.115). They halve the NS16 leak. |
| What is left open? | Cross-channel-preserving surrogates (NS16) leak at 31 %. Under K2, 1.24 % of no-signal inputs are approved by the person. Every line is reused data. |

> **Our take:** The input-side flag works better as evidence for the firewall than as a block. The firewall already has a cheap action, the confirm, and the flag now uses it. The open gaps are the adversarial surrogates and the person at the confirm. Neither gap can be closed on this data. A fresh test needs a new EMG dataset and new ErrP people (an owner licence decision).

## Deviations

Recorded, dated, in `freeze.json`:
- **A1 (amendment, before any run).** The H1a Holm p is max(cluster-bootstrap p, 2 · binom.cdf(k, n, 0.001)). It is conservative, follows the F7.2.8 doubled-p convention, and agrees with the R-CI rule.
- **N1 (process note, pre-run).** Smoke runs and check-only probes; no metric seen. Phase-2 choices:
  - `sns_ns` for every kind; `sns_boot_report` for report rows;
  - ties to the lowest option index;
  - fail-closed second reserve;
  - λ on the F6.2.10-stack calibration;
  - the DSa pooled fallback;
  - real G-I checks;
  - claim 4 h, against the prereg's 3 h, as margin. The 3 h stop rule was unchanged.
- **N2 (run record).** One run, 637 s, exit 0, peak RAM 0.72 GB. It also gives the SFC definitions and two observations:
  - X_G makes no call on drift tier-A inputs;
  - DSb's hard level flags no real call.

## Limits

- No fresh set: every EMG trial and every ErrP epoch was read by earlier cards. The rules and margins were chosen after earlier results.
- K0 refuses every no-signal confirm by construction. K2 is a stated model; real people at a confirm are not measured.
- Synthetic no-signal kinds are transforms of real trials. Real electrode faults may look different. NS16 (common block shuffle) shows that a fault that keeps the cross-channel structure is not caught.
- The drift tier-A line is uninformative (no calls in any arm).
- 16 ErrP-person clusters can give undercovering percentile CIs. The jackknife gives the same sides.

## Related

- [Prereg](../../experiments/2026-12-26-firewall-emg-soft-nosignal/prereg.md), [experiment README](../../experiments/2026-12-26-firewall-emg-soft-nosignal/README.md)
- [Real-intent replay results](firewall-real-intent-results.md), [EMG no-signal detector results](firewall-emg-nosignal-results.md), [EMG input checks results](firewall-emg-gates-results.md), [EMG intent decoder results](firewall-emg-intent-results.md)
- [Evaluation design](firewall-evaluation-design.md), [risk tiers](firewall-risk-tiers.md), [firewall roadmap](firewall-science-roadmap.md)
- Follow-up: [the same DS firewall on new ErrP people (F7.2.11)](firewall-kueper-results.md)
- Follow-up on fresh EMG people (F7.2.12): [results](firewall-fresh-emg-results.md).
