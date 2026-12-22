---
title: "When should a ghost event abstain?"
type: question
tags: [ghost-layer, trust, conformal, calibration]
sources: [conformal-risk-control, adaptive-conformal-inference]
updated: 2026-12-21
---

# When should a ghost event abstain?

> **Our take** — Ask how often the prediction set contains the truth, how often it gives one answer, and how often that answer is wrong. Coverage and the singleton rate use all events as their denominator. Singleton risk is the fraction of singleton answers that are wrong. A detector can cover every event by always returning both labels.

## What carries over from the trust guard

The [wrong-commit study](m2-13-conformal-result.md) used [conformal risk control](../concepts/conformal-risk-control.md) to limit expected wrong commits per input. With 408 calibration items, the decoder averaged 4.83% across random splits against a 5% target. The 95th percentile was 7.1%. Calibrating earlier and testing later within days gave 6.25%. A bound in expectation leaves room for poor sessions.

For a binary event we can use the simpler [split prediction sets](../../src/fidetype/trust/conformal.py). The [event contract](../../src/fidetype/ghost/contract.py) gives the probability of presence, even on an abstention. Use the pair `(1 − p, p)` for absence and presence. Both labels are available, so the library's conditional mode loses no truths outside the candidate list. It gives no promise conditional on the person, class or decision to answer.

After freezing the detector and its probability map, use separate labelled events to find the upper rank of the true label's score, one minus its probability. Keep every candidate under or at this cutoff. Count an empty set as a miss and both labels as covered. Abstain on either. A singleton gives one candidate. The detector's own abstention still vetoes it. This is an offline test. It changes neither the event nor the authority to act on it.

Every wrong singleton is a coverage miss. If 90 of 100 sets cover and only 20 are singletons, as many as 10 of those 20 could be wrong. Report risk among retained answers too, including how often positive events survive. A system that drops every target flash can look good on a stream dominated by other flashes.

## Where the assumption can break

The finite-sample rank argument needs exchangeable calibration and future scores for a fixed model. Repeated flashes share a target, adjacent windows share a recording, and a later visit can change both signal and task. The [registered replay](../../experiments/2026-12-21-ghost-conformal/prereg.md) measures visit transfer for ErrP, later runs in one visit for P300, and transfer to other people for workload (STEW, internal benchmark). Only the ErrP comparison observes a change of visit.

[Adaptive conformal inference](../concepts/adaptive-conformal-inference.md) would need feedback about past errors. A stream of detector probabilities alone cannot supply that feedback. The [roadmap](ghost-science-roadmap.md#g62-guarantees) calls for measured coverage. Until evaluated, 90% is a target.
