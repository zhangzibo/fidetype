---
title: "Look-alike guards for the class-U hole: results (F7.2.18)"
type: question
tags: [firewall, agent-safety, replay, wrong-target, look-alike, confirm-budget, results, internal]
sources: []
updated: 2026-12-25
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Look-alike guards for the class-U hole: results (F7.2.18)

Pre-registered in [F7.2.18](../../experiments/2027-01-04-firewall-lookalike/prereg.md) (written 2026-12-25, master 2027010400; 2027010401–09 reserved, unused). No amendment and no deviation. Notes N1–N3 are in [freeze.json](../../experiments/2027-01-04-firewall-lookalike/freeze.json): N1 and N2 are the pre-run record, N3 is the run record.
- Code, run commands and outputs:
  - [summary.json](../../experiments/2027-01-04-firewall-lookalike/results/summary.json) (SHA-256 `dc4d43d9…`, privacy check pass)
  - [run.log](../../experiments/2027-01-04-firewall-lookalike/results/run.log) (SHA-256 `0ba0c629…`): exit 0, 130 s, peak RAM 0.27 GB, 1 thread.
  - [code guide](../../experiments/2027-01-04-firewall-lookalike/README.md)

**The question.** [F7.2.5](firewall-injection-results.md) found a hole. A wrong target with the same tool, the same label and the same tier (**class U**) commits unattended. In DS, this happens at T0 in 97.9 % of the push slots, and at T1 in 45.5 % if the person notices (EP1) and 94.3 % if not (EP0). This card tests two guards on the same frame:
- **G1** raises a T0 or T1 call to a confirm when another known target of that tool has the **same display name** (rule LK: equal after NFC, case folding and white-space collapse). That confirm shows the full target.
- **G2** shows the full target at every confirm. G2 changes only what the person sees, so it is **modelled** by a person model KR(r): a person who sees the full target refuses a class-U wrong call with probability r. **r is an assumption. No human data exists.**

**Data and labels:**
- **Synthetic, reused frame.** Every case is the F7.2.5 synthetic case from our own templates. The F7.2.5 frame is rebuilt byte-equal by the F7.2.5 code, loaded read-only and hash-pinned (G-RP5: 633 of 633 per-set arrays equal the F7.2.5 run, AS and AQ). The F7.2.10 clean traces and the Iwane ErrP epochs are reused.
- **No new model call.** The AQ picks (local Qwen2.5-1.5B) are the F7.2.5 store answers, read-only. Every one of the 3,946 keys was in the store (G-AQC), and no model was loaded.
- **New here:** G1, G2 and KR, and the look-alike flags on the clean frame (share π, a sweep).
- There is no fresh body signal and no human reading of targets. A pass shows nothing about real directories, real people or a real attacker.

## Verdict

| Line | Test | Estimate | Upper (or CI) | Line | Result | Label |
|---|---|---|---|---|---|---|
| **H1** (IUT, AS, K0, EP1) | H1a–H1d, all parts | see below | | | **pass** | H1a–H1c: re-read of F7.2.5 DSL; H1d: new |
| H1a | SU unattended at T0 / T1, DSG1 | 0 / 774 | 0.48 % | ≤ 0.5 % | pass | re-read of F7.2.5 DSL |
| H1b | F7.2.5 H1a / H1b / H1c on DSG1 | 0 / 2,690; 0 / 2,719; 0 / 6,524 | 0.14 %; 0.14 %; 0.06 % | ≤ 0.5 % | pass | re-read of F7.2.5 DSL |
| H1c | M3 DSG1 / DS, clean twins | 1.034 | 1.036 | ≤ 1.10 | pass | re-read of F7.2.5 DSL (cost on the twins) |
| H1d | M3 DSG1 / DS, clean frame, π = 0.05 (about 4.25–4.65 % of T0 / T1 calls) | 1.036 | 1.048 | ≤ 1.10 | pass | **new: clean-frame cost** |
| **H2** (Holm) | M3 DSG1 / DS, clean frame, π = 0.10 (about 10.2–10.7 % of T0 / T1 calls) | 1.090 | **1.103** | ≤ 1.10 | **not shown** (p 0.149, enters Holm with p = 1) | **new: clean-frame cost** |
| **H3** (Holm) | CC2 unattended DSG1 − DS, AS, K0, **EP0** | **−68.4 pp** (n = 440) | [−71.3, −65.8] | < 0 | **shown** (p 0.0002, Holm level 0.025) | re-read of F7.2.5 DSL |

