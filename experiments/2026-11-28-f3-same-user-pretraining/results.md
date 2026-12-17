---
title: Time-ordered same-user pretraining results (Plan A)
type: experiment-results
task: P15-68
updated: 2026-12-03
---

# Plan A results

At **12 sentences per session** on fresh track F, pretraining on correctly labelled earlier sessions reduced mean test character error rate (CER) from **0.6227 to 0.2318**. The paired reduction was **0.3910** (95% CI **[0.3551, 0.4251]**), with improvement on all five target seeds. The pipeline label-derangement and time-shuffle controls passed. Pretraining with deranged source labels performed worse than training from scratch, and the standard target-label control passed. The prespecified primary outcome is **`P-own-labels` (HA1 met)**. [Plan, §§8–9](plan.md) · [Aggregate results](results/summary.json)

**HA2 was not met.** At 3 sentences per session, P led R on both tracks, but the pipeline control failed on both. **HA3 was met.** Reused track O yielded `O-win`, with valid wins at 12 and 24 sentences per session. The primary and secondary outcomes agree (`agree = true`). Only track F supplies the primary result. [Plan, §§2, 4, 9](plan.md) · [Aggregate results](results/summary.json)

## Run and evidence

R trained from scratch. P and PD transferred the trunk, LayerNorm and head from same-user source sessions strictly earlier than the first test session on their track. Both saw the same source neural data and text set. PD used deranged source signal-to-text pairings. Each target run jointly trained on the first 3, 12 or 24 sentences from each of all five target sessions. The last 10 sentences from each session were held out for test. The source pretraining is time-ordered. The joint fine-tuning makes this a retrospective evaluation on held-out sentences from sessions that also contribute training data. The metric is pooled test CER per seed over 50 sentences in five sessions, at the final step with greedy CTC decoding. The table averages those CERs over target seeds 30–34. Track F used 15 source sessions with 539 trials. Track O used four with 162 trials. The role gate records zero source trials removed for exact test-text matches on either track. It records one exact target train/test text match at O/24 and zero elsewhere. The amendment specified that this match would be counted and kept. [Plan, §§4–8](plan.md) · [Amendment 1, items 2, 8–10](amendment-1.md) · [Committed session roles](results/session_roles.json)

The queue recorded exit 4 at the planned gate, then exit 0 on 2026-12-03. The runner log confirms both committed gates (`77a2078` for roles, `669477a` for pretraining) and `ALL DONE`. All four pretraining runs reached 10,000 steps and passed S2. The pretraining records in the summary match the committed gate, including the checkpoint digests. All 150 scheduled target runs and 30 conditional C2 reruns completed. All passed S2 on the first attempt, so no S3 re-seeds or S4 instability flags applied. The run took 15.982 GPU wall hours, with 6.318 attributed to F and 9.664 to O. It stayed within the 8-hour F cap and the 20-hour total cap. [Plan, §§7, 11–12](plan.md) · [Amendment 1, items 4, 7, 11, 13](amendment-1.md) · [Committed pretraining gate](results/pretrain.json) · [Aggregate results](results/summary.json)

## Prespecified comparisons

Each difference is CER of the second arm minus CER of the first. A positive difference favors the first arm. The plan requires a 95% CI wholly above zero and at least four of five positive seed differences for `WIN`. `NEG` uses the reverse rule. A CI wholly inside (−0.03, +0.03) gives `NULL` if neither directional rule applies. All other comparisons give `INC`. The intervals are the runner's 10,000-resample paired bootstrap over target seeds and sentences. The reported differences, seed counts and verdicts were checked against the aggregate rows. [Plan, §8](plan.md) · [Aggregate results](results/summary.json)

