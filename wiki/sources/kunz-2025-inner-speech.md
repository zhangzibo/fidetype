---
title: "Inner speech in motor cortex and implications for speech neuroprostheses (Kunz et al. 2025)"
type: source
tags: [implant, intracortical, speech, inner-speech, t12, t15, t16, t17, mental-privacy, unintended-output, keyword, f2]
sources: [kunz-2025-inner-speech]
updated: 2026-12-13
---

# Kunz et al. 2025: inner speech in motor cortex, and how to stop unintended output

## Citation and links
- E. M. Kunz, B. Abramovich Krasa, F. Kamdar, D. Avansino, ..., J. M. Henderson, F. R. Willett (23 authors; Kunz and Abramovich Krasa equal first; Willett senior). "Inner speech in motor cortex and implications for speech neuroprostheses." *Cell* 188, 4658–4673.e17 (August 2025). https://doi.org/10.1016/j.cell.2025.06.015 (PMC12360486).
- **Licence:** CC BY 4.0 (licence element of the Europe PMC XML).
- **Local raw path:** `references/papers/kunz_2025_cell_inner_speech_europepmc.xml` + `.txt` (author manuscript from Europe PMC; no PDF; git-ignored).
- **Data:** the manuscript says "publicly available on Dryad [DOI]" (placeholder). Our [Dryad list](../entities/dryad-intracortical-datasets.md) has doi:10.5061/dryad.gf1vhhn1j (size not checked).

## TL;DR
Four BrainGate2 participants with arrays on the precentral gyrus. Inner speech (imagined speech) is represented in the same motor-cortex regions as attempted speech, as a **weaker, scaled-down copy** with the same word structure. A real-time BCI decoded imagined sentences. Some **uninstructed** inner speech (sequence recall, counting) could also be decoded. A "motor-intent" dimension separates attempted from inner speech. Two methods stop unintended output: "imagery-silenced" training and an inner-speech **keyword** that unlocks the decoder.

## Key facts
| Item | Value | Where |
|---|---|---|
| Participants | T12, T15 (ALS, dysarthric), T16 (pontine stroke, dysarthric), T17 (ALS, anarthric, ventilator) | Results |
| Arrays | 2 (T12), 4 (T15, T16), 6 (T17) on precentral gyrus (areas 6v, 4, PEF, 55b, 6d) | Fig. 1C |
| Word decoding across 7 behaviours | above chance (14.3 %) in i6v in three participants; T16 listening 92.1 % (95 % CI 86.4–96.0) vs 80.0 % attempted vocalised; T12 motoric inner speech 72.6 % (65.7–78.8) vs 97.9 % attempted | Fig. 1E–F |
| Geometry | high cross-behaviour correlations; inner and perceived speech scaled down relative to attempted | Fig. 2 |
| Real-time inner speech, 50 words | WER 24 % (T12), 14 % (T15), 33 % (T16) | Fig. 3D |
| Real-time inner speech, 125,000 words | WER 26 % to 54 % (T15, T16; Switchboard sentences) | Fig. 3D |
| Attempted-speech decoder on inner speech | above chance for all participants | Fig. 3E |
| Uninstructed inner speech | 3-element arrow recall: all positions decodable in T12 i6v; 1-element arrows and line sequences: not decodable | Fig. 4B |
| Counting task | decoded numbers rise over the trial (T15 slope 0.48, p = 1.69 × 10⁻⁹; T16 slope 0.33, p = 4.84 × 10⁻⁹) | Fig. 5C–D |
| Motor-intent dimension | modulation comparable to (T12, T16, T17) or greater than (T15) word modulation; removing it raises behaviour confusion | Fig. 6 |
| Imagery-silenced training | inner speech labelled as silence: attempted WER kept, inner-speech output suppressed (offline only) | Fig. 7A–D |
| Keyword unlock | "chittychittybangbang"; T12, real time, 80 trials (40 cues with and without keyword): 98.75 % correct (95 % CI 93.23–99.97 %) | Fig. 7E; STAR Methods |

## Limitations
- Four participants. Free-form thought could not be decoded into complete, intelligible sentences (Limitations).
- The imagery-silenced result is offline. The keyword test is one participant, one session, 80 trials.
- Decoded "thought" outputs were mostly gibberish; the authors do not report them.

## Why it matters for us
It is a second kind of **unintended output**: text that comes from a real brain process that the user did not mean to send. This sits next to [Brosler et al. 2026](brosler-speech-gesture.md) (gesture attempts decoded as speech) in our F2 threat list.

> **Our take:** for the [faithful-decoding niche](../questions/decision-queue.md), "faithful" has two sides: (a) the language model must not invent words, and (b) the decoder must not pass on words the user did not intend to say, even if the brain produced them. Kunz et al. show that (b) is real and that a per-user gate (keyword, or "silence" training on the non-target behaviour) can control it. Our trust layer already has a no-signal and non-target track ([hallucination benchmark](../questions/frontier-e3-hallucination.md)); inner speech is a natural non-target class to add when a public dataset allows it. The keyword result (98.75 %, 80 trials) is too small to certify a low false-unlock rate; a [Learn then Test](../concepts/learn-then-test.md) bound would need far more trials.

## Feeds
- [Frontier write-up E3 (F2)](../questions/frontier-e3-hallucination.md)
- [Brosler et al. 2026](brosler-speech-gesture.md)
- [Dryad intracortical datasets](../entities/dryad-intracortical-datasets.md)
- [Hou et al. 2025](hou-error-encoding.md) (same BrainGate2 participants T12 and T15)
