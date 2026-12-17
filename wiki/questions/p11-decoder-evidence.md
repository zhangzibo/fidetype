---
title: Which decoder results meet the P11 research criteria?
type: question
tags: [decoding, llm, grounding, emg, meg]
sources: [emg2qwerty, brain2qwerty-v2]
updated: 2026-12-16
---

# Which decoder results meet the P11 research criteria?

The [P11 deliverables](roadmap-standard.md#p11-research-track-in-parallel) retain the wording introduced in [the original roadmap](https://github.com/zhangzibo/fidetype/blob/3601e73f/wiki/questions/roadmap-standard.md#p11-research-track-in-parallel). The [original tracker](https://github.com/zhangzibo/fidetype/blob/3601e73f/wiki/progress/tracker.json) gives the item names. Neither item has a separate numerical acceptance rule.

## P11-03 · Can the language model commit without neural evidence?

The criterion is “an LM that helps but cannot commit text without neural evidence.” The [T15 implementation and control audit](../../experiments/2026-11-17-f2-m4-13/notes-2026-12-16-llm-evidence.md) separates three findings.

| Question | Evidence on 701 held-out sentences from one participant |
|---|---|
| Does a large language model help? | Yes. Qwen rescored existing candidates. Word error rate fell from 0.1827 for the n-gram baseline to 0.1617 with rescoring alone and 0.1609 with grounding after the [ordering correction](../../experiments/2026-11-19-p15-22-llm-learned/results.md#addendum-2026-11-19-p15-27-check-of-the-9-trial-top-1-difference-gap-94). |
| Can the model issue a commit on its own? | The [joint guard](../../experiments/2026-11-17-f2-m4-13/results.md#part-b-p15-06-on-m4-13-held-out-val_eval-701) checks the proposed text against the current frames before committing. It committed 36 times, with two errors, one fluent. The [control card](../../benchmark/results/halluc-v0.2/b2t25-t15-val-eval--m4-13-p15-06-B1_rescore_G--llm.card.json) records zero commits on 300 null, 300 scrambled and 701 swapped inputs. |
| Does passing the historical checks require informative neural input? | Relative scores can tie on completely uniform frames. The generated example in the audit passes both historical grounding checks. It does not test the whole decoder. The controls measure rates on specific inputs. They cannot establish impossibility. |

The new [strict option and example](../../experiments/2026-11-17-f2-m4-13/notes-2026-12-16-llm-evidence.md#opt-in-positive-acoustic-evidence) require a unique aligned acoustic peak for every lexical label occurrence. [Generated public API tests](../../tests/test_strict_acoustic_evidence.py) check that the LM can resolve a supported homophone but cannot override missing support. Historical guards keep their original behavior.

> **Our take:** This implements a measurable requirement on decoder scores. The benefit of the strict configuration on recorded signals has not been measured. The scores alone cannot establish that the underlying signal caused the prediction. Keep the historical estimates separate from any evaluation of the new rule.

The [learned confidence study](../../experiments/2026-11-19-p15-22-llm-learned/results.md) separately reports 4.91 versus 2.64 safe WPM under version 0.1. Its learned arm made 196 commits, including 13 wrong and five fluent wrong. It used candidate grounding. The 36-commit joint guard's fluent-error bound does not apply to it. The [replication](../../experiments/2026-11-19-p15-26-replication/results.md) found no clear gain over learned n-gram confidence on T12.

## P11-02 · Was cross-subject pretraining followed by per-user fine-tuning?

| Modality | Evidence |
|---|---|
| Wrist EMG | Yes. The [split](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md) used 100 generic training users and eight separate users. The [personal training stage](../../experiments/2026-11-16-p11-01-emg-decoder/train.py) initialized each fit from the best generic checkpoint. [Mean test character error rate](../../experiments/2026-11-16-p11-01-emg-decoder/results.md) fell from 53.52% to 15.09%. All eight improved. Training each user from scratch was not tested in that comparison. |
| MEG | [M1-C](../../experiments/2026-11-08-m1c-decoder-aux/results.md) first trained on keystrokes, then added the CTC objective in a shared model. [M1-09](../../experiments/2026-11-11-m1-09-async-full/results.md) reports a participant-specific affine layer and a mean over 19 participants. Neither report documents a separate fine-tuning run per user from a cross-subject checkpoint. [M1-B](../../experiments/2026-11-08-m1b-decoder/results.md) lists that sequence as future work. |

> **Our take:** Keep P11-02 open for MEG. To verify that deliverable, link the shared checkpoint, the per-user updates and evaluation on separate examples. The roadmap specifies both modalities and sets no minimum improvement.

The phase-level eWPM comparison is separate. For example, the [T12 track guard](../../experiments/2026-11-16-p6-02-scorer/results.md) reported 6.36 eWPM versus 4.00 for gaze typing. Its safe WPM was 0.48. Neither metric establishes the two item-specific requirements.