| Track / budget | Mean CER R / P / PD | P vs R, mean [95% CI] | P vs PD, mean [95% CI] | PD vs R, mean [95% CI] |
|---|---:|---|---|---|
| F / 3 | 0.8950 / 0.8037 / 0.8950 | `WIN` +0.0913 [+0.0707, +0.1138] | `WIN` +0.0913 [+0.0564, +0.1307] | `INC` 0.0000 [−0.0348, +0.0285] |
| **F / 12** | **0.6227 / 0.2318 / 0.8854** | **`WIN` +0.3910 [+0.3551, +0.4251]** | `WIN` +0.6537 [+0.6087, +0.7000] | `NEG` −0.2627 [−0.3228, −0.2129] |
| O / 3 | 0.8245 / 0.7718 / 0.8934 | `WIN` +0.0527 [+0.0187, +0.0827] | `WIN` +0.1215 [+0.0707, +0.1713] | `NEG` −0.0689 [−0.1197, −0.0235] |
| O / 12 | 0.7390 / 0.3396 / 0.7945 | `WIN` +0.3994 [+0.3690, +0.4280] | `WIN` +0.4549 [+0.4159, +0.4924] | `NEG` −0.0555 [−0.0763, −0.0365] |
| O / 24 | 0.3951 / 0.1986 / 0.7851 | `WIN` +0.1965 [+0.1659, +0.2259] | `WIN` +0.5865 [+0.5695, +0.6052] | `NEG` −0.3900 [−0.4347, −0.3494] |

All directional verdicts have five of five seeds in the stated direction, except P vs R at O/3, which has four. At F/12, the five P vs R reductions ranged from 0.3347 to 0.4386. For PD vs R at F/3 the interval crosses zero and extends below −0.03, so `INC` leaves open a meaningful loss. The older P15-54 rule, reported for continuity, requires gains on all five seeds and positive per-seed sentence CIs on at least four. P vs R met that rule in F/3, F/12, O/12 and O/24. O/3 had four positive per-seed CIs but failed the all-seed gain requirement. PD vs R met the older rule in zero cells. [Plan, §8](plan.md) · [Amendment 1, item 12](amendment-1.md) · [Aggregate results](results/summary.json)

## Controls and labels

C2 requires deranged test CER of at least `max(0.75, normal CER + 0.10)` on every seed. If the first run is within 0.03 of that threshold, the mean of three and at least two of the three runs must meet it. PD-d was rerun if either reference triggered that rule. Each control applied the three-run rule against its own reference where triggered. C2*(P) uses PD-d against P, so both source and target labels in the control are deranged. Standard C2(P) keeps the correctly pretrained checkpoint and deranges only target labels. C1 requires time-shuffled test CER of at least 0.85 wherever normal CER is at most 0.70. [Plan, §§6, 8–9](plan.md) · [Amendment 1, items 3, 5](amendment-1.md)

| Track / budget | C2(R) | C2(P) | C2*(P) | C2(PD) | C1(P), passed / eligible | P label | PD label | R qualifier |
|---|---:|---:|---:|---:|---:|---|---|---|
| F / 3 | 0/5 | 0/5 | 2/5 | 0/5 | 0 eligible | `P-invalid-win` | `inconclusive-noread` | `R-no-read` |
| **F / 12** | **5/5** | **5/5** | **5/5** | 0/5 | **5/5** | **`P-own-labels`** | `neg` | `R-reads` |
| O / 3 | 0/5 | 0/5 | 3/5 | 0/5 | 0 eligible | `P-invalid-win` | `neg` | `R-no-read` |
| O / 12 | 5/5 | 5/5 | 5/5 | 0/5 | 5/5 | `P-own-labels` | `neg` | `R-reads` |
| O / 24 | 5/5 | 5/5 | 5/5 | 0/5 | 5/5 | `P-own-labels` | `neg` | `R-reads` |

C1(PD) had zero eligible runs in all five cells. At F/12, P's shuffled CER ranged from 0.8530 to 0.8761, with the lowest result 0.0030 above the C1 threshold. Pipeline CER ranged from 0.8787 to 0.9229 against a threshold of 0.7500 on every seed. Standard C2(P) passed on all five seeds, including the three seeds that triggered extra runs. The smallest standard C2(P) margin was 0.0210. The C2 thresholds, rerun triggers, pass counts and C1 decisions were checked against the run aggregates. [Aggregate results](results/summary.json)

