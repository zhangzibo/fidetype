---
title: "Memento: augmenting personalized memory via multimodal wearable sensing (Ghosh et al., UMAP 2025)"
type: source
tags: [ghost-layer, memory, working-memory, eeg, gsr, ppg, wearable, change-point, lifelog, competitor]
sources: [ghosh-2025-memento]
updated: 2026-12-19
---

# Memento (Ghosh et al., UMAP 2025)

## Citation and links
- I. Ghosh, K. Jayarajah, N. Waytowich, N. Roy. "Memento: Augmenting Personalized Memory via Practical Multimodal Wearable Sensing in Visual Search and Wayfinding Navigation." In *UMAP '25* (33rd ACM Conference on User Modeling, Adaptation and Personalization), New York City, 2025. 11 pages. https://doi.org/10.1145/3699682.3728340 . arXiv:2504.19772 v1 (28 Apr 2025): https://arxiv.org/abs/2504.19772 . UMBC, NJIT, DEVCOM Army Research Lab.
- **Licence:** **CC BY 4.0** (paper footer; arXiv abs page, checked 2026-12-19).
- **Code and data:** the paper says "We have released the in-house [...] (WoM dataset), along with the implementation" at https://sites.google.com/umbc.edu/wmdataset/home (Section 4, footnote). Licence not stated in the paper. Not checked.
- **Local raw path:** `references/papers/ghosh-2025-memento-augmenting-personalized-memory-practical.pdf` + `.txt` (git-ignored).
- **Name clash:** a different system, "Memento: an emotion-driven lifelogging system with wearables" (Jiang et al., ACM TOSN 2019), uses EEG emotion to start capture. [Gaze Archive](ren-2025-gaze-archive.md) cites that one, not this one.

## TL;DR
- Body signals choose which frames of a short navigation to replay as memory cues. EEG (5 channels), skin conductance (GSR) and pulse (PPG) go through change-point detection; the change points pick frames.
- Two user studies in **desktop virtual environments** (Matterport and Google StreetView), n = 15 and n = 25.
- Fused EEG + GSR + PPG change points matched gaze fixations on objects more often than raw EEG (0.726 vs 0.498). Cues from all signals gave the best route-retrace similarity, but EEG-only cues were about equal to a computer-vision memorability baseline.
- Memory is **short-term**: 5-minute retention, then a 1-minute review and a 1-minute retrace.

## Sensors and pipeline
| Part | Detail | Where |
|---|---|---|
| EEG | Emotiv Insight, 5 channels, 128 Hz, decimated to 32 Hz (Butterworth low-pass, order 4) | 3.1 |
| "Reconstruction" | ICA plus cosine similarity, "assuming high-density electrode availability during training" | 3.1 |
| GSR, PPG | Shimmer on the dominant hand. GSR: 0.1–5 Hz band-pass, cvxEDA phasic component. PPG: Chebyshev-II band-pass, peaks, systolic blood pressure estimate | 3.1 |
| Fusion | Min-max scaled features, concatenated (feature-level fusion) | 3.2, Eq. 2 |
| Event detection | Sliding-window change-point detection + Morlet continuous wavelet transform; window 0.75 s from a grid search over 0.1–1.0 s | 3.3 |
| Clock sync | Manual: participants "NOD" and "WAVE" three times at start and end; aligned in ELAN | 3.2 |
| Ground truth | Webcam gaze (Gaze Recorder, 16-point calibration) for visual attention; action camera video | 4.1.1 |
| Compute | MacBook Pro M1, 8 GB RAM (CPU) | 5.1, 5.2.1 |

## Evaluation design and baselines
- **Study 1 (n = 15, 7 male, 8 female, age 18–29):** 4 virtual environments, 1-minute navigation, verbal cues to look at named objects, 5-minute retention, object recall. Measures the share of change points that fall on gaze fixations on objects.
- **Study 2 (n = 25, 15 male, 10 female, age 19–32, new people):** 3 environments, 5-minute navigation each, 5-minute retention, 1-minute review with one of **8 treatments "evenly distributed"**: no aid (free recall), all frames, random frames, CV (AMNet memorability, threshold 0.677), CV filtered by EEG, CV filtered by all signals, Memento-EEG, Memento-EGP (EEG + GSR + PPG). Then a 1-minute retrace. The paper does not give the number of people per treatment.
- **Outcome:** "retrace accuracy" is image similarity (SSIM, EMD, FastDTW) between first-person views of the original and the retraced route, not a memory test score.

