---
title: Candidate eye gestures for confirmation
type: question
tags: [ghost-layer, confirmation, gaze, blink]
sources: []
updated: 2026-12-21
---

# Candidate eye gestures for confirmation

> **Our take** for [G4.1.1](ghost-science-roadmap.md). Can ordinary viewing mimic a deliberate gesture? Times and regions are design choices. Risks are hypotheses.

**Offline only.** Gaze cannot arm a test or establish intent. A match never authorizes execution, emits a live event or overrides a [firewall](../../docs/ghost-firewall.md) hold or block.

## One attempt

Replay each candidate separately with identical markers. Start disarmed. Only a trusted arm marker after a visible preview opens a four-second window for that exact preview. Ignore earlier samples.

Use screen coordinates from 0 to 1 from the upper left. Both targets span y in `[0.40, 0.60)`. Target **A** spans x in `[0.45, 0.55)` and **B** spans x in `[0.75, 0.85)`. **N** is the remaining screen. Each requires valid gaze with both eyes open.

Start in N for at least 200 ms, then enter A. Time each continuous hold from entry to the next transition. Duration bounds are inclusive. Match only on a sample still in A when the final minimum is met.

| Candidate | Sequence from entry into A | Possible accidental match and trade-off |
|---|---|---|
| Dwell | Hold A for at least 1,200 ms. | Reading a label or hesitating could match. No extra movement is needed, but a blink breaks the hold. |
| Deliberate double blink | A ≥300 ms → both eyes closed 100–350 ms → A 150–500 ms → both closed 100–350 ms → A ≥300 ms. | Two spontaneous blinks while reading could match. The rhythm adds a constraint but needs reliable eyelid sensing. |
| Look away and back | A ≥300 ms → B ≥300 ms → A ≥400 ms. Each crossing may include one stay in N of up to 400 ms. | Checking a side panel could mimic the route. The extra target draws gaze away from the preview. |

## Stop and reset

Require good quality and a known lid state at every sample. Only measured closure of both eyes during the blink sequence permits missing gaze. Never infer closure from dropout. Cancel on invalid or missing input, non-increasing sample times or a gap over 50 ms since arming or the last sample. Use one monotonic clock. Never bridge gaps.

Cancel on any sequence violation, manual cancel, focus loss, preview change or removal, repeat arm or expiry. Cancel wins ties, including at four seconds. One match or cancellation clears all timers and disarms. Require a fresh preview and arm marker to retry.

In later replay without intended confirmations, count each match as a false trigger. Track armed time, attempts and cancellations by cause separately. Dropout gives no evidence of correct rejection.
