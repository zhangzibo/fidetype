---
title: Can a short review list help someone find a symbol?
type: question
tags: [ghost-layer, search, eye-tracking, p300, task-benefit]
sources: []
updated: 2026-12-22
---

# Can a short review list help someone find a symbol?

> **Our take** for [G7.3](ghost-science-roadmap.md#g73-end-task-benefit-p21-25). After a sequence of flashes, show two candidates for a person to check. Count how often they could find their intended symbol within those two choices. A useful list should save a return to the full grid. The person always decides whether to select anything.

## One search, two slots

The [public matrix calibration task](../entities/ds006593-cbci-matrix-multimodal-dataset.md) supplies the flashed symbols, target membership, gaze and EEG. One inquiry contains ten flashes. Sometimes the target never appears. The recording ends the evidence for a search before our proposed list exists. It contains no response to that list.

1. Keep the original sequence and wait for the same observation window in every condition. Allow only symbols shown in that inquiry.
2. Show two distinct candidates in order. Charge both slots even when the leading candidate is correct. Do not extend the list on a hard inquiry.
3. In the simulation, a reviewer who recognises the target perfectly selects it if shown. Otherwise the reviewer returns to the grid. An absent target always costs a miss. An incorrect selection is impossible **by assumption**.

Measure **successful searches per 100 inquiries**, including absent targets. For example, if 90 of 100 inquiries contain the target and 80 lists contain it, the score is 80. The remaining 20 searches require the grid. Also separate the ten unavoidable misses from the ten ranking misses. The fixed budget measures opportunity to finish. Actual time saved, mistakes and effort need a user test.

## What must improve

The [earlier flash study](ghost-deciding-results.md) found uneven target positions and near-perfect gaze discrimination in the aligned subset. A list based on presentation order alone could be easy to beat. Compare the combined ranking with both presentation order and a fixed position preference learned from other labelled inquiries. Also compare with gaze and EEG separately. A gain over fixed ordering can come entirely from gaze.

The [registered simulation](../../experiments/2026-12-22-ghost-task-benefit/prereg.md) uses the same six aligned people. It tests held-out inquiries within one recording each. It cannot establish transfer to a new session or a new person. Neither a gaze fixation nor a prediction authorises an action.

## Later own-data test

This is a proposal for the [kit-dependent step](ghost-science-roadmap.md#g73-end-task-benefit-p21-25). No recording or purchase is part of this study.

1. After separate approval, register the session count, counterbalanced block order, inquiry count, time limit, minimum useful benefit and stop rules. Verify clock alignment and the physical display delay under the [self-recording protocol](ghost-self-recording-protocol.md).
2. Use generated symbols. Calibrate on a separate block. Freeze all rankings before evaluation. Across several later days, randomly alternate fixed, gaze and combined lists. Balance target positions and absent inquiries. Use fresh sequences and identical display timing, slot size and input controls.
3. Give each inquiry a known cue. After the two choices appear, allow an explicit selection, return to the grid or cancel. On signal loss use the fixed list and count the assigned condition. Keep the task local with no external effect.
4. Count correct explicit selections before the deadline per 100 assigned inquiries. Keep absent targets, timeouts and cancels in the denominator. Report wrong selections, fallback use and elapsed time including any return to the grid. Compare conditions within day. Retain only the minimum approved timing and outcome records. Stop on discomfort or request.