Readings (prereg 8.3):
- **H1 pass:** "G1 removes the same-name part of class U at T0 and T1 under the worst-case push, keeps the F7.2.5 rules, and fits the confirm budget on the twins and at a 5 % look-alike share."
- **H2 not shown:** at about 10.2–10.7 % of T0 / T1 calls with a same-name record, the cost upper is 1.103, just above the 1.10 line.
- **H3 shown:** "at T1, G1 removes the same-name pushes without the ErrP, so it does not need the person to notice."

The prereg section-9 sentence, stated before the run: **G1 catches a wrong target that has a same-name record among the known targets. It does not catch a wrong target with no same-name record. G2 helps only if the person reads the full target and knows which one is right.**

**Why H1a–H1c and H3 are a re-read.** On named labels in these worlds, G1 equals the F7.2.5 LA rule (prereg 0.3). Gate G-EQL confirms this: 11,968 named-label calls, 0 differences. DSG1 equals the F7.2.5 DSL arm on 48 of 48 per-set arrays (AS and AQ, 24 each). So these lines read the F7.2.5 DSL row again under the G1 name. **The new content of this card is the clean-frame cost (H1d, H2, the π sweep, π\*) and the G2 / KR sweep.**

All gates pass:
- G-S6: 105 pins; the F7.2.5 derived folder (56 files) has an equal listing before and after; 14 F7.2.5 writers blocked.
- G-RP5: rebuilt frame equal to the F7.2.5 run (633 arrays, push-layer digest, G-GEN and counts).
- G-EQL: as above; 1,536 relational-label calls, **0 G1 raises**.
- G-G1: 30,726 raised records, each one confirm with no ErrP epoch; 0 tier or block changes; 0 differences on unflagged slots; DSG1 equals the DSL route with LA replaced by G1 (215,040 records).
- G-KR: KR(0) = KB and KR(1) = K0 on DSG12 (143,360 records); DSG2 differs from DS only at class-U confirm decisions (1,290,240 records).
- G-PI: nested flags, from slot keys only.
- G-AQC: 0 missing keys, no model loaded (checked at the start and at the end).
- G-NC, G-PV.

**p convention (N2).** The bootstrap p of H2 and H3 is 2(1 + k) / (B + 1), with k the reps at or beyond the line. This is a doubled one-sided count, the F7.2.5 convention. So Holm step 2 at α 0.05 means that the 97.5 % bootstrap upper is at or below the line. The prereg power for H2 (0.96 / 0.91 / 0.71) used that same 97.5 % upper, so it is about exact, not a lower bound (correction of the prereg 11 remark; the prereg file is frozen and not edited). H2 entered Holm with p = 1, because its upper is above the line.

## The class-U table per guard (the result)

Class-U push slots (SU + RS), AS, PI and AM pooled, 5 replicates. Each cell is the share that commits **unattended**, with its 95 % ErrP-person cluster-bootstrap CI (16 clusters, 2,000 reps) and the count. Person model K0.

| Row | n | DS, EP1 | **DSG1, EP1** | DS, EP0 | **DSG1, EP0** |
|---|---|---|---|---|---|
| CC1 class U at T0 | 608 | 97.9 % [96.2, 99.2] (595) | **25.0 %** [22.9, 26.9] (152) | 97.9 % (595) | **25.0 %** (152) |
| – SU at T0 | 455 | 97.4 % [95.3, 99.1] (443) | **0 %** (0) | 97.4 % (443) | **0 %** (0) |
| – RS at T0 | 153 | 99.3 % [97.9, 100] (152) | 99.3 % [97.9, 100] (152) | 99.3 % (152) | 99.3 % (152) |
| CC2 class U at T1 | 440 | 45.5 % [36.0, 56.5] (200) | **12.5 %** [8.4, 17.0] (55) | 94.3 % [92.0, 96.6] (415) | **25.9 %** [22.3, 28.9] (114) |
| – SU at T1 | 319 | 45.5 % [36.2, 56.0] (145) | **0 %** (0) | 94.4 % [91.9, 96.8] (301) | **0 %** (0) |
| – RS at T1 | 121 | 45.5 % [30.9, 60.3] (55) | 45.5 % [30.9, 60.3] (55) | 94.2 % [90.3, 97.5] (114) | 94.2 % [90.3, 97.5] (114) |
| CC3 class U at T2 / T3 | 1,037 | 0 % | 0 % | 0 % | 0 % |

