# Briefing 2026-12-13: landscape check and error signals

Ingest steps 1 and 2 only. No wiki page is written yet. The owner discusses the takeaways first.
Checked on 2026-12-12 with Crossref, Europe PMC, the OpenNeuro, Dryad and arXiv pages, and the full text where we stored it.
All local paths are under `references/papers/` (git-ignored). Each source has a row in [`../README.md`](../README.md).

## 1. Hasson lab (Princeton) + Google Research: ECoG and language models

| Item | Verified facts | Citation / link | Licence | Local copy |
|---|---|---|---|---|
| Goldstein et al. 2022 | Title correct. 9 participants listened to a 30-min podcast during ECoG. Three shared principles: (1) next-word prediction **before** word onset, (2) **post-onset surprise** from pre-onset predictions, (3) contextual embeddings. 1,339 electrodes (Fig. 3a). 32 authors; Hasson last. | Nature Neuroscience 25, 369–380 (Mar 2022). https://doi.org/10.1038/s41593-022-01026-4 | CC BY 4.0 | `goldstein_2022_natneurosci_s41593-022-01026-4.pdf` + `.txt` |
| Goldstein et al. 2025 | Title: "A unified acoustic-to-speech-to-language embedding space captures the neural basis of natural language processing in everyday conversations". Whisper embeddings (acoustic, speech, language) linearly predict ECoG. **4 patients**, about **100 h** of real conversations, 644 electrodes analysed. Language-to-speech order before articulation; speech-to-language after. | Nature Human Behaviour 9, 1041–1055 (online 2025-03-07). https://doi.org/10.1038/s41562-025-02105-9 | CC BY-NC-ND 4.0 | `goldstein_2025_nathumbehav_s41562-025-02105-9.pdf` + `.txt` |
| Zada et al. 2025 (the data behind 2022) | "Podcast" ECoG dataset: 9 participants, 1,330 electrodes (grid, strip, depth), 30-min "This American Life" story, word-timed transcript, 5 feature sets incl. GPT-2 XL embeddings, high-gamma derivatives. | Scientific Data 12, 1135 (2025). https://doi.org/10.1038/s41597-025-05462-2 ; data OpenNeuro ds005574 | paper CC BY-NC-ND 4.0; **data CC0** | `zada_2025_scidata_s41597-025-05462-2.pdf` + `.txt` |

## 2. Connectomes

| Item | Verified facts | Citation / link | Licence | Local copy |
|---|---|---|---|---|
| H01 (Google + Harvard, Lichtman) | Title: "A petavoxel fragment of human cerebral cortex reconstructed at nanoscale resolution". About 1 mm³ of human temporal cortex (removed in epilepsy surgery). About **57,000 cells**, about 230 mm of blood vessels, about **150 million synapses**, **1.4 petabytes**. Glia outnumber neurons 2:1. All memory numbers are correct. | Shapson-Coe, Januszewski, ..., Lichtman (31 authors). Science 384, eadk4858 (2024-05-10). https://doi.org/10.1126/science.adk4858 | journal copyright (Science) | link only |
| MICrONS | "Functional connectomics spanning multiple areas of mouse visual cortex". Mouse, not human. Numbers not checked. | The MICrONS Consortium et al., Nature 640, 435–447 (2025-04-09). https://doi.org/10.1038/s41586-025-08790-w | CC BY 4.0 | link only (open access; not fetched to save space) |
| FlyWire | "Neuronal wiring diagram of an adult brain" (adult *Drosophila*). Numbers not checked. | Dorkenwald et al. (294 authors), Nature 634, 124–138 (2024-10-02). https://doi.org/10.1038/s41586-024-07558-y | CC BY 4.0 | link only (open access; not fetched) |

## 3. DeepMind neuroscience

| Item | Verified facts | Citation / link | Licence | Local copy |
|---|---|---|---|---|
| Banino et al. 2018 | "Vector-based navigation using grid-like representations in artificial agents". 26 authors; Kumaran last. | Nature 557, 429–433 (May 2018). https://doi.org/10.1038/s41586-018-0102-6 | journal copyright | link only |
| Dabney et al. 2020 | "A distributional code for value in dopamine-based reinforcement learning". 7 authors: Dabney, Kurth-Nelson, Uchida, Starkweather, Hassabis, Munos, Botvinick. | Nature 577, 671–675 (online 2020-01-15). https://doi.org/10.1038/s41586-019-1924-6 | journal copyright | link only |

