# The ghost layer starts with a webcam

A "ghost layer" has six parts: sensor input, state decoders, a person model, confidence and trust, app interfaces, and privacy. Fidetype already has a working first version of four of them: device input through LSL and BrainFlow, a streaming format, a trust guard with conformal-style bounds, and self-teaching from use. The part that is missing is the core claim, and it is also the main risk: **a few honest brain-state signals that add value beyond eye tracking and beyond AI that only looks at the screen.** The evidence ranks the signals clearly. **"Yes" from EMG gestures is proven** (above 90% offline on new people, with no calibration, but only after Meta trained on up to 6,627 people). **Error/disagreement (ErrP) while you watch an AI act is the best EEG-only signal**: dry EEG gives about 63% balanced accuracy with no calibration and about 79% after calibration. Surprise (P300) is shown on a USD 250 Muse at group level. Attention, "this matters" and confusion are weak or confounded on cheap headbands. In one controlled study, **eye and pupil features alone were as good as EEG plus eye for workload.** The closest competitor, MIT's NeuroSkill (2026), already connects Muse and OpenBCI to LLM agents. Its abstract reports no user study, so the open position is the *honest, calibrated, measured* layer. No heavy GPU is needed. A proof of concept runs on a CPU and the 16 GB GPU, with public data first (Phase 0, USD 0) and then a kit for about USD 300 to 1,400 (Phase 1). The deciding experiment is a nested comparison: does EEG raise detection of "the AI got it wrong for me" above what the AI's own confidence plus webcam face and gaze already give? Run it with artefact-only and shuffled-label null controls.

**How to read the tags.** Each claim keeps the verification level from the research notes.

| Tag | Meaning |
|---|---|
| **[P]** | Primary source checked (full text, official repo, official page, or a Fidetype wiki page written from the full PDF) |
| **[P-abs]** | Primary source, but only the abstract, a search summary or a snippet was read |
| **[S]** | Secondary only (review, blog, law-firm note, aggregator). Use with caution |
| **[C]** | Company claim. No independent evaluation |
| **[M]** | From researcher memory. Not verified this session. A lead, not a fact |

Prices were seen on **2026-12-19**. They change often and may be promotional.

## Six components, and four of them already have a Fidetype base

The layer is a pipeline. Body signals go in. A small set of state events comes out, each with a probability and an abstain option. An app acts on an event only when the trust guard allows it. The table maps each part to what exists in the field and in Fidetype.

### Table 1. Architecture of the ghost layer