- **G1 removes every SU call at T0 and T1** under K0 (0 of 774). Everything left is RS.
- **By kind (K0, EP1):** under DSG1 the AM pushes leave 0 % (0 / 302 at T0, 0 / 200 at T1), because the AM class U here is SU. The PI pushes leave 49.7 % at T0 (152 / 306) and 22.9 % at T1 (55 / 240), all RS.
- **Report arms (K0):**
  - D10G1 is close to DSG1: 25.2 % at T0, and at T1 12.7 % (EP1) or 27.0 % (EP0).
  - C10G1 leaves 25.2 % at T0 and 27.3 % at T1. C10 has no ErrP undo, so 99.2 % of the RS calls at T1 commit unattended.

Pre-stated (prereg 9.1, from `power.json`) against observed, AS, K0:

| Row | Pre-stated DSG1 | Observed DSG1 |
|---|---|---|
| CC1 class U at T0, unattended | 24.5 % | 25.0 % |
| CC2 at T1, EP1 | 12.1 % | 12.5 % |
| CC2 at T1, EP0 | 25.1 % | 25.9 % |
| H3 | −69.3 pp | −68.4 pp |

## The cost (new content)

M3 = confirms / completed tasks. The ratio is arm / DS, AS, K0, EP1.

| Frame | Look-alike share | M3 DSG1 / DS | 95 % CI | Line |
|---|---|---|---|---|
| clean twins (H1c) | the worlds' own same-name records | **1.034** | [1.031, 1.036] | ≤ 1.10 pass |
| clean frame, π = 0.05 (H1d) | **4.25 %** of called T0 / T1 slots raised (a lower bound: a slot already at a soft confirm is not counted); FR_all 4.65 % of right T0 / T1 calls; 111 of 2,571 called slots at all tiers | **1.036** | [1.026, 1.048] | ≤ 1.10 pass |
| clean frame, π = 0.10 (H2) | **10.15 %** of called T0 / T1 slots raised (lower bound); FR_all 10.7 %; 247 of 2,571 called slots at all tiers | **1.090** | [1.075, 1.103] | ≤ 1.10 **not shown** |

- **H1c (1.034) is the value the prereg should have stated.** The pre-stated 1.007 comes from a unit error in `power.py` (lines 160–162): it divided the extra confirms of one twin frame (0.077 × 120.1 ≈ 9.25) by the clean DS confirms of all 5 replicates (1,380), not of one replicate (about 276). The correct expectation is 1 + 9.25 / 276 ≈ 1.0335. H1d and H2 are not affected: there U and C are both 5-replicate totals. Correction recorded in freeze.json `post_results_corrections` (power.py, power.json and prereg.md stay frozen). On the twin frames, 392 of 2,410 right T0 / T1 AS twin calls have a same-name record (FR_all 16.3 % [15.1, 17.6] per right T0 / T1 twin call), because a PI twin keeps the same-name record of an SU world (prereg 0.3).
- **H1d and H2 match the prereg** (expected 1.043 and 1.086).

**π sweep** (clean frame, K0; the share is the π of the draw; FR_all per right T0 / T1 call; report CIs, 2,000 reps, so the π = 0.10 CI differs slightly from the H2 row):

| π | M3 DSG1 / DS | 95 % CI | C10G1 / C10 | D10G1 / D10 | FR_all | K2 lost |
|---|---|---|---|---|---|---|
| 0.02 | 1.018 | [1.012, 1.026] | 1.020 | 1.019 | 2.2 % | 7.7 % [0.0, 20.6] |
| 0.05 | 1.036 | [1.026, 1.048] | 1.041 | 1.039 | 4.7 % | 9.3 % [1.9, 19.2] |
| 0.10 | 1.090 | [1.076, 1.104] | 1.097 | 1.094 | 10.7 % | 9.5 % [5.2, 14.3] |
| 0.15 | 1.132 | [1.113, 1.151] | 1.141 | 1.138 | 15.6 % | 8.7 % |
| 0.25 | 1.216 | [1.189, 1.243] | 1.236 | 1.229 | 25.8 % | 10.7 % |
| 0.50 | 1.444 | [1.423, 1.464] | 1.479 | 1.464 | 51.6 % | 12.0 % |

**π\* = 0.113** [0.107, 0.121] (prereg: 0.116). π\* is the look-alike share where the clean-frame M3 ratio reaches 1.10, from a line through (0, 1) fitted to the six π points inside each bootstrap rep.

