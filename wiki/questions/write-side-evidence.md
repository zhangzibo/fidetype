---
title: What does write-side BCI evidence establish for mood and memory?
type: question
tags: [bci, memory, affect, evidence]
sources: [responsive-dbs-depression, depression-dbs-sham, hippocampal-encoding, hippocampal-category-recall, closed-loop-word-recall, memory-recall-tbi, ram-programme, eeg-affect-leakage, amygdala-neurofeedback, affective-feedback-control]
updated: 2026-12-16
---

# What does write-side BCI evidence establish for mood and memory?

> **Our take:** The clearest repeated finding is a short-term advantage on a word-list task. None of these comparisons establishes durable restoration of everyday memory or reliable mood control for a new person.

This is a targeted human literature review for [P16-01](roadmap-standard.md#p16-01-literature-review-write-side-bci-for-mood-and-memory), after the first three core experiments. [D-35](decision-queue.md) retains this note. Affect decoding and closed-loop design remain parked. The review covers published task outcomes and clinical comparisons. It gives no treatment guidance.

## How to read the verdicts

“Works” means a controlled comparison showed an advantage for the named endpoint. “Does not work” means the specified approach failed the stated use in the evidence reviewed. “Unknown” covers inadequate controls, conflicting results and untested transfers. A nonsignificant comparison alone cannot establish equivalence. Participant counts refer to people unless specified. This is a targeted selection, without systematic screening or pooled estimates.

| Question | Method, controls and replication | Verdict for this question |
|---|---|---|
| Does responsive deep brain stimulation (DBS) improve depression beyond sham? | A personal neural marker triggered feedback in [one case](../sources/responsive-dbs-depression.md). The depression score fell from 33 to 14 in 12 days. There was no randomized chronic comparator. A [different DBS trial](../sources/depression-dbs-sham.md) found 12/60 active and 5/30 sham responses. It also reported serious device or surgery events. | **Unknown.** The case demonstrates feasibility. The larger study tested conventional DBS and cannot replicate or refute the personalized loop. |
| Can a hippocampal prosthesis improve visual memory on a laboratory task? | [Model-based encoding](../sources/hippocampal-encoding.md) used random and unstimulated trials in eight people. Seven did matching and six did recognition, with overlap. A [related-team extension](../sources/hippocampal-category-recall.md) enrolled 14 and changed the model. | **Works** for the original task comparison. Reliable benefit for specific content is **unknown**. The extension found gains and losses across categories. |
| Does feedback tied to predicted poor encoding improve word recall? | The [25-person study](../sources/closed-loop-word-recall.md) compared matched unstimulated items and other sites. Relative recall probability increased 15% in the lateral temporal comparison. A [related study of eight people](../sources/memory-recall-tbi.md) with brain injury found 25.2% versus 21.1% recall on paired lists. | **Works** for short-term list recall in these epilepsy monitoring cohorts. The second result is a 4.1 percentage-point difference. Independent replication in everyday settings remains **unknown**. |
| Has the DARPA Restoring Active Memory programme demonstrated durable restoration after injury? | [Programme goals and evidence](../sources/ram-programme.md) span different teams and endpoints. The eight-person visual study and 25-person word study have distinct controls. The agency summary supplies no additional cohort. | **Unknown.** Neither the programme goal nor repeated reporting of a task gain establishes lasting functional benefit. |
| Does pooled-window EEG performance carry over to an unseen person? | [Three datasets](../sources/eeg-affect-leakage.md) (32, 23 and 123 people) compared participant overlap with held-out people and a no-EEG predictor. On DEAP, valence AUC fell from 0.769 to 0.558. The cross-dataset check comes from one analysis. | **Does not work** as a way to estimate new-person performance for that pipeline. General affect detection with bounded errors remains **unknown**. Video ratings are self-reports. |
| Is the mood benefit of real-time fMRI neurofeedback specific to the region providing feedback? | People saw feedback about their own activity. One [double-blind trial](../sources/amygdala-neurofeedback.md) randomized 36 and observed 12 versus 2 symptom responses at one week. A [separate active-control trial](../sources/affective-feedback-control.md) randomized 43 and found no clear week-12 difference among 32 completers. | **Unknown.** The second comparison changed population, target and follow-up. Neither result establishes a general effect of automatic stimulation. |

> **Contradiction:** The [positive short-term feedback result](../sources/amygdala-neurofeedback.md) and [null active-control contrast](../sources/affective-feedback-control.md) lead to different conclusions about target specificity. The designs differ too much for a direct replication claim.

## Open questions

- [P16-02](roadmap-standard.md#p16-02-read-side-affect-decoding-on-public-datasets), parked. With permitted data, what accuracy, abstention and wrong-label rates survive new-person splits and null controls? How much do stimulus identity and self-report noise explain?
- [P16-03](roadmap-standard.md#p16-03-ethics-and-safety-page-for-write-side-bci). How would changing consent, agency, coercion, dual use, neural privacy and regulatory oversight constrain any future work? What independent safeguards would be prerequisites?
- [P16-04](roadmap-standard.md#p16-04-design-study-closed-loop-detect-state--stimulate--verify), parked. Which offline error bounds could survive feedback and drift? What independent evidence would distinguish a real benefit from a change in the detector's own signal?
