---
title: When should a ghost detector keep its old calibration?
type: question
tags: [ghost-layer, calibration, update, safety]
sources: []
updated: 2026-12-22
---

# When should a ghost detector keep its old calibration?

## What carries over from the decoder gate?

The [decoder update study](roadmap-standard.md#p19-08-label-free-self-teaching-behind-the-update-gate) and [gap 526](open-gaps.md) distinguish losing proposals from the amount of harm they cause. They flag two failure modes. A tolerance can admit a real loss. A check block can also disagree with later data. [Gaps 441 and 442](open-gaps.md) motivate measuring a sensitive endpoint and checking that an apparent safety result had opportunities to fail.

> **Our take:** Keep an immutable incumbent and a separate candidate. Make the decision before seeing the next block. Check the probabilities themselves. A change in calibration can leave the ranking and the winning class unchanged. A count of rejected attacks alone cannot show that a gate helps.

| Decoder concept | Detector rule |
|---|---|
| Champion and proposed decoder | Freeze the signal model, input layout, event meaning, timing and abstention policy. Change only the probability map. |
| Noisy teaching signal | Treat feedback used for fitting as untrusted. Reserve independent, verified event labels for a one-use check. Never validate on the detector's own guesses. |
| Held-out error check | Compare paired squared probability errors on identical rows. Also limit the change in absolute mean calibration bias. |
| Refused harm and lost benefit | Score both maps on later rows even after rejection. Count harmful updates caught, harmful updates missed and beneficial updates rejected. Include the size of the losses. |
| No activity | Report coverage and abstention. With no credible harm or useful updates, the relevant test is inconclusive. |

## Proposed check for one update

1. With consent, bind the old map to its device, signal, label definition and version. Keep the candidate in shadow. On a fixed chronological budget of at least 120 valid events reserve equal floor thirds for fitting and checking, then keep the remainder sealed for audit. Keep abstentions in probability scoring. A missing verified label, incompatible device, bad input or insufficient support leaves the old map in place.
2. Freeze the candidate after fitting. Require at least three examples of each class in the supplied fit labels and the trusted check labels. For the binary error detector require a positive slope. On the check block require old minus new Brier loss of at least 0.001 and new absolute mean bias at most old plus 0.01. Use the [registered definitions](../../experiments/2026-12-22-ghost-update-check/prereg.md). Reject on any failed check. Never adjust a proposal against a used check block.
3. In a future deployment, retain the old version for atomic restoration. Audit against the old version on a fresh verified block. Restore it and suspend updates on a Brier increase of at least 0.002, absolute bias increase above 0.01 or loss of verification. Keep the device and quality veto independent. Revoke access and clear personal state on withdrawal. Keep only consented encrypted local state and minimum audit counts. No automatic action follows a score.

The [offline replay](../../experiments/2026-12-22-ghost-update-check/prereg.md) tests step 2. Its label attacks are separate simulations starting from the same map. The later block grades decisions without changing them. The margins are research choices for this endpoint. A different detector needs its own event truth, time boundary and loss. An undo or dwell can suggest a candidate label but cannot independently verify intent. This leaves [multi-day rollback](roadmap-standard.md#p21-19-personal-calibration-and-safe-self-teaching) and [the decoder study](roadmap-standard.md#p19-08-label-free-self-teaching-behind-the-update-gate) open.
