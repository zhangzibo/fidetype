# Independent electrode quality assessment

Draft for the four-second Hyser recording. Freeze this protocol before
review. Keep the review separate from the detector and its reports.
No labels or measurements are included here.

## Coordinator

1. Verify the three source hashes in `validate.py`. Use only the raw
   recording and its header for display. Do not expose the repository,
   gesture labels, detector settings, flags or prior findings to reviewers.
2. Generate all 1,024 channel-seconds. Column means the zero-based WFDB
   column before grid reordering. Second s starts at sample 2,048 × s and
   ends just before 2,048 × (s + 1). Keep the key to each view private.
3. Randomize the view order independently for two qualified reviewers.
   Keep a local record of the permutation, display settings and source hashes.
   Give each reviewer a neutral view ID, the raw trace with time and amplitude
   scales, and simultaneous traces from the same grid for context. Allow zoom.
   Use no filtering, common reference or automatic quality overlays.

## Reviewer instructions

Judge only the target trace. Mark it **poor** for clear recording defects
such as dropout, clipping or isolated electrode jumps. Mark it **clean**
if the full trace is interpretable and there is no visible recording defect.
Use **unknown** for ambiguity, including uncertainty between a movement
and a recording defect. Quiet muscle activity alone is insufficient to
identify dropout. Submit one label per view before seeing the other review.

## Lock and score

Require complete, independent assessments and a documented check that
neither reviewer saw detector results. Stop on broken blinding or missing,
duplicate or mismatched views. Preserve the original ratings locally.
Retain agreed clean and poor labels. Set every other cell to unknown.
Record disagreement counts separately. Freeze the resulting JSON and its
SHA-256 before scoring.

Use the input format in [score_clean.py](score_clean.py). Set
`protocol_sha256` to the SHA-256 of the exact protocol bytes supplied,
including any frozen display instructions. Set `blinded` only after verification.
Run the scorer with the recording folder and private JSON path, in that order.
Report the number of flagged agreed-clean cells divided by all agreed-clean
cells, alongside counts for poor, unknown and disagreement. With no agreed-clean
cells the rate is undefined. This describes one recording during startup.
Do not treat adjacent electrodes or seconds as independent observations.