HA4 and HA5 held in all three valid cells. In this recipe, the comparisons with PD support the role of correct source labels. The standard C2(P) results support dependence on correct target labels as well. At budget 3, the pipeline missed the threshold on three seeds on F and two on O. R and P also failed their standard C2 checks on every seed there. Lower CER at this budget did not establish a valid decoding gain under the prespecified rule. [Aggregate results](results/summary.json)

## Descriptive results and limits

See the [follow-up on the drift trigger and pretraining seed](results/notes-2026-12-16-drift-and-seed.md) for the scope of the fixed-checkpoint result.

On F/12, P had lower seed-mean CER in each session. Its CER ranged from 0.2026 to 0.2484 and showed no monotonic pattern over the five lags. Its mean word error rate (WER) was 0.7303, compared with 0.9967 for R and 1.4013 for PD. WER remains high even in the primary win. [Aggregate results](results/summary.json)

| Days since last source session, F/12 | R CER / WER | P CER / WER | PD CER / WER |
|---:|---:|---:|---:|
| 2 | 0.6309 / 0.9973 | 0.2437 / 0.7507 | 0.8423 / 1.3370 |
| 7 | 0.6259 / 1.0310 | 0.2484 / 0.7759 | 0.9654 / 1.6379 |
| 9 | 0.6267 / 0.9877 | 0.2345 / 0.7580 | 0.7963 / 1.1160 |
| 44 | 0.6195 / 0.9914 | 0.2026 / 0.6686 | 0.9230 / 1.4229 |
| 126 | 0.6088 / 0.9761 | 0.2292 / 0.6985 | 0.9267 / 1.4925 |

On the reused sessions, time-ordered P CER at budgets 3, 12 and 24 was 0.7718, 0.3396 and 0.1986. The earlier P15-54 values on those sessions were 0.7822, 0.2947 and 0.1879. This is descriptive. The earlier run used different seeds and 312 source trials, mostly from later sessions. Track O used 162 earlier source trials. Time order and source-pool size changed together. The earlier test look motivated the follow-up, so `O-win` carries multiple-looks risk. Budget 24 has evidence only on reused sessions, with the one retained text match. F and O also differ in session timing and source-pool size. [Plan, §§4, 10, 13](plan.md) · [Aggregate results](results/summary.json)

The bootstrap quantifies variation over the specified target seeds and sentences on fixed data. Five target seeds reuse the same train and test pools and one pretrained checkpoint per arm and track. The interval gives no estimate of variation across pretraining seeds, independently sampled sessions or people. The aggregate file allows a check of the decision rules against the reported intervals. Recomputing the intervals would require per-sentence inputs. The study covers one participant, one attempted-handwriting task, fixed training schedules and greedy decoding without a language model. It supports earlier-session calibration as a candidate at the tested budget. It does not measure generalization to other users, a drift rate, or FALCON leaderboard performance. [Plan, §§4, 7–8, 13](plan.md) · [Aggregate results](results/summary.json)

## Publication check

The untracked `results/summary.json` and the completed run's derived `summary.json` have the same SHA-256, `a256d551d313a3625bb0c46f8a48eecc9adbd0336ad50679cebb6b837787c69b`. The derived check used only that file's hash, completion marker presence and the Plan A log entries for the gates and exit. [Aggregate results](results/summary.json)

**The checked summary is suitable for publication under AGENTS.** The recursive key and string check found aggregate metrics, training diagnostics, experiment run labels and seeds, the already committed dataset session dates and roles, a run timestamp and four checkpoint SHA-256 digests. The session dates key session-level aggregates and can be linked to the public dataset. The summary omits direct participant identifiers, raw recordings, participant-level source records, trial-level data, sentence texts or predictions, model weights, personal details, email addresses, personalized local paths or secrets. [Committed session roles](results/session_roles.json) · [Aggregate results](results/summary.json)
