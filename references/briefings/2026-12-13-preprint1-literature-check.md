# Briefing 2026-12-13: preprint 1 literature check (step E0)

Step E0 of the [preprint 1 study plan](../../experiments/2026-12-13-preprint1-lm-share-audit/plan.md) (owner answers: D-40). Ingest steps 1 and 2 only. No wiki page is written yet.
Checked on 2026-12-13 with arXiv, medRxiv, bioRxiv, ACL Anthology and Nature pages, and the full text where we stored it.
All local paths are under `references/papers/` (git-ignored). Each new source has a row in [`../README.md`](../README.md).

**Question.** Does a published work already run one protocol across modalities that measures how much of a brain- or body-to-text decoder's score stays without the signal (the LM share), with an LM-strength axis, per-word attribution and a separate duration share?

**Short answer.** No. But two 2026 preprints come close on parts of it. Gorenshtein et al. (medRxiv, Aug 2026) has an LM ladder (25 priors) and per-selection attribution, on one P300 speller. Zhang et al. (arXiv, May 2026) splits a duration shortcut from neural evidence and calls the problem "attribution", on MEG perception only. The claim holds only in a narrowed form (section 2).

---

## 1. Prior controls

"Signal-free null" = the decoder (with its LM stage) runs on noise, zeroed, permuted or no input, and the output is scored against the reference. "OA" = open access. Numbers are as the source gives them.

### 1a. Works the plan already cites (full texts re-read)

