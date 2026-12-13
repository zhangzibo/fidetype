---
title: North star — a BCI that teaches itself and never puts words in your mouth
type: question
tags: [planning, north-star, frontier, self-improving, online-learning, conformal, risk-control, hallucination, llm, cross-modality, emg, implant, roadmap]
sources: [adaptive-conformal-inference, conformal-risk-control, brain-to-text-25-copytask, brain2qwerty-v2, continual-calibration, conformal-gating-mi-bci, corteg-eeg-to-ecog, card-2026-home-use, corp, levin-cross-brain-transfer, falcon-benchmark, chen-falcon-h2-fewshot, possm, ndt3, mona-lisa, gaddy-digital-voicing, probabilistic-co-control, ocp-corrupted-feedback, brosler-speech-gesture, jayalath-timing-shortcuts, wang-semg-beam-llm, banville2026-universal-brain-model, careil2026-brain-perception-decoder]
updated: 2026-12-10
---

# North star (2026-11-15)

**Question asked (user, 2026-11-15):** "Stop attaching this project to an existing project. Find a new frontier that does not exist in BCI yet. Think big, outside the boundaries of what is possible, and go that route." The user also said that "OpenTelemetry" meant *a big project that many people use*, not *the same subject as OpenTelemetry*.

**Answer in one line:** we build **a BCI that reads language from any body signal, teaches itself from daily use, and provably never puts words in the user's mouth.**

