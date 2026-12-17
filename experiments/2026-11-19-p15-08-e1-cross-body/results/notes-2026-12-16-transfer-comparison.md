# What transfers to a new user or a new sensor?

2026-12-16 · Retrospective comparison of public records at `0389a246`. No new fits or scores.

**[P15-09](../../../wiki/questions/roadmap-standard.md#p15-09-new-modality-benchmark-and-reverse-transfer) remains open.** There is a public held-out-user baseline and a separate experiment with fixed minutes on a new modality. They cannot isolate the effect of changing sensors. The [version 0.2 splits](../../../src/fidetype/benchmark/splits/tracks-v0.2/) and [cards](../../../benchmark/results/v0.2/) do not supply paired target-minute tracks for both questions. I found no committed E1b result from a Willett plus T15 initialization adapted to KT-sEMG or one emg2qwerty user.

CER is character error rate, lower is better. Compare arms within a row or a matched budget. The tasks, targets and readouts differ across studies.

## New user, same modality

| Training and test | Baseline result | What changes |
|---|---|---|
| Toronto sEMG, [four participant folds](../../../benchmark/results/v0.2/toronto-semg__cnn-xsubject__always-commit.json) versus [cross-session](../../../benchmark/results/v0.2/toronto-semg__cnn-xsession__always-commit.json). CNN and character 6-gram, 551 composed sentences each. | Held-out user CER 0.4790 versus 0.3977 across days. | The [fold model](../../2026-11-11-emg-toronto/results.md) trains on both days of other people with zero target-user recordings. The day-transfer model trains on day one of all 19 people. Both the people and training days change. These are isolated presses assembled into sentences. |
| [emg2qwerty](../../2026-11-16-p11-01-emg-decoder/plan.md), generic training on 1,036 sessions of 100 people, then personal fitting on 67 earlier sessions across eight other users. | [Mean user CER](../../2026-11-16-p11-01-emg-decoder/results.md) without an LM fell from 53.52% to 15.09% on the last two sessions per user. | Same wrist sensors. Generic checkpoint selection already used the eight users' validation sessions. Personal training adds 6–14 sessions each. This is neither unseen-user selection nor a common minute budget. |

Toronto uses CC BY 4.0 recordings. The emg2qwerty results are research only (CC BY-NC-SA 4.0). Neither experiment initializes an EMG decoder from implants.

## New modality and new person together

The [E1a plan](../plan.md) adapts to attempted handwriting by T5, with 781 pool sentences, 106 validation sentences and 80 last-block test sentences. Seeds 0 and 1 determine both the training subset and optimization. Each arm gets the same subset within a seed, a new input layer and greedy CTC decoding. The budget is the first prefix of a seeded sentence order reaching the requested writing time. It excludes pretraining.

R starts from scratch on CC0 handwriting. T uses synthetic signals rendered from emg2qwerty keys and timing. E transfers the generic wrist-EMG trunk and character head. S permutes weights inside E's tensors. **T, E and S are research only**, including T despite its synthetic inputs. E versus T compares source representations with a shared key vocabulary. Neither arm holds the source people and target person constant across sensors.

| Target minutes | Training sentences, seeds 0 / 1 | R | T | E | S | E versus T, with person and modality changing together |
|---|---:|---:|---:|---:|---:|---|
| 3 | 4 / 5 | 0.8648 | 0.9595 | 0.9565 | 0.9186 | Gain exceeds seed spread only |
| 10 | 14 / 16 | 1.3273 | 0.8633 | 0.8841 | 0.9215 | T lower |
| 30 | 47 / 47 | 0.8508 | 0.7857 | 0.8121 | 1.0032 | T lower, label control failed |
| 100 | 147 / 160 | 0.8373 | 0.7773 | 0.7670 | 0.9188 | Gain exceeds seed spread only |
| All (506.0) | 781 / 781 | 0.6127 | 0.8045 | 0.3953 | 0.9247 | E lower at full data |

These are mean final-step CERs from [summary.json](summary.json), rounded after averaging. For [P15-08](../../../wiki/questions/roadmap-standard.md#p15-08-e1-cross-body-pretraining-on-willett-handwriting), the registered secondary rule compares mean CER(T) − CER(E) with the larger absolute two-seed gap of T and E. It passed at 3 minutes (0.00305 > 0.00261) and 100 minutes (0.01030 > 0.00290). Both paired 95% intervals include zero. The primary rule also required a positive interval and wins at two of 3, 10 and 30 minutes. It got **zero of three**. The [time-shuffle check](../results.md) passed on three applicable runs. At 30 minutes the label-deranged E run scored 0.836 against a required 0.909.

**P15-08 remains incomplete.** The secondary rule was evaluated. The minutes grid differs from the requested 10/25/50/100% grid, and the clean KT-sEMG initialization is missing. The [common LM follow-up with handwriting text blocked](../../2026-11-20-p15-38-e1-lm-willett-blocked/results.md) gave T minus E of −0.008, −0.037 and −0.020 at 3, 10 and 30 minutes. It reused the same person and sensor change. A null finding is allowed, but it cannot fill an absent arm.

## What later comparisons resolve

Here a positive gain is baseline CER minus transfer CER. C2 tests learning with deranged target labels. A failed control prevents a claim of signal use under that study's rule.

| Study and budget | Result | What remains confounded |
|---|---|---|
| [Budget-matched handwriting](../../2026-11-22-p15-41-more-seeds/results.md), five seeds | T minus E at 10 minutes was +0.038 [−0.004, 0.081] and at 30 minutes −0.002 [−0.034, 0.031]. [C2](../../2026-11-23-p15-43-c2-30min/results.md) passed on every seed at none of the three low budgets. | The recipe changed. The same EMG-to-T5 comparison still changes person, task and sensor. |
| [Tuned full-data handwriting](../../2026-11-23-f3-full-data-controls/results.md), five seeds | E+ beat T by 0.599 [0.558, 0.640]. The gain over R+ was 0.459 [−0.039, 0.957]. Three scratch fits stalled. The clean T15 speech initialization I did not beat R+. | Full data, different optimization stability. I changes person and task within implants, and replaces the head. The [plan](../../2026-11-23-f3-full-data-controls/plan.md) separates CC0 R+ and I from research-only E+ and T. K was not run. |
| [FALCON H2](../../2026-11-25-f3-small-data-falcon/results.md), 12 training sentences per session, three seeds | R 0.704, E 0.654, I 0.831. Neither transfer arm passed C2 on every seed at 12. | T5 remains the target. E changes person and modality and copies the head. I changes person and task and uses a fresh head. Source input layers differ. The [plan](../../2026-11-25-f3-small-data-falcon/plan.md) uses CC BY 4.0 H2 and CC0 T15 for I. E remains research only. |
| [Plan B](../../2026-11-28-f3-emg-vs-scratch-seeds/results.md), 12 per session | E gain −0.008 [−0.054, 0.037] on fresh sessions and +0.006 [−0.024, 0.041] on reused sessions. E failed C2 on 7/12 and 5/8 seeds respectively. | Same cross-person, cross-modality change. The [new session-specific EMG plan](../../2026-12-16-f3-session-emg/plan.md) goes in this same forward direction and supplies no score. |
| [Plan A](../../2026-11-28-f3-same-user-pretraining/results.md), fresh sessions, 12 per session | Earlier T5 handwriting versus scratch gained 0.3910 [0.3551, 0.4251] with valid controls. | Same user and modality, 15 earlier sessions and a fixed source checkpoint. The [fresh target sessions](../../2026-11-28-f3-same-user-pretraining/plan.md) differ from [Plan B's](../../2026-11-28-f3-emg-vs-scratch-seeds/plan.md). Subtracting these gains cannot estimate the cost of changing users. |

The FALCON comparisons use five target sessions with ten test sentences each. Twelve training sentences per session means 60 training sentences, with no common duration implied. These are local comparisons on held-in calibration files.

## Missing comparison

The [KT-sEMG baseline](../../../benchmark/results/v0.2/kt-semg__lda-oracle__always-commit.json) uses oracle key times and LDA on one typist across sessions. It is a reference, not a pretrained trunk. For E1b, compare a Willett plus T15 initialization with scratch on identical EMG training minutes and held-out trials. Separate the CC BY KT target from research-only emg2qwerty. Fix the target adaptation subsets, validation access, head initialization, readout, seeds and signal controls before scoring. A cross-user baseline within the same sensor family at the same budgets would help interpret the result. Without paired data from the same people across sensors, attribution to modality alone would still require assumptions.