| Work | Modality, task | Control run | Key number | OA, local copy |
|---|---|---|---|---|
| Jayalath & Parker Jones 2026, arXiv:2609.40359 | MEG, perceived speech (word-aligned) | synthetic no-brain signal with the same window overlap; noise + LM; shuffled + LM | joint word decoding: 22.0 % synthetic vs 22.3 % real balanced accuracy (Fig. 1b); WER 36.6 % real (Table 2b) | CC BY 4.0; `jayalath_parker_jones_2026_timing_shortcuts_arxiv_2609.40359.*` |
| Careil et al. 2026 (Meta FAIR manuscript) | fMRI, perceived language | train and test on Gaussian noise | generation retrieval: noise 0.501 (chance 0.5); BLEU-1 separates methods much less (App. K) | repo PDF; `careil2026-brain-perception-decoder.*` |
| Banville et al. 2026, Universal Brain Model | MEG typing (Brain2Qwerty v1 data) | **none** for the typing result. Llama-3.2-3B beam search, weights tuned on validation sentences (App. A.6). NeuralBench has generic no-brain controls (site, window position) for its task validation, not for text | — | repo PDF; `banville2026-universal-brain-model.*` |
| Lévy et al. 2026, Brain2Qwerty v1 | MEG/EEG typing | LM ablation only (Conv → Conv+Trans → +char 9-gram); dummy most-frequent-class chance | no signal-free LM output | CC BY-NC-ND 4.0; on disk |
| Zhang, Lévy et al. 2026, Brain2Qwerty v2, arXiv:2608.18114 | MEG typing | "no MEG tokens" ablation: LLM sees only the CTC text | Fig. S4: CER 0.34 vs 0.38, WER 0.43 vs 0.49; main text: v2 CER 0.31 vs encoder alone 0.28 and n-gram 0.26; LLM writes "coherent but entirely different" sentences for weak subjects | CC BY-NC-SA 4.0; on disk |
| Card et al. 2026, Nat. Med. (BrainGate home use) | implant, attempted speech | **none** (n-gram beam + LLM rescoring; shuffled-data nulls only for a fatigue correlation) | — | on disk |
| Willett et al. 2023, Nature, https://doi.org/10.1038/s41586-023-06377-x | implant, attempted speech | phoneme error (no LM) vs WER (with LM); WER vs LM vocabulary size (Fig. 4a) on real data only | PER 19.7 % (vocal); no signal-free null | CC BY 4.0; `willett_2023_nature_s41586-023-06377-x.*` (new) |
| Metzger et al. 2023, Nature, https://doi.org/10.1038/s41586-023-06443-4 | ECoG, attempted speech | not re-read (PDF download returned HTML). The survey in §1b says it reports unit error separately from LM-decoded WER | — | CC BY 4.0; link only |
| Willett et al. 2024, Brain-to-Text '24 lessons, arXiv:2412.17227 | implant | none; notes that LLM "hallucinations" drove WER in one entry | — | CC BY 4.0; `willett_2024_b2t24_lessons_arxiv_2412.17227.*` (new) |
| Tang et al. 2023, Nat. Neurosci. (Huth lab); bioRxiv 10.1101/2022.09.29.509744 | fMRI, perceived/imagined speech | **LM-only null**: 200 sequences sampled from the LM without brain data, used as the significance null (bioRxiv methods l. 706). Published version: random likelihood scores → chance (per the 2026 survey) | significance only; no share | journal closed; bioRxiv "all rights reserved"; `tang_2022_biorxiv_semantic_reconstruction.*` (new, local reading only) |
| Défossez et al. 2023, Nat. Mach. Intell., https://doi.org/10.1038/s42256-023-00714-5 | MEG/EEG, perceived speech (3 s segment retrieval) | no LM stage; chance-level retrieval | not an LM-share study | CC BY 4.0; `defossez_2023_natmachintell_s42256-023-00714-5.*` (new) |
| Feng et al. 2026, BEST, arXiv:2610.23175 | implant (B2T '24/'25) | "LM-controlled comparison" of encoders under the same LM (Table 7); none/4-gram/5-gram tiers | no signal-free null | on disk |
| Wang, Shu, Koike 2026, EMNLP (sEMG beam + LLM) | wrist EMG typing (emg2qwerty) | **edit-level attribution**: LLM edits classed as beam-supported vs unsupported (App. A.11, Table 12); no signal-free null | beam-supported edits more often helpful than unsupported ones | on disk |
| Sivakumar et al. 2024, emg2qwerty | wrist EMG typing | with vs without char 6-gram LM | no signal-free null | on disk |
| Durgam et al. 2026, arXiv:2611.18464 | wrist EMG typing | **prior ladder**: same network and search, three priors (keystrokes, prose, prose rewritten as typing) | priors worth 1.78, 3.07 and 11.56 CER points over greedy (l. 349); no signal-free null | CC BY-NC-ND 4.0; on disk |
| Gaddy & Klein 2020/2021; Benster et al. 2024 (MONA LISA) | facial EMG, silent speech | none (LM beam; LLM picks among beams) | — | on disk |

### 1b. New works found (most relevant first)