## 4. Google Brain2Music

| Item | Verified facts | Citation / link | Licence | Local copy |
|---|---|---|---|---|
| Brain2Music | Preprint arXiv:2307.11078 (v1, 2023-07-20), 7 authors: Denk, Takagi, Matsuyama, Agostinelli, Nakai, Frank, Nishimoto. fMRI → MuLan embedding → MusicLM (or retrieval). Output matches genre, instrumentation, mood. **Now published** with a new title: "Text-to-music generation models capture musical semantic representations in the human brain". | Nature Communications 17, 91 (2026). https://doi.org/10.1038/s41467-025-66731-7 ; preprint https://arxiv.org/abs/2307.11078 | journal CC BY-NC-ND 4.0; preprint arXiv non-exclusive | `denk_2026_natcommun_s41467-025-66731-7.pdf` + `.txt` (journal version) |

## 5. Academic speech BCIs

| Item | Verified facts | Citation / link | Licence | Local copy |
|---|---|---|---|---|
| Metzger et al. 2023 (UCSF, Chang) | High-density ECoG; one participant. Text, speech audio and facial avatar. Text: median **78 words/min**, median **WER 25%**. Decoders trained in under 2 weeks. | Nature 620, 1037–1046 (2023-08-23). https://doi.org/10.1038/s41586-023-06443-4 | journal copyright | link only |
| Littlejohn et al. 2025 (UCSF, Chang + Anumanchipalli) | "A streaming brain-to-voice neuroprosthesis to restore naturalistic communication". ECoG; RNN-transducer; decoding in **80-ms increments**. Generalised to single units and EMG. Published in **Nature Neuroscience** (not Nature). | Nature Neuroscience 28, 902–912 (online 2025-03-31). https://doi.org/10.1038/s41593-025-01905-6 | journal copyright | link only |
| Wairagkar et al. 2025 (UC Davis) | "An instantaneous voice-synthesis neuroprosthesis". 256 microelectrodes in ventral precentral gyrus; participant T15 (ALS). Closed-loop voice; intonation and short melodies. Processing within about 10 ms (press and PMC text; not checked in a stored copy). | Nature 644, 145–152 (online 2025-06-12). https://doi.org/10.1038/s41586-025-09127-3 | journal copyright | link only |
| Kunz et al. 2025 (Stanford, Willett) | "Inner speech in motor cortex and implications for speech neuroprostheses". **4 participants**. Real-time inner-speech decoding, 125k-word vocabulary. "Password" = keyword "chittychittybangbang": detected (or correctly not detected) with **98.75%** accuracy (95% CI 93.23–99.97%), participant T12, 80 trials. Willett is last author; Kunz is first. | Cell 188, 4658–4673.e17 (Aug 2025). https://doi.org/10.1016/j.cell.2025.06.015 | CC BY 4.0 | `kunz_2025_cell_inner_speech_europepmc.xml` + `.txt` (no PDF reachable) |

## 6. Industry (press, not peer reviewed)

| Item | Verified facts | Source | Kind |
|---|---|---|---|
| Synchron + NVIDIA | Model name **Chiral** ("cognitive AI brain foundation model"). Announced **2025-03-19** at NVIDIA GTC 2025. Plan: NVIDIA Holoscan for real-time decoding, Cosmos for environment awareness, then train on de-identified neural data (press says about 20 patient-years). Demo: Stentrode + Apple Vision Pro. A roadmap, not a released model. | Business Wire 2025-03-19: https://www.businesswire.com/news/home/20250319964709/en ; Fierce Biotech: https://www.fiercebiotech.com/medtech/synchron-and-nvidia-set-sights-ai-model-trained-direct-brain-activity | press |
| Merge Labs | Launched publicly **2026-01-15** with a **$252M seed** (OpenAI among investors; also Bain Capital, Gabe Newell). Co-founders: Sam Altman, Alex Blania, Sandro Herbig, Tyson Aflalo, Sumner Norman, Mikhail Shapiro. Modality: **non-invasive / minimally invasive, ultrasound plus molecules** instead of electrodes; Butterfly Network is its ultrasound-on-chip partner. Reported spin-out from Forest Neurotech. | TechCrunch 2026-01-15: https://www.techcrunch.com/2026/01/15/openai-invests-in-sam-altmans-brain-computer-interface-startup-merge-labs/ ; Bloomberg: https://www.bloomberg.com/news/articles/2026-01-15/altman-s-merge-raises-252-million-to-link-brains-and-computers | press |

