# G4.1.3 | Accidental eye gesture matches during natural viewing

Pre-registration, 2026-12-21. Commit this plan and [freeze.json](freeze.json) together and pass independent review before reading participant samples. Prior exposure is limited to release documentation, archive structure and header metadata. No signal inspection, fitting, threshold search or outcome labels.

## Question and scope

How often would the [three fixed patterns](../../wiki/questions/ghost-confirm-gestures.md) match during browsing with simulated opportunities to confirm? Treat all matches as accidental **under a no-confirmation replay assumption**. There is no recorded prompt, arm, intent or verified blink label. This estimates pattern frequency under a specified schedule. It cannot measure deliberate success, prove accidental authorization risk in use or establish a safe action policy. No live event or execution.

## Frozen inputs

Use [MCFW-Gaze v1](https://zenodo.org/records/18725479), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with the [ETRA paper](https://doi.org/10.1145/3797246.3806660) and [dataset note](../../wiki/questions/ghost-confirm-eye-data.md). Verify the pinned document hashes and archive MD5 before scoring. Keep the archive private. Read only the three named TSV tasks from each of 15 folders. Require 45 unique members and intact CRCs. Do not use demographics, password or authentication tasks, images, screen content or other recordings.

The supplied header from one eligible file gives the following tab-separated fields. Require `device_time_stamp` in integer microseconds. For each prefix `left_` and `right_` use `gaze_point_on_display_area_x`, `gaze_point_on_display_area_y`, `gaze_point_valid`, `gaze_point_available`, `eye_openness_diameter`, `eye_openness_valid` and `eye_openness_available`. Ignore unrelated columns. Only true or numeric one means a good flag. Accept case-insensitive booleans and trim whitespace. Blanks, unknown flags and nonnumeric measurements are unusable. Never substitute pupil size or another clock.

Missing lid fields trigger the fallback below. Duplicate required fields, missing gaze fields, ambiguous units or unparseable timestamps invalidate replay. Read in file order without sorting or deduplication. Require strictly increasing times, at least one complete cycle per recording and a median interval between 7,000 and 10,000 microseconds inclusive, a structural check on nominal 120 Hz timing. Do not fill missing samples.

## Markers and control

Use integer microseconds after timestamp conversion. Set time zero to the first device sample of each file. End at the earlier of its last timestamp and 600 seconds. Never join files. For integer j ≥ 0, schedule a fresh simulated preview at 5j seconds, arm one second later and expire four seconds after arming. Include only cycles whose expiry is at or before the end. Report recording span used, discarded tail time and cycle count. No attempt selection by gaze, quality or outcome. No manual inputs, focus changes or overlapping previews are simulated.

Replay every candidate on identical markers. As a timing sensitivity control, repeat with previews at 2.5 + 5j seconds under the same end rule. Keep control counts and exposures separate. Never pool the overlapping schedules or select the better one.

## Sample states and fallback

A valid gaze sample needs both eyes' available, valid, finite display coordinates, each in [0, 1] on both axes. Use the arithmetic mean of the two points. No clipping, smoothing, pupil inference or interpolation. Use the upper-left origin. A and B share y in `[0.40, 0.60)`. A has x in `[0.45, 0.55)`, B has x in `[0.75, 0.85)` and N is the remaining screen.

For the original tracks require valid, available, finite, nonnegative openness in millimetres for each eye. Both above 1.0 mm means open and requires valid gaze. Both at or below 1.0 mm means closed (C). This threshold is a design choice for measured closure, without physiological validation. Disagreement or invalid openness is unknown. Only a C in the double blink's closure states permits missing gaze. Unknown always cancels. Missing gaze or pupil alone never means C.

Always run two separate **gaze-only proxies** for dwell and return. Require the same binocular gaze checks, ignore lid fields entirely and never infer open eyes. Use the same geometry, clocks and sequence rules. If either lid stream lacks its required fields or has fewer than two distinct usable values across the selected files, run only the proxies. Mark all original tracks unassessable. Report scheduled opportunities and the reason, with null original match counts, exposures and rates. Never substitute a proxy for the original or invent a blink proxy. Treat a constant or entirely missing lid stream within a file as unknown throughout that file. Partial loss cancels affected attempts and remains in coverage accounting.

## One-shot sequence rules

Start disarmed. At arm time discard prior state. Use only samples in `[arm, expiry)`. The initial sample must be N. Stay in N for at least 200 ms then enter A. Time each continuous run from its entry sample until the next state's entry sample. Minimum and maximum durations are inclusive. In the final A state match on the earliest sample still in A at or beyond its minimum. Leaving at that instant does not match.

| Track | From entry into A |
|---|---|
| Dwell | A ≥1,200 ms |
| Double blink | A ≥300 ms → C 100–350 ms → A 150–500 ms → C 100–350 ms → A ≥300 ms |
| Return | A ≥300 ms → B ≥300 ms → A ≥400 ms. Each crossing can be direct or include one continuous N run ≤400 ms. No backtracking. |

Cancel at the earliest failure. For ties use expiry, external cancel, gap, invalid input, sequence violation, then match. An external cancel includes focus loss, a changed or hidden preview or another arm marker. A wait longer than 50 ms for the initial or next sample cancels at the first microsecond over that limit, even during silence. Exactly 50 ms is allowed. Cancel on unexpected states, early transitions or the first sample exceeding a maximum without restarting. A non-increasing timestamp cancels the attempt and fails the clock check. A match or cancellation immediately disarms until a new preview and arm. Count one terminal outcome per scheduled attempt, including attempts without samples.

## Exposure and assessability

For each track and schedule let K be the number of scheduled attempts. The budget is 5K seconds of replay including preview time and 4K seconds of nominal arm windows. Both include early cancellations, matches and time spent disarmed. Neither is observed armed exposure.

- Measure signal coverage independently of the response to a gesture. Across the full scheduled arm windows sum the intervals between consecutive usable samples within the same window, no more than 50 ms apart. Use valid gaze for proxies. For original tracks count open with valid gaze or measured bilateral C. Missing lid streams contribute no usable duration. Divide by 4K seconds. This quality check cannot make an illegal C transition legal.
- Measure valid armed seconds V only while the attempt is active. Sum the same consecutive intervals through a match or an observed sequence violation, including the terminal sample if usable. A C without gaze is usable here only if it is a permitted double blink closure. Exclude time before the first sample, intervals touching bad input, any gap over 50 ms, extrapolation to timeout and all time after termination. An immediate cancellation contributes zero. Never give four seconds of credit for a canceled attempt.
- Require positive K and V and at least 50% signal coverage for each reported rate group. For original tracks require at least 50% of scheduled arm time in intervals with valid open gaze at both ends. For double blink check for observable closure independently of A, B, markers and matches. Within each reporting group scan the full capped files, ignoring target position. Look for a run of C lasting 100–350 ms directly between two valid open gaze samples with no gap over 50 ms. Require at least one such run in each of five or more distinct people. Otherwise mark double blink unassessable. A failed closure check suppresses blink matches, rates and intervals. Report aggregate coverage and gate outcomes even on failure. These are fixed feasibility choices. They do not validate a blink detector.

## Estimates, controls and uncertainty

The main estimate pools attempts over all three tasks on the unshifted schedule. Also report each task separately and the shifted pooled control. Apply coverage checks to each group independently. For each track with adequate measurements give K, number of matches M, cancellations by terminal reason including expiry, signal coverage, nominal seconds, V and the number of contributing people. Require M plus all cancellations to equal K. Report ratios of sums, without averaging file rates.

| Quantity | Definition |
|---|---|
| Primary matches per scheduled replay hour | 3,600 M / (5K) |
| Unconditional matches per scheduled attempt | M / K, including all early stops in K |
| Matches per valid armed hour | 3,600 M / V, a duration diagnostic affected by early stopping |
| Attempt outcomes | Count and fraction of K for each cancellation reason |

Keep M and K together for later fixed-budget calculations. These are descriptive replay frequencies. Do not condition on completing a sequence or treat cancellation as a verified correct rejection.

**Complementary suppression.** For each track, check the three tasks, the main pool and the shifted pool before publication. If any one group fails, withhold outcomes for **all five groups of that track**, even a pooled zero. Publish only schedule totals, signal coverage independent of stopping, measurement availability and gate status. Withhold M, cancellations, V, outcome-dependent contributor counts, rates, intervals, resamples and any totals or contrasts that could recover them. Apply this rule to every output, including summaries and logs. Missing lids withhold all original tracks. Assess each gaze-only proxy separately. Never report an unobservable blink as zero.

For uncertainty, sort the 15 folder keys lexically. Use one NumPy `default_rng(413)` draw of integer indices in [0, 15) with shape (10000, 15). Resample people with replacement, keeping all their files together. Reuse the same indices across tasks, schedules and tracks. For assessable groups recompute the three ratios from resampled totals without reapplying coverage gates. Give linear 2.5th and 97.5th percentiles. If any resampled denominator is zero, mark that interval undefined. Never replace a zero denominator by one. With zero observed matches report zero only for assessable rates. Label the degenerate bootstrap uninformative and give no finite bootstrap upper limit. No significance test, comparative ranking or safety pass threshold.

## Stop rules and evidence

Stop as invalid on input or hash mismatch, malformed structure or clock, inconsistent accounting, nonfinite derived results or failed implementation checks. Distinguish invalid replay from insufficient measurement and from an assessable negative observation. No tuning after inspection. Record a dated, committed amendment before changing the protocol and preserve the original outcome.

Before scoring use generated traces to test exact region and timing edges, initial dwell, both permitted crossings, repeated matches, cancellation ties, gaps, unavailable lids, unilateral closure, absent gaze, empty windows, schedule offsets, exposure arithmetic and paired resampling. Test one failed task with both zero and nonzero pooled matches and check that no complementary outcome escapes. Disarmed replay must always yield no matches. Check an independent tally against the implementation. Publish only aggregates, code and input hashes, environment versions, deviations and review. Keep identifiers, sample streams and attempt histories outside Git.
