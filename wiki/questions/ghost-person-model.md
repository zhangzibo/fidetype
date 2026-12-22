---
title: What should a person model share across sensors?
type: question
tags: [ghost-layer, personalization, calibration, privacy, drift]
sources: []
updated: 2026-12-22
---

# What should a person model share across sensors?

[The parent task](roadmap-standard.md#p21-23-person-model-across-sensors) asks for learning across EEG, EMG, gaze and behaviour with calibrated confidence and safe adaptation over time. [The shift study](../../experiments/2026-12-21-ghost-shifts/README.md) shows why a pooled calibration curve alone cannot validate a personal setting. A single visit can also confound person and session differences.

> **Our take:** Keep one local profile with separate settings for each signal and device. Allow a tested source setting to propose a target baseline. Keep the target detector, probability map, consent and authority separate. This is a design proposal. No profile store or live transfer is enabled here.

## Minimum state

| Scope | Keep only when needed | Boundary |
|---|---|---|
| Local profile | Random local handle, schema revision, permitted purposes, enabled sources, allowed transfer directions and expiry | No identity, demographics, diagnosis, account link or cross-device identifier |
| Device and setup | Sensor family, montage or layout, reference, units, sample rate, preprocessing version, clock and quality checks | No serial number or precise time history. A changed setup requires a new compatibility check. |
| Per signal and task | Immutable detector and calibration revision, population fallback, verified range, abstention policy, current derived baseline, support count and validity | A map belongs to one target, timing definition and setup. Never copy a probability or decision threshold to another target. |
| Transfer | Approved source and target revisions, transform revision, permitted shift bound and dependency record | A candidate can change only named baseline coordinates. Missing compatibility means no transfer. |
| Drift and recovery | Last verified snapshot, one candidate, bounded summaries of quality, shift, abstention, verified calibration error and rollback reason | Retain at most seven completed session summaries. Use session order and counts. Do not store event histories. |

Use only the relevant rows. A profile entry can reference a fixed model by version. It needs no copy of training data or model weights. End temporary settings when the session closes. If the person opts into continuity, expire the stored profile after 30 days without use or earlier on consent expiry. These are proposed retention limits, independent of the replay protocol.

## How settings move

- EEG may use reference-specific log-power centers. EMG may use per-channel rest levels. Gaze may use valid fixation offsets for a particular display. Behaviour may use coarse timing summaries for an opted-in task. Eye electrodes measure electrical activity and cannot stand in for gaze coordinates.
- Estimate settings from past, quality-passing windows without outcomes. Verify units, channel order, sampling and detector versions. A frozen transform learned on other people can suggest a target baseline. Keep it fixed for the next evaluation block. No raw windows, target labels, current source scores or person identifiers enter the transform.
- A source setting can encode habits or task context. Require explicit permission for the source, target and direction before deriving, applying or reopening a transferred setting. Do not infer permission from a paired device. Do not chain transfers. Keep source dependencies even if the source is later disconnected.
- Never treat predictions, confidence, absence of undo or missing feedback as truth. If separately permitted, explicit corrections can verify a candidate against a frozen comparator. Without independent verification the candidate stays in shadow. Label-free estimation alone cannot establish calibration.

## Drift, fallback and rollback

1. Start with the verified setup or a compatible frozen population model. If neither is safe, abstain. A sensor fault, clock failure or withdrawn permission immediately disables the affected path. A new headset, montage, gain, task, firmware affecting the signal or feature version invalidates dependent settings.
2. For each approved setup, fix minimum support, a shift limit and quality limits before adaptation. Compare recent aggregate feature centers and missingness with the verified range. Monitor abstention separately. If any limit is missing or breached, freeze updates and discard the candidate. A history gap cannot count as evidence of stability.
3. Compare a candidate and the verified version on the same later, independently verified opportunities, including abstentions. Track Brier loss, calibration error, coverage and wrong actions per opportunity by session. Use predeclared margins and sample floors for that task. Keep the verified version on insufficient evidence or any failed gate. Do not tune on the verification block.
4. Promote atomically only after the gate passes. Restore the last compatible verified version on worsening verified calibration, safety regression or failed integrity. Recheck consent and device compatibility before restoration. Otherwise return to the population fallback or abstain. Keep only a coarse reason and the permitted summaries. Test interrupted writes, revocation during update and rollback before any live use.

## Privacy and evidence boundary

Follow the [local data flow](../../docs/ghost-data-flow.md). All sensing and persistence start off. Keep derived state in memory by default. Encrypt any opted-in profile locally, outside sync and backups. No network, telemetry, raw signals, images, words, key sequences, gaze traces, individual predictions or external profile matching. Lock on user change. Revoke immediately, stop affected readers and erase settings, candidates, snapshots and summaries that depend on the revoked source. Delete-all also clears the profile and its recovery copies. Do not re-create it from cached events. Preserve the [event contract](../../src/fidetype/ghost/contract.py), abstentions and action checks.

The [registered replay](../../experiments/2026-12-22-ghost-personal-transfer/prereg.md) tests one direction in [ATTLAPSE](../entities/attlapse-sart-dataset.md). Can an early eye-electrode baseline improve later scalp-only forecasts? Both signals share a recorder and session. The replay cannot establish multi-day adaptation, tested rollback, independent hardware transfer, gaze or EMG benefit, or end-task utility. [Personal calibration and safe self-teaching](roadmap-standard.md#p21-19-personal-calibration-and-safe-self-teaching) and the broader parent remain open regardless of the result.