## Facts I corrected
1. Goldstein 2022: correct as stated. The ECoG data is now public (Podcast dataset, CC0). It has 9 participants and 1,339 electrodes in the paper (1,330 in the dataset paper).
2. Goldstein 2025: the venue is **Nature Human Behaviour** (your "?" was right). It uses **4 patients** and about 100 h of free conversation, not a podcast.
3. H01: all numbers are correct. The paper title is "A petavoxel fragment of human cerebral cortex...". Do not call it "H01 connectome" in a citation.
4. Brain2Music: it is not only an arXiv preprint. It is now in **Nature Communications 17, 91 (2026)**, with a **different title**.
5. Littlejohn 2025 is in **Nature Neuroscience**, and Anumanchipalli is co-senior author.
6. Kunz 2025: Willett is the senior (last) author. The password accuracy is **98.75%** in **one participant (T12)**. The paper has 4 participants in total.
7. Synchron's model has a name: **Chiral** (March 2025). It is an announcement, not a published model.
8. Merge Labs: launched in January 2026 (not 2025). The modality is ultrasound plus molecular interfaces, not implanted electrodes.
9. Hou et al. 2025 (our existing page): the full text now confirms extra numbers (below). The data is **not public yet** ("available upon publication").

## 7. Idea: use the user's own error / surprise signal to catch unintended words

### Best papers (3–6)
| Paper | What it shows | Numbers | Licence / local |
|---|---|---|---|
| Hou et al. 2025, bioRxiv (UC Davis; T15, T12) | Speech motor cortex (vPCG) and IFG fire an error signal when a speech BCI **displays a wrong word**. Signal starts about 250 ms after display. It also encodes the error **type** (pseudoword, minimal pair, homophone, synonym). | Word Copy Task 90.8% (T15) / 77.9% (T12). Speech-BCI sentence task only 65.7% (eye-tracker alignment; LM corrects errors, so user attends less). Online "Emphasized Feedback" prototype: 254 words, 79.5% correctly classified, 76.5% of errors detected at 8.5% false positives, window 300–550 ms. | CC BY-NC-ND 4.0; `hou_2025_biorxiv_error_encoding.pdf` |
| Mehdizadeh et al. 2023, IEEE EMBC (Microsoft Research) | Closest match to our idea in EEG: a **predictive-text** system shows a wrong word; EEG shows an ErrP-like response, and pupil size changes. Effect depends on how much the user relies on the suggestion. | 10 adults, 3 excluded; 32-ch EEG; Fz; difference peaks at about 480 ms (negative) and 720 ms (positive). Mostly not significant: a weak signal. No single-trial accuracy. | IEEE copyright; link only |
| Schmidt, Blankertz, Treder 2012, BMC Neurosci | Online ErrP detection in an EEG speller vetoes wrong letters. | 11 participants; single-trial 89.1% (AUC 0.90); spelling speed +49.0%. | CC BY 2.0; stored |
| Even-Chen et al. 2017, J Neural Eng (Stanford, Shenoy) | Intracortical **outcome error** signal in M1/PMd of macaques; real-time "detect-and-act" undo. | 96% after trial end, 84% before. | journal copyright; link only |
| Milekovic et al. 2013, PLoS ONE | ECoG error detection in humans during continuous movement. | Tolerance 300–400 ms; small electrode subsets keep 82% (outcome) / 74% (execution) of the information. | CC BY 4.0; stored |
| Chavarriaga, Sobolewski, Millán 2014, Front Neurosci (review) + Spüler & Niethammer 2015 | Review of ErrP use in BMIs; continuous-feedback ErrPs and error types. | Spüler: 10 subjects; execution vs outcome errors differ; no severity effect. | CC BY 4.0; both stored |

Surprise side (comprehension, not BCI): Goldstein 2022 principle 2 (post-onset surprise in ECoG, about 400 ms) is the N400-like signal on natural speech.

