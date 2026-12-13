# Briefing 2026-12-13 (b): UBM language datasets for our niche, and the T15 post-display check

Ingest steps 1 and 2 only. No wiki page is written yet. The owner discusses the takeaways first.
No dataset was downloaded. We read only code, metadata and host APIs.
This briefing does not repeat the [landscape and error-signal briefing](2026-12-13-landscape-and-error-signals.md) of the same day. It adds to it.

Sources used:
- `references/repos/neuroai/` (MIT; commit `830d162`, 2026-12-11; row in [`../README.md`](../README.md)).
- OpenNeuro GraphQL API, OSF API v2 (licence only: the file listing hit HTTP 429), Zenodo API, Hugging Face API. All checked 2026-12-13.
- Local, read-only: `<bci-data>\brain-to-text-25\` (pkl and HDF5) and `references/papers/hou_2025_biorxiv_error_encoding.txt`.

Legend: **[v]** = checked on the host page or API today. **[nf]** = from the `neuralfetch` class or the NeuralBench table only. **[u]** = not verified.

---

## Part A. The UBM dataset catalogue

### A.1 Where the catalogue is

| Item | Where | What it holds |
|---|---|---|
| Study classes | `neuralfetch-repo/neuralfetch/studies/*.py` | 93 files, 241 classes (many are MOABB subsets). Each class has `url`, `licence`, `bibtex`, a docstring and `StudyInfo` (subjects, event types, channels, sample rate). |
| UBM pretraining list | `neuralbench-repo/neuralbench/plots/_models.py`, `_PT_UNIVERSAL_BRAIN` | **529 study names** (the paper says 526). |
| NeuralBench study table | `docs/_static/landing/data-04.json` (`datasets_table`) | 234 studies with device, tasks, participants, recordings, estimated hours, BibTeX. |
| Task configs | `neuralbench-repo/neuralbench/tasks/<device>/<task>/config.yaml` (+ `datasets/*.yaml` variants) | Default study, split rule, target, window. |

Three facts limit what the public code gives:
1. **Most of the 529 studies have no public Study class.** Only 93 study files ship. For example, `Gwilliams2022Neural`, `Armeni2022Ten`, `Zada2025Podcast`, `Broderick2018Electrophysiological`, `Lebel2023Natural`, `Jie2026Seeg` and `Ozdogan2025LibriBrain` appear only as names. Generic OpenNeuro (`DsNNNNNN`) and NEMAR (`NmNNNNNN`) entries are also names only.
2. **Only the EEG Extended suite ships** (`registry.py`: `FULL_SUITE_DEVICES = ("eeg",)`). For MEG, iEEG and fMRI, the split rules of non-default datasets "plugins keep to themselves". So we see the split for a default study only.
3. Some NeuralBench rows are "Unnamed ... (review pending)". We matched them to the default study of their task config: MEG 3 = `Armeni2022Ten`, fMRI 1 = `Lebel2023Natural`, iEEG 29 = `Jie2026Seeg`, iEEG 7 = `Tang2017Intonational`. Inferred, not certain: iEEG 6 = Brain Treebank (`Wang2024Brain`), iEEG 1 = `Verwoert2022Dataset`, EEG 2 = `Xiao2026Pkueeg`.

### A.2 NeuralBench split rules for language tasks (default studies)

| Task | Default study | Split | New people in test? |
|---|---|---|---|
| meg/word, meg/speech, meg/sentence | Armeni2022Ten | `SklearnSplit` by **session** (chapter); 10–20 % test | No |
| meg/typing, eeg/typing | Levy2026 (SpanishBCBL) | `SimilaritySplit`, 20 % test | No |
| eeg/speech | Brennan2019 | `PredefinedSplit`: sentences after sentence 67 | No |
| eeg/sentence | ZuCo | by **run**, 20 % test | No |
| eeg/word | Nieuwland2018 | by **sequence item**, 10 % test | No |
| eeg/n400 | Kappenman2021 ERP CORE N400 | by **subject**, 20 % test | **Yes** |
| ieeg/phoneme, word, sentence, speech | Jie2026Seeg | `PredefinedSplit`: block 4 | No (ieeg/speech has a second, subject split variant) |
| ieeg/produced_word, produced_speech | Angrick2025 (1 person) | 2 named sessions | No |
| fmri/speech, fmri/word | Lebel2023 | `PredefinedSplit` (held-out story) | No |

> **Our take:** this confirms the wiki note on [NeuralBench](../../wiki/entities/neuralbench.md). Only eeg/n400 tests new people among the language tasks. A held-out-person track is still open ground.

### A.3 Language-related studies (perceived speech, reading, speaking, typing)

Hours and NeuralBench (NB) use come from `data-04.json`. "Pretrain only" = in the UBM pretraining list, not in NB. Sizes are the whole dataset unless a subset is named.

**MEG**

| Study (class) | Citation | People | Hours | Size | Licence | Access | Host | Word / phoneme timing | NB use, split |
|---|---|---|---|---|---|---|---|---|---|
| MEG-MASC (`Gwilliams2022Neural`) | Gwilliams et al., Sci Data 10, 862 (2023); NB cites Nat Commun 2022, doi 10.1038/s41467-022-34326-1 | 27 | 21.6 | **[u]** (OSF API 429) | CC0 1.0 **[v]** (OSF API) | open | https://osf.io/ag3kj | words + phonemes (docs example shows `Word` events) | meg/word, speech, sentence (Extended; split not public) |
| Armeni 10-h narrative (`Armeni2022Ten`) | Armeni et al., Sci Data (2022) | 3 (10 sessions each) | 39.7 | **[u]** | Donders DUA **[u]** (page shows no licence) | login | https://data.ru.nl/collections/di/dccn/DSC_3011085.05_995 | words (paper) **[u]** | **core default** for meg/word, speech, sentence; split by session |
| LPP-Listen (`Bel2026PetitListen`) | Bel et al. 2026 (French *Le Petit Prince*) | 58 | – | 477.6 GB **[v]** | CC0 **[v]** | open | OpenNeuro ds007523 | Word, Sentence, Text, Audio **[nf]** | pretrain only |
| LPP-Read (`Bel2026PetitRead`) | same | 50 | – | 320.6 GB **[v]** | CC0 **[v]** | open | OpenNeuro ds007524 | Word, MissedWord (reading) **[nf]** | pretrain only |
| LibriBrain (`Ozdogan2025LibriBrain`) | Özdogan et al., NeurIPS 2025 D&B | 1 | 56.1 | 552.2 GB repo tree **[v]** | CC BY-NC 4.0 **[v]** | open | HF `pnpl/LibriBrain` | words + phonemes | meg/word (Extended) |
| LibriBrain100 (`Mantegna2026Libribrain100`) | Mantegna et al., arXiv:2608.25204 (search result, not read) | 33 (1 deep + 32 × ~40 min) **[u]** | ~104 **[u]** | LibriBrain2 238.5 GB **[v]**; competition set 5.68 GB **[v]** | CC BY-NC 4.0 **[v]** | open | HF `pnpl/LibriBrain2`, `pnpl/LibriBrain-Competition-2026` | words | pretrain only |
| MOUS (`Schoffelen2019TwoListen/Read`) | Schoffelen et al., Sci Data (2019) | 204 **[u]** | – | **[u]** | Donders DUA **[nf]** | login | https://data.ru.nl/collections/di/dccn/DSC_3011020.09_236 | words (sentences, word lists) | pretrain only |
| SpanishBCBL (`Levy2026Noninvasive{Meg,Eeg}`) | Lévy et al., Nat Neurosci 29 (2026) | 23 MEG / 20 EEG (NB) | 17.2 each | local already | CC BY-NC 4.0 **[nf]** | HF licence prompt | HF `bcbl190626/SpanishBCBL` | keystrokes, words | core meg/typing, eeg/typing |
| Appleseed audiobook | OpenNeuro ds007870 | 13 | – | 34.9 GB **[v]** | CC0 **[v]** | open | ds007870 | not checked | pretrain only (`Ds007870`) |
| BCCWJ-MEG (Japanese reading) | OpenNeuro ds007763 | 35 | – | 36.4 GB **[v]** | CC0 **[v]** | open | ds007763 | not checked | pretrain only |
| Auditory single words | OpenNeuro ds004276 | 19 | – | 16.1 GB **[v]** | CC0 **[v]** | open | ds004276 | single words | pretrain only |
| Syntax frequency tagging | OpenNeuro ds003703 | 34 | – | 99.2 GB **[v]** | CC0 **[v]** | open | ds003703 | not checked | pretrain only |
| HCP-MEG Story-Math | Larson-Prior et al. 2013 | 82 **[nf]** | – | **[u]** | HCP DUA | login | HCP | block events only | pretrain only |

**EEG**

| Study (class) | Citation | People | Hours | Size | Licence | Access | Host | Word timing | NB use, split |
|---|---|---|---|---|---|---|---|---|---|
| Nieuwland 2018 (`Nieuwland2018Large`) | eLife 7:e33468 | 295 **[nf]** (NB: 222) | 213.7 | **[u]** (OSF 429) | CC BY 4.0 **[v]** (OSF API) | open | https://osf.io/eyzaq | RSVP words, predictable vs unpredictable article/noun | core eeg/word; split by item |
| ERP CORE N400 (`Kappenman2021ErpN400`) | Kappenman et al., NeuroImage 2021 | 40 | 6.4 | **[u]** | CC BY 4.0 **[nf]** | open | OSF (via MOABB) | word pairs | core eeg/n400; **split by subject** |
| Brennan "Alice" (`Brennan2019Hierarchical`) | PLoS ONE 14:e0207741 | 33 | 6.7 | **[u]** (Deep Blue 403) | CC BY 4.0 **[nf]**, host **[u]** | Globus | doi 10.7302/746w-g237 | words + sentences | core eeg/speech; sentence-position split |
| Broderick 2018 | Curr Biol 2018 | 19 **[u]** | – | 14.84 GB **[v]** (briefing a) | CC0 **[v]** | open | doi 10.5061/dryad.070jc | word onsets (semantic dissimilarity) | pretrain only |
| ZuCo (`Hollenstein2018Zuco`) | Sci Data 5:180291 | 12 (NB 11) | 16.7 | **[u]** | CC BY 4.0 **[v]** | open | https://osf.io/q3zws | eye-tracking fixations per word | core eeg/sentence; split by run |
| LPPHK (`Momenian2024PetitEeg`) | Sci Data 2024 (Cantonese) | 52 on host (NB 45) | 18.3 | 39.8 GB all; **EEG 20.95 GB** **[v]** | CC0 **[v]** | open | ds004718 | words | eeg/speech (Extended), block split |
| Stoll 2025 (`Stoll2025Auditory`) | PLoS Biol, doi 10.1371/journal.pbio.3003407 | 66 on host (NB 52) | 66.9 | 110.7 GB **[v]** | CC0 **[v]** | open | ds006434 | words (two-talker attention) | eeg/word (Extended), split by chapter |
| SparrKULee (`Accou2024Sparrkulee`) | Accou et al., Data 9(8):94 (2024) | 85 | – | >100 GB **[u]** | CC BY-NC 4.0 **[u]** (portal listing) | request for some files | KU Leuven RDR | not checked | pretrain only |
| Fuglsang 2017 (`Fuglsang2017Noise`) | Zenodo 1199011 | 18 **[u]** | – | 18.27 GB **[v]** | CC BY-NC 4.0 **[v]** | open | Zenodo | audio only **[u]** | pretrain only |
| Semantic imagination (`Wilson2023Eeg`) | ds004306 | 12 | – | 0.69 GB **[v]** | CC0 **[v]** | open | ds004306 | words (stimulus) | not in NB language tasks |
| PKU EEG (`Xiao2026Pkueeg`) | not found | 25 **[u]** | 145.7 **[u]** | **[u]** | **[u]** | **[u]** | not found | words | eeg/speech (Extended) |

**iEEG**

| Study (class) | Citation | People | Hours | Size | Licence | Access | Host | Word timing | NB use, split |
|---|---|---|---|---|---|---|---|---|---|
| Podcast ECoG (`Zada2025Podcast`) | Sci Data 12:1135 (2025) | 9 | 4.5 | 6.05 GB (raw iEEG 3.45 GB) **[v]** | CC0 **[v]** | open | ds005574 | word-timed transcript | ieeg/word, speech, sentence (Extended) |
| Brain Treebank (`Wang2024Brain`) | Wang et al., NeurIPS 2024 D&B, arXiv:2411.08343 | 10 | 49.6 (if iEEG 6) | ~257 GB **[u]** (EEGDash mirror) | CC BY 4.0 **[u]** (secondary; Kreiman page has its own terms) | accept terms | braintreebank.dev | word onsets + parse trees | likely ieeg/word, speech, video |
| Sinusoidal SEEG Mandarin (`Jie2026Seeg`) | not public | 19 | 25.9 | – | – | not public **[u]** | – | phonemes, words | **core default** ieeg/phoneme, word, sentence, speech |
| Berezutskaya film (`Berezutskaya2022Open`) | Sci Data 2022 | 63 on host | – | 16.3 GB (iEEG 12.2) **[v]** | CC0 **[v]** | open | ds003688 | not checked | pretrain only |
| Verwoert words aloud (`Verwoert2022Dataset`) | Sci Data 2022 | 10 | 1.7 (if iEEG 1) | 2.79 GB **[v]** | CC BY 4.0 **[v]** | open | https://osf.io/nrgx6 | word cues + audio | likely ieeg/produced_word |
| Penn RAM FR1 (`Herrema2024Fr1`) | Herrema et al. 2024 | 280 on host (NB 267) | 721.8 | 618.8 GB **[v]** | CC0 **[v]** | open | ds004789 | word lists: shown + spoken recall | ieeg/word, produced_word (Extended) |
| CortiCom (`Angrick2025Real`) | J Neural Eng (2025), doi 10.1088/1741-2552/ae0965 | 1 (ALS) | 6.1 | **[u]** | CC BY 4.0 **[v]** | open | https://osf.io/s9juc | spoken words | core ieeg/produced_word, produced_speech |
| Bouchard 2013 | Nature 495:327 | 4 | 5.6 | **[u]** | CC BY 4.0 **[nf]** | open | DANDI 000019 | CV syllables | core ieeg/syllable |

**fMRI** (slow; only for use 4 and as a control)

| Study | People | Hours | Size | Licence | Host | NB |
|---|---|---|---|---|---|---|
| Lebel 2023 natural stories (`Lebel2023Natural`) | 10 on host (NB 8) | 87.1 | 158.0 GB **[v]** | CC0 **[v]** | ds003020 | core fmri/speech, word |
| Le Petit Prince fMRI (`Li2022Petit`) | 112 | 160.7 (NB, 49 people) | 154.6 GB **[v]** | CC0 **[v]** | ds003643 | fmri/speech, word (Extended) |

### A.4 Ranking for our four uses

Scores are our judgement. "Clean" = CC0 or CC BY.

| Rank | (1) Faithfulness audit, perceived speech/text | (2) Error / surprise idea | (3) Many-person new-person tests | (4) Small licence-clean pretrain |
|---|---|---|---|---|
| 1 | **MEG-MASC** (CC0, 27 people, phoneme+word times, each story heard twice) | **Nieuwland 2018** (CC BY, 222–295 people, cloze-controlled expected vs unexpected words = a built-in surprise label) | **Nieuwland 2018** (most people, one shared stimulus set) | **MEG-MASC** (CC0) |
| 2 | **Podcast ECoG** (CC0, 6 GB, high SNR, word-timed) | **Podcast ECoG** (LM surprisal per word; Goldstein principle 2) | **ERP CORE N400** (CC BY, 40 people, NB already splits by subject) | **Podcast ECoG** (CC0) |
| 3 | LibriBrain competition set (5.68 GB, but NC) | Broderick 2018 (CC0, 14.8 GB) | MEG-MASC (27 people, same stories) | Broderick (CC0) + LPPHK EEG part (CC0, 21 GB) |
| 4 | Brennan "Alice" (small; licence to confirm) | ERP CORE N400 | LPPHK EEG (45–52 people, CC0, 21 GB; Cantonese) | ZuCo, Nieuwland, Verwoert (CC BY) |
| 5 | Brain Treebank (large; terms unclear) | MEG-MASC (compute surprisal) | Stoll 2025 (52–66 people, 110 GB) | Berezutskaya (CC0, 16 GB) |
| Avoid | Armeni, MOUS (DUA login) | – | Penn FR1 (619 GB), LPP MEG (478 / 321 GB): too large for a first step | LibriBrain, SparrKULee, Fuglsang, SpanishBCBL (all NC) |

Notes:
- Repeated stimuli matter for use 1. In MEG-MASC each person hears each story twice. Same text, two brain responses. This lets us separate "signal" from "LM prior" on identical text.
- Nieuwland is RSVP reading of single sentences, not continuous speech. It is the cleanest surprise test, but not a speech-decoding test.

### A.5 Recommended first download set (uses 1–3)

| Dataset | Serves | Size | Licence |
|---|---|---|---|
| Podcast ECoG, OpenNeuro ds005574 v1.0.3 | 1, 2 | 6.05 GB **[v]** (raw iEEG only: 3.45 GB) | CC0 |
| MEG-MASC, OSF ag3kj (two parts) | 1, 3 | **not verified** (OSF API rate limit) | CC0 **[v]** |
| Nieuwland 2018, OSF eyzaq | 2, 3 | **not verified** (OSF API rate limit) | CC BY 4.0 **[v]** |

- Verified total so far: **6.05 GB**. The two OSF sizes must be read before the download. If either is too large, the fallback is **ERP CORE N400** (CC BY, 40 people) for use 3 and **Broderick** (CC0, 14.84 GB) for use 2. With that fallback, the verified total is 6.05 + 14.84 = **20.89 GB** plus the N400 set (size not checked).
- All three are licence-clean: no NC, no DUA, no login. Attribution is needed for Nieuwland (CC BY).
- Step order: Podcast first (smallest, already planned in briefing a). Then MEG-MASC. Then Nieuwland.
- The download needs the owner's OK.

---

## Part B. Free check: do the T15 neural trials cover the time after each decoded word is shown?

### B.1 What the local data holds (fields only; no text was copied)

| File | Per-trial fields | Timing fields |
|---|---|---|
| `t15_copyTask.pkl` (1,718 evaluation trials) | `post_implant_day`, `vocab_size`, `cue_sentence`, `cue_sentence_phonemes`, `decoded_logits` (T × 41), `decoded_phonemes_raw`, `decoded_sentence`, `decoded_sentence_phonemes`, `speech_duration_s` | logits every 80 ms; `speech_duration_s`. **No display times. No partial (streamed) text.** Only the final sentence. |
| HDF5 `hdf5_data_final/<session>/data_{train,val,test}.hdf5` (45 sessions, 23 GB, already local) | datasets `input_features` (T × 512, 20 ms bins), `seq_class_ids`, `transcription`; attributes `block_num`, `trial_num`, `session`, `n_time_steps`, `seq_len`, `sentence_label` | 20 ms bins from trial start to trial end. **No event markers, no decoded output, no gaze.** |

Correction to briefing (a): the HDF5 neural data is local (`<bci-data>\brain-to-text-25\neural\extracted\`), not missing.

### B.2 How the task ran (Hou et al. 2025, Methods, "BCI Sentence Copy Task")

- "A phoneme decoder and a 5-gram language model processed the neural data continuously, generating predictions every 80 ms."
- "The predicted sentence was dynamically updated and displayed on the screen in real time."
- "Once the participant completed the utterance, he ended the trial using the eye tracker interface."
- Hou analysed this same kind of data with gaze times. Accuracy was only **65.7 %** (vs 90.8 % in the Word Copy Task).

### B.3 Timing measured on the 1,718 pkl trials (aggregates only)

| Measure | 5 % | 25 % | median | 75 % | 95 % |
|---|---|---|---|---|---|
| Trial length (s), from the logit window | 8.44 | 11.72 | 15.24 | 19.56 | 27.33 |
| Trial length minus `speech_duration_s` (s) | 1.64 | 2.36 | 3.16 | 4.92 | 14.49 |
| Trial start to first non-blank greedy emission (s) | 1.32 | 1.72 | 2.20 | 2.84 | 6.13 |
| **Last non-blank greedy emission to trial end (s)** | 0.00 | 0.32 | **0.72** | 1.28 | 2.64 |

- 327 of 1,718 trials have a final sentence that differs from the cue.
- The earlier split audit (`experiments/2026-11-17-t15-split-audit/match.py`) matched pkl trials to HDF5 trials. In most unique matches (1,008), the online logits have **16 fewer 80 ms frames** than the HDF5 trial gives. So the HDF5 trial is about **1.28 s longer** than the online logit window. We did not check if the extra time is at the start or the end. If it is at the end, the median tail after the last phoneme in the HDF5 data is about 0.72 + 1.28 ≈ 2.0 s.

### B.4 Answer

**Partly yes, but not usable for a clean test.**
1. **Covered:** streamed partial words are shown during the trial, so the neural data does cover the time after most displayed words. For all but the last word, seconds of data follow.
2. **Last word:** in the online window, the median tail after the last decoded phoneme is 0.72 s (0.32 s at the 25th percentile). Hou's online window is 300–550 ms after display. The HDF5 trials are about 1.28 s longer; if that time is at the end, the last word is covered too. Not yet checked.
3. **Probably not covered:** the **final sentence** (after LM and OPT rescoring) appears when the trial ends. Words that the LM changes at the end are shown after the online window stops. The extra 1.28 s in the HDF5 trial might include part of that time, but nothing marks it.
4. **Missing labels:** there are no display timestamps, no record of which partial words were shown, and no gaze data. The pkl holds only the final sentence. We could estimate display times from the logits (word end = SIL emission), but the online 5-gram partial text cannot be rebuilt exactly.

> **Our take:** a T15 test is possible only as a weak proxy: label each final word as right or wrong, estimate its display time from the logit path, and classify HDF5 features 300–550 ms later. Hou got 65.7 % with real gaze times. Without them we expect less. This is cheap (data is local, CPU only), but low value. The Podcast-surprise test (Part A) is a better first step. Keep the T15 proxy as an optional follow-up.

---

## Open checks
1. OSF sizes for MEG-MASC (ag3kj, two parts) and Nieuwland (eyzaq): retry when the OSF API rate limit clears.
2. Armeni and MOUS licence text (Donders DUA) and sizes.
3. Brennan licence on the Deep Blue page (Cloudflare blocks automated fetches).
4. Brain Treebank terms and size on braintreebank.dev.
5. Hosts for `Jie2026Seeg`, `Xiao2026Pkueeg`, `MindSentences2025`, `Wang2025PetitEeg`: no public source found.
6. Which end of the trial the extra ~1.28 s of HDF5 data is on (16 logit frames). A cross-correlation of our own decoder's logits with the online logits on matched trials would show it.
