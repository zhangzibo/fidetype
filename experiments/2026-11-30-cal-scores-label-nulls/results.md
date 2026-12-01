# Stored calibration-item scores and label nulls of the pooled cards (2026-11-30)

**Status:** done (CPU only, no GPU, no new decoder run). Script: [`run.py`](run.py). Aggregates: [`results/summary.json`](results/summary.json).

## Why

The [pooled-guard check](../2026-11-25-pooled-guard-check/results.md) ran the label nulls NX, NW and NP only on emg2qwerty and SpanishBCBL. The Toronto, T15, T12 and B2T '25 cards got a per-group breakdown only, because their calibration-item scores were not stored. This run rebuilds these scores from local outputs that already exist, stores them, and runs the same nulls with the same rules (R1, R1-ref, R2 of the [plan](../2026-11-25-pooled-guard-check/plan.md)).

## Where the scores come from

| Guard | Card | Source of the calibration scores | Reproduces the card |
|---|---|---|---|
| S-B2T ours / published, CRC / LTT | `b2t25-t15__{ours,published}__{crc,ltt}` | committed M2-13 items files (the fit half = the track cal split) | yes: threshold and test commits / wrong commits equal the card (4 of 4) |
| T-CAL, T-XS | `toronto-semg__cnn-{calib,xsession}__crc` | refit of the build step (same logits, split, seed, decoder, fit), then the CRC items of the pipeline | yes: CRC threshold and test 21 / 2, 10 / 2 equal the card |
| S-T15 | `b2t25-t15__m4-13__guard` | committed guard file + stored M4-13 val_select log-probs; LTT items of the guard split | yes: lambda 0.51, 28 / 6 LTT commits equal the guarantee sheet |
| S-T12 | `b2t24-t12__t12v2__guard` | committed guard file + stored T12 v2 log-probs; LTT items of the guard split | yes: lambda 0.43, 8 / 3 LTT commits equal the guarantee sheet |

The per-item files stay local (`<derived>/cal-scores-label-nulls/items-<guard>.json`). They hold salted hashes (unit, group), the commit score, the "top-1 wrong" label and the fallback flag. No text and no plain id.

## Results (20 seeds per null)

| Guard | Cal items (can commit) | Groups | Real in-sample commits | Null commits, median (NX / NW / NP) | Certified runs (NX / NW / NP) | p NW > NP | p NX > NP | Null outcome |
|---|---|---|---|---|---|---|---|---|
| S-B2T ours CRC | 812 (510) | 14 days | 175 | 73 / 76 / 75.5 | 20 / 20 / 20 | 0.76 | 0.87 | pass (R1-ref, R2) |
| S-B2T ours LTT | 812 (510) | 14 days | 137 | 58 / 60 / 58 | 20 / 20 / 20 | 0.21 | 0.58 | pass (R1-ref, R2) |
| S-B2T published CRC | 812 (465) | 14 days | 368 | 269.5 / 242 / 248 | 20 / 20 / 20 | 0.74 | 0.019 | pass (R1-ref, R2) |
| S-B2T published LTT | 812 (465) | 14 days | 329 | 221 / 219.5 / 207.5 | 20 / 20 / 20 | 0.26 | 0.081 | pass (R1-ref, R2) |
| T-CAL | 142 (142) | 19 participants | 3 | 3 / 3 / 3 | 20 / 20 / 20 | 1.0 | 1.0 | pass, but not informative (see below) |
| T-XS | 142 (142) | 19 participants | 2 | 2 / 2 / 2 | 20 / 20 / 20 | 1.0 | 1.0 | pass, but not informative (see below) |
| S-T15 | 231 (56) | 40 days | 28 | 12.5 / 23.5 / 14.5 | 20 / 20 / 20 | **0.00003** | 0.97 | **FAIL (R2)** |
| S-T12 | 330 (310) | 24 sessions | 17 | 11 / 11 / 11 | 20 / 20 / 20 | **0.0004** | 0.081 | **FAIL (R2)** |

Rules: R1 = NX certifies in at most 4 of 20 runs. R1-ref = NP also certifies in more than 4 of 20, so an R1 failure reads as "loss type, not group identity" and R2 decides. R2 = fail if the in-sample commit counts of NW (or NX) are larger than those of NP (one-sided Mann-Whitney U, p < 0.01).

## What this says

- **All guards certify commits under every label null** (R1 fails everywhere; R1-ref applies everywhere). With alpha 0.05, a calibration set whose committable items are mostly right lets CRC / LTT certify some commits whatever the labels are. The real calibration certifies more commits than the null medians on every B2T '25 and T15 guard: there is signal, but part of each certificate does not depend on the labels.
- **B2T '25 (S-B2T), four guards:** no group-identity leak (R2 passes). The per-day exceedance of the "published" cards (one day above alpha) stays as recorded.
- **T15 (S-T15) and T12 (S-T12): R2 fails.** Labels permuted inside each day (session) certify more commits than labels permuted over all items. Part of the certificate comes from which day (session) an item is in, not from the item: the base-rate effect of the B1 failure. For S-T12 the effect is small in size (NW 11 to 14 commits, NP always 11), but systematic.
- **Toronto (T-CAL, T-XS): not informative.** The shipped step is max(grid commit_p, CRC lambda). The grid commit_p (0.7 and 0.3) was fitted with the real labels on other items, and it sets the threshold under every null. A null that also refits the policy grid needs the grid items too; this run did not do that.

> **Our take:** S-T15 and S-T12 should get a safety finding on their cards (label null R2 failed), in the same way as the per-day finding of the "published" B2T '25 cards. This run changes no card.

## Limits

- B2T '25: the items files keep the fallback loss, not the OFFER_WORDS flag, so the fallback loss stays as stored under the nulls (the same simplification as the SpanishBCBL nulls of the pooled-guard check).
- Toronto and the guards: the policy grid is not refit under the nulls (see above).
- The per-item files are local only. The data licences (CC0 1.0, CC BY 4.0) would allow committing them; they hold no text.