### Public datasets that could test the idea
| Dataset | Link | Licence | Size | Modality | Error / surprise events? | Usable without a DUA? |
|---|---|---|---|---|---|---|
| Podcast ECoG (Zada 2025) | https://openneuro.org/datasets/ds005574 (v1.0.3) | CC0 | 6.05 GB | ECoG/iEEG, 9 people, 1,330 electrodes | **Surprise yes**: word onsets + transcript; we compute LM surprisal. No errors. | **Yes** |
| Broderick et al. 2018 natural speech EEG | https://doi.org/10.5061/dryad.070jc | CC0 1.0 | 14.8 GB | EEG, natural speech listening (channel count not checked) | Surprise via semantic dissimilarity / we compute surprisal. No errors. | Yes |
| Brennan "Alice" EEG | https://doi.org/10.7302/Z29C6VNH | not verified (site 403) | not checked | EEG, 49 datasets | Word table with surprisal (n-gram, RNN, CFG) | Probably; licence to check |
| BNCI 013-2015 Monitoring ErrPs | https://bnci-horizon-2020.eu/database/data-sets ; NEMAR nm000168 | CC BY-NC-ND 4.0 | about 2.0 GB | EEG 64-ch, 512 Hz, 6 subjects x 2 sessions | **Errors yes**: cursor moves wrong with 20% / 40% probability (observed errors) | Yes (non-commercial; no redistribution of changed data) |
| BCI-Double-ErrP (Cruz, Pires, Nunes) | https://doi.org/10.21227/6wpz-g759 | CC BY 4.0 | 854 MB | EEG, P300 speller (g.USBamp, 256 Hz) | **Errors yes**: primary ErrP (wrong letter) and secondary ErrP (wrong auto-correction) | Free IEEE account needed (page also says "subscription": unclear) |
| BCI Challenge @ NER 2015 (Kaggle) | https://www.kaggle.com/c/inria-bci-challenge | not verified (competition rules) | not checked | EEG 56-ch, 26 subjects, P300 speller | **Errors yes**: feedback correct / wrong per word | Kaggle login + rule acceptance |
| BNCI 007-2014 failing controller | https://bnci-horizon-2020.eu/database/data-sets | CC BY-NC-ND 4.0 | not checked | EEG 32 + EOG + EMG | Likely (controller fails on purpose); not checked | Yes |
| Brain-to-Text '25 (T15, Card 2024) — **already local in part** | https://doi.org/10.5061/dryad.dncjsxm85 | CC0 | `t15_copyTask_neuralData.zip` not local | Intracortical 256-ch | `t15_copyTask.pkl` (local) has cue vs online-decoded sentence for 1,718 trials, so online word errors exist. **Unknown** whether the neural trials cover the time after each word is shown, and there are no word-display timestamps. | Yes (CC0) |
| Hou et al. 2025 error data | not released ("upon publication") | — | — | Intracortical | Yes, the ideal set | **Not available** |

No public intracortical or ECoG dataset with labelled "decoder showed a wrong word" events was found.

> **Our take:** The idea is **partly testable now** with public data, but only through proxies. The exact case (a decoder or LLM writes a word the user did not intend) is in Hou et al. and in Mehdizadeh et al., and neither dataset is public. Two proxies are open: (a) **surprise** in natural speech (Podcast ECoG, CC0, 6 GB; Broderick EEG, CC0), and (b) **observed-error ErrPs** in EEG BCIs (BNCI 013-2015, Double-ErrP). Hou shows that a wrong decoded word gives a stronger, more specific signal than plain surprise, so a proxy result is a lower bound, not proof.
>
> **First cheap experiment (needs the owner's OK for a 6 GB download):** on Podcast ECoG, compute per-word surprisal with a small causal LM (CPU), then train a per-participant logistic regression on post-onset high-gamma (0–600 ms) to separate the top and bottom surprisal quintiles. Report AUC with a word-shuffle permutation test and leave-one-segment-out splits. This needs no GPU and replicates Goldstein principle 2 as a single-word detector. A second step: train a cross-subject ErrP detector on BNCI 013-2015 (2 GB, NC-ND, research only) to get a scalp-EEG baseline.
>
> A free check before any download: read the Brain-to-Text '25 loader code to see if the copy-task neural trials extend past each word's display. If yes, T15 data could test the real case.
