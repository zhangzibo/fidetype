---
title: Error-related potentials (ErrPs) and brain error signals
type: concept
tags: [errp, error-signals, eeg, ecog, intracortical, feedback, surprise, n400, f1, f2, faithful-decoding]
sources: [chavarriaga-2014-errp-review, schmidt-2012-errp-speller, spuler-2015-errp-continuous, milekovic-2013-ecog-error, hou-error-encoding, goldstein-2022-shared-computational-principles]
updated: 2026-12-13
---

# Error-related potentials (ErrPs) and brain error signals

An **error-related potential (ErrP)** is a brain response that appears when a person notices an error: their own, someone else's, or a machine's. A BCI can decode it in one trial and use it to **undo** the last output or to **learn** from it. The ErrP sources below are open access; local copies are in `references/papers/` (git-ignored) and in [`references/README.md`](../../references/README.md).

## Kinds of error signal
| Kind | When | Timing | Source |
|---|---|---|---|
| Error-related negativity (ERN) | after one's own wrong response | 50–100 ms after the response, fronto-central | Chavarriaga 2014, sec. 2 |
| Feedback-related negativity (FRN) | after feedback that shows a loss or an error | 200–300 ms after feedback | Chavarriaga 2014, sec. 2 |
| **Interaction ErrP** | when a BCI misreads the user's intent | difference wave at FCz: positive about 200 ms, negative about 250 ms, positive about 320 ms; source estimate in anterior cingulate cortex | Chavarriaga 2014, Fig. 2 |
| Interaction ErrP in a speller | wrong letter shown | Ne after 270 ms, larger Pe 350–450 ms after feedback | Schmidt 2012, Background |
| Execution vs outcome error | continuous control: the cursor does not follow, or the goal is missed | different waveforms and spectra | Spüler 2015; Milekovic 2013 |
| Speech motor cortex error signal | a speech BCI shows a wrong word | from about 250 ms; best 390–460 ms | [Hou 2025](../sources/hou-error-encoding.md), Fig. 1–2 |
| Word surprise (N400-like) | a heard word that the listener did not predict | increase about 400 ms after word onset | [Goldstein 2022](../sources/goldstein-2022-shared-computational-principles.md), Fig. 5 |

Surprise (the last row) is a comprehension prediction error, not an error of the user or the machine. We list it because it is the only one of these signals with large public natural-language data.

## Evidence for single-trial decoding
| Study | Recording, people | Task | Result |
|---|---|---|---|
| Ferrez & Millán 2008 (in Chavarriaga 2014, sec. 3) | EEG, 5 | motor-imagery cursor, discrete steps | about 80 % error vs correct |
| Schmidt, Blankertz, Treder 2012, *BMC Neurosci.* 13:19 | EEG 64 ch, 11 | gaze-independent Center Speller, online veto of the selected letter | single-trial **89.1 %** (AUC **0.90**) with a classifier trained on online data; **0.79** mean AUC when trained on a key-press calibration task; false alarms set to at most 5 %; spelling speed **+49.0 %**; largest gain for weak spellers |
| Spüler & Niethammer 2015, *Front. Hum. Neurosci.* 9:155 | EEG, 10 | continuous cursor video game | event-locked: outcome vs no error 73.9–75.6 %; execution vs no error 64.2–66.0 %; execution vs outcome 70.6–75.5 %. Asynchronous (no event time): AUC 0.692 (execution), 0.657 (outcome). **Error severity not decodable** (45° vs 180°: 47.1–50.5 %). EOG and joystick controls 50.9–56.4 % |
| Milekovic et al. 2013, *PLoS ONE* 8:e55235 | ECoG, 4 epilepsy patients | continuous joystick game; collision = outcome error, 500-ms reversed motion = execution error | asynchronous detection with 366-ms tolerance: outcome TPR 0.87 ± 0.03, FPR 0.24 ± 0.04; execution TPR 0.64 ± 0.04, FPR 0.61 ± 0.03 (FPR = false detections / all detections). 2 × 2 electrode quartets keep most of the information |
| [Hou et al. 2025](../sources/hou-error-encoding.md), bioRxiv | intracortical, 2 (T15, T12) | speech BCI, wrong word shown | 86.6 % (sequential words), 90.8 % / 77.9 % (word copy), 65.7 % (standard sentence task with LM correction), **online** 79.5 % with 76.5 % of errors caught at 8.5 % false positives |

> **Contradiction (Milekovic 2013, internal):** the abstract says electrode subsets keep "82%" (outcome) and "74%" (execution) of the detection information; the Results give a maximum of 87 ± 6 % and 78 ± 10 % for electrode quartets at 366-ms tolerance. The abstract value is probably an average over tolerances; the paper does not say. We quote both. (Our pdftotext copy renders "2×2" as "262".)

