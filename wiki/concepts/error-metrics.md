---
title: Error metrics for brain-to-text (HER, CER, WER, SemER)
type: concept
tags: [evaluation, metrics]
sources: [brain2qwerty-v1, brain2qwerty-v2, brain2qwerty-code, jayalath-timing-shortcuts, brosler-speech-gesture, careil2026-brain-perception-decoder]
updated: 2026-12-22
---

> **User doc (canonical):** [Metrics](../../docs/concept-metrics.md) and [safe WPM](../../docs/safe-wpm.md). This page keeps the research notes.

# Error metrics

| Metric | Definition | Used in |
|---|---|---|
| **HER**: hand error rate | How often the predicted key is on the wrong half of the keyboard. Left-hand keys are those left of Y/H/B. Space, digits and special characters are excluded. | [v1](../sources/brain2qwerty-v1.md) |
| **CER**: character error rate | Levenshtein distance (substitutions + deletions + insertions) divided by the number of target characters. Computed per sentence, averaged within each subject, then averaged across subjects. | v1 (headline metric), [v2](../sources/brain2qwerty-v2.md) |
| **WER**: word error rate | The same edit distance at word level, after splitting on whitespace. | v2 (headline metric) |
| **SemER**: semantic error rate | L2 distance between the L2-normalised, mean-pooled RoBERTa-large embeddings of the prediction and the target. | v2 |

## Notes
- **Metric choice changes the ranking.** In v2, CTC + n-gram has the best CER (0.26), while the NeuroLLM has the best WER (0.39) and SemER (0.059). An LLM can produce a fluent sentence with a different meaning, which costs a lot of CER without improving WER or SemER. Which metric matters depends on the use: exact characters for a password, meaning for a conversation ([v2](../sources/brain2qwerty-v2.md), Discussion).
- **Chance level** for CER in v1 is a model that always predicts the most frequent character.
- **Implementation quirk**: v1's *training-time* CER is computed per batch, not per sentence. The offline scripts compute it per sentence ([code](../sources/brain2qwerty-code.md)).
- **Missing from both papers**: neither reports information transfer rate or characters/words per minute in a closed-loop setting. Both evaluate offline only.

## Control conditions

A CER alone does not show that a model decodes the brain signal. A strong text prior can give a CER well below 1.0 with no neural input. So we report every CER next to two controls. The same trained model decodes each input.

| Input | What it is | What it measures |
|---|---|---|
| **Real** | The MEG of the trial | Decoder performance |
| **Shuffled** | The MEG of another trial in the same split | The text prior plus generic signal statistics (for example, segment length) |
| **Zeros** | A flat (all-zero) input of the same length | The text prior alone, with no signal |