**Roadmap:** phase [P15 Frontier](roadmap-standard.md#p15-frontier-added-2026-11-15-leads) leads from 2026-11-15. P1–P14 stay as they are. **Later: [P16 write side](roadmap-standard.md#p16-write-side-emotion-and-memory-exploration-added-2026-11-15-later)** (emotion and memory, exploration; after the P15 core work). **Diagram:** `11-roadmap-standard` on [the diagram page](../diagrams/index.html#s11).

## The moonshot
A person puts on **any sensor**: an implant, a wristband or a cap. Within **minutes**, they communicate at **conversation speed**. The system **gets better every day** from normal use. It **provably never says what they did not mean**.

Today no system does any one of these three things well. Each part below is a research step toward it.

| Part of the moonshot | What it needs | Pillar |
|---|---|---|
| "provably never says what they did not mean" | A stated error bound that stays valid while the system changes | F1, F2 |
| "gets better every day" | The decoder learns from the user's accept / reject / correction actions | F1 |
| "conversation speed" | A language model that fills gaps, but only with text that the signal supports | F2 |
| "any sensor, within minutes" | One shared output space across body signals, so a new sensor or a new user needs little data | F3 |

## Why this is new
Two studies on 2026-11-15 (local scratch notes, not committed) checked the prior art and our feasibility. The prior-art study read abstracts, proceedings pages and some secondary summaries (about 30 searches per direction). **It did not read full papers.** A "not found" result means "not found in these searches", not "does not exist".

> **Rule:** in public (README, post, paper) use only the safe wordings in [Verdicts of the literature check](#verdicts-of-the-literature-check-p15-10-2026-11-15) below. The check is [P15-10](novelty-check-2026-11.md) (done 2026-11-15).

### What the sources say (abstract level)
**F1, learning from feedback with a guarantee:**
- [CORP](../sources/corp.md) (NeurIPS 2023) uses language-model-corrected outputs as pseudo-labels to update an intracortical handwriting decoder for 403 days (one participant). It states no error bound.
- [DietCORP](https://arxiv.org/abs/2507.02800) (NeurIPS 2025) does the same for speech and updates only one layer. It states no error bound.
- [ALIGN](https://arxiv.org/abs/2603.18299) (2026) warns that pseudo-label adaptation can compound its own errors when the first error rate is high.
- Online conformal methods ([adaptive conformal inference](../sources/adaptive-conformal-inference.md), rolling risk control, [conformal risk control](../concepts/conformal-risk-control.md)) keep a long-run bound for any sequence. They treat the model as given. Newer work gives coverage with bandit (shown-only) feedback, for example [OCP-Unlock+](https://arxiv.org/abs/2604.17984) (ICLR 2026). It is not applied to BCI.
- A 2026 preprint on [continual calibration](https://www.alphaxiv.org/abs/2604.23987) reports that coverage can fail before accuracy during repeated LLM fine-tuning (secondary summary only).
- Conformal methods in BCI so far are static: offline split conformal or selective prediction, for example [geometry-aware conformal motor decoding](https://proceedings.mlr.press/v329/bonini26a.html) (COPA 2026).

**F2, faithful language-model decoding:**
- [Jo et al. 2024](https://arxiv.org/abs/2405.06459) show that EEG-to-text models score the same or better on pure noise.
- BIT-LLM (ICML 2026, secondary summary only) tests whether an fMRI-to-text model uses the signal by removing or scrambling it. This is an offline evaluation, not a run-time check.
- [Brain-to-Text '24 lessons](https://arxiv.org/abs/2412.17227): the top pipelines rescore with LLMs. The competitions score accuracy only.
- Brain2Qwerty v2 adds an LLM on MEG and gets better WER but worse CER ([NeuroLLM](../concepts/neuro-llm.md), [v2](../sources/brain2qwerty-v2.md)).
- Conformal factuality and abstention exist for text LLMs, for example [conformal abstention](https://arxiv.org/abs/2405.01563). None was found for brain-decoded text.

**F3, one language model across body signals:**
- [NDT3](../sources/ndt3.md) (NeurIPS 2025): intracortical motor, many subjects. Its authors doubt that scale alone fixes sensor variability.
- [BIT](https://arxiv.org/abs/2511.21740) (2025–2026): cross-species intracortical speech with an audio LLM. Implant only.
- [BrainOmni](https://arxiv.org/abs/2505.18185) (NeurIPS 2025): EEG + MEG. [iBrain](https://arxiv.org/abs/2609.06960) (2026): iEEG + spikes. [NeuGPT](https://arxiv.org/abs/2410.20916) (2024): framed as six brain modalities to text, low quality, no cross-modality transfer result.
  > **Contradiction:** the NeuGPT full text uses only MEG (MEG-MASC) for brain-to-text ([novelty check](novelty-check-2026-11.md#c3-f3-cross-body-model)). The abstract-level line above is kept for the record.
- Meta's [generic neuromotor interface](https://doi.org/10.1038/s41586-025-09255-w) (Nature 2025) and [emg2qwerty](../entities/emg2qwerty.md): wrist EMG only. [Inoue et al.](https://arxiv.org/abs/2506.13835) (Interspeech 2025): EEG + EMG, word classes, no implant (secondary summary only).

### The gaps found
| Pillar | Gap in the prior art found | Novelty (study rating) |
|---|---|---|
| **F1** | Decoder self-improvement from feedback exists. Online risk control exists. **No BCI work found joins them**: a decoder that learns from user feedback while a stated error bound stays valid through each update | **High** |
| **F2** | Faithfulness is tested only offline. **No run-time grounding check** of LLM text against the neural evidence, and **no hallucination-rate guarantee**, was found for brain-decoded text. No standard hallucination benchmark | **Medium-high** (high for the guarantee; low for "semantic decoding with LLMs") |
| **F3** | No model found joins implant + EMG + MEG/EEG for text. **No transfer to a new modality** for text is reported | **High on paper, medium in practice** (fast trend, compute, NC data, a null result is likely for MEG/EEG) |

### Verdicts of the literature check (P15-10, 2026-11-15)
The focused check is in [novelty check 2026-11](novelty-check-2026-11.md). It read the full text of the closest papers. It changed two of the three gap statements above.

| Pillar | Verdict | Closest works | Safe public wording |
|---|---|---|---|
| **F1** | Holds with narrower wording | CORP, Card 2024 (learn from use, no bound); [ACI](../sources/adaptive-conformal-inference.md) and [continual calibration](../sources/continual-calibration.md) (bound through model updates, not BCI) | "To our knowledge (literature check of 2026-11-15), no published BCI study updates its decoder from user feedback and reports a stated error bound — for example a long-run limit on the wrong-commit rate — that stays valid across those updates. We use known online conformal methods (Gibbs & Candès 2021) for the bound; what is new is applying them, with an update gate, to a self-improving BCI." |
| **F2** | Holds with narrower wording | BIT-LLM, SemKey (offline faithfulness tests); Probabilistic Co-Control 2026 (calibration, no bound); [conformal gating](../sources/conformal-gating-mi-bci.md) (run-time conformal abstention for closed-set EEG commands) | "To our knowledge (literature check of 2026-11-15), no published brain-to-text system checks language-model output against the neural evidence at run time with a stated, distribution-free bound on the rate of unsupported (hallucinated) words that it commits. Earlier work tests faithfulness offline (noise or shuffled inputs) or bounds errors for closed-set BCI commands." |
| **F3** | Part 1 holds; part 2 ("transfer to a new modality") **false as written** | [CORTEG](../sources/corteg-eeg-to-ecog.md) (EEG → ECoG / sEEG transfer, no text); NOBEL, BrainOmni (non-invasive unions, no held-out modality) | "To our knowledge (literature check of 2026-11-15), no published model is trained jointly on implanted, EMG and MEG/EEG recordings for text output, and no published study reports text decoding from a recording modality that the model did not see in training. Cross-modality transfer exists for other tasks (for example scalp EEG to ECoG, CORTEG 2026)." |

Never say in public: "first conformal BCI", "first guarantee for an adaptive model", "first hallucination control for BCIs", "first cross-modality transfer". Since 2026-11-24 also never say: "first cross-person transfer" ([Levin et al. 2026](../sources/levin-cross-brain-transfer.md)), "first conformal / ACI in speech BCI" (chen d. 2026), "first gated decoder update" ([Card et al. 2026](../sources/card-2026-home-use.md)).

### Update of the verdicts (2026-11-24)
A second literature check narrowed F1 again and changed the F3 mechanism ([novelty check update](novelty-check-2026-11.md#update-2026-11-24-literature-check)). The F1 safe wording in the table above is **replaced** by the 2026-11-24 line on that page.

| Pillar | What changed | Effect |
|---|---|---|
| **F1** | The real T15 home system ([Card et al. 2026](../sources/card-2026-home-use.md)) fine-tunes continuously and keeps a checkpoint only if validation improves; T15 rates every sentence | F1 novelty = **a statistically tested update gate plus a stated long-run wrong-commit bound with null controls**. A Card-rule arm is the baseline. Explicit ratings are the first answer to silent errors ([OCP with corrupted feedback](../sources/ocp-corrupted-feedback.md)) |
| **F2** | Co-Control full text read; confidence-ordering reversal (MEG) | C2 holds. The window is short |
| **F3** | Cross-person transfer exists ([Levin et al. 2026](../sources/levin-cross-brain-transfer.md)); gains appear only with little target data (Levin: < 200 sentences; [NDT3](../sources/ndt3.md): < 1.5 h); per-session input layers are needed; [FALCON H2](../sources/falcon-benchmark.md) is the community few-shot protocol ([Chen et al. 2026](../sources/chen-falcon-h2-fewshot.md): 7.41 % WER with LM from 3 sentences); the best cross-modal text result uses a shared output space ([MONA LISA](../sources/mona-lisa.md)) | Transfer is a **low-data effect**. Mechanism = **per-signal encoders + per-session input layers + a shared output space**. A full-data null in P15-50 is the expected result and does not falsify F3. Next F3 test: the [small-data FALCON pre-registration](../../experiments/2026-11-25-f3-small-data-falcon/plan.md) |

### F3 small-data result (P15-54, 2026-11-28)
**The F3 small-data claim is not supported on this data.** The pre-registered test on FALCON H2 ([results](../../experiments/2026-11-25-f3-small-data-falcon/results.md), `31b9911`) gives the outcome "none (C2 partly invalid)". No trunk from another body signal (E, wrist EMG), another person and task (I, T15 speech implant) or another species (M, monkey motor cortex) gave a valid gain over training from scratch (R) at 3, 12 or 24 sentences per session. Mean test CER at 24: R 0.325, E 0.338, E0 0.250, I 0.432, M 0.572, P 0.188. The E win at 3 is not valid: C2 fails on all seeds. M is worse than R at 12 and 24. Only same-user pretraining (P) beats R at every core budget. Limits: one person, one task, 50 test sentences, 3 seeds, no LM, short schedules.

> **Our take:** F3 is not falsified in general, but the small-data mechanism of 2026-11-24 (per-session input layers + a cross-body trunk) gave no valid cross-body gain here. Per-session input layers did matter: the shared-stem arms were worse than R on every seed. For a product, pretraining on earlier sessions of the same user is the useful direction. Follow-ups: [P15-66](roadmap-standard.md#p15-66-f3-outcome-table-coverage-for-every-tested-arm) to [P15-70](roadmap-standard.md#p15-70-more-seeds-for-e-vs-r-at-12-sentences-per-session).

> **Our take:** F1 is the strongest lead. It is new as a composition, it needs no new hardware, it fits our CC0 data, and it builds directly on code that we already have (online re-calibration in [M2-16](m2-16-online-recal-result.md), [per-session risk control](per-session-risk-control.md), the [provenance ledger](../concepts/provenance-ledger.md)). The claim must not be "a new conformal theorem", unless we prove one. (2026-11-24: it also must not be "first BCI application with a decoder-update gate", because [Card et al. 2026](../sources/card-2026-home-use.md) has one; the claim is a statistically tested update gate plus a stated long-run wrong-commit bound with null controls.) F2 extends the same guarantee engine to LLM output. F3 is the largest idea and the riskiest. We start it small, on one GPU, with strong controls.

**2026-11-28 check ([novelty check update](novelty-check-2026-11.md#update-2026-11-28-literature-check-window-2026-09-to-2026-11)):** the verdicts do not change. The F2 problem now has two measured cases outside language models: a real implant decoder that outputs speech on non-speech attempts (up to 76.0 %, [Brosler et al.](../sources/brosler-speech-gesture.md)) and a non-invasive decoder that scores as well on no-brain signals as on MEG (22.0 % vs 22.3 %, [Jayalath & Parker Jones](../sources/jayalath-timing-shortcuts.md)). An LLM corrector for EMG typing ([Wang et al.](../sources/wang-semg-beam-llm.md)) still corrupts correct text and has no bound.

## Frontier result write-ups (P15-12, 2026-11-18)
One write-up per experiment line. Each page gives the question, the pre-registration and its commit, the design, every pre-registered verdict with numbers, the negative results, the library changes, the limits and the open gaps.

| write-up | pillar | steps | main pre-registered verdicts | status |
|---|---|---|---|---|
| [E2 self-teaching](frontier-e2-self-teaching.md) | F1 | T12 pilot, update-gate tests, T15 learning replay | Simulated feedback lowered last-third WER by 34.7 and 37.0 points against frozen on T15. All 24 runs made zero phase-C commits. | [T15 complete](../../experiments/2026-12-02-e2-analysis/results.md). [Prefix-guard follow-ups](frontier-e2-self-teaching.md#what-the-follow-ups-establish) used a different commit unit. T12 learning replication remains open. |
| [F1 online guarantees](frontier-f1-online-guarantees.md) | F1 | P15-04, G3 review + fixes (P15-17), P5-11 | R1, R3-R5 pass; review "sound with fixes" (H1 fixed) | done |
| [E3 hallucination](frontier-e3-hallucination.md) | F2 | Grounded rescoring, fluent-wrong bound and benchmark | WER improved on T15, but S4 failed on both decoders. T12 missed S1. The M4-13 bound guard made 36 real commits, two wrong, and zero swapped commits. | [Replication and signal controls](frontier-e3-hallucination.md#replication-and-later-controls). Measured weaker-noise cards and the T15 no-brain audit remain open. |
| [Decoder quality](frontier-decoder-quality.md) | base | M4-12, M4-13 | M4-12 "close" rule **fail** (PER 0.2574); M4-13 pass (0.1210) | done |
| [Safe WPM](frontier-safe-wpm.md) | value | P14-05, P14-23, P5-23, P5-24, P14-28, P5-27, P5-28, P15-22, P15-26, P15-29, P11-17, P11-19, P11-28 | learned beats current (2.64); prefix beats sentence (4.87, v0.2); single beats stream (2.34, v0.2); hybrid beats single (4.89, v0.2, WPM gain not robust; first right word 2.7 s vs 14.0 s); P15-22 LLM + learned 4.91 [4.25, 5.57] v0.1 with one calibration draw (gap 53 closed); [P15-26](../../experiments/2026-11-19-p15-26-replication/results.md): 4 new T15 calibration draws 5.23–6.00; **[P15-29](../../experiments/2026-11-20-p15-29-calibration-ci/results.md): with calibration variation 5.18 [0.00, 6.99], above 4.02 on average only** | T15 **not reliably** above gaze typing: the calibration-inclusive interval contains 4.02 (2 / 40 draws above alpha earn 0; the single-draw CI 4.91 [4.25, 5.57] does not include calibration variation; gap 132, P15-34); not above gaze typing on T12 (2.37 [1.34, 3.62] vs 4.11; 1.05 [0.00, 3.18] with calibration draws; decoder too weak, 35 / 400 top-1 exact); EMG P11-14 6.80 [4.49, 9.63] with one calibration draw, **5.00 [0.00, 9.55] once the calibration draw is counted** ([P11-17](../../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md)): above no-BCI 3.09 on average, not reliably. **EMG headline (user decision 2026-11-22): above no-BCI, narrowly, for one sentence guard (8 users, one test set)**: BX3, safe-WPM v0.1, 5.90 [3.45, 8.89] vs 3.09 ([P11-19](../../experiments/2026-11-21-p11-19-multi-split/results.md)); replicated 5.99 [3.52, 8.96], safety headroom 0.0107 ([P11-28](../../experiments/2026-11-22-p11-28-bx3-headroom/results.md)). The EMG prefix guard 5.67 [3.43, 8.26] holds only under the proposed v0.2; v0.2 proposed, not adopted |
| [Personalisation and drift](frontier-personalisation-drift.md) | F1 | P5-01, P5-09, P5-10, P5-11 | P5-01 all pass; P5-09 **S3 fail** (small-shift cost) | done |
| [E1 cross-body pretraining](frontier-decoder-quality.md#e1-transfer-to-willett-handwriting-p15-08) | F3 | Willett handwriting, EMG versus text-only and scratch | The label control failed at 3, 10 and 30 minutes. At 506 minutes the tuned EMG trunk beat text-only (mean CER 0.164 vs 0.763). The advantage over tuned scratch remained uncertain. | [Budget controls](../../experiments/2026-11-23-p15-43-c2-30min/results.md), [full data](../../experiments/2026-11-23-f3-full-data-controls/results.md) and [few-shot follow-up](../../experiments/2026-11-25-f3-small-data-falcon/results.md). The clean-track KT arm remains open. |

**Additional result pages**

- E1 recipe development measured the [low-data recipe](../../experiments/2026-11-20-p15-33-low-data-recipe/results.md), [synthetic augmentation](../../experiments/2026-11-21-p15-35-synthetic-augmentation/results.md) and [augmentation on top of real data](../../experiments/2026-11-21-p15-35b-synthetic-on-top/results.md). Later studies tested [time-ordered same-user pretraining](../../experiments/2026-11-28-f3-same-user-pretraining/results.md) and [EMG versus scratch across seeds](../../experiments/2026-11-28-f3-emg-vs-scratch-seeds/results.md).
- **FBX check-block power.** For the synthetic challenger specified as better in the plan amendment, 22 of 20,000 simulated sessions passed at 45 offer-only checks and 19,998 of 20,000 passed at 720. This was the smallest tested block to meet the planning screen. Availability of the required 745 eligible items in one real session remains unverified. [Completed power study](../../experiments/2026-12-07-p15-59-fbx-power/results.md)
- E2 prefix guards produced [non-vacuous per-item results on T15](../../experiments/2026-11-29-commit-guard-safety/results.md) and a [conditional-error comparison on T15 and frozen T12](../../experiments/2026-12-04-commit-guard-v2/results.md). Fault containment remains unresolved. Related tests cover [two label sources](../../experiments/2026-11-30-p5-48-label-sources/results.md), [backspaces as feedback](../../experiments/2026-12-05-p15-71-backspace-feedback/results.md) and [label-free updates](../../experiments/2026-12-10-self-teaching-harm/results.md). In the last study the gate admitted 40% of the harm from poisoned updates.
- E3 follow-ups include [calibration with a safety margin](../../experiments/2026-11-20-p15-34-margin-guard/results.md) and [synthetic non-target controls](../../experiments/2026-11-30-p5-47-nontarget/results.md). The standalone audit measured [Willett handwriting](../../experiments/2026-12-10-no-brain-audit/results.md) and a [duration-swap control](../../experiments/2026-12-12-no-brain-lengthswap/results.md).
- **Local review batch (publication in progress).** The [gated comparison](../../experiments/2026-12-07-p5-60-gated-nontarget/results.md) and [timing-only observations](../../experiments/2026-12-07-p6-15-timing-only/observations-2026-12-12.md) have local reports, as does the [descriptive EMG length rescore](../../experiments/2026-12-10-no-brain-audit/step3-rescore.md). The [Gaussian benchmark software](../../docs/hallucination-benchmark.md#14-gaussian-sensor-noise-opt-in) passed local independent review for word overlap and retrieval. A measured T15 audit and the [5% and 10% noise-mixture cards](../../experiments/weaker-noise-controls/plan.md) remain pending.


### Local review batch for publication

The owner needs the following working-tree files in the publication history before or with these indexes. The reports and the Gaussian guide section resolve locally. The frontier links also use the revised sections in `frontier-decoder-quality.md`, `frontier-e2-self-teaching.md` and `frontier-e3-hallucination.md` in this directory.

| Follow-up | Files needed with the index links |
|---|---|
| Gated non-target replay | In `experiments/2026-12-07-p5-60-gated-nontarget/`: `results.md`, `results.json`, `replay_registered.py` and the review `notes-2026-12-12-replay-review.md`. |
| Timing-only observations | In `experiments/2026-12-07-p6-15-timing-only/`: `observations-2026-12-12.md`, `emg2qwerty-timing-2026-12-12.json`, `emg2qwerty-guard-timing-2026-12-12.json`, `bigp3bci-timing-2026-12-12.json` and `review-2026-12-12-observations.md`. |
| Descriptive EMG length rescore | In `experiments/2026-12-10-no-brain-audit/`: `step3-rescore.md`, `rescore_step3.py` and `results/notes-2026-12-12-step3-rescore-review.md`. The driver requires the output-length null in `src/fidetype/benchmark/no_brain.py`, covered by `tests/test_no_brain_output_length.py` and documented in `docs/no-brain-audit.md`. |
| Gaussian sensor control | Section 1.4 of `docs/hallucination-benchmark.md`, the command in `src/fidetype/benchmark/hallucination.py`, `tests/test_hallucination_gaussian.py` and `experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-gaussian-control-review.md`. |

## The three pillars and their first experiments
The feasibility study numbers the experiments by direction, not by rank: **E2 is the F1 experiment, E3 is the F2 experiment, E1 is the F3 experiment.** We keep these names so the notes and the experiment folders match.

| Pillar | Rank | First experiment | Original cost estimate | Measured result |
|---|---|---|---|---|
| F1 Safe self-improving BCI | 1 (lead) | E2 | 3–8 GPU-h; CPU pilot | T12 pilot and T15 learning replay complete |
| F2 Faithful LLM decoding | 2 | E3 | 0 GPU-h (CPU, 1.7–4B model) to 1–3 GPU-h | T15 and T12 CPU replays complete |
| F3 Cross-body language model | 3 | E1 | 20–45 GPU-h + a few CPU-h | Willett minutes-scale and full-data studies complete |

The table retains the feasibility study's original cost estimates. The result index above links to the completed studies.

The success criteria below are **proposed**. Each experiment freezes them in its own `plan.md` and commits it **before** the runs, as P14-03 did.

### F1: safe self-improving BCI (E2)
**Goal:** the decoder learns from accept / reject / correction feedback, and the stated wrong-commit bound stays valid through every update.

**Method (replay in time order, T12, 24 sessions over 4 months, CC0):**
1. Train the base decoder on the first K sessions (K = 4–8).
2. For each later trial: decoder → n-best → trust policy → COMMIT / OFFER / WITHHOLD.
3. A simulated user knows the intended text. OFFER: accept if the truth is in the list, else reject (and retype with probability p_retype). Wrong COMMIT: the user corrects it with probability q_notice, else it is a **silent error**. Noise: accept a near miss with probability p_sloppy.
4. Learn from feedback between sessions: accepted and retyped items become labels; rejects are a negative signal only. Update a day-specific input layer first, then the last layers.
5. Keep the guarantee: each update gets a new `config_id`; online risk control (`aci`) runs across updates; a per-session e-process monitor raises an alarm; a new decoder goes live only if it passes a block test on recent feedback that it did not train on (champion / challenger); the commit gate and the uniform / shuffled null controls run again after each update.

**Arms:** frozen decoder; feedback-only adaptation; oracle recalibration (all labels); self-training on commits only (negative control: shows confirmation bias); calibration block only.

**Controls:** frozen arm; oracle arm (upper bound); self-training arm; null inputs after each update; 2 seeds; 3 simulated-user settings.

**Metrics per session:** PER / WER, commit rate, wrong-commit rate with Clopper-Pearson intervals, silent-error rate, eWPM, labels used.

**Proposed success criteria:**
- The feedback-only arm has a lower PER than the frozen arm on the later sessions, by more than the seed spread.
- The long-run wrong-commit rate of every deployed configuration stays at or below α plus the stated finite-sample slack of `aci`.
- No deployed update fails the null controls.
- The self-training arm is reported, even if it looks good.
- Silent errors and the share of items with known truth are reported separately.

**Original cost estimate:** 3-8 GPU-h for the planned T12 adaptation study.

**Implementation:** the pilot led to an evidence gate, per-update null checks and update hooks. [Gated replay](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results-gated.md) and [hook tests](../../experiments/2026-11-16-p15-02-hooks/results.md).

**Follow-ups.** The shown-only audit and the T15 adaptation replay have results. T12 stage 2 remains open. [Audit](frontier-f1-online-guarantees.md) and [T15 replay](frontier-e2-self-teaching.md#p15-49-completes-the-t15-learning-replay).

**CPU pilot result (2026-11-16, [P15-01](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md)):** feedback-only adaptation lowers PER from 0.686 (frozen) to 0.470 over 16 T12 days; each of seven guarded arms met the 5% wrong-commit bound pooled over 6,720 items across 16 days; self-training collapses; but uniform null inputs commit in every arm (no evidence gate yet) and 88-100 % of commits are wrong, so this is a working harness, not F1 evidence.

**M4-13 rerun (2026-11-18, [P15-03a](../../experiments/2026-11-17-p15-03-f1-m4-13/results.md), [summary](m4-13-trust-reruns.md)):** with real decoders of different quality, the champion / challenger gate accepts M4-13 and keeps the wrong-commit bound (0.0055-0.0082) in all 4 runs. It refuses the worse M4-12 and a time-reversed decoder with an oracle user, but accepts both with the feedback-r0.3 user (H2, H3 fail). The default-deny gate refused these proposals, and the recalibration rule accepted all eight same-decoder proposals. [Gate fix](../../experiments/2026-11-18-p15-13-gate-fix/results.md) and [recalibration results](../../experiments/2026-11-18-p15-24-recal-rule/results.md).

### F2: faithful language-model decoding (E3)
**Goal:** an LLM improves the decoded text, and a run-time check makes sure that it adds nothing that the neural evidence does not support, with a risk-controlled bound on hallucinated commits.

**Method (T15 published logits + our M4-12 logits; T12 v2):**
1. Arms: n-gram LM (current); + LLM rescoring of the n-best; + LLM rewrite limited to the n-best lattice.
2. Grounding checks: (a) the CTC forced-alignment log-prob of the final text under the neural emissions must not fall below the top-1's by more than τ; (b) the existing guard signals (`lm_acoustic_gap`, `low_evidence_frac`); (c) the trust gate commits only when calibrated.
3. Bound: calibrate τ and the commit threshold with CRC / LTT on a "fluent but wrong" loss.

**Controls:** uniform and frame-shuffled null inputs; **swapped-signal** input (the neural data of another sentence); text-only LLM baseline; the published T15 logits as a strong reference decoder.

**Metrics:** WER, sentence accuracy, wrong-commit rate, **fluent-wrong rate** (committed sentences that are wrong but have a high LM score), commits on null and swapped inputs.

**Proposed success criteria:**
- The LLM arm improves WER or sentence accuracy over the n-gram arm at the same α.
- Its held-out wrong-commit rate stays at or below α at the stated confidence.
- Null and swapped-signal commits stay at the P14-03 control level (about 0 per 300).
- Its fluent-wrong rate is not higher than the n-gram arm's.

**Cost:** CPU only with a 1.7–4B model (hours of CPU), or under 1 GPU-h per arm with an 8B model.

**Tested model:** the completed CPU replays used Qwen2.5-1.5B. Results apply to the tested model, participant and split.

**Result (2026-11-16, T15 + T12, [P15-05](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md)):** on T15, LLM rescoring lowers WER 0.3985 to 0.3827 (corrected) under the bound (wrong-commit 0.0029, null 0/300), but fluent-wrong commits are 2 vs 0 (S4 fails). The T12 replication gives no significant WER gain (0.3885 -> 0.3851, CI95 [-0.0086, +0.0021]) with the bound, controls and fluent-wrong count held (4 vs 4). On both sets the grounding check stops all swapped-signal commits (ungrounded up to 28 of 701 and 25 of 400) but does not block fluent text on the true signal. E3 does not pass its pre-registered criteria ([P15-06 bound results](../../experiments/2026-11-16-p15-06-halluc-bound/results.md)).

**M4-13 rerun (2026-11-18, [F2 reruns](../../experiments/2026-11-17-f2-m4-13/results.md), [summary](m4-13-trust-reruns.md)):** on T15, LLM rescoring + grounding lowers WER 0.1827 to 0.1609 (corrected) with 154 commits (12 wrong); S4 fails again (fluent-wrong 6 vs 2). The fluent-wrong bound now commits 36 sentences (34 right; fluent-wrong 1 / 701) and is the first entry that passes all tracks of the hallucination benchmark 0.2. On T12 the pre-registered V-single variant gives a certified bound (closes P15-14), but only 3 commits.

**Follow-ups:** a **public hallucination benchmark** with null / scrambled / swapped-signal tracks as standard tracks (it joins the P6 leaderboard and the P13 hub; it does not replace them).

**Ordering check, 2026-12-06.** Sorting after grounding gives B1 WER **0.3827** on T15 M4-12 and **0.1609** on T15 M4-13. S1 passes on both. T12 gives **0.3851** and its paired interval includes zero. Grounding displaced the first free rewrite on 48/701 M4-12 trials and 3/400 T12 trials. The recorded fluent-wrong counts still determine S4. [M4-12 and T12 cache check](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md) · [Earlier M4-13 correction](../../experiments/2026-11-19-p15-22-llm-learned/results.md#addendum-2026-11-19-p15-27-check-of-the-9-trial-top-1-difference-gap-94)

### F3: cross-body language model (E1)
**Goal:** one shared output space (characters, plus phonemes for speech implants) across implant and EMG first, later MEG/EEG. A new modality or a new user then needs only minutes of data.

**Method (Willett handwriting, CC0, native character target):**
1. Data fractions: 10 / 25 / 50 / 100 % of the training sentences. Held out: the last block of each session.
2. Arms (same architecture, a new input stem each time): random init; trunk pretrained on **text only**; trunk pretrained on **emg2qwerty** keys (research only); trunk pretrained on **KT-sEMG** (CC BY, the licence-clean version); optional: trunk pretrained on T15 with a character head.
3. Readout: greedy CER and CER with the same character LM; 2 seeds.

**Controls:** the text-only pretraining arm and the same-LM rule. Without them a gain can come from English character statistics, not from the signal.

**Proposed success criterion (from the study):** an EMG-pretrained arm beats the text-only arm by more than the seed spread at 25 % data or less.

**Cost:** about 20–45 GPU-h (1–2 GPU days) + a few CPU-h for caches; under 20 GB of new cache.

**Remaining constraint:** the clean-track comparison needs a trained KT-sEMG trunk. Cross-person and cross-modality effects remain confounded in the completed EMG transfer study.

**Licence tracks:** a **clean track** (CC0 + CC BY: T15, T12, Willett, KT-sEMG, Toronto, about 98 h) and a **research-only track** (adds emg2qwerty, CC BY-NC-SA, and SpanishBCBL, CC BY-NC). Each checkpoint carries its data licences. Clean-track weights can ship; research-track weights never ship.

**Update 2026-11-24:** the literature now favours modality-specific encoders with small per-session input layers on a shared trunk, and a shared output space across modalities, over one shared input trunk ([verdict update](#update-of-the-verdicts-2026-11-24)). Licence-clean candidate sources: monkey motor cortex for T5 ([POSSM](../sources/possm.md)) and facial EMG silent speech ([Gaddy & Klein 2020](../sources/gaddy-digital-voicing.md), CC BY 4.0).

**Follow-ups:** the reverse direction (implant → EMG, E1b); a public **"new modality / new user with minutes of data"** benchmark; a joint model on one GPU before any larger scale; MEG only later (Spanish, low sentence diversity, weak decoder, NC).

## Honest risks
| Risk | Effect | What we do |
|---|---|---|
| **Weak base decoders** (our T15 PER 0.257 vs published 0.101; T12 7.75 % right sentences) | A gain may come from fixing the decoder, not from the new method | Use the published T15 logits as a strong reference; report frozen and oracle arms |
| **Silent errors** (a wrong commit that the user does not correct) | Outside every guarantee that uses feedback | Report them separately; simulate several q_notice values; never claim they are covered |
| **Guarantee scope** | Only long-run (`aci`) and alarm (e-process) bounds hold across updates. A per-session finite-sample bound needs a fresh labelled block after each update | State the scope on every result; no "per-session" claim without a fresh block |
| **Selected labels** (the decoder trains on what the trust layer chose to show) | Biased updates; runaway errors (ALIGN's warning) | Champion / challenger gate on held-back feedback; self-training arm as a negative control |
| **Licences** (emg2qwerty NC-SA, SpanishBCBL NC) | Research weights cannot ship | Separate clean and research tracks; licence tags on every checkpoint |
| **Compute** (one RX 7800 XT, busy until about 2026-11-19) | Foundation-scale pretraining is out of reach | One-GPU scale first; CPU work while the GPU trains |
| **Mixed person and modality effects** (T5, T12, T15 are different people and tasks) | "Cross-modality" gains may be "cross-person" gains | Name the confound; add within-person controls where data allows |
| **Fast-moving field** (bandit conformal, continual calibration, BIT-LLM in 2026) | Others may publish first | Cite them; claim the composition and the BCI evidence; literature check before any public claim |
| **Null results** (especially F3 on MEG/EEG) | Months with no positive result | Pre-registered criteria; publish negative results as write-ups |

## How existing work maps in
| Existing work | Role under the north star |
|---|---|
| Trust layer (CRC, LTT, online `aci`, e-process monitor, commit gate, null controls, drop-in wrapper [P14-03](roadmap-standard.md#p14-03-trust-layer-as-a-drop-in-wrapper)) | The **guarantee engine** for F1 and F2 |
| [Provenance ledger](../concepts/provenance-ledger.md) | Links each correction to its decision: the feedback log for F1 |
| Decoders (T15 M4-12 / M4-13, T12 v2, P11-01 EMG, MEG ConvCTC), [adapters](../concepts/ctc-logits-adapter.md), dataset replay | The **base** for F3 and the test decoders for F1 / F2 |
| NTS spec, SDKs, collector, conformance (P1–P3, P7) | Internal plumbing and the way results flow to other tools. Kept, lower priority |
| Live demo (P14-06) | Shows F1 / F2 progress: a decoder that improves across sessions while the guarantee line stays |
| Benchmark (P6, P13) | Gets the F2 hallucination tracks and the F3 "new modality, minutes of data" track |

## Related pages
- [Autonomous work cycle](autonomous-cycle.md) (how the work toward this north star runs, 2026-11-30) and its [decision queue](decision-queue.md)
- [Roadmap: P15 Frontier](roadmap-standard.md#p15-frontier-added-2026-11-15-leads)
- [Direction decision](direction-decision.md#north-star-decision-2026-11-15-frontier-route)
- [Overview](../overview.md)
- [Who uses Fidetype](who-uses-fidetype.md)
- [M2-16 online re-calibration](m2-16-online-recal-result.md), [per-session risk control](per-session-risk-control.md)
- [Public datasets](public-datasets.md), [Willett handwriting](../entities/willett-handwriting-2021.md), [Brain-to-Text '25](../entities/brain-to-text-25.md), [KT-sEMG](../entities/kt-semg-dataset.md), [emg2qwerty](../entities/emg2qwerty.md)
- [Brain foundation model](../concepts/brain-foundation-model.md) (2026-12-10: UBM, one model across people and brain devices), [per-person input layer](../concepts/per-person-input-layer.md), [noise control](../concepts/noise-control.md)