## How ErrPs are used
| Use | How | What it needs | Source |
|---|---|---|---|
| **Correction** | veto or undo the last output; or pick the second-best option | high specificity: users see every false alarm. Perrin et al. 2012: some users preferred the speller **without** correction despite good ErrP decoding | Chavarriaga 2014, sec. 4 and 8; Schmidt 2012 |
| **Learning** | ErrP = negative reward; update the decoder or the device policy | less accuracy: reinforcement learning can converge with a noisy reward above chance; false alarms are hidden | Chavarriaga 2014, sec. 5 and 8 |

Known problems (Chavarriaga 2014, sec. 8): few subjects per study; attention and motivation change ErrPs; most work uses discrete feedback with 2 s or more between events; continuous and fast feedback is harder (Spüler 2015, Milekovic 2013); frequency features transfer across tasks better than time features (Omedes et al. 2013, cited there).

## Relation to our work
- **F1 (self-teaching):** an ErrP is an implicit label for the [E2 update loop](../questions/frontier-e2-self-teaching.md). It can mark silent errors that the user does not report. The learning use tolerates a weak detector, which matches the noisy-feedback theory in [OCP with corrupted feedback](../sources/ocp-corrupted-feedback.md).
- **F2 (faithful decoding):** an ErrP is a signal-side check that does not depend on the language model ([E3](../questions/frontier-e3-hallucination.md)).

> **Our take (2026-12-13): the brain error / surprise idea for our niche.** The [faithful-decoding niche](../questions/decision-queue.md) asks how much of the output comes from the signal and how much the language model makes up. Today every check we have (grounding, null and swapped controls) looks at the decoder's own evidence. A user's error response is a **second, independent witness**: if a decoder or an LLM invents a word, the user sees it and their brain may flag it within about 300–550 ms ([Hou 2025](../sources/hou-error-encoding.md)). Three limits shape how we would use it:
> 1. **Attention.** The signal is weak when a language model keeps fixing text and the user stops checking each word (65.7 % in Hou's sentence task). Showing a word only once the trust layer is about to commit it may give a stronger signal than streaming provisional text.
> 2. **False alarms.** At 8.5 % false positives (Hou, online), a hard veto would block many right words. A soft use is safer: an ErrP lowers the commit score, or it marks a word as a candidate error for the [E2](../questions/frontier-e2-self-teaching.md) learner. Any guarantee must count the ErrP detector's own error rate.
> 3. **Data.** No public dataset has "decoder showed a wrong word" events with brain data. We can test only proxies now: single-trial word **surprise** on the [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md) (download started 2026-12-13), and later expected vs unexpected words in [Nieuwland 2018](../entities/nieuwland-2018-dataset.md) and repeated stories in [MEG-MASC](../entities/meg-masc-dataset.md) (both over the 50 GB download limit). A proxy result is a lower bound, not proof. The real test needs a partner with an implant or an EEG speller study.

## Sources
- R. Chavarriaga, A. Sobolewski, J. d. R. Millán, "Errare machinale est: the use of error-related potentials in brain-machine interfaces", *Front. Neurosci.* 8:208 (2014), doi:10.3389/fnins.2014.00208, CC BY 4.0. Review.
- N. M. Schmidt, B. Blankertz, M. S. Treder, "Online detection of error-related potentials boosts the performance of mental typewriters", *BMC Neurosci.* 13:19 (2012), doi:10.1186/1471-2202-13-19, CC BY 2.0.
- M. Spüler, C. Niethammer, "Error-related potentials during continuous feedback: using EEG to detect errors of different type and severity", *Front. Hum. Neurosci.* 9:155 (2015), doi:10.3389/fnhum.2015.00155, CC BY 4.0.
- T. Milekovic, T. Ball, A. Schulze-Bonhage, A. Aertsen, C. Mehring, "Detection of error related neuronal responses recorded by electrocorticography in humans during continuous movements", *PLoS ONE* 8(2):e55235 (2013), doi:10.1371/journal.pone.0055235, CC BY 4.0.
- [Hou et al. 2025](../sources/hou-error-encoding.md); [Goldstein et al. 2022](../sources/goldstein-2022-shared-computational-principles.md).
- Search notes and public ErrP datasets (BNCI 013-2015, BCI-Double-ErrP, Kaggle NER 2015): [landscape and error-signal briefing](../../references/briefings/2026-12-13-landscape-and-error-signals.md), section 7.
