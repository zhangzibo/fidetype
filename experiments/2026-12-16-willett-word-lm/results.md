# P14-12 · Handwriting with a frozen word unigram [partial: 81/254]

2026-12-16. **The correction raised exact matches from 3 to 10 of 81.
Calibration refused the guard.** Both built-in null controls exceeded
the allowed commit count. No guard was returned.

## Decoder-only results

The [registered plan](plan.md) and [runner](run.py) at `fe095a94` used
the published real-time RNN probabilities. Only 81 of 254 test trials
have that output. The other 173 remain unscored. After refusal, the
same frozen 50,000-token unigram callback scored each condition at
temperature 1. No guard decisions enter this table.

| Input | Greedy exact | Corrected exact | Exact gains / losses | Greedy edits / characters (CER) | Corrected edits / characters (CER) |
|---|---:|---:|---:|---:|---:|
| Real | 3/81 (3.70%) | 10/81 (12.35%) | 7 / 0 | 252/3,144 (8.015%) | 214/3,144 (6.807%) |
| Shuffled rows | 0/81 (0.00%) | 0/81 (0.00%) | 0 / 0 | 2512/3,144 (79.898%) | 2514/3,144 (79.962%) |
| Uniform rows | 0/81 (0.00%) | 0/81 (0.00%) | 0 / 0 | 2977/3,144 (94.688%) | 2977/3,144 (94.688%) |

On real inputs the correction gained 8.64 percentage points in exact
accuracy and removed 38 character edits in total. Shuffling made the
correction two edits worse than greedy. Uniform input gave no change.
Both test controls preserve length and alter decoder output only.
They cannot establish what a decoder would do without neural input.

## Why calibration refused

The guard used 195 earlier closed-loop train and validation trials
(49 fit, 73 policy, 73 learn-then-test), seed 0, alpha 0.05 and delta 0.10.
The rejected candidate's sheet marked threshold 0.60 feasible with
2 commits and 0 wrong commits on the last 73 calibration trials.
That check concerns marginal wrong commits. It cannot establish precision
from two commits or guarantee transfer across sessions.

| Built-in calibration control | Candidate commits | Maximum allowed |
|---|---:|---:|
| Near-uniform frames | 256/300 | 15/300 |
| Shuffled frames | 123/300 | 15/300 |

These are separate calibration checks. Both failed, triggering
`NullControlError` (cause `commit`). The candidate was discarded without
retry. **Test actions, commit coverage, wrong-commit rate and error among
commits are unavailable** for all three conditions. Refusal gives no
evidence of zero test commits.

## Checks and scope

One isolated, single-thread CPU run exited successfully. All registered
input hashes, split checks and counts passed. Greedy reproduced 3/81
exact on real inputs and all three [P6-02 card](../../benchmark/results/v0.2/willett-hw__rnn-published__always-commit.json)
character error rates within 1e-10. The correction kept greedy word
boundaries and used external token frequencies. The external corpus may
overlap prompts. These descriptive results apply only to the previously
reported subset. The benchmark rankings remain unchanged.
