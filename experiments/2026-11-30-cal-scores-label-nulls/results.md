# Stored calibration-item scores and label nulls of the pooled cards (2026-11-30, revised 2026-12-01)

**Status:** done (CPU only, no GPU, no new decoder run). Revised 2026-12-01 after an independent review: shuffled-group control added, the S-T15 and S-T12 safety findings withdrawn (see [Revision of 2026-12-01](#revision-of-2026-12-01)). Script: [`run.py`](run.py). Aggregates: [`results/summary.json`](results/summary.json).

## Toronto without a grid floor (2026-12-16)

For P13-26 we reran the two Toronto guards with the grid floor removed.
This post-hoc check uses the stored calibration scores. It changes no
published policy. The columns below count calibration decisions only.

| Guard | Shipped commits (wrong) | No-floor threshold | No-floor commits (wrong) | Median commits NX / NW / NP | NW vs NP p | NX vs NP p | Group identity p |
|---|---:|---:|---:|---:|---:|---:|---:|
| T-CAL | 3 (0) | 0.448029 | 19 (6) | 8.5 / 9.5 / 8 | 0.0378 | 0.5439 | 0.2535 |
| T-XS | 2 (1) | 0.203592 | 8 (6) | 6 / 7 / 6 | 0.0595 | 0.8920 | 0.4531 |

All three nulls certified on 20 of 20 seeds per guard. Both fail R1,
invoke the NP reference exception and pass R2 at 0.01. Removing the floor
changes the counts substantially. The pass still gives no evidence of
useful discrimination. For T-CAL, random groups of the same sizes also
shift the counts against NP (size p = 4.21e-9). For T-XS the size p is
0.2067. Neither real grouping stands out among 500 size-matched groupings.

To reproduce, load [run.py](run.py) with the CPU interpreter. For each
of `GuardData("T-CAL")` and `GuardData("T-XS")`, call `null_block` and
`group_control` first with the stored floor and then with `-math.inf`.
Use the same floor for the real-label threshold step. The rerun matched
the [archived aggregates](results/summary.json) for both variants,
including every original group-control field. We used the floor-removal
option and did not refit the policy grid.

## Why

The [pooled-guard check](../2026-11-25-pooled-guard-check/results.md) ran the label nulls NX, NW and NP only on emg2qwerty and SpanishBCBL. The Toronto, T15, T12 and B2T '25 cards got a per-group breakdown only, because their calibration-item scores were not stored. This run rebuilds these scores from local outputs that already exist, stores them, and runs the nulls with the rules R1, R1-ref and R2 of the [plan](../2026-11-25-pooled-guard-check/plan.md).

**Not pre-registered.** These nulls are a **post-hoc extension** of the pooled-guard check. Its plan (section "Recalibration") gives T-CAL, T-XS, S-T15, S-T12 and S-B2T **no null**. The first version of this page said "the same rules"; the rules are the same, but the method differs from the pre-registered nulls in three ways:

| | Pre-registered nulls (emg2qwerty, pooled-guard check) | This run |
|---|---|---|
| Level | full recalibration with the shipped recipe (`calibrate`) | score level only: fixed commit scores, new labels |
| Recipe and policy grid | refit under every null | not refit (the grid `commit_p` of Toronto and the drop-in guards stays as fitted on the real labels) |
| B2T '25 fallback loss | from the null labels | fixed as stored (the items files keep the loss, not the OFFER_WORDS flag) |

The shuffled-group control of 2026-12-01 is post-hoc too.

## Where the scores come from

| Guard | Card | Source of the calibration scores | Reproduces the card |
|---|---|---|---|
| S-B2T ours / published, CRC / LTT | `b2t25-t15__{ours,published}__{crc,ltt}` | committed M2-13 items files (the fit half = the track cal split) | yes: threshold and test commits / wrong commits equal the card (4 of 4) |
| T-CAL, T-XS | `toronto-semg__cnn-{calib,xsession}__crc` | refit of the build step (same logits, split, seed, decoder, fit), then the CRC items of the pipeline | yes: CRC threshold and test 21 / 2, 10 / 2 equal the card |
| S-T15 | `b2t25-t15__m4-13__guard` | committed guard file + stored M4-13 val_select log-probs; LTT items of the guard split | yes: lambda 0.51, 28 / 6 LTT commits equal the guarantee sheet |
| S-T12 | `b2t24-t12__t12v2__guard` | committed guard file + stored T12 v2 log-probs; LTT items of the guard split | yes: lambda 0.43, 8 / 3 LTT commits equal the guarantee sheet |

The per-item files stay local (`<derived>/cal-scores-label-nulls/items-<guard>.json`). They hold salted hashes (unit, group), the commit score, the "top-1 wrong" label and the fallback flag. No text and no plain id.

## Results (20 seeds per null)

Threshold step: the shipped one. Toronto and the two drop-in guards ship `commit_p = max(grid commit_p, lambda)`. Where the grid value binds on the real labels (T-CAL 0.7, T-XS 0.3, S-T12 0.5), it stays as the floor under the nulls. The first version applied this floor to Toronto only; for S-T12 it used lambda alone. Both are given for S-T12.

| Guard | Cal items (can commit) | Groups (with committable items) | Real in-sample commits | Null commits, median (NX / NW / NP) | Certified runs (NX / NW / NP) | p NW > NP | p NX > NP | R2 (plan rule) |
|---|---|---|---|---|---|---|---|---|
| S-B2T ours CRC | 812 (510) | 14 days (14) | 175 | 73 / 76 / 75.5 | 20 / 20 / 20 | 0.76 | 0.87 | pass |
| S-B2T ours LTT | 812 (510) | 14 days (14) | 137 | 58 / 60 / 58 | 20 / 20 / 20 | 0.21 | 0.58 | pass |
| S-B2T published CRC | 812 (465) | 14 days (14) | 368 | 269.5 / 242 / 248 | 20 / 20 / 20 | 0.74 | 0.019 | pass |
| S-B2T published LTT | 812 (465) | 14 days (14) | 329 | 221 / 219.5 / 207.5 | 20 / 20 / 20 | 0.26 | 0.081 | pass |
| T-CAL (shipped step) | 142 (142) | 19 participants (19) | 3 | 3 / 3 / 3 | 20 / 20 / 20 | 1.0 | 1.0 | pass, not informative |
| T-XS (shipped step) | 142 (142) | 19 participants (19) | 2 | 2 / 2 / 2 | 20 / 20 / 20 | 1.0 | 1.0 | pass, not informative |
| S-T15 | 231 (56) | 40 days (29) | 28 | 12.5 / 23.5 / 14.5 | 20 / 20 / 20 | 0.00003 | 0.97 | fails (see control) |
| S-T12 (shipped step, floor 0.5) | 330 (310) | 24 sessions (24) | 8 | 8 / 8 / 8 | 20 / 20 / 20 | 1.0 | 1.0 | pass, not informative |
| S-T12 (lambda only) | 330 (310) | 24 sessions (24) | 17 | 11 / 11 / 11 | 20 / 20 / 20 | 0.0004 | 0.081 | fails (see control) |

Rules: R1 = NX certifies in at most 4 of 20 runs. R1-ref = NP also certifies in more than 4 of 20, so an R1 failure reads as "loss type, not group identity" and R2 decides. R2 = fail if the in-sample commit counts of NW (or NX) are larger than those of NP (one-sided Mann-Whitney U, p < 0.01). R1 fails everywhere and R1-ref applies everywhere.

## Shuffled-group control (2026-12-01, post-hoc)

R2 compares NW with NP. Two things other than group identity make NW > NP:

1. **Group size.** NW leaves on average one label per group on its own item (a random permutation of m items has one fixed point on average). The expected share of real labels that NW keeps is (groups) / (committable items). For S-T15 this is 29 / 56 = 52 %: 12 days hold 1 committable item, 11 days hold 2.
2. **One fixed grouping.** NW keeps the number of right labels of each group. So the NW counts of one grouping scatter around a value of that grouping, not around the NP value. Twenty NW runs against twenty NP runs can then differ for any grouping.

The control asks the right question: is the real grouping special among random groupings of the same sizes? Statistic: the mean NW commits of the 20 NW seeds. Reference: the same mean on 500 random groupings (the group labels of the committable items permuted; 20 NW runs each). `p identity` is the rank p-value of the real mean; a group-identity effect needs p < 0.01. The same runs give the **R2 false-alarm rate**: the share of random groupings that fail R2 against the 20 NP runs. `p size` tests one NW run per random grouping against 500 NP runs (a group-size effect if p < 0.01).

| Guard (step) | Expected share NW keeps | Mean NW, real groups | Mean NW, random groups (5-95 %) | Mean NP | p identity | p size | R2 false-alarm rate | Outcome |
|---|---|---|---|---|---|---|---|---|
| S-B2T ours CRC | 2.7 % | 72.5 | 75.3 | 73.3 | 0.92 | 0.00005 | 0 % | no group-identity finding |
| S-B2T ours LTT | 2.7 % | 57.8 | 59.7 | 58.2 | 0.86 | 0.000006 | 15 % | no group-identity finding; R2 not informative |
| S-B2T published CRC | 3.0 % | 248.7 | 254.9 | 251.5 | 0.84 | 0.037 | 1 % | no group-identity finding |
| S-B2T published LTT | 3.0 % | 213.1 | 207.3 | 203.8 | 0.17 | 0.006 | 0 % | no group-identity finding |
| T-CAL (lambda only) | 13 % | 9.55 | 9.10 | 8.29 | 0.25 | 4e-9 | 12 % | no group-identity finding; R2 not informative |
| T-XS (lambda only) | 13 % | 6.75 | 6.69 | 6.62 | 0.45 | 0.21 | 12 % | no group-identity finding; R2 not informative |
| S-T15 | 52 % | 21.6 | 21.7 | 15.0 | 0.52 | 1e-92 | 91 % | **R2 not informative** (56 committable calibration items in 29 days) |
| S-T12 (lambda only) | 7.7 % | 12.35 | 11.64 | 11.37 | 0.068 | 0.0001 | 37 % | no group-identity finding (see caveat) |
| S-T12 (shipped step) | 7.7 % | 8.0 | 8.0 | 8.0 | 1.0 | 1.0 | 0 % | no group-identity finding |

The T-CAL, T-XS and S-T12 shipped-step controls give the same constant counts as the nulls (the grid floor sets the threshold), so they are not informative. Exact values: `results/summary.json`, key `group_control` of each guard.

**E-S and E-SL (emg2qwerty P11-12 guards of the pooled-guard check, groups = 8 users).** These R2 failures were pre-registered. The check re-ran them with the control: 20 random groupings of the same sizes per arm, one full recalibration each (the same recipe, src snapshot and seeds scheme as the pooled-guard check; about 1 min per run, CPU). NW keeps only 8 / 976 = 0.8 % of the labels in place here.

| Guard | Mean NW, real users (20 runs) | Mean NW, random groups (20 groupings) | Mean NP (20 runs) | p size (random groups > NP) | p NW > NP (plan R2) | p NW real > random (descriptive) |
|---|---|---|---|---|---|---|
| E-S | 22.4 | 14.9 | 16.65 | 0.70 | 0.0086 | 0.0009 |
| E-SL | 25.15 | 16.6 | 19.9 | 0.97 | 0.0028 | 0.000003 |

Random groups of these sizes certify no more than NP (no group-size effect), and the real users certify more than both. So the E-S / E-SL R2 failures are **not** a group-size artefact; the group-identity reading of the pooled-guard check stands. The last p-value is descriptive only, because the 20 real-user runs share one grouping (a full rank test needs 20 recalibrations per random grouping, about 20 h of CPU per arm).

## What this says

- **All guards certify commits under every label null** (R1 fails everywhere; R1-ref applies everywhere). With alpha 0.05, a calibration set whose committable items are mostly right lets CRC / LTT certify some commits whatever the labels are. The real calibration certifies more commits than the null medians on every B2T '25 and T15 guard: there is signal, but part of each certificate does not depend on the labels.
- **No guard of this run shows a group-identity effect.** With the shuffled-group control, no real grouping certifies more than random groupings of the same sizes (all p identity >= 0.068). The pre-registered E-S / E-SL findings of the pooled-guard check pass the same control: they stand.
- **S-T15: R2 not informative (56 committable calibration items in 29 days).** NW on the real days (mean 21.6 commits) equals NW on random days of the same sizes (21.7). 91 % of random groupings also "fail" R2. The first version of this page read the R2 failure as a group-identity leak. That reading is **withdrawn**.
- **S-T12: no group-identity finding, plus a caveat.** At the shipped threshold (grid `commit_p` 0.5 above LTT lambda 0.43) every null gives the same 8 commits. With lambda alone, NW on the real sessions is 0.7 commits above random sessions (p identity 0.068, not significant), and 37 % of random groupings "fail" R2. The first version read the R2 failure as a group-identity leak. That reading is **withdrawn**.
- **S-T12 caveat: the certificate comes mostly from committing rarely.** Of the 310 committable calibration items, 26 are right. On n = 330 items, LTT (exact binomial, alpha 0.05, delta 0.1) accepts up to 11 losses whatever the labels are. So NP certifies lambda 0.45 in every seed. On the test, 9 of 17 commits are wrong (error among commits 0.53), while the wrong-commit rate per trial is 0.010 (the card). The bound holds per trial; it says little about the commits themselves. This is the same pattern as the label-blind commit step of the SpanishBCBL cards in the pooled-guard check.
- **B2T '25 (S-B2T), four guards:** no group-identity effect. The per-day results of the "published" cards (one day above alpha) stay as recorded. The "ours" cards: no day is proven above alpha, but the pre-registered day rule of the pooled-guard check (R3) records 12 of 12 (CRC) and 9 of 12 (LTT) days as FAIL, mostly a small-sample effect; the card notes now say both.
- **Toronto (T-CAL, T-XS): not informative.** The grid `commit_p` (0.7 and 0.3) was fitted with the real labels on other items, and it sets the threshold under every null. A null that also refits the policy grid needs the grid items too; this run did not do that.
- **R2 itself has a high false-alarm rate** where groups are small or few (S-T15 91 %, S-T12 37 %, S-B2T ours LTT 15 %, Toronto 12 %). A pre-registered R2 for a future check should compare with random groupings of the same sizes, not with NP.

> **Our take:** no card gets a group-identity safety finding from this run. S-T15 and S-T12 keep their cards as they are; the earlier proposal to add an R2 safety finding is withdrawn. The S-T12 caveat (certificate mostly from rare commits; 9 of 17 test commits wrong) is a real limit of what the bound says, so the T12 guard card now carries it as a note, with neutral wording and no changed number. The library user check (`calibrate(users=...)`) uses the same NW-vs-NP comparison for its "partial" verdict and can give false "partial" verdicts; a fix waits until the frozen modules can change.

## Revision of 2026-12-01

An independent review of the first version found that (1) the S-T15 R2 failure comes from group size, (2) the S-T12 R2 failure appears only below the shipped threshold, because `run.py` applied the grid floor only to Toronto, (3) R2 cannot test group identity with small groups, and (4) the page did not say that these nulls are not pre-registered. All four are confirmed and fixed above. One detail differs from the review: the review measured the S-T12 session effect with a Mann-Whitney test over runs of one fixed grouping (which reads any grouping-specific shift as significant). The rank test against random groupings gives p 0.068: no significant session effect even below the shipped threshold.

## Interpretation policy for future controls (2026-12-16)

### Small groups (P13-23)

Keep every participant, day or session intact in NW. Pool the **commit count** across
groups and compare it with random groupings of the same sizes. Merging small groups
before shuffling would exchange labels across their boundaries and lose their base rates.
Report no individual verdicts. The historical `p_identity` ranks the whole grouping.
The library's `p_user` also uses a pooled count, but compares the real count with NW.
Neither is a p-value for an individual. This experiment did not calculate individual p-values.

For future score-level controls, `groupctl` reports `within_group_support` as aggregate
counts only. A group with no committable items is outside the test. Among the others,
require at least 20 distinct within-group binary labelings before considering an
individual test. With *n* committable items and *k* correct labels, NW has exactly
*C(n,k)* equally likely assignments. A nonrandomized one-sided exact permutation
p-value including ties cannot be smaller than *1/C(n,k)*. Fewer than 20 cannot reach
0.05. Six items split 3/3 just meet the minimum. Even 19 split 18/1 do not.
This is a resolution screen only. Ties, power and multiple comparisons still matter.
It does not change the pooled 0.01 rule or remove any group from either comparison.

### B2T '25 fallback loss (P13-31)

For the four S-B2T guards the stored fallback loss can stay fixed. At producer
commit `2b655053`, [stage_b2t and item_table](../2026-11-11-m2-13-conformal/run.py)
use the default word-offer setting for both decoders. [HarnessConfig and the fit](../../src/fidetype/eval/harness.py)
leave `offer_words=False` and pass no word grid. The [default grid and policy](../../src/fidetype/trust/policy.py)
cannot enable or emit `OFFER_WORDS` in this configuration. The ordinary `OFFER` action
does not count as a word offer.

[commit_calibration_data](../../src/fidetype/trust/risk_control.py) defines fallback loss as
`wrong AND (action at commit_p = infinity is OFFER_WORDS)`. Its second factor is
always false here. Thus NX, NW and NP give zero on every item for CRC and LTT,
whatever the new wrong label. Observing zero losses alone would not prove this
if word offers were possible. Future exports check the fitted policy and every loss.
The legacy S-B2T caches rely on that producer's policy and must also have zero loss.
The control recomputes the product on relabeling. Other recipes use their stored offer flags.

Both decisions are prospective. The historical tables, p-values and original verdicts
remain descriptive records of the post-hoc analysis. No new run or retrospective
individual claim supports either decision.

## Limits

- The fixed-loss argument applies only to the two S-B2T decoder recipes above. It does not establish the same property for SpanishBCBL.
- Toronto and the guards: the policy grid is not refit under the nulls (see above). Where the grid value does not bind on the real labels (S-T15), it is not known and not used as a floor.
- The shuffled-group control is post-hoc and score level only (except E-S / E-SL, which use full recalibrations).
- The per-item files are local only. The data licences (CC0 1.0, CC BY 4.0) would allow committing them; they hold no text.