- A model decodes the signal only if the real-input CER is clearly **below** the shuffled-input CER.
- If real equals shuffled, the CER comes from the text prior. Example: our first M1 decoder got test CER 0.671 (real), 0.669 (shuffled) and 0.858 (zeros) ([decoder M1 results](../questions/decoder-m1-results.md)).
- Our M1-C decoder with a keystroke auxiliary loss passes this test: test CER 0.619 (real), 0.776 (shuffled), 1.000 (zeros) ([decoder M1 results](../questions/decoder-m1-results.md#ctc-decoder--keystroke-auxiliary-loss-m1-c-2026-11-08)).
- This is the same test as the null-input audit of the trust layer ([trust core v0 results](../questions/trust-core-v0-results.md#null-input-audit-median-t--10)). There, the trust policy must not commit text for shuffled or flat input.

### Two controls that the table above does not cover (2026-11-28)
| Control | What it is | What it catches | Evidence |
|---|---|---|---|
| **Structure-preserving null** (timing-only) | Keep the event times, window layout and overlaps; replace the neural content with a synthetic signal, or give the model only the event intervals | Gains from timing or alignment cues in the input, not from the brain. A shuffled trial breaks these cues too, so the shuffled control can miss them | MEG word decoding: joint decoder 22.0 % on synthetic vs 22.3 % on real MEG; timing-only input 22.9 % ([Jayalath & Parker Jones](../sources/jayalath-timing-shortcuts.md), Fig. 1b). Brain2Qwerty passes: 6.8 % synthetic vs 34.9 % real (test; App. A.7) |
| **Non-target false-activation rate** | Run the decoder on attempts of another behaviour (other effector, other task) and count non-rest outputs | Output that the user did not intend, caused by real but unrelated brain activity. True-rest tests miss it | ECoG speech decoder: opposite-modality FPR 76.0 % vs true-rest FPR 2.7 % (Bravo-1r); 0.0 % after cross-modality training ([Brosler et al.](../sources/brosler-speech-gesture.md), Fig. 4b) |

### How to read the timing control

The [v0.2 scorer](../../src/fidetype/benchmark/scorecard.py) accepts paired timing evidence with `--timing-evidence`. The [protocol](../../experiments/2026-12-07-p6-15-timing-only/plan.md) fits the same decoder on recorded signals and on continuous noise. Both fits use the same event times, windows, labels and splits. Substituting noise before cutting windows preserves shared samples where windows overlap.

Read the difference in top-1 accuracy in percentage points. The interval resamples paired people, or runs for a single typist. A lower endpoint at or below zero flags timing ambiguity. Multiple policies can share one decoder comparison. Check shuffled input, zero input and commit behavior separately.

The [local report](../../experiments/2026-12-07-p6-15-timing-only/card-report.md) checks the EMG cards and standalone EEG and synchronous MEG comparisons. The MEG CPU rerun has its own scores. The original signal bytes cannot be verified against the historical fit.

Report the non-target rate whenever a recording has periods of other activity. Timing controls alone cannot measure that rate.

## Usefulness metrics: a no-BCI baseline
Error rates do not show if a BCI saves the user time. We report effective WPM (eWPM) and the keystroke saving rate (KSR = 1 − fallback keystrokes / target characters, as in Cai et al. 2024). We compare them with a **no-BCI baseline**: the same user types with the fallback method alone (for example, a gaze keyboard). On real MEG (2026-11-08), every BCI policy was below gaze typing alone (trust 2.96 vs gaze 3.14 eWPM) ([trust core v0 results](../questions/trust-core-v0-results.md#7-per-word-offer-and-partial-correction-2026-11-08)).

## Headline metric: safe WPM at alpha (P14-05, 2026-11-16)
Safe WPM counts only the words that the system **commits** and gets exactly right, per minute of neural input time. Each wrong commit adds a correction time (2.0 s + 0.79 s per character of the sentence). Offered or withheld text counts 0 words. The value is reported only when the policy has a certified bound on the wrong-commit rate (LTT: rate <= alpha with probability >= 1 - delta; CRC: in expectation). The entry states alpha, delta, the method and the calibration size, and shows the measured test wrong-commit rate next to it. The no-BCI eWPM reference stays. Full definition: [docs/safe-wpm.md](../../docs/safe-wpm.md); baselines: [P14-05 results](../../experiments/2026-11-16-p14-05-safe-wpm/results.md).

| Set (alpha 0.05) | Safe WPM | eWPM | No-BCI |
|---|---|---|---|
| B2T '25 T15, published decoder + LTT | 12.24 | 18.73 | 4.08 |
| B2T '25 T15, our word decoder + LTT | 4.05 | 11.51 | 4.08 |
| T12 v2 + P14-03 drop-in guard | 1.27 | 7.13 | 4.11 |
| SpanishBCBL MEG + LTT | 0.03 | 3.20 | 3.15 |

> **Our take:** eWPM and safe WPM answer different questions. eWPM asks "how fast does the user finish, with help from offers?". Safe WPM asks "how much does the system type by itself, safely?". Our decoders gain eWPM from offers, but their safe WPM is low.

> **Our take:** Any work of ours should report all three (CER, WER, SemER). It should also add a **latency or streaming metric** once decoding becomes causal. It should always report the shuffled-input control next to CER.

Related: [NeuroLLM](neuro-llm.md) · [CTC](ctc.md) · [Noise control for LLM-backed decoders](noise-control.md) (word overlap can reward a no-signal decoder)