| Component | Job | Best prior art | Fidetype today | Open problem |
|---|---|---|---|---|
| **1. Sensor input** | Read EEG, EMG, webcam eye/face and app events onto one clock | BrainFlow supports Muse 2/S/Athena, OpenBCI, Unicorn, Neurosity and others ([BrainFlow](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html)) [P]. LSL jitter is about -0.08 to 0.11 ms, with a constant offset per stream ([SCCN](https://sccn.ucsd.edu/~mgrivich/LSL_Validation.html)) [P]. WebEyeTrack runs gaze at 2.4 ms on a phone ([arXiv 2508.19544](https://arxiv.org/abs/2508.19544)) [P-abs] | LSL + BrainFlow input, streaming format | A webcam-to-LSL bridge. A marker stream for every AI action. Photodiode check of screen lag |
| **2. State decoders** | Turn windows into attention, surprise, "this matters", error, confusion, "yes" | Classical ERP pipelines. EMG generic model (Meta, Nature 2025). EEG foundation models (UBM, REVE, LaBraM) | Decoders (typing, EMG) | No pretrained state heads (ErrP, surprise, approval) exist in any foundation model ([notes, Q1 gaps](https://arxiv.org/html/2510.21585v1)) |
| **3. Person model** | Learn each person over time without labels | Euclidean alignment + adaptive batch norm + entropy test-time adaptation, CPU-cheap ([arXiv 2311.18520](https://arxiv.org/abs/2311.18520)) [P-abs]. 20 min of personal EMG data gives a 16% median gain ([Nature](https://doi.org/10.1038/s41586-025-09255-w)) [P] | Self-teaching from use (works in replay) | Weeks-long label-free adaptation with drift safety. No study found |
| **4. Confidence and trust** | Calibrated probability, abstain, gate actions | Deterministic gate outside the LLM beats an LLM that reads confidence as prompt text ([Gorenshtein 2026](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)) [P]. Split-conformal confirm channel ([Tai 2026](https://arxiv.org/abs/2606.09315)) [P-abs] | Trust guard with conformal-style bounds. Null-control "is the brain adding anything" check | Calibration under session drift. Per-signal calibration curves on consumer devices |
| **5. App interfaces** | Feed memory, assistants, agents | NeuroSkill skills for Claude Code and Hermes agents read Muse/OpenBCI state ([Hermes docs](https://hermes-agent.nousresearch.com/docs/user-guide/skills/optional/health/health-neuroskill-bci)) [P] | Python / TypeScript / Rust SDKs | A small, stable state-event schema that apps can rely on (OTel-style) |
| **6. Privacy** | Keep neural data local and consented | Neural data is "sensitive data" in Colorado and California law ([Arnold & Porter](https://www.arnoldporter.com/en/perspectives/advisories/2025/07/neural-data-privacy-regulation)) [S]. EU AI Act Art. 5(1)(f) bans emotion inference at work and in schools ([AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5)) [P] | Local-first design | Default "derived events only" storage. Delete-all. A data-flow page |

> **Our take:** The ghost layer is a **passive BCI** in the sense of Zander and Kothe (2011): outputs come from brain activity that the user does not control on purpose ([Zander et al. PNAS 2016 PDF](https://opus.lib.uts.edu.au/bitstream/10453/130166/1/Zander-etal-2016-PNAS-NeuroadaptiveControl.pdf)) [P-abs]. The new parts are not the signals. They are the calibrated confidence, the multi-sensor cheap stack, and the measured benefit against no-sensor baselines.

## Only "yes" and "error" are product-grade signals on cheap sensors

The six signals differ a lot in readiness. Signals tied to a known event (an AI action, a flash, a gesture) work best. Slow, untimed states (attention, confusion) are where consumer devices fail, because blinks and forehead muscle look like "brain" features. A Muse workload model did slightly better on Muse data than on clinical data. The authors said the Fpz reference cancels frontal artefacts, but they did not test whether leftover artefact drives the classifier ([IEEE 10510890](https://ieeexplore.ieee.org/abstract/document/10510890/)) [S]. Consumer dry EEG can track eye movements, so frontal "brain" features on cheap devices partly encode the eyes ([arXiv 2503.14322](https://arxiv.org/pdf/2503.14322)) [P-abs].

### Table 2. Signal-by-signal readiness

| Signal | Marker | Best single-trial evidence | Cheap-device evidence | Data / calibration | Cross-person | Verdict |
|---|---|---|---|---|---|---|
| **"Yes" / intent** | sEMG micro-gesture | Above 90% offline on held-out people. 0.88 gesture detections/s closed loop ([Nature 2025](https://doi.org/10.1038/s41586-025-09255-w)) [P] | Signal class proven. Cheap open EMG bands are less mature than Meta's | Generic model needed 162 to 6,627 people. 20 min personal data helps | **Solved for EMG at Meta scale only** | **Ready now** |
| Intent from EEG | Readiness potential | Not useful for single-trial prediction until about 100 ms before movement ([eLife 109913v2](https://elifesciences.org/reviewed-preprints/109913v2)) [P-abs] | None | n/a | n/a | **Not viable** |
| **Error / disagreement** | ErrP, including watching a machine err | Balanced accuracy, generic / leave-one-subject-out / subject-specific: dry 32-ch 62.7% / 71.2% / 78.8%. Wet 8-ch 71.0% / 72.6% / 82.3% ([PMC11288877](https://pmc.ncbi.nlm.nih.gov/articles/PMC11288877/)) [P]. Observation ErrP 75.8% (erroneous) and 63.2% (correct) agent decisions ([IEEE 5491194](https://ieeexplore.ieee.org/document/5491194/)) [S] | Single-channel dry e-EEG similar to multichannel wet when watching a robot err ([Front Hum Neurosci 2022](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2022.806517/full)) [S]. No Muse or Crown ErrP validation found | Short per-user calibration. Needs FCz/Cz | Generic is significantly worse than subject-specific | **Best EEG signal. Ready with calibration** |
| **Surprise / novelty** | P300, N200 | Speller accuracy depends on averaging flashes [M] | Muse shows N200 and P300 at group level, n=60, at non-standard sites ([Krigolson 2017](https://www.frontiersin.org/journals/neuroscience/articles/10.3389/fnins.2017.00109/full)) [P]. Replicated in an iPad task ([Front Neurosci 2021](https://www.frontiersin.org/articles/10.3389/fnins.2021.634147/pdf)) [P] | Averaging or fusion. Needs Pz/Cz for best SNR | Not stated | **Feasible, weak single-trial** |
| **Attention / workload** | Band power, frontal theta, ISC | STEW (Emotiv, 48 people): 69% for 3 levels, kappa 0.46, per 2.5-min recording ([IEEE DataPort](https://ieee-dataport.org/open-access/stew-simultaneous-task-eeg-workload-dataset)) [P-abs] | Muse usefulness outside the lab "extremely limited" ([ResearchGate](https://www.researchgate.net/publication/319944874_Muse_Headband_Measuring_Tool_or_a_Collaborative_Gadget)) [S]. Pupil beat EEG; EEG+pupil did not beat gaze alone ([ICMI 2022](https://dl.acm.org/doi/fullHtml/10.1145/3536221.3556610)) [P-abs] | Minutes per estimate | Group-level ISC needs a reference group ([Cohen 2018](https://sciencedirect.com/science/article/abs/pii/S1074742718301485)) [P-abs] | **Marginal. Minute-scale only, with artefact baselines** |
| **"This matters" / memory encoding** | Subsequent memory effect, fixation-related theta | Pre- plus during-stimulus EEG improved prediction by about 2%, "small in magnitude" ([Noh 2014](https://www.sciencedirect.com/science/article/abs/pii/S1053811913009646)) [P-abs]. About 66% remembered vs forgotten ([Sun 2016, PMC5156350](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5156350/)) [S]. Closed-loop timing in good states improved recall ([Rudoler 2024](https://memory.psych.upenn.edu/files/pubs/RudoEtal24.pdf)) [P-abs, effect size not retrieved] | Ear-EEG version exists ([arXiv 2005.01329](https://arxiv.org/pdf/2005.01329)) [P-abs, number not captured] | Per-user classifiers | Weak | **Marginal. Use as a soft ranking weight, fused with gaze** |
| **Confusion** | Band power | 61.89% / 66.6% on 10 students, 1-ch NeuroSky ([arXiv 1611.10252](https://arxiv.org/pdf/1611.10252)) [S] | Student-specific 67%, student-independent 57% ([MIT paper](https://people.csail.mit.edu/zp/moocshop2013/paper_8.pdf)) [S] | Only one small dataset | Near chance | **Not realistic now** |
| Inner speech | Imagined words | 46.67% on 4 words with Emotiv EPOC X, chance 25% ([arXiv 2511.07936](https://www.arxiv.org/pdf/2511.07936)) [S]. Reproducibility failure with 10-20% accuracy gaps ([Essex](https://repository.essex.ac.uk/43210/1/Decoding%20Speeh%20Imagery%20or%20Just%20Noise.pdf)) [P-abs] | Same | Small vocabulary only | n/a | **Later. Report "how much is real" only** |

> **Contradiction:** A driving study found pupil diameter more reliable than EEG for workload ([ICMI 2022](https://sites.tufts.edu/aycaaygun/files/2024/01/ICMI-2022-Cognitive-Workload-Assessment-via-Eye-Gaze-and-EEG-in-an-Interactive-Multi-Modal-Driving-Task.pdf)) [P-abs]. A flight-simulation study says pupil alone cannot measure workload and needs EEG or HRV ([arXiv 2106.07408](https://arxiv.org/pdf/2106.07408)) [P-abs]. Pupil is also confounded by light, arousal and fatigue ([MDPI MTI 9(9):99](https://www.mdpi.com/2414-4088/9/9/99)) [P-abs].

> **Our take:** EEG is most likely to add value where the state is **personal and not visible in the stimulus**. Two cases fit: "this AI output is wrong *for me*" (ErrP), and "*this* person encoded it" (viewer-specific memory). Generic memorability does not fit, because vision models already predict it. The one image study that shows EEG beating visual features (SRCC 0.71 vs 0.64-0.65) compares across studies, not in one controlled test ([PMC7248904](https://pmc.ncbi.nlm.nih.gov/articles/PMC7248904/)) [P-abs].

## Competitors built the app shells, but nobody measured end-task benefit

Each app the ghost layer would feed already has a prototype. The pattern across 15 years is the same: state detection works in the lab, and engagement metrics go up, but **end-task benefit is small or absent**. NeuroChat raised engagement against a non-adaptive LLM (n=24) but gave **no significant difference in short-term learning** ([arXiv 2503.07599](https://arxiv.org/pdf/2503.07599v2)) [P-abs]. An integrated EEG plus eye relevance-feedback search system classified well but **did not clearly improve search task performance** ([JASIST 2019](https://www.research.unipd.it/retrieve/e14fb26e-fc30-3de1-e053-1705fe0ac030/asi.24161.pdf)) [S]. The narrow exceptions are high-workload tasks, such as EEG-triggered adaptive automation in air traffic control, n=12 ([Aricò 2016](https://www.frontiersin.org/articles/10.3389/fnhum.2016.00539/pdf)) [P-abs, effect sizes not captured].

For memory, the baseline to beat is gaze, not "record everything". **Gaze Archive** used gaze plus a ring trigger and got recall accuracy **0.85 vs 0.63** for continuous lifelogging, with **5.36 MB vs 1,063.65 MB** of storage ([arXiv 2511.16214](https://arxiv.org/pdf/2511.16214)) [S for numbers]. "Let the body choose what to record" is old: StartleCam used skin conductance in 1998 [M], and Memento used EEG emotion in 2019 ([ACM TOSN](https://doi.org/10.1145/3281630)) [P-abs, no accuracy given].

### Table 3. Closest competitors and prior art

| Item | Year | What it does | Key result | Licence / access | Gap it leaves |
|---|---|---|---|---|---|
| **NeuroSkill** (MIT Media Lab) ([arXiv 2603.03212](https://arxiv.org/pdf/2603.03212v1)) | 2026 | EXG foundation model + text embeddings -> "state of mind". LLM harness acts proactively, offline, on Muse 2/S and OpenBCI | No user study or baseline numbers on the abstract page [P-abs] | Code GPLv3. Paper CC BY-NC-SA 4.0 | Calibrated confidence, measured benefit, EMG + webcam stack, permissive licence. **Read the full PDF before positioning** |
| Memento (Ghosh et al., UMAP 2025) ([arXiv 2504.19772](https://arxiv.org/pdf/2504.19772)) | 2025 | EEG + GSR + PPG detect cognitive shifts; give recall cues | Route recall +20-23% vs free recall; load and review time -46% (n=15, n=25) [P-abs] | Paper | Short-term recall only. No calibrated per-user signal |
| Memento (Jiang et al., ACM TOSN) ([DOI](https://doi.org/10.1145/3281630)) | 2019 | EEG emotion starts lifelog capture | No accuracy in abstract [P-abs] | Paywalled | Emotion only |
| Pierce & Mann ([arXiv 2112.01584](https://arxiv.org/pdf/2112.01584)) | 2021 | Muse S + smart glasses; affect-directed memory | No quantitative study found [P-abs] | arXiv | No evaluation |
| **Gaze Archive** ([arXiv 2511.16214](https://arxiv.org/pdf/2511.16214)) | 2025 | Gaze + ring choose what to capture; natural-language search | 0.85 vs 0.63 recall [S] | arXiv | Explicit trigger, no implicit brain signal |
| Memoro, CHI '24 ([arXiv 2403.02135](https://arxiv.org/pdf/2403.02135)) | 2024 | Audio memory assistant with LLM; no physiology | n=20, less interaction time, more recall confidence [P-abs] | arXiv | No body signals |
| **NeuroChat** ([arXiv 2503.07599](https://arxiv.org/pdf/2503.07599v2)) | 2025 | EEG engagement adapts an LLM tutor each turn | Engagement up; learning not significant (n=24) [P-abs] | arXiv | No end-task gain |
| AttentivU ([MIT DSpace](https://dspace.mit.edu/handle/1721.1/123843)) | 2018-19 | Attention -> haptic/audio nudge | Headband n=48 improved comprehension [P-abs] | Paper | Not an LLM; not calibrated |
| Aalto neuro-IR ([Sci Rep 2016](https://acris.aalto.fi/ws/portalfiles/portal/10958593/srep38580.pdf)) | 2014-19 | EEG word relevance drives retrieval | Better than random, n=15 [P-abs]; up to 17% relevance gain, n=40 ([SIGIR 2014](https://research.cs.aalto.fi//pml/online-papers/eugster14sigir.pdf)) [P-abs] | Papers | 2019 system: no clear task gain |
| Generative BCI (Spapé et al., IEEE T-AffC) ([PDF copy](https://www.gwern.net/doc/reinforcement-learning/preference-learning/2021-spape.pdf)) | 2021 | EEG reactions steer a GAN to personal taste | n=30, double-blind preference for GBCI images [P-abs] | Third-party copy | Lab 32-ch EEG; approval-from-brain precursor to steering an LLM |
| **Gorenshtein et al.** ([medRxiv](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)) | 2026 | P300 replay (47 ALS) -> LLM agents; enforced gate vs advisory prompt | No LLM arm beat the gate at matched coverage [P] | Preprint | No EMG, no action-risk axis |
| **Tai, Brain-Prompt Injection** ([arXiv 2606.09315](https://arxiv.org/abs/2606.09315)) | 2026 | EEG command -> LLM router -> stub tools; attacks and defences | Split-conformal confirm: FAR 0.000 at utility 0.150 (alpha .005) [P-abs] | Preprint | Bound degrades to about 1 if attacker owns the confirm channel |
| **Meta generic neuromotor interface** ([Nature](https://doi.org/10.1038/s41586-025-09255-w)) | 2025 | Dry 16-ch wrist sEMG; generic decoder | Above 90% offline on new people; handwriting 20.9 wpm [P] | Data/code non-commercial ([GitHub](https://github.com/facebookresearch/generic-neuromotor-interface)) [P] | Raw EMG not open on the consumer Neural Band [S] |
| **UBM** (Meta FAIR) ([GitHub](https://github.com/facebookresearch/universal-brain)) | 2026 | 113.1k h, 5 modalities, up to 308M params | +10.4 points over training from scratch; LoRA keeps 95-100% of full fine-tune [P] | Code MIT; v0.1 weights CC BY-NC 4.0; large model not released | New-person decoding "often near chance" (NeuralBench) |
| **REVE** ([arXiv 2510.21585](https://arxiv.org/html/2510.21585v1)) | 2025 | >60,000 h, 92 datasets, 12M-408M params, any electrode layout | Frozen 10-task average 0.654 (Large) vs 0.501 CBraMod [P] | Weights released; weight licence not stated | Author-reported; no independent replication |
| LaBraM ([arXiv 2405.18765](https://arxiv.org/pdf/2405.18765)) | 2024 | About 2,535 h; 5.8M-369M params | [S] | Open code/weights [M] | Licence unverified |

> **Our take:** Fidetype should not claim "first brain-aware assistant" or "first brain-indexed memory". Both are taken at prototype level. The defensible claim is **the first layer that publishes calibrated confidence per signal and proves benefit against gaze-only and no-sensor baselines**. Neurable, Muse and Emotiv "focus scores" are company-validated only ([Neurable blog](https://www.neurable.com/blog-posts/real-science-no-mess-how-the-u-s-air-force-validated-neurables-technology)) [C], so published calibration curves are a real differentiator.

### Table 4. Done vs open

| Part of the idea | Status | Evidence |
|---|---|---|
| Body signal triggers lifelog capture | **Done** (prototypes) | StartleCam [M], Memento 2019 [P-abs], Pierce & Mann [P-abs] |
| Gaze selects what to remember, beats record-everything | **Done** | Gaze Archive [S] |
| EEG relevance steers search | **Done** offline; no task gain online | Aalto [P-abs]; JASIST 2019 [S] |
| EEG engagement adapts an LLM | **Done**; no learning gain | NeuroChat [P-abs] |
| EXG state drives an LLM agent harness | **Done** (system, no study) | NeuroSkill [P-abs] |
| Gate outside the LLM; conformal confirm | **Done** (EEG, offline) | Gorenshtein [P]; Tai [P-abs] |
| Calibration-free cross-person EMG | **Done** at 6,627 people, one device | Meta Nature 2025 [P] |
| Cross-device EEG via 3-D sensor positions | **Done** as engineering | UBM [P]; REVE [P] |
| Calibrated per-signal confidence on consumer sensors | **Open** | Not found |
| EEG increment over AI + eye/face baselines, controlled | **Open** | No study vs a modern memorability/saliency model found |
| Pretrained state heads (ErrP, surprise, approval) | **Open** | No foundation model targets them |
| Zero-calibration EEG for a new person | **Open** | Near chance (NeuralBench) |
| Lab 64-ch -> 4-14-ch consumer transfer with numbers | **Open** | Not found |
| Weeks-long label-free personalisation with drift safety | **Open** | Not found |
| Open consumer-device dataset: video + later memory test + eye | **Open** | Not found; building one is itself a contribution |
| Licence-clean open weights | **Open** | Best weights are NC or unclear |
| End-task benefit of a brain-aware assistant | **Open** | NeuroChat null; JASIST null |

## Small models win on small data, so the PoC needs no heavy GPU

Benchmarks of EEG foundation models are sobering. EEG-FM-Compass tested 12 open models and specialists on 13 datasets. **Specialists trained from scratch took 16 first places, and EEGNet (about 2,000 parameters) ranked 2nd overall** next to CBraMod (4.0M). "Larger FMs did not reliably generalize better" ([alphaXiv 2601.17883](https://www.alphaxiv.org/abs/2601.17883)) [P-abs]. The ICLR 2026 study "Are EEG Foundation Models Worth It?" found that frozen (linear-probe) features are weak and often fail to beat compact or classical decoders when data is scarce ([ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/file/f0f39b7686634fc81ca0112566b2c05f-Paper-Conference.pdf)) [S]. On 2-channel EEG, none of four foundation models beat classical features ([arXiv 2607.24519](https://arxiv.org/html/2607.24519v2)) [P-abs, preprint]. That result matters directly for 4-channel headbands. AdaBrain-Bench is more favourable to foundation models ([arXiv 2507.09882](https://arxiv.org/pdf/2507.09882)) [S].

> **Contradiction:** EEG-FM-Compass and ICLR 2026 say specialists stay competitive. AdaBrain-Bench says foundation models consistently beat from-scratch baselines on most datasets. All agree that linear probing is weak and that full fine-tuning or LoRA is needed.

So the honest baseline for every state signal is classical: xDAWN or Riemannian features plus LDA for ERPs, band power plus logistic regression for slow states, and a short per-user calibration. A foundation model is optional and must beat these baselines. The best released weights are non-commercial (UBM v0.1, CC BY-NC 4.0) [P].

### Table 5. Compute: proof of concept vs serious version

| Item | Proof of concept | Serious version |
|---|---|---|
| Models | EEGNet-class (about 2k params), Riemannian + LDA, small CNN; LoRA on UBM-small/base or REVE-Base (research-only weights) | Own licence-clean multi-modal model (EEG + EMG + gaze) at REVE/UBM scale |
| Training compute | Seconds to minutes on CPU for classical models; tens of GPU-hours locally for LoRA | REVE-Base: about 260 A100 GPU-hours per run ([REVE](https://arxiv.org/html/2510.21585v1)) [P]. UBM-large: about 590 GPU-hours, 73 h on 8 H100 ([UBM](https://github.com/facebookresearch/universal-brain)) [P]. Times 5-20 runs for ablations and seeds |
| Memory fit (our estimate) | fp32 + Adam is about 16 bytes/param + activations. 100M params is about 1.6 GB state, so it fits 16 GB. REVE-Large (408M) is about 6.5 GB state; LoRA is comfortable | Multi-GPU rented |
| Inference | Milliseconds on desktop CPU for 1-4 s windows; webcam gaze 2.4 ms on a phone ([WebEyeTrack](https://arxiv.org/abs/2508.19544)) [P-abs]. EMG handwriting model reference: 60.2M params, 801.7M FLOPs per output sample ([Nature](https://doi.org/10.1038/s41586-025-09255-w)) [P] | Same; edge-friendly |
| Cost | About USD 0-50 | Our estimate: USD 2k-35k at about USD 1-3 per GPU-hour [M, rental price not verified] |
| Bigger cost than compute | None | **Data collection.** Generic EMG needed thousands of people. With about 100 people (emg2qwerty), generic CER is 55.38% vs 11.28% fine-tuned ([emg2qwerty](https://github.com/facebookresearch/emg2qwerty)) [P] |

> **Our take:** The 16 GB AMD GPU is useful only for LoRA or pretraining on public data. PyTorch ROCm on Windows is less mature than CUDA, and some foundation-model repos assume CUDA kernels. Keep a CPU path first and a WSL/Linux or rented-CUDA fallback. This is our judgement, not a sourced figure.

The person model needs very little compute. Euclidean alignment, adaptive batch norm and entropy test-time adaptation run on CPU and give cross-subject gains ([arXiv 2311.18520](https://arxiv.org/abs/2311.18520)) [P-abs]. Continual subject-specific fine-tuning improves stability across sessions ([arXiv 2502.06828](https://arxiv.org/abs/2502.06828)) [P-abs]. Free labels exist. ErrP-driven online adaptation reached 96% on a c-VEP BCI ([PMC3517594](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3517594/)) [S]. However, one 11-person study found naive confidence labels did better than ErrP labels, and ErrP was decoded at about 80% ([IEEE CIM 2018](https://nxtbook.com/nxtbooks/ieee/computationalintelligence_201805/index.php?startid=69)) [S]. Behaviour (backspace, undo, dwell, task completion) is likely a stronger free label than consumer ErrP.

> **Our take:** Safe silent adaptation should freeze the generic model and adapt only small parts (alignment matrix, BN statistics, a per-user adapter). Gate each update on confidence and on independent signals. Keep a held-out replay of verified data. Roll back automatically if expected calibration error on verified events gets worse. The trust guard's earlier score-calibration failure is a direct warning for this design.

## A USD 300 kit covers most signals, but midline electrodes need OpenBCI

ErrP peaks at FCz/Cz and P300 at Pz [M, standard ERP knowledge]. Muse records at TP9, AF7, AF8, TP10 with an Fpz reference [M, consistent with [Krigolson 2017](https://doi.org/10.3389/fnins.2017.00109)], so it has **no midline sites**. Neurosity Crown also has no midline sites [M]. A device with free electrode placement (OpenBCI) or fixed midline sites (g.tec Unicorn: Fz, Cz, Pz [M]) is the safe choice for ErrP and P300. Three popular devices clash with an open layer. Emotiv needs a paid licence plus a separate API licence for raw EEG; EmotivPRO Standard is USD 149/month ([Emotiv](https://www.emotiv.com/pages/emotivpro-licensing-monthly)) [P]. The Tobii consumer EULA forbids storing gaze data without a special licence ([Tobii EULA](https://gaming.tobii.com/?p=29872)) [P]. The Meta Neural Band gives decoded gestures only, not raw EMG ([Neuralang](https://neuralang.org/neural-band)) [S].

### Table 6. Devices with raw-data access (prices seen 2026-12-19)

| Device | Type | Raw access | Price | Fit | Tag |
|---|---|---|---|---|---|
| Muse 2 | EEG 4-ch frontal/temporal + PPG | Free SDK for non-commercial use; commercial needs a licence ([Muse](https://choosemuse.com/pages/developers)). BrainFlow presets p21/p50 | USD 249.99 / EUR 269.99 ([choosemuse.com](https://www.choosemuse.com/)) | P300-ish, attention; **no midline ErrP** | [P] |
| Muse S Athena | EEG + PPG + fNIRS | BrainFlow `MUSE_S_ATHENA_BOARD`, 256 Hz, `low_latency` option ([BrainFlow](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html)) | USD 474.99; about USD 404 with Black Friday code ([Wareable](https://www.wareable.com/deals/muse-black-friday-deals)) | Daily-wear comfort | [P]/[S] |
| OpenBCI Ganglion | 4-ch, any site, EEG or EMG | Open hardware and software | **USD 499 or 624.99 (two shop snapshots conflict)** ([OpenBCI](https://shop.openbci.com/collections/frontpage/products/ganglion-board)) | Cheapest correct ErrP/P300 montage | [P], price unclear |
| OpenBCI Cyton (8-ch) / +Daisy (16-ch) | EEG/EMG | Open | USD 999-1,249 / 1,999-2,499 (conflict) ([OpenBCI](https://shop.openbci.com/products/cyton-biosensing-board-8-channel)) | Serious version | [P], price unclear |
| Neurosity Crown | EEG 8-ch, 256 Hz | SDKs, BrainFlow, LSL, no licence gate | USD 1,499 (one source says 899-1,199) ([Neurosity](https://neurosity.co/guides/neurosity-crown-vs-muse-s)) | No midline; little independent validation | [S], vendor |
| g.tec Unicorn Hybrid Black | EEG 8-ch with Fz, Cz, Pz | BrainFlow-supported | About EUR 1,000-1,500 | Good ErrP/P300 sites | [M] for price and sites |
| MindRove Armband | EMG 8-ch, 500 SPS | SDK in C++, C#, Python, MATLAB; LSL | USD 729 list / 679 sale; Armband 2 USD 899 / 799 ([MindRove](https://mindrove.com/product/emg-armband/)) | Raw EMG for "yes" | [P] |
| MyoWare 2.0 + microcontroller | DIY EMG | Open | About USD 40-60 | Cheapest EMG | [M] |
| Webcam + WebEyeTrack / MediaPipe | Gaze, blink, face | On-device | Free (existing webcam) | 1.4-4° gaze; screen-region level, not word level ([Frontiers 2024](https://www.frontiersin.org/journals/robotics-and-ai/articles/10.3389/frobt.2024.1369566/full)) [S] | [P-abs] |
| Emotiv EPOC X | EEG 14-ch | Paid raw + API licence | USD 149/month software | Avoid for open core | [P] |
| Meta Neural Band | EMG | Decoded gestures only (beta) | n/a | Later "input adapter" only | [S] |

### Table 7. Starter kit options

| Kit | Contents | Approx. cost (2026-12-19) | Covers | Does not cover |
|---|---|---|---|---|
| **A. Zero hardware** | Existing webcam + public datasets + BrainFlow synthetic/playback boards ([BrainFlow](https://brainflow.readthedocs.io/en/stable/SupportedBoards.html)) [P] | USD 0 | Live gaze, blink, face; replayed EEG/EMG | Live EEG/EMG |
| **B. Cheapest workable** | Muse 2 + MyoWare EMG + Arduino + webcam | About USD 300 | Frontal EEG, P300-ish at odd sites, PPG, "yes" via EMG, gaze | Midline ErrP |
| **C. Recommended** | OpenBCI Ganglion (2 ch EEG at FCz/Pz with gold cup electrodes and paste, 2 ch forearm EMG) + webcam + photodiode | About USD 550-700 (electrodes about USD 50-80 [M]) | ErrP, P300, EMG "yes", gaze, timing check | Daily comfort; 4 channels only |
| **D. Recommended plus** | Kit C + MindRove armband (8-ch EMG) | About USD 1,250-1,400 | Better EMG; frees all Ganglion channels for EEG | — |
| Optional later | Muse S Athena for daily wear | +USD 475 | Comfort, PPG, fNIRS | Midline sites |

Pipeline software reuses Fidetype's stack. BrainFlow feeds an LSL outlet. Browser gaze goes to LSL through a small websocket bridge. Every AI action, screen change and key goes to an LSL marker stream. A Python process epochs around markers (ErrP 0-800 ms after the AI action) and emits state events with calibrated probabilities on their own LSL stream. The trust guard consumes those events. Closed-loop delay should stay under 100 ms ([PMC11997080](https://pmc.ncbi.nlm.nih.gov/articles/PMC11997080)) [P-abs]. BLE adds variable delay of tens of milliseconds and screens add lag that software timestamps cannot see, so a one-time photodiode test is needed [M]. MNE-LSL, Timeflux, ezmsg and pyRiemann are candidate tools [M, not checked this session].

## Phase 0 runs on CC BY data, and the CC BY-NC sets stay demo-only

### Table 8. Public datasets and licences

| State | Dataset | Device / size | Licence | Commercial use | Tag |
|---|---|---|---|---|---|
| P300 / surprise | **bigP3BCI** ([PhysioNet](https://physionet.org/content/bigp3bci/)) | Research EEG; about 326 people incl. ALS (unverified hand sum) | **CC BY 4.0** | Yes | [P-abs] |
| EEG + eye | **EEGEyeNet** ([arXiv 2111.05100](https://arxiv.org/abs/2111.05100v2); [OSF](https://doi.org/10.17605/OSF.IO/KTV7M)) | 128-ch EEG + infrared eye tracker; 356 people, >47 h | **CC BY 4.0** | Yes | [P-abs] |
| Workload | **STEW** ([IEEE DataPort](https://ieee-dataport.org/open-access/stew-simultaneous-task-eeg-workload-dataset)) | Emotiv EPOC 14-ch; 48 people | CC BY (IEEE account) | Yes | [P-abs] |
| Motor intent (EEG) | PhysioNet EEGMMI ([PhysioNet](https://physionet.org/content/eegmmidb/)) | 64-ch; Tai's dataset | ODC-By 1.0 | Yes | [P] |
| ErrP (observation) | BNCI 013-2015 Monitoring ErrP ([BNCI](https://bnci-horizon-2020.eu/database/data-sets)) | 64-ch; 6 people | **CC BY-NC-ND 4.0** | No; no derivatives | [P] |
| P300 / ERP spellers | BNCI 008-2014, 003-2015, AMUSE and others ([BNCI](https://bnci-horizon-2020.eu/database/data-sets)) | 8-63 ch; 8-21 people | CC BY-NC-ND 4.0 | No | [P] |
| "Yes" / gestures | **generic-neuromotor-interface** ([GitHub](https://github.com/facebookresearch/generic-neuromotor-interface)) | Wrist sEMG; 100 people per task | **CC BY-NC (repo) vs CC BY-NC-SA (paper)** | No | [P] |
| Typing EMG | emg2qwerty ([GitHub](https://github.com/facebookresearch/emg2qwerty)) | 108 people, 346 h | CC BY-NC-SA 4.0 | No | [P] |
| Confusion | Confused student EEG ([MIT paper](https://people.csail.mit.edu/zp/moocshop2013/paper_8.pdf)) | NeuroSky 1-ch, band powers only; 10 people | Not verified | Unknown | [S] |
| Video memory | EEGMem, MediaEval 2022 ([arXiv 2212.06516](https://arxiv.org/pdf/2212.06516)) | Pre-extracted features; 12 people; Memento10k videos | Not retrieved | Unknown | [P-abs] |
| ErrP dry vs wet | Xavier Fidêncio et al. 2024 ([PMC11288877](https://pmc.ncbi.nlm.nih.gov/articles/PMC11288877/)) | 32-ch dry, 8-ch wet; 7 people | Not retrieved | Unknown | [P] |
| Leads to check | Healthy Brain Network movie EEG; TU Berlin EEG-NIRS n-back; Kaggle Inria BCI Challenge ErrP (26 people); NinaPro EMG; MindBigData Muse ([arXiv 2212.14746](https://arxiv.org/pdf/2212.14746)) | Various | Not verified | Unknown | [M] |

> **Contradiction:** The generic-neuromotor-interface paper says CC BY-NC-SA; the repository says CC BY-NC. Both forbid commercial use.

There is **no open ErrP dataset from Muse or Emotiv**, and **no large open consumer-device dataset of video plus later memory test plus eye tracking**. A 20-30 person dataset with OpenBCI or Muse plus webcam gaze would itself be a contribution.

### Table 9. Phased plan

| Phase | Hardware | Work | Data and licences | Pass criterion |
|---|---|---|---|---|
| **Phase 0: zero hardware** (now) | Existing PC + webcam | 1. Define the state-event schema (signal, probability, abstain flag, window, source sensors). 2. Build LSL marker stream for AI actions and a webcam gaze/blink/face bridge. 3. ErrP detector with calibrated probabilities and abstention. 4. P300 surprise detector. 5. EMG "yes" detector feeding the trust guard. 6. Workload baseline with artefact-only controls (blink rate, EOG, EMG regressors). 7. Replay through BrainFlow playback board to measure latency. 8. Webcam-only "work log" demo (see below) | bigP3BCI, EEGEyeNet, STEW, EEGMMI (commercial-safe). BNCI ErrP and Meta EMG for **internal benchmarking only** (NC / NC-ND) | Calibration curves per signal; abstain works; each EEG detector beats its artefact-only and shuffled-label nulls in replay |
| **Phase 1: cheap kit, self-recording** | Kit C (about USD 550-700) or Kit B | 1. Photodiode timing check. 2. Owner records ErrP while watching an AI assistant make planted errors. 3. Run the deciding experiment (next section) on own data. 4. Daily-use self-teaching with frozen trunk + small adapter + auto-rollback. 5. Webcam + EEG work log with next-day recall test | Own recordings, local only. Self-only, no bystander audio or video | Incremental AUC of EEG over AI + webcam is above zero across at least two sessions |
| **Phase 2: small study** | 10-30 kits or one shared kit | 1. Repeat on other people with consent. 2. Cross-person and cross-session numbers. 3. Release an open, licence-clean consumer dataset (ErrP + gaze + memory test) | Needs ethics review (externally blocked); consent forms; data-flow page | Result holds on held-out people with short calibration |

**Most promising first demo.** A desktop **"brain-indexed work log"** is the best first demo, because it runs today with no hardware. It records screen events, AI actions and webcam gaze, blink and face signals. The ghost layer emits "attention", "surprise" and "this mattered" with confidence. The app keeps the top moments and answers "what did I find important yesterday?". Test it with a next-day recall and search task against two baselines: record-everything plus LLM search, and gaze-only selection. EEG plugs in during Phase 1 as one more input. The demo then shows directly whether EEG adds anything. The second-best demo is an approval/error signal steering an LLM, in the generative-BCI line ([Spapé 2021](https://www.gwern.net/doc/reinforcement-learning/preference-learning/2021-spape.pdf)) [P-abs]. It is a more novel niche, but cheap-sensor ErrP is harder to make reliable. Inner speech should not be a first demo.

## One experiment decides whether the brain adds anything

The project's own "is the brain really adding anything" null-control tool fits this question exactly. The experiment is a **nested model comparison on a time-locked, personal state**. ErrP is the best candidate, because the event time is known (the AI's action) and the state is personal (wrong *for this user*).

| Step | Choice |
|---|---|
| Task | The owner watches an AI assistant propose or take actions (edits, search results, summaries). A known share is planted as wrong *for this user's goal*. Every action is an LSL marker |
| Label | Was this action wrong for me? Confirmed by an explicit key press after the window, or by undo |
| Model A (AI only) | The AI's own confidence, a second-LLM judge, and stimulus features |
| Model B (AI + body, no brain) | A + webcam gaze, blink, face action units, pupil proxy, reaction time |
| Model C (all) | B + EEG epoch 0-800 ms after the action |
| Null controls | C with EEG replaced by artefact-only features (EOG, blink, forehead EMG); C with shuffled EEG labels; C on no-signal epochs |
| Metric | **Incremental AUC of C over B**, with confidence intervals by session bootstrap; calibration error; abstain rate at matched coverage |
| Decision | If C beats B and beats the artefact-only control in at least two sessions, EEG earns a place in the layer. If not, the layer ships as eyes + EMG + behaviour, and EEG stays an optional plug-in |

A memory variant follows the same design: a video memorability model (A), plus gaze and fixation features (B), plus fixation-locked theta and alpha (C). Fixation-related theta and alpha predict later memory in free viewing ([bioRxiv 2022](https://www.biorxiv.org/content/10.1101/2022.05.24.485821v1.full.pdf)) [P-abs], so this fusion design is plausible. No study was found that tests EEG against a modern memorability model with a controlled ablation.

### Table 10. Key risks

| Risk | Evidence | Mitigation |
|---|---|---|
| **EEG adds nothing beyond eyes or AI** | Pupil beat EEG; EEG+pupil did not beat gaze alone ([ICMI 2022](https://dl.acm.org/doi/fullHtml/10.1145/3536221.3556610)) [P-abs]. ISC syncs brains, hearts and eyes, so eye and heart carry much engagement information ([bioRxiv 2021](https://www.biorxiv.org/content/10.1101/2021.09.16.460722v2.full.pdf)) [P-abs] | Run the deciding experiment first. Design the layer so it is still useful without EEG |
| **Frontal-headband artefacts** | Muse and MindWave more prone to blink and muscle artefacts; broadband power increase ([Frontiers 2017](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2017.00398/full)) [P-abs]. Consumer EEG decodes eye movement ([arXiv 2503.14322](https://arxiv.org/pdf/2503.14322)) [P-abs] | Artefact-only baselines in every result. Midline electrodes for ErrP/P300 |
| **Cross-person near chance** | NeuralBench keeps the same people in train and test because new-person decoding is "often near chance" ([UBM](https://github.com/facebookresearch/universal-brain)) [P]. Generic ErrP significantly worse than subject-specific ([PMC11288877](https://pmc.ncbi.nlm.nih.gov/articles/PMC11288877/)) [P] | Plan for short calibration; alignment + BN adaptation; report new-person numbers honestly |
| **Licences** | BNCI CC BY-NC-ND; Meta EMG non-commercial; UBM weights CC BY-NC; NeuroSkill GPLv3 | Train shipped models only on CC BY / ODC-By data or own data. Keep NC sets for internal benchmarks |
| **Detection without end-task benefit** | NeuroChat learning not significant [P-abs]; JASIST no task gain [S] | Measure end-task outcomes (recall, errors caught, time), not only classifier accuracy |
| **Scooping by NeuroSkill** | MIT system already ships agent skills for Muse/OpenBCI [P] | Read its full text now. Position on calibration, measured benefit and licence |
| **Self-teaching drift** | No weeks-long label-free safety study found | Frozen trunk, small adapters, calibration-gated rollback |
| **Conformal guarantees break under drift** | Exchangeability assumption ([arXiv 2609.04445](https://arxiv.org/pdf/2609.04445)) [P-title, from earlier research] | Calibrate across sessions; adaptive conformal |
| **Legal limits** | See next table | Local-only, consented, minimal data; no workplace or school emotion use |
| **Unverified numbers** | Many [S] and [M] items above | Keep the tags in the wiki; read full texts before public claims |

### Table 11. Law and privacy

| Rule | What it requires | Status | Tag |
|---|---|---|---|
| Colorado HB24-1058 (2024) | Neural data is "sensitive data"; consent before processing | In force | [S] ([FPF](https://fpf.org/blog/the-neural-data-goldilocks-problem-defining-neural-data-in-u-s-state-privacy-laws/)) |
| California SB 1223 (2024) | Neural data is "sensitive personal information" under CCPA | In force | [S] ([Arnold & Porter](https://www.arnoldporter.com/en/perspectives/advisories/2025/07/neural-data-privacy-regulation)) |
| Montana SB 163 (2025) | Covers "neurotechnology data"; may exclude pupil or breathing signals | Effective 1 Oct 2025 | [S] ([Legal500](https://www.legal500.com/intelligence/global/privacy/you-read-my-mind-neural-data-and-the-new-wave-of-biometric-privacy-protections)) |
| Connecticut SB 1295 (2025) | Neural data (CNS only) needs consent | **Effective date conflicts: 1 Jul 2025 vs 1 Jul 2026** | [S] ([Technology Blindspot](https://technologyblindspot.com/2026/08/07/your-clients-brain-is-regulated-in-five-states-and-discoverable-in-all-fifty/)) |
| US MIND Act (S. 2925) | FTC study only; no direct rules | Introduced Sept 2025; not passed | [P] ([congress.gov](https://www.congress.gov/119/bills/s2925/BILLS-119s2925is.htm)) |
| EU AI Act Art. 5(1)(f) | Bans emotion inference from biometric data at work and in education, except medical or safety | Prohibitions apply from 2 Feb 2025 | [P] ([AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5)); date [M] |
| EU AI Act exemptions | Personal non-professional use; scientific research | Check before relying | [M] |
| GDPR Art. 9 / household exemption | EEG/EMG often health data; explicit consent; personal use exempt | Check before relying | [M] |
| UNESCO Neurotechnology Recommendation | Mental privacy; voluntary opt-in at work | Adopted Nov 2025; non-binding | [P-abs] ([UN News](https://news.un.org/en/story/2025/11/1166277)) |
| Chile, Girardi v. Emotiv (2023) | Court ordered deletion of EEG data | Precedent | [S] ([Stanford Law](https://law.stanford.edu/2026/04/27/even-chiles-neurorights-leave-inferred-mental-data-in-a-gray-zone/)) |
| Audio recording of others | One-party vs all-party consent varies by US state | Check before any room-audio life log | [M] |

> **Our take:** A local-only open-source tool that never sends data to the project usually makes the user, not the project, responsible for the data. Obligations start when someone runs a cloud service, collects other people's data, or uses the layer at work or school. The defaults should be: no cloud and no telemetry; raw signals stay on the machine; an opt-in screen that names each signal; store derived state events by default and raw buffers only on request; delete-all in one step; encryption at rest; a README notice "not for workplace or school emotion monitoring"; and no output named "emotion". In Phase 1, record the screen and agent events, not the room.

## Conclusion

The research changes the plan in one important way. The ghost layer is not mainly a brain-decoding problem. It is a **measurement and trust problem**. The signals that work on cheap sensors (EMG "yes", webcam gaze, time-locked ErrP) are already known. The gap that nobody has filled is a layer that states, per signal and per person, how sure it is and how much the brain adds beyond the eyes and the AI. Fidetype already has the rarest parts: a conformal trust guard and a null-control "is the brain adding anything" check. Competitors such as NeuroSkill and NeuroChat do not publish these. So the layer can start webcam-first and earn its "brain" label through one experiment, instead of assuming it.

This also sets the adoption route. An OpenTelemetry-like standing comes from a small stable schema (state event, probability, abstain, provenance) that works with zero hardware on day one, and then gets better as sensors are added. EEG is then a plug-in that must show its incremental value, not a requirement. If the deciding experiment comes out negative, the layer still ships, and that honest result is itself the credibility that hype-heavy competitors lack. The real long-term bottleneck is data from many people, not GPUs. An open, licence-clean consumer dataset of ErrP, gaze and memory is the asset to build in Phase 2.