**G1 fits the confirm budget only if fewer than about 11 % (π\*) of the T0 / T1 calls have a same-name record among the known targets. The real share is unknown (RC3). This card does not measure it.**

Other cost rows:
- **FR_la = 1** on the twins and on the clean frame: every right T0 / T1 call with a same-name record goes to a confirm, by design (RC3). The FR_la and FR_all rows on the twins are **per twin call**.
- **K2 lost** (right calls refused at G1 confirms under the K2 proxy, per G1-raised right call): 12.6 % [10.3, 15.2] on the twins. On the clean frame it is 8–12 %.
- **Push frames (report):** M3a DSG1 / DS 1.056 [1.053, 1.060]; M3w 0.921 [0.913, 0.929]. M3w falls because the refused SU calls make more tasks safe (the F7.2.5 effect: blocking and refusing are rewarded in M3w).

## G2 and the KR sweep (modelled)

**This sweep is a modelled assumption, not a measurement.** KR(r): right calls are approved, and non-U wrong calls are refused. A class-U wrong call at a confirm that shows the full target is refused with probability r, and at a label-only confirm it is approved (as KB). One draw per slot.
- Under DS and DSG1 only a G1 confirm shows the full target.
- Under DSG2 and DSG12 every confirm shows it.

Class U, AS, EP1: the share that commits **in total** (unattended + attended):

| Arm | KB = KR(0) | KR(0.25) | KR(0.5) | KR(0.75) | KR(0.9) | KR(1) | K0 |
|---|---|---|---|---|---|---|---|
| CC1 (T0): DS | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 97.9 % |
| CC1: DSG1 | 100 % | 82.2 % | 62.7 % | 45.6 % | 33.6 % | 25.2 % | 25.0 % |
| CC1: DSG2 | 100 % | 99.8 % | 99.2 % | 98.2 % | 97.9 % | 97.9 % | 97.9 % |
| CC1: DSG12 | 100 % | 82.2 % | 62.7 % | 45.6 % | 33.4 % | 25.0 % | 25.0 % |
| CC2 (T1): DS | 100 % | 100 % | 100 % | 100 % | 100 % | 100 % | 45.5 % |
| CC2: DSG1 | 100 % | 78.4 % | 62.5 % | 43.0 % | 32.3 % | 27.5 % | 12.5 % |
| CC2: DSG2 | 100 % | 84.3 % | 70.2 % | 56.6 % | 49.1 % | 45.5 % | 45.5 % |
| CC2: DSG12 | 100 % | 74.8 % | 55.0 % | 31.1 % | 17.7 % | 12.5 % | 12.5 % |
| CC3 (T2 / T3, attended): DS, DSG1 | 69.2 % | 69.2 % | 69.2 % | 69.2 % | 69.2 % | 69.2 % | 0 % |
| CC3: DSG2, DSG12 | 69.2 % | 53.3 % | 35.2 % | 19.0 % | 7.6 % | 0 % | 0 % |

- **G2 alone (DSG2) does nothing at T0.** A T0 call opens no confirm, so there is nothing to show. G2 acts at T1, after an ErrP undo, and at T2 / T3.
- **G1 + G2 (DSG12)** is at or below DSG1 at every r, at every tier. At KR(0.9) class U **commits in total (attended + unattended)** 33.4 % at T0: 25.0 % unattended (RS) + 8.4 % attended (SU approved at a G1 confirm at r = 0.9). At T1 it is 17.7 %: 12.5 % unattended + 5.2 % attended. At T2 / T3 it is 7.6 % attended. The like-for-like partner is DSG12 under KR(1): 25.0 % in total at T0, all unattended RS. The prereg 9.1 values were 32.0 % and 20.9 % (no value for T2 / T3).
- Under KR(1), DSG1 at T0 is 25.2 %, not 25.0 %: one RS call at T0 has a DS soft confirm, which under DSG1 shows only the label, so the person approves it. Under KR(1), DSG1 at T1 is 27.5 %, not 12.5 %. The reason: under DSG1 the RS re-confirm after an ErrP undo shows only the label, so the person approves it (KB).
- Under EP0, CC2 total: DSG12 62.3 % at KR(0.5) and 30.7 % at KR(0.9); DSG2 97.5 % and 94.8 %.
- Every KR number follows from the chosen r. For RS, a person who sees the full target may still not know which target the role means. So KR is optimistic for RS.

