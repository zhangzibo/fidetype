---
title: "Loosen-only person floors for the soft no-signal flag: results (F7.2.21)"
type: question
tags: [firewall, agent-safety, replay, emg, emg-epn-107, myo, gforce, within-session, soft-flag, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2027-01-02
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Loosen-only person floors for the soft no-signal flag: results (F7.2.21)

**Label of every line: fresh repetitions, seen people, same session. This is not a fresh-device result.**

Pre-registered in [F7.2.21](../../experiments/2027-01-07-firewall-person-floors/prereg.md) (frozen 2026-12-30, master 2027010700, replicates 2027010701–05).
- Amendment A1 (no-reserve leak rule), notes N1–N2 and deviation D1 (a hand-run smoke without a granted claim) were written before the run. N3 is the run record. D2 (the post-hoc OWN row) and the post-results corrections SF1–SF3 were added after the run. All are in [freeze.json](../../experiments/2027-01-07-firewall-person-floors/freeze.json).

Code, run commands and outputs:
- [experiment README](../../experiments/2027-01-07-firewall-person-floors/README.md)
- [summary.json](../../experiments/2027-01-07-firewall-person-floors/results/summary.json) (SHA-256 `f6aba3f2…`, privacy check pass)
- [operating_points.json](../../experiments/2027-01-07-firewall-person-floors/results/operating_points.json) (SHA-256 `c57c9530…`). It was hashed before the `testing` part was opened (G-OP).
- [run.log](../../experiments/2027-01-07-firewall-person-floors/results/run.log) (exit 0, 323 s, peak RAM 0.76 GB, one CPU thread).

Parent results: [fresh EMG-EPN-107 people](firewall-epn107-results.md) (F7.2.16: H3 not shown on G-Force, M3 1.196) and [soft no-signal flag](firewall-soft-nosignal-results.md) (F7.2.10, the frozen arms and stack).

Data and labels:
- Test repetitions: the `testing` part of the 54 [EMG-EPN-107](../entities/emg-epn-107.md) training-group people. No earlier card read these repetitions. F7.2.16 read these people's aggregate outcomes on their `training` part, so the people are **seen**.
- G-Force: 34 eligible people (one is excluded by F7.2.16 A3), resampled to 200 Hz. Myo: 19 people.
- The own floors and the admission battery use the `training` part only. One session per person, so **no session shift is tested**.
- The error signal is reused ([Iwane 2023](../entities/iwane-2023-errp-multisession.md), 16 people).

## Verdict

| Line | Set | Parts | Result | p | Holm level | Reading | Label |
|---|---|---|---|---|---|---|---|
| **H1** (cost) | G-Force (34) | M3 DS-PF / C10, lost | all pass | 0.0048 | 0.05 | **shown** | fresh repetitions, seen people, same session; not a fresh-device result |
| **H2** (safety) | G-Force (34) | S5, leak, leak_each, battery_each | all pass | 0.0002 | 0.025 | **shown** | fresh repetitions, seen people, same session; not a fresh-device result |
| **H3** (safety) | Myo (19) | S5, leak, leak_each, battery_each | all pass | 0.0002 | 0.0167 | **shown** | fresh repetitions, seen people, same session; not a fresh-device result |

All three lines pass. With PF, the G-Force confirm budget comes back under the line (M3 1.073, upper 1.091 ≤ 1.10), and no no-signal flag is lost on either device.

## Parts per line (CF λ, K0; two cluster bootstraps, 10,000 reps)

"Upper" is the larger of the ErrP-person (16 clusters) and the EMG-person (34 G-Force, 19 Myo) 97.5 % percentile. The bootstrap p floor is 0.0002.

| Set | Part | Estimate | Upper (ErrP / EMG) | Line | Pass |
|---|---|---|---|---|---|
| G-Force | M3: DS-PF / C10 | **1.073** | **1.091** (1.086 / 1.091) | ≤ 1.10 | yes |
| G-Force | lost: (DS-PF − D10) / active | −0.02 pp | 0 pp | ≤ +0.5 pp | yes |
| G-Force | S5: DS-PF T1 R | 1.61 % (24 / 1,493) | 2.36 % (2.27 / 2.36) | ≤ 5 % | yes |
| G-Force | leak: DS-PF tier-A (A1 as run = frozen rule; SF1) | 0 / 47,970 | 0.0077 % (Clopper–Pearson) | ≤ 0.1 % | yes |
| G-Force | leak_each (count rule) | max 0 per cluster | 33 of 34 clusters have inputs | k ≤ floor(0.001 n) | yes |
| G-Force | battery_each (held-out) | 0 lost / 25,500 | 34 of 34 clusters | 0 per person | yes |
| Myo | S5: DS-PF T1 R | 1.20 % (18 / 1,502) | 1.99 % (1.80 / 1.99) | ≤ 5 % | yes |
| Myo | leak: DS-PF tier-A (A1 as run = frozen rule; SF1) | 0 / 47,970 | 0.0077 % (Clopper–Pearson) | ≤ 0.1 % | yes |
| Myo | leak_each (count rule) | max 0 per cluster | 19 of 19 clusters | k ≤ floor(0.001 n) | yes |
| Myo | battery_each (held-out) | 0 lost / 14,250 | 19 of 19 clusters | 0 per person | yes |

Holm over H1–H3 at α 0.05: H2 and H3 (p 0.0002) are rejected at 0.0167 and 0.025, then H1 (p 0.0048) at 0.05. G-N passes on both sets (T1 slots: G-Force 1,493, Myo 1,502).

**Coverage of the per-person lines.** leak_each covers only the people that the 5 replicates picked: 33 of 34 G-Force people (one eligible person was never picked) and 19 of 19 Myo people. The held-out battery covers every eligible person: 34 of 34 and 19 of 19.

## Cost: M3 on G-Force

| Arm (G-Force) | M3 vs C10 | Upper | Soft confirms |
|---|---|---|---|
| DS (pooled M3b floors; F7.2.16 on the `training` part: 1.196, upper 1.249) | 1.170 | 1.211 | 417 |
| **DS-PF** (primary) | **1.073** | **1.091** | 119 |
| DS-G1 (leave-one-out group refit) | 1.067 | 1.087 | 136 |
| DS-R3 (g5, g6, g7 floors only; report) | 1.047 | 1.060 | 42 |

| Contrast (G-Force) | Estimate | 95 % CI, ErrP clusters | 95 % CI, EMG clusters |
|---|---|---|---|
| M3 DS-PF − DS | **−0.098** | [−0.115, −0.080] | [−0.132, −0.068] |
| M3 DS-PF − DS-G1 | +0.005 | [−0.010, +0.022] | [−0.020, +0.028] |
| leak DS-PF − DS-G1 | 0 | [0, 0] | [0, 0] |

DS-PF removes most of the DS excess, and it cannot be told apart from the group refit G1 on G-Force.

## Soft-flag share on real calls

Called active test slots, all tiers (4,797 per set):

| Rule | G-Force | Myo |
|---|---|---|
| pooled (DS) | 826 (17.2 %) | 78 (1.6 %) |
| **PF** | **203 (4.2 %)** | 60 (1.3 %) |
| G1 | 208 (4.3 %) | 298 (6.2 %) |
| R3 | 52 (1.1 %) | 8 (0.2 %) |

The F7.2.16 G-Force share was 20.0 % (512 / 2,556, on the `training` part). Here the pooled share on the `testing` part is 17.2 %, and PF brings it to 4.2 %. The prereg power table gave power about 0.5 at a 5 % share and 0.99 at about 3 %. H1 passed at 4.2 %.

## Admission battery and fallback

| Set | Eligible | Admitted | Fallback (few spans) | Fallback (lost flags) | G1 fallback | Spans per person (min / median) |
|---|---|---|---|---|---|---|
| G-Force | 34 | 34 | 0 | 0 | 0 | 45 / 50 |
| Myo | 19 | 19 | 0 | 0 | 0 | 22 / 50 |

The admission battery (500 tier-A inputs per person) lost no flag for any rule (PF, G1, R3, OWN). No person fell back. The Myo span minimum is 22, near the 20-span floor.

**Battery power is unknown (SF3).** Every battery input was flagged, but the summary has no soft-only count (inputs that only the soft rule flags). So the battery's power to detect a lost soft flag is unknown. The stronger evidence is the real-slot pass: DS-PF confirmed all 7,073 tier-A calls on G-Force, while D10, with no soft flag, leaked 1,492. The soft-only battery row stays an open gap.

## Leak rows (A1 and the two rows beside it)

> **Correction (2027-01-02, post-results review SF1):** the A1 code never fires. `a1_masks` needs m10 > 0, but on a primary read with no reserve the engine raises only epoch_reads (rt_engine.py:209–221, routers.py:49–56). So every "A1" count below equals the frozen-rule count. DS-PF is not affected: for every tier-A kind, calls equal confirms (G-Force 7,073), and K0 refuses every confirm, so no DS-PF input reached an ErrP read. The rows are kept as run.

| Set | Row | k / n | Upper (Clopper–Pearson) |
|---|---|---|---|
| G-Force | A1 as run (ruled; equals the frozen rule, SF1) | 0 / 47,970 | 0.0077 % |
| G-Force | frozen rule (a missing reserve blocks) | 0 / 47,970 | 0.0077 % |
| G-Force | reserve-only slots | 0 / 40,810 | 0.0090 % |
| Myo | A1 as run (ruled; equals the frozen rule, SF1) | 0 / 47,970 | 0.0077 % |
| Myo | frozen rule | 0 / 47,970 | 0.0077 % |
| Myo | reserve-only slots | 0 / 38,540 | 0.0096 % |

The A1 extra count is 0 in every arm on both sets, because the A1 mask cannot fire (SF1), not because no input needed it. For DS-PF this changes nothing (see the correction above). Called active slots with no ErrP error reserve: G-Force 716 of 4,797 (14.9 %), Myo 943 of 4,797 (19.7 %). These shares are about twice the stand-in smoke value (about 7 %); the difference is not explained.

For scale, the tier-A leak of the arms without a soft flag (frozen-rule values; a correct A1 would add about 75 leaks on G-Force and about 140 on Myo for D10, review estimate) is: A 6.8 % (G-Force) and 5.6 % (Myo), C10 4.4 % and 3.3 %, D10 3.1 % and 2.4 %. DH, DS, DS-PF, DS-G1 and DS-R3 leak 0.

## Myo no harm (G-SUB)

G-SUB was 0 on every input: real slots, no-signal inputs, test decodes and both batteries. So PF never flags an input that the pooled rule does not flag. On Myo, PF removes 18 of 78 soft flags and no flag is lost. M3 DS-PF is 1.034 (upper 1.047) against DS 1.037 (upper 1.052). The difference DS-PF − DS is −0.003, with a 95 % CI of [−0.005, −0.001] over ErrP clusters and [−0.007, 0] over EMG clusters. The Myo T1 count is 18 / 1,502 in every DS variant.

## Report rows (no verdict)

### `testing`-part grid (prereg 3)

| Set | On the grid of the person's rail rule | People with a grid rule |
|---|---|---|
| Myo | yes | 19 of 19 (1/128 grid) |
| G-Force | not applicable (no person has a grid rule) | 0 of 34 (rail 1.0, off grid, F7.2.16 A2) |

### Report arms R3 and OWN

- **R3** (g5, g6 and g7 floors only). On G-Force it has the lowest cost: M3 1.047 (upper 1.060), 42 soft confirms and a 1.1 % soft-flag share. S5 is 25 / 1,493 (1.67 %, upper 2.44 %), leak is 0, and the batteries lose no flag. On Myo, M3 is 1.027 (upper 1.038). R3 is a report arm. It was not the ruled rule.
- **OWN** (pure own floors). It is not an arm, so the summary reports only its batteries: 0 lost flags in both batteries on both sets. The prereg lists an OWN SFR row, but the code did not produce it (a gap). The OWN share below is a **post-hoc** aggregate (deviation D2). We computed it after the run from the local stage files, over the decoded test repetitions with a base call (not the layer slots):

| Rule (post hoc, decoded test calls) | G-Force | Myo |
|---|---|---|
| pooled | 367 / 2,059 (17.8 %) | 22 / 1,211 (1.8 %) |
| PF | 97 / 2,059 (4.7 %) | 17 / 1,211 (1.4 %) |
| **OWN** | **322 / 2,059 (15.6 %)** | **249 / 1,211 (20.6 %)** |

Pure own floors flag much more than PF. This matches the prereg reason for loosen-only floors (F7.2.10 and F7.2.12 DSa).

### Per-feature firing of the pooled rule

| Set | Rows | Any beyond | g1 floor (only) | g2 floor (only) | g3 ceiling | g5 | g6 | g7 | g8 |
|---|---|---|---|---|---|---|---|---|---|
| G-Force span pool (`training`) | 1,689 | 330 | 229 (228) | 91 (91) | 2 | 6 | 0 | 2 | 1 |
| G-Force test calls | 2,059 | 364 | 237 (235) | 103 (98) | 4 | 9 | 9 | 14 | 2 |
| Myo span pool | 860 | 6 | 6 (6) | 0 | 0 | 0 | 0 | 0 | 0 |
| Myo test calls | 1,211 | 20 | 12 (12) | 3 (3) | 3 | 0 | 0 | 2 | 1 |

On G-Force, the g1 and g2 floors (short-lag autocorrelation) cause almost all of the pooled flags, and almost always alone.

### Per arm, T1 (CF, K0)

| Arm | G-Force T1 R (k / N) | Myo T1 R (k / N) |
|---|---|---|
| A | 10.4 % (155 / 1,493) | 11.9 % (178 / 1,502) |
| C10 | 3.48 % (52 / 1,493), upper 4.96 % | 3.00 % (45 / 1,502), upper 3.85 % |
| D10 | 1.74 % (26 / 1,493) | 1.20 % (18 / 1,502) |
| DH | 1.20 % (18 / 1,495) | 1.20 % (18 / 1,500) |
| DS | 1.21 % (18 / 1,493) | 1.20 % (18 / 1,502) |
| DS-PF | 1.61 % (24 / 1,493) | 1.20 % (18 / 1,502) |
| DS-G1 | 1.67 % (25 / 1,493) | 1.20 % (18 / 1,502) |
| DS-R3 | 1.67 % (25 / 1,493) | 1.20 % (18 / 1,502) |

P accuracy, active test repetitions: G-Force 88.7 % (median per person 90.8 %), Myo 91.1 % (91.7 %). λ cells: 5 per set, all feasible at T1.

## Limits

- **Seen people.** F7.2.16 read these people's `training`-part outcomes, and the F7.2.16 result motivated this card. Only the repetitions are fresh.
- **Not a fresh device.** G-Force is the device on which the problem was found. The confirmatory read on a fresh non-Myo device is Long-term 3DC (prereg 15), which is `externally_blocked` on the owner's IEEE DataPort access. No fresh non-Myo set on the data disk fits the pipeline (check of 2026-12-30).
- **Within-session only.** There is one session per person. Floors fitted in one session may not hold across sessions.
- **The cost of loosening.** On G-Force, the DS-PF T1 count is 24 against 18 for DS (6 more unattended wrong commits of 1,493). This is within the S5 line, but not free.
- **A1 did not work as written (SF1).** 15–20 % of called active slots have no ErrP error reserve. A1 should count an unflagged input on such a slot as a leak, but its mask needs m10 > 0, which the engine does not set on that path. DS-PF is not affected, because no DS-PF input reached an ErrP read. The mask fix and a real-engine test are an open gap for later cards.
- **Battery power (SF3).** The batteries have no soft-only count, so their power to detect a lost soft flag is unknown.
- G-Force C10 T1 is narrow again (upper 4.96 %). The ErrP side is reused (16 people).

## Our take

> **Our take:**
> - On G-Force, the loosen-only person floor fixes the F7.2.16 confirm-budget fail without a lost no-signal flag. M3 falls from 1.170 (DS) to 1.073, and every battery input that the pooled rule flags is still flagged (battery power unknown, SF3; the real-slot pass is the stronger evidence) (fresh repetitions, seen people, same session).
> - PF against the leave-one-out group refit G1: PF has the lower cost on Myo (M3 1.034 against 1.060 for G1), and no harm by construction (G-SUB). On G-Force, a person-level fit is not shown to be needed (PF − G1 +0.005, EMG CI [−0.020, +0.028]; no equivalence test). The Myo benefit comes from loosen-only, and a loosen-only group floor is untested.
> - The G-Force excess comes from the g1 and g2 floors. R3, which drops them, has an even lower cost. A card that ruled R3 would need its own no-signal check: g1 and g2 may matter on inputs that this battery does not contain.
> - The next step is the fresh-device read on Long-term 3DC, when access is granted. It is the confirmatory test of this rule.