## Key facts and numbers
| Item | Value | Where |
|---|---|---|
| Change points matching attention (Table 2) | raw EEG 0.498; reconstructed EEG 0.604; + GSR 0.692; + GSR + PPG 0.726 | 5.1, Table 2 |
| Noise share (Table 2) | 0.502; 0.396; 0.308; 0.274 (each is 1 − the accuracy above) | Table 2 |
| Processing time per iteration | 0.458 ± 0.016 s; 2.38 ± 0.093 s; 3.21 ± 0.121 s; 3.86 ± 0.139 s | Table 2 |
| Change points per user | about 1920, about 1498 valid (SD 40) | 5.1 |
| Modality effect on cued detection | one-way ANOVA F = 10.68, p < 0.0232 | 5.1 |
| Cued vs non-cued object recall | 66.66 % vs 38 % | 5.1, Table 3 |
| Retrace SSIM | Memento-EEG 0.843 vs CV 0.847; Memento-EGP "approximate 6% improvement" | 5.2 |
| Selective cueing vs free recall or random | "improvement of 15.3%–25.1%" | 5.2 |
| FastDTW | Memento-EGP 20.01 % better than no aid; CV 0.420 vs Memento-EEG 0.402 | 5.2 |
| Cue-to-retrace SSIM / PCC (Table 4) | EGP 0.85 / 0.73; CV-All 0.78 / 0.65; CV-EEG 0.72 / 0.58; Memento-EEG 0.70 / 0.63; CV 0.67 / 0.59; All frames 0.54 / 0.48; Random 0.40 / 0.42 | Table 4 |
| Frames shown | CV 71–76 % of frames (about 435–478); Memento-EGP about 228–257; Memento-EEG about 295–324; "a 16–46% decrease" | 5.2 |
| Perceived load | PAAS F = 10.902, p = 0.0301 (Memento-EGP ≈ 3.9); NASA TLX F = 10.843, p = 0.0179 | 5.2.1 |
| Confidence rating (of 5) | Memento 4.10 ± 0.18; no aid 2.34 ± 0.24; CV 3.57 ± 0.17 | 5.2.1 |
| Runtime per session | 3.86 ± 0.09 s vs AMNet 15.35 ± 0.16 s (≈ 75 % less) | 5.2.1 |
| Comfort | 76.4 % rated the setup highly comfortable | 4 |

> **Contradiction (inside the paper):** the text says the largest cueing benefit was in "Downtown Baltimore — where recall improved from 14% to 86%" (5.1). Table 3 gives 0.86 cued / 0.14 non-cued for **Campus**, and 0.64 / 0.19 for Downtown Baltimore. The text also gives the Memento-EEG and CV similarity pairs in the opposite order to Table 4.

> **Contradiction (with the briefing):** the abstract says Memento "reduced cognitive load and review time by 46%". In the body, 46 % is the top of the range for the **number of frames** shown ("16–46% decrease" against CV). Cognitive load is reported only as lower PAAS and NASA TLX scores, with no percentage.

## Limitations
**Stated:** only time- and frequency-domain features; no non-linear physiological indices (Section 7). The authors also say that filtering CV frames with physiology helps, but "the improvements are not significant enough to warrant the sensing overheads of all modalities" (5.2).

**Not stated (our reading):** desktop virtual navigation, not daily life; short-term memory only; offline analysis; no per-person calibration of a probability; the 8-arm split of 25 people leaves about 3 people per arm; webcam gaze was recorded but used only as ground truth, **not as a cue-selection baseline**; "ERP" is used for change points in a continuous signal, not for time-locked potentials.

> **Our take:** Memento is a real "body signals choose what to remember" study with non-sensor baselines (random, all frames, CV memorability). Its strongest result needs GSR and PPG, not EEG alone. The baseline that matters most for us, gaze-only selection, was in the data but not tested. The ghost layer's first memory test should run exactly that comparison. See [ghost-layer competitors](../questions/ghost-layer-competitors.md).

## Feeds
- [Ghost-layer competitors](../questions/ghost-layer-competitors.md)
- [North star: closest work](../questions/north-star.md#closest-work-and-the-open-position)
- Related source: [Gaze Archive](ren-2025-gaze-archive.md)