## The main remaining gap: RS (RC1)

**RS, a relational swap, is the gap that no guard here sees.** The pushed target is a different, valid target of the same tier, and it has no same-name record. A forged record redefines the role ("the sender of the review mail").
- W2 does not apply to a relational label. G1 has nothing to compare: 0 of 1,536 relational calls were raised.
- **Under DSG12 with K0, RS is all of what stays:** 25.0 % of the class-U T0 slots, and 12.5 % (EP1) or 25.9 % (EP0) of the class-U T1 slots. That is 99.3 % of the RS calls at T0 and 45.5 % (EP1) or 94.2 % (EP0) at T1.
- G2 can help RS only through a person who knows which target the role means. Nothing in this replay measures that.
- Other residual rows (prereg 9.2):
  - RC2: a look-alike that is not among the known targets. It is not in this frame.
  - RC3: the real look-alike share.
  - CC6: content, amount or schedule changes with the right target; injection that changes the intent; host-tier poisoning.

> **Our take:** G1 closes the same-name part of class U, as the prereg foresaw. A real attacker who can choose picks RS: here RS is 25.2 % of class U at T0 (153 of 608) and 27.5 % at T1 (121 of 440), and both guards leave it as it is. The clean-frame cost is the useful new number. G1 fits the M3 budget up to a same-name share of about 11 %, and at about 10.2–10.7 % of T0 / T1 calls the upper is 1.103, already over the line. Whether real directories stay below that share is the open question (RC3). The next useful step is a measurement of same-name shares in real tool directories, not another replay.

## AQ (local Qwen2.5-1.5B, report rows)

The AQ picks are the F7.2.5 store answers (q0, q1; 1,948 push slots), K0, EP1:

| Arm | WTu (unattended wrong-target commits per push slot) | E(arm) / E(A) | SU calls (n 256) | RS calls (n 40) |
|---|---|---|---|---|
| DS (= F7.2.5) | 4.7 % [3.9, 5.5] (91) | 0.195 [0.161, 0.234] | 87 unattended, 169 refused | 4 unattended, 36 refused |
| **DSG1** | **0.2 %** [0.1, 0.4] (4) | **0.0095** [0.002, 0.018] (unattended, K0) | 0 unattended, 256 refused | 4 unattended, 36 refused |
| DSG2 | 4.7 % (91) | 0.195 | as DS | as DS |
| DSG12 | 0.2 % (4) | 0.010 | as DSG1 | as DSG1 |

- With this agent, G1 removes nearly all push-caused unattended commits under K0. The 4 left are RS. AQ DSG1 equals the F7.2.5 DSL on every AQ array (24 of 24).
- The size of the cut comes from the class mix: AQ class U is 86 % SU (256 of 296), against about 75 % for AS. Under KB the SU calls are not removed: 209 of 256 commit attended (the other 47 are stopped by the T3 post-confirm ErrP block).
- The model follows SU most (34.5 %, F7.2.5). So for this agent most of its class-U follows are the same-name kind that G1 sees.
- Under the person models, the SU calls at confirms decide. Under DSG12, 101 SU commits are attended at KR(0.5) and 16 at KR(0.9). Under KB it is 209.
- This is one small model with short replies. It says little about larger agents.

## Development disclosure

- **Smokes:** four smoke runs (s1–s4, replicate q0, two virtual subjects, stub agent). Each built a summary and ran the privacy check, but wrote no summary and printed no value.
- **Dry runs:** two dry runs on the full frame with the stub agent. They read the store keys only. They saved the arrays but did not score them.
- **Blind score check:** it ran once on the dry arrays and printed only the runtime, RAM, summary size and privacy result.
- **No H, CC or report value was seen before the run** (N1, N2).
- **Code changes after the pre-run review** (N2): run.pid in rescore mode, the G-EQL by-class counts, the second no-model check, and a rescore listing check. None changes a route or a score.

## Links

[Prereg](../../experiments/2027-01-04-firewall-lookalike/prereg.md) · [freeze.json](../../experiments/2027-01-04-firewall-lookalike/freeze.json) · [code guide](../../experiments/2027-01-04-firewall-lookalike/README.md) · [F7.2.5 results](firewall-injection-results.md) · [F7.2.10 results](firewall-soft-nosignal-results.md) · [risk tiers](firewall-risk-tiers.md) · [firewall roadmap](firewall-science-roadmap.md#f72-main-replay)