| Work | Modality, task | Control run | Key number | OA, local copy |
|---|---|---|---|---|
| **Gorenshtein et al. 2026**, "Quantifying Large Language Model Influence in Brain Computer Interface Communication for ALS", medRxiv 10.64898/2026.08.20.26360941 (posted 2026-08-25) | EEG P300 speller (BigP3BCI, 47 people with ALS, 3,373 selections) | **LM ladder**: 25 priors, char 5-grams to 46.7B; per-selection KL "posterior displacement"; "phantom agreement" (fused output correct, neural alone wrong); prior overturns; stratified context-permutation negative control. **No** signal-free null, no duration share, one modality, explicit per-character Bayesian fusion | prior share 8.6 % (median 2.9 %); neural contribution 0.914 (0.896–0.934); phantom agreement 4.4 % (3.5–5.3); **no association with parameter count** over 21 neural LMs (Spearman rho −0.03, P = .91); char 5-grams gave the largest accuracy gain (80.4 % vs 71.6 % uniform); prior influence rises with position in the word (2.5 % → 7.7 %) and with lower decoder AUC | CC BY-NC 4.0; `gorenshtein_2026_llm_influence_p300_medrxiv_2026.08.20.26360941.*` |
| **Zhang, Liu, Lu, Woolgar, Wang 2026**, "What Are We Actually Decoding? Source Attribution for Non-Invasive Brain-to-Language Retrieval", arXiv:2605.24524 | MEG, perceived speech (Gwilliams, MOUS); EEG contrast | duration-preserving Gaussian noise through the identical pipeline; fixed-duration windows; stimulus-identity splits; oracle sentence bucket; random-grouping control | noise 66.3 % next-token R@1 vs 90.6 % real MEG under variable length; both collapse with fixed windows; 95.7 % of top-1 errors pick the wrong sentence | CC BY 4.0; `zhang_2026_source_attribution_arxiv_2605.24524.*` |
| Jo et al. 2024, "Are EEG-to-Text Models Working?", arXiv:2405.06459 | EEG reading (ZuCo) | 2 × 2 train/test on EEG vs Gaussian noise; with/without teacher forcing | BART, no TF: BLEU-1 13.69 (EEG/EEG) vs 14.22 (noise/noise); with TF 39.31 vs 39.69 (Table 2) | CC BY 4.0; `jo_2024_eeg_to_text_working_arxiv_2405.06459.*` |
| Jo et al. 2026, "Evaluating EEG-to-text models through noise-based performance analysis", Sci. Rep. 16:350, https://doi.org/10.1038/s41598-025-29587-x | EEG reading (ZuCo), BART/Pegasus/T5 | as above (peer-reviewed version) | models "perform similarly or even better on noise" | CC BY-NC-ND 4.0; `jo_2026_scirep_s41598-025-29587-x.*` |
| Yang et al. 2024, NeuSpeech, arXiv:2403.01748 | MEG, perceived speech | Gaussian noise of the same length; random test sentences | first MEG-to-text noise baseline (cited by Jo as the origin) | CC BY 4.0; `yang_2024_neuspeech_arxiv_2403.01748.*` |
| Akama, Yoshida, Müller-Eberstein, Oseki 2026, CMCL @ LREC, https://aclanthology.org/2026.cmcl-1.11.pdf | fMRI (Narratives), LLM decoder | **LLM-only** (no fMRI) and random 424-d vectors | BLEU-1 0.1276 real vs 0.1154 LLM-only vs 0.1148 random; ΔLoss −0.209 nats ≈ 0.30 bits/token (Table 1) | ELRA, licence not stated in PDF; `cmcl_2026_brain_atlases_b2t.*` |
| Suvakovic, Marhoefer, Grant-Richards 2026, "The Capacity of Thought", arXiv:2607.12079 | fMRI (Huth data), Llama-3.2 Flamingo-style | fMRI zeroed before the resampler ("blind control") | ranking accuracy unchanged at ~43 % (1-in-100); WER ≈ 0.960 both | CC BY 4.0; `capacity_of_thought_2026_arxiv_2607.12079.*` |
| Ye et al. 2023/2025, BrainLLM, arXiv:2311.09889 | fMRI, three datasets | permuted brain input (PerBrainLLM); LM without brain (StdLLM) | win rate vs PerBrainLLM 64.9 %, 78.9 %, 66.5 % | arXiv non-exclusive; `ye_2023_brainllm_arxiv_2311.09889.*` |
| Jayalath, Landau, Parker Jones 2025, "Unlocking Non-Invasive Brain-to-Text", arXiv:2505.13446 | MEG (LibriBrain), LLM rescoring | noise inputs (same mean/SD) and random word selection; reports "delta to random" | noise WER ≈ 0.99–1.00 vs real ≈ 0.90 (Table 3) | CC BY 4.0; `jayalath_2025_unlocking_arxiv_2505.13446.*` |
| Landau, Jayalath, Parker Jones 2026, "The Semantic Bottleneck", arXiv:2609.10296 | MEG, sentence decoding | noise control per method; "signal uplift" metric | BERTScore uplift 1.2 (theirs) vs 3.2 (d'Ascoli word-aligned); BrainECHO WER 1.018 real vs 1.012 noise | CC BY 4.0; `landau_2026_semantic_bottleneck_arxiv_2609.10296.*` |
| Yin et al. 2025, "Rethinking Cross-Subject data splitting for Brain-to-Text decoding", EMNLP 2025, https://doi.org/10.18653/v1/2025.emnlp-main.289 | fMRI and EEG | shuffled brain input under four split methods | with text leakage, scores unchanged by shuffling | CC BY 4.0 (ACL); `yin_2025_emnlp_cross_subject_split.*` |
| Brain-CLIPLM 2026, arXiv:2604.16370 | EEG reading (ZuCo), keyword anchors + LLM | random vs ordered vs oracle anchors | top-5 retrieval 12.3 % random vs 67.6 % ordered (Table 4) | CC BY 4.0; `brain_cliplm_2026_arxiv_2604.16370.*` |
| "Escaping the BLEU Trap" 2026, arXiv:2603.03312 | EEG reading | real EEG vs Gaussian noise at inference (Table 3) | earlier no-TF model: concept recall 2.04 % real = 2.04 % noise | arXiv non-exclusive; `bleu_trap_2026_arxiv_2603.03312.*` |
| Zhang Z. et al. 2026, COFETT, arXiv:2607.18749 | EEG (new 128-ch corpus) | noise replaces EEG in train and test on ZuCo, 8 model classes (Table 1) | "scores obtained with true EEG are not statistically distinguishable from those obtained with noise" | arXiv non-exclusive; `zhang_2026_eeg2text_feasible_arxiv_2607.18749.*` |
| Yang et al. 2026, survey "Brain-to-Language Decoding: Paradigms, Signals, Methods, Evaluation, Practical Use and Beyond", arXiv:2609.27650 | all | review; §6.4.2 and Fig. 22 give a control taxonomy ("prior-only", shuffled, noise, cue) and say "No single control resolves all of these explanations" | no new data | CC BY 4.0; `yang_2026_brain_to_language_survey_arxiv_2609.27650.*` (23 MB) |
| Jayalath, Ballyk, Parker Jones 2026, "A Common Measure of Communication for Speech BCIs" (OVMI), arXiv:2609.02887 | all speech BCIs | metric, not a control; cites Speier 2013 | — | CC BY 4.0; `jayalath_2026_common_measure_arxiv_2609.02887.*` |
| Speier, Arnold, Pouratian 2013, PLoS ONE 8 (MI with language models) | EEG P300 | LM-aware mutual-information correction of ITR, on the whole output string | — | CC BY; link only (cited by Gorenshtein and Jayalath) |
| Zhang & Liu 2026, Confidence-ordering reversal, arXiv:2610.08229 | MEG retrieval | fusion weight intervention; prior gains 14.74 / 14.40 points | confidence, not share | on disk |
| PhonoBridge 2026, arXiv:2610.27678 | facial EMG (Gaddy) + LLM | none in abstract | WER 24.77 % | not downloaded |

---

## 2. Verdict on the novelty claim: **holds, narrowed**

| Part of the claim in plan §1b–1c | Status | Why |
|---|---|---|
| Signal-free null through the decoder's own LM stage | **Not new as a method.** | Done for EEG (Jo 2024/2026, BLEU Trap, COFETT), MEG (NeuSpeech, Jayalath 2025/2026, Landau, Zhang 2026), fMRI (Tang, BrainLLM, Akama, Capacity of Thought, Careil, Yin) |
| One protocol across modalities | **New.** | Every null above is one modality. Production decoders (implant speech, implant handwriting, facial EMG, wrist EMG, MEG typing) have **no** published signal-free null that we found. EMG work has none at all |
| LM-strength axis | **Partly new; the direction is at risk.** | Gorenshtein 2026 has a 25-prior ladder on one P300 speller and finds **no** association with parameter count. Durgam 2026 and Willett 2023 vary the prior on real data only, without a null. A factorial LM tier × signal-free null is new |
| Per-word attribution | **Partly new.** | Per-selection attribution exists for P300 (Gorenshtein: displacement, phantom agreement, effect of position in the word). Edit-level beam-support labels exist for sEMG (Wang 2026). A per-word LM-only hit rate against surprisal, on sequence decoders, is new |
| Separate duration share | **Partly new.** | Duration shortcuts are shown for MEG perception (Jayalath 2026; Zhang 2026: 66.3 % R@1 on noise). A decomposition of the LM-only share into a prior share and a duration share, on production decoders, is new |
| "Accuracy metrics alone do not show it" | **Not new.** | Careil (BLEU vs retrieval), Zhang 2026 (embedding metrics), Jo (BLEU), Gorenshtein (accuracy hides prior dependence), the 2026 survey. Keep it as a replication, not a claim |

**Narrowed claim (proposed wording for plan §1c):**
> No published work applies one signal-free audit (noise, zeroed and length-matched nulls through each decoder's own LM stage) to **production** brain- and body-to-text decoders across implant, EMG and MEG typing data, crossed with an LM-tier axis, and splits the LM-only share into a prior part and a duration part. Signal-free nulls exist only one modality at a time, mostly for perception decoders. An LM ladder with per-selection attribution exists for one P300 speller (Gorenshtein et al. 2026), without a signal-free null or a duration split.

> **Our take:** the "grows with LM strength" part of the one-sentence claim in plan §1b should become an open question, not an expected result. Gorenshtein found no trend over 21 neural LMs, and their n-grams beat the LLMs on accuracy. Our own data are also mixed (plan §2c). Plan §3e already treats a flat L3 − L0 contrast as publishable. That framing is now more important.

---

## 3. Papers we must cite

| Priority | Paper | Why |
|---|---|---|
| must | Gorenshtein et al. 2026 (medRxiv) | closest prior: LM ladder + per-selection attribution; counter-evidence on LM scale |
| must | Zhang, Liu et al. 2026 (arXiv:2605.24524) | attribution framing; duration shortcut with signal-blind noise |
| must | Jayalath & Parker Jones 2026 (arXiv:2609.40359) | timing shortcut; timing-only control for Brain2Qwerty v1 |
| must | Jo et al. 2024 and Jo et al. 2026 (Sci. Rep.) | origin of the noise-input standard for text decoders |
| must | Yang et al. 2024 (NeuSpeech) | first MEG-to-text noise baseline |
| must | Tang et al. 2023 | LM-only null sequences in a decoder with a strong prior |
| must | Careil et al. 2026 | train-on-noise control; metric disagreement |
| must | Speier et al. 2013 | earliest LM-aware correction of BCI communication rate |
| must | Willett 2023, Metzger 2023, Card 2026, Brain2Qwerty v1/v2, UBM, emg2qwerty, Gaddy, Wang 2026 (sEMG LLM) | the decoders and LM stages we audit; state that none reports a signal-free null |
| should | Akama et al. 2026 (CMCL); Capacity of Thought 2026; BrainLLM; Yin et al. 2025 | LLM-only / zeroed / permuted / shuffled nulls in fMRI |
| should | Jayalath 2025 (Unlocking); Landau 2026; Brain-CLIPLM; BLEU Trap; COFETT | further noise controls (MEG, EEG) |
| should | Yang et al. 2026 survey; Jayalath 2026 (OVMI) | control taxonomy; common metric |
| should | Durgam 2026; BEST 2026 | prior ladders on real data without a null |

---

## 4. Methods to borrow

| Method | From | Use in our study |
|---|---|---|
| Posterior-displacement share (KL), "phantom agreement" (fused correct, signal alone wrong), "prior overturn" (signal correct, fused wrong) | Gorenshtein 2026 | per-word attribution for CTC decoders: compare L0 (greedy) and Lk outputs per reference word. Gives a second, signal-present attribution next to the signal-free null |
| Stratified context-permutation negative control | Gorenshtein 2026 | for LM tiers: give the LM a context from the same position/length stratum of another item; separates context-specific help from generic sharpening |
| Emitted-context vs intended-context sensitivity | Gorenshtein 2026 | matches our `free-context` null for perceived speech |
| Per-source temperature calibration before fusion; report raw and calibrated | Gorenshtein 2026 | the LM weight grid (Gaddy lm_weight {0.5, 1, 2}) needs the same treatment, or the share depends on the weight |
| Influence vs position in the word and vs decoder quality (AUC tertiles) | Gorenshtein 2026 | cheap secondary curves next to the surprisal curve |
| Signal-blind input through the identical pipeline; fixed-duration windows | Zhang 2026 | already our `noise` / `lengthswap`; cite as precedent |
| 2 × 2 train/test on signal vs noise | Jo 2024 | our E14 (train-on-noise) is the "noise/noise" cell; add "signal-train / noise-test" = our `noise` |
| LM-only null distribution (sample N sequences from the LM, no brain) | Tang 2023 | a "pure prior" floor that needs no decoder run; compare with our deranged-reference floor |
| "Delta to random" and "signal uplift" reporting | Jayalath 2025; Landau 2026 | report signal share both as a fraction and as an absolute uplift |
| ΔLoss in bits per token between real and LLM-only | Akama 2026 | an information-based secondary for LLM tiers |
| Beam-supported vs unsupported edits | Wang 2026 (sEMG) | label LLM-rescoring (L3) changes on T15/T12 |

---

## 5. Risk that someone already published this, or soon will

| Group | Evidence | Risk |
|---|---|---|
| BIDMC BRIDGE GenAI Lab (Gorenshtein, Klang) | LM-influence paper on BigP3BCI (Aug 2026); a second BCI paper on disk (`gorenshtein_2026_ai_agents_bci_medrxiv_*`). A move to speech-BCI data (Brain-to-Text '24/'25 is CC0) is an easy next step | **high** for the LM-ladder + attribution part |
| KTH (Zhang, Liu) | two 2026 preprints on attribution and priors (source attribution; confidence-ordering reversal). They write: "The same audit standard should apply" to generation | **medium-high** for an attribution audit of text generation, but they work on MEG/EEG perception |
| Oxford PNPL (Jayalath, Landau, Parker Jones) | four 2025–2026 preprints with noise/timing controls and a common metric (OVMI) | **medium**: MEG perception focus |
| Jo / Yang (NeuSpeech group) | noise baselines for EEG and MEG text; Yang leads the 2026 survey | **medium**: they could extend to more modalities |

No paper we found audits implant speech, implant handwriting or EMG decoders with a signal-free null. No paper crosses LM tiers with a signal-free null. On 2026-12-13 the cross-modality production audit is still open.

> **Our take:** the open window is the cross-modal, production-decoder part. The MVP (plan §4: six decoders, five modalities, CPU only) is the right scope. Do the Gorenshtein-style per-word attribution as a secondary, and cite them as the closest work. Speed matters more than adding perceived-speech data.

---

## 6. Corrections for plan §1c

| Plan row | Correction from the full text |
|---|---|
| UBM | Confirmed: no LM-only, noise or timing control for the typing result (App. A.6). NeuralBench uses generic no-brain controls for task validation only |
| Card 2026 | Confirmed: no LM-only or noise control. LM = unpruned n-gram beam + LLM rescoring; a "spelling mode" limits the vocabulary to 26 letters |
| Brain2Qwerty v2 | "CER 0.38 vs 0.31" mixes two places. Fig. S4: v2 0.34 vs no-MEG-token 0.38 (WER 0.43 vs 0.49). Main text: v2 CER 0.31 vs encoder alone 0.28 and n-gram 0.26. Quote one of them with its figure |
| Add rows | Gorenshtein 2026; Zhang 2026; Jo 2024/2026; Tang 2023 LM-only null |
