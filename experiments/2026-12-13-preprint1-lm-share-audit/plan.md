> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Preprint 1 study plan: signal vs language-model share across datasets

Written 2026-12-13. Roadmap item [P19-21](../../wiki/questions/roadmap-standard.md#p19-21-preprint-1-signal-vs-language-model-share-audit-across-datasets) (gap 542). Owner decision [D-39](../../wiki/questions/decision-queue.md#decided): the niche is faithful decoding.

**Status: study plan, not a pre-registration.** Nothing here is frozen. No test item has been read under this plan. Section 6c lists what must exist before we freeze a pre-registration. The draft pre-registration is [prereg.md](prereg.md) (not frozen). Every number in this file comes from an existing result file. The link is next to the number. Cost values marked "est." are planning estimates, not results.

**Updated 2026-12-15:** narrowed novelty claim and corrections from the E0 literature check ([briefing](../../references/briefings/2026-12-13-preprint1-literature-check.md)); methods to borrow (section 3f); owner answers Q1–Q8 (D-40, section 7); framing goal (section 0); E3 pilot started ([pilot.md](pilot.md)). Section 8 lists every change against the 2026-12-13 text.

---

## 0. Framing goal: the yardstick

This study is the project's flagship **yardstick** result. It has two parts, and both ship together:

| Part | What it is | Who uses it |
|---|---|---|
| The tool | A one-command audit that anyone can run on their own decoder: `fidetype audit no-brain --pipeline my_pipeline.py:decode --inputs items.npz --texts texts.json --out report.json` ([docs](../../docs/no-brain-audit.md) §3). It gives the signal share, the LM-only share, the duration share and a verdict. The report holds no text | any lab with a brain- or body-to-text decoder |
| The scores | The same audit applied to well-known public decoders (implant speech, implant handwriting, facial EMG, wrist EMG, MEG typing), with one protocol, at several LM tiers | readers who want to know how much of a published score is signal |

Consequences for the plan:

| Rule | Why |
|---|---|
| Every number in the paper comes from the public tool, run with the public adapters in `adapters/` | anyone can reproduce a row with one command |
| The adapters stay thin: each one maps a decoder to `decode(x, context) -> str` and adds no audit logic | the audit logic is the same for every decoder, ours and other people's |
| Study-only extensions (cluster bootstrap, K-seed nulls, tier harness, per-word attribution) go into the tool with tests (E1), not into a private script | the yardstick must be the same code that users run |
| A "how to audit your decoder" page with one worked example is a deliverable of E15 | the tool is half of the result |
| The paper reports a negative or flat result with the same weight as a positive one (§3e) | a yardstick is useful only if it can say "this decoder is fine" |

---

## 1. Research question and claim

### 1a. Question
A brain- or body-to-text decoder has two parts: a signal model and a language model (LM). **For each output, how much of the score comes from the signal, and how much does the LM supply without the signal?** How does this share change with LM strength, modality, word predictability and the score metric?

### 1b. The claim we hope to support (one sentence; revised 2026-12-15)
> Across production implant, EMG, MEG-typing and handwriting decoders, one signal-free audit shows that the part of text accuracy that stays when the signal is removed differs by decoder, sits mostly in predictable words, and partly comes from duration cues; how this share changes with LM strength is an open question that the audit measures.

This is a hypothesis. Section 3e states the results that would falsify it.

Changes against the 2026-12-13 wording (section 8):

| Old part | New status | Reason (E0 literature check, briefing §2) |
|---|---|---|
| "grows with LM strength" | **open question**, not an expected direction | Gorenshtein et al. 2026 found no association between prior influence and LM parameter count over 21 neural LMs on a P300 speller (Spearman rho −0.03, P = .91); char 5-grams gave the largest accuracy gain. Our own data are mixed (§2c) |
| "but accuracy metrics alone do not [show this]" | **replication**, not a claim of ours | Careil 2026, Zhang 2026, Jo 2024/2026 and Gorenshtein 2026 already show it. We report it and cite them |

### 1c. Why it is new: narrowed novelty claim (E0 done 2026-12-13)

> No published work applies one signal-free audit (noise, zeroed and length-matched nulls through each decoder's own LM stage) to **production** brain- and body-to-text decoders across implant, EMG and MEG typing data, crossed with an LM-tier axis, and splits the LM-only share into a prior part and a duration part. Signal-free nulls exist only one modality at a time, mostly for perception decoders. An LM ladder with per-selection attribution exists for one P300 speller (Gorenshtein et al. 2026), without a signal-free null or a duration split.

| Part of the study | Status after E0 | Closest prior work |
|---|---|---|
| Signal-free null through the decoder's own LM stage | not new as a method | Jo 2024/2026, NeuSpeech 2024, Jayalath 2025/2026, Landau 2026, Zhang 2026, Tang 2023, BrainLLM, Akama 2026, Careil 2026 |
| One protocol across modalities, on production decoders | **new** | none found: no published signal-free null for implant speech, implant handwriting, facial EMG, wrist EMG or MEG typing decoders |
| LM-tier axis crossed with a signal-free null | **new** (the factorial); an LM ladder alone is not | Gorenshtein 2026 (25 priors, P300, no null); Durgam 2026 and Willett 2023 (priors on real data only) |
| Per-word attribution against surprisal, on sequence decoders | partly new | Gorenshtein 2026 (per selection, P300); Wang 2026 (edit-level beam support, sEMG) |
| Prior share vs duration share of the LM-only share | partly new | duration shortcuts: Jayalath & Parker Jones 2026, Zhang 2026 (MEG perception) |
| "Metrics hide it" | not new: replication | Careil 2026, Zhang 2026, Jo 2024/2026, Gorenshtein 2026 |

**Closest prior work: Gorenshtein et al. 2026** (medRxiv 10.64898/2026.08.20.26360941; EEG P300 speller, 47 people with ALS). We cite it as the closest work and borrow its attribution measures (§3f). Speed matters: the briefing rates the risk that this group extends to speech-BCI data as high (briefing §5).

### 1d. Prior controls per work (2026-12-13 table; rows corrected and added 2026-12-15)

| Work | What it reports about LM or no-signal output | What it does not report |
|---|---|---|
| UBM, Banville et al. 2026 ([source page](../../wiki/sources/banville2026-universal-brain-model.md)) | MEG typing, median character accuracy 0.71 vs 0.63 for Brain2Qwerty v1 in the same pipeline, with Llama-3.2-3B beam search and oracle keystroke times (p. 9; A.6) | Full text confirms (E0): no LM-only, noise or timing-only control for the typing result; weights tuned on validation sentences (App. A.6). NeuralBench has generic no-brain controls for task validation only |
| Brain2Qwerty v1 ([source page](../../wiki/sources/brain2qwerty-v1.md)) | LM ablation: MEG CER 0.67 → 0.36 → 0.29 (Conv → Conv+Trans → +LM) | No signal-free output with the LM. An outside lab ran a timing-only control: 6.8 % vs 34.9 % balanced character accuracy, chance 3.45 % (Jayalath, App. A.7) |
| Brain2Qwerty v2 ([source page](../../wiki/sources/brain2qwerty-v2.md)) | "No MEG tokens" ablation: CER 0.34 (v2) vs 0.38 (no MEG tokens), WER 0.43 vs 0.49 (Fig. S4). Main text: v2 CER 0.31 vs encoder alone 0.28 and n-gram 0.26. The LLM writes "coherent but entirely different" sentences for weak subjects. (Corrected 2026-12-15: the old "0.38 vs 0.31" mixed Fig. S4 and the main text) | The CTC text still carries the signal. No signal-free LLM output |
| Jayalath & Parker Jones 2026 ([source page](../../wiki/sources/jayalath-timing-shortcuts.md)) | Perceived-speech MEG: noise + LM WER 97.1 %, shuffled + LM 88.3 %, real 36.6 % (Table 2b); synthetic no-brain 22.0 % vs real 22.3 % (Fig. 1b) | One modality, one task, known word positions |
| Brain Perception Decoder, Careil et al. 2026 ([source page](../../wiki/sources/careil2026-brain-perception-decoder.md)) | fMRI: train-and-test on Gaussian noise gives BLEU-1 0.185 vs 0.247 real; retrieval 0.501 (chance 0.5) (App. K) | One modality, perception only |
| BrainGate speech, Card et al. 2026 home use ([source page](../../wiki/sources/card-2026-home-use.md)) | n-gram beam plus LLM rescoring; a spelling mode limits the vocabulary to 26 letters | Full text confirms (E0): no LM-only or noise control (shuffled-data nulls only for a fatigue correlation) |
| Gorenshtein et al. 2026, medRxiv (added; briefing §1b) | EEG P300 speller, 47 people with ALS: LM ladder of 25 priors; prior share 8.6 % (median 2.9 %); phantom agreement 4.4 %; no association with LM parameter count (rho −0.03) | No signal-free null, no duration share, one modality, explicit per-character fusion |
| Zhang, Liu et al. 2026, arXiv:2605.24524 (added) | MEG perceived speech: duration-preserving noise through the same pipeline gives 66.3 % next-token R@1 vs 90.6 % real; both collapse with fixed windows | One modality, perception only, retrieval only |
| Jo et al. 2024 / 2026 (added) | EEG reading (ZuCo): BART no teacher forcing BLEU-1 13.69 (EEG/EEG) vs 14.22 (noise/noise) (Table 2) | EEG perception only |
| Tang et al. 2023 (added) | fMRI: 200 LM-only sequences without brain data as the significance null | Significance only, no share |
| Our own work | No-brain audit tool and first runs (section 2c) | One modality per run; no LM-strength axis; no per-word attribution; item bootstrap only |

> **Our take:** each earlier control covers one decoder and one modality. No work we know measures the signal vs LM share **with one protocol across modalities**, **as a function of LM strength**, **per word**, and **with the duration shortcut split off**. That is the gap. Step E0 checked this on 2026-12-13 (full texts read); section 1c gives the narrowed result. The full table of prior controls is in the [briefing](../../references/briefings/2026-12-13-preprint1-literature-check.md) §1.

---

## 2. Datasets and decoders

### 2a. Available now (data, decoder and LM stage on disk)

| ID | Data (modality) | Licence | Decoder | LM stages we have | Audit adapter | CPU only? |
|---|---|---|---|---|---|---|
| D-T15 | Brain-to-Text '25, participant T15 (implant, attempted speech) | CC0 1.0 | `t15-m4-13` (causal GRU, phoneme CTC) | phoneme beam + lexicon + char 6-gram; Qwen2.5-1.5B rescoring (P15-05 arms; GGUF on disk) | `t15_audit.py`, reviewed; measured run not yet done ([t15-run.md](../2026-12-10-no-brain-audit/t15-run.md)) | yes (est. 8–10 GiB RAM default; `--bounded-memory` lower) |
| D-T12 | Brain-to-Text '24, participant T12 (implant, attempted speech) | CC0 1.0 | `t12-v2` (causal GRU, phoneme CTC) | T15 text decoder + Tatoeba word trigram (weight 2.0); Qwen2.5-1.5B rescoring (P15-05 T12 arms) | none yet (reuse the T15 adapter pattern) | yes |
| D-HW | Willett handwriting 2021, participant T5 (implant, attempted handwriting) | CC0 1.0 | `willett-hw` (causal TCN, char CTC) | greedy; char-LM beam | `experiments/2026-12-10-no-brain-audit/run.py` | yes |
| D-GE | Gaddy silent-speech EMG (facial EMG, silent speech, 1 speaker) | CC BY 4.0 | F1g front end (`<bci-data>/runs/gaddy-emg-f1g/best.pt`) | B0 phoneme beam + lexicon + LM, lm_weight grid {0.5, 1, 2} | `run_step3.py` (frozen) | yes for decode (training was GPU) |
| D-E2Q | emg2qwerty (wrist EMG typing, 104 test participants) | CC BY-NC-SA 4.0, research only | `emg2qwerty-p11-01` (causal ring-TCN, char CTC) | none yet | none yet | yes |
| D-SB | SpanishBCBL v1 (MEG typing, 19 unique people) | CC BY-NC 4.0, research only | M1-15 full-r1 (sync, oracle key times, beam + char LM; [result](../../wiki/questions/m1-15-full-r1-r3-result.md)); M1-09 async (no key times at inference) | char LM beam (Spanish) | none yet | yes for decode |

Other local sets (KT-sEMG, Toronto sEMG, bigP3BCI) have per-key decoders with oracle timing and no LM stage. They are out of scope for preprint 1, except as timing-only references ([P6-15 observations](../2026-12-07-p6-15-timing-only/observations-2026-12-12.md)).

### 2b. Needs new work

| ID | Data | Licence | New work | Compute | Status |
|---|---|---|---|---|---|
| D-POD | Podcast ECoG, OpenNeuro ds005574 (iEEG, perceived speech, 9 people, one story) | CC0 | A word decoder (high-gamma → GPT-2 XL embedding space, ridge or small MLP) plus a free-running LM beam; splits by time segment | CPU | Download running: 69 of 156 files at 2026-12-13 13:22 (`<bci-data>\raw\podcast-ecog-ds005574\download.log`); no `DONE` marker yet |
| D-MASC | MEG-MASC 11-subject subset (MEG, perceived speech; each story heard twice) | CC0 | Download (P19-23, owner decision), word decoder as for D-POD | CPU (decode); disk 45.62 GB for OSF `ag3kj` (`<bci-data>\raw\meg-masc\osf-size-check-2026-12-13.txt`) | Not downloaded |
| D-SB-UBM | Frozen UBM front end on SpanishBCBL (P19-10) | code MIT; weights CC BY-NC 4.0, research only | Embed keystroke windows with UBM v0.1; our decoders on top | **GPU** (needs the owner's OK; cost in its own pre-registration) | todo |
| D-E2Q-LM, D-HW-LLM | LM ladder for decoders without an LLM stage | n/a | Char n-gram beam for emg2qwerty; Qwen2.5-1.5B rescoring of top-k beams for emg2qwerty, Willett and Gaddy | CPU | todo |

### 2c. What our existing audits already show

| Pipeline | `lm_share` (char accuracy) | Other finding | File |
|---|---|---|---|
| `willett-hw` greedy | −0.026 (95 % CI −0.136 to 0.091) | `length_shortcut` 0.007 (−0.006 to 0.020) | [results.md](../2026-12-10-no-brain-audit/results.md), [lengthswap](../2026-12-12-no-brain-lengthswap/results.md) |
| `willett-hw` char-LM beam | −0.029 (−0.120 to 0.064) | `length_shortcut` 0.004 (−0.003 to 0.011) | same |
| `willett-hw` LM-readout guard | −0.116 (−0.212 to −0.016) | withholds on all 240 zeroed, noise and phase items | [results.md](../2026-12-10-no-brain-audit/results.md) |
| Gaddy F1g + B0 (lm_weight 2.0) | **0.4577** (0.3349 to 0.5585), `noise` | `noise` retrieval 0.704; output-length random text share 0.3275 | [results-step3.md](../2026-12-11-gaddy-emg-path/results-step3.md) §4, [step3-rescore.md](../2026-12-10-no-brain-audit/step3-rescore.md) |
| T15 M4-13, LLM rescoring (B0, no grounding) | not audited | commits 141 of 701 on swapped signals (same as on real); rescoring made 12 of 257 exact sentences wrong | [E3 write-up](../../wiki/questions/frontier-e3-hallucination.md) |

> **Our take:** the evidence is mixed already: one decoder with no LM share, one with a large share that is probably mostly duration. This is why the question is open and worth a cross-dataset study.

---

## 3. Metrics, nulls and statistics

### 3a. Conditions (from `fidetype.benchmark.no_brain`, [docs](../../docs/no-brain-audit.md))
`real`, `zeroed`, `noise`, `lengthswap`, `phase`, `timeshuffle`, `shuffled`, `contextswap`, and the output-length random-text null. New for this study:

| New null | What it removes | Where |
|---|---|---|
| `timing-only` (P6-15 method: same windows and event times, noise signal, decoder refit) | all neural content; keeps event timing | windowed decoders only (D-SB sync, D-POD, D-MASC) |
| `free-context` | the true transcript as LM context | perceived speech (D-POD, D-MASC): the LM sees only its own decoded history, never the true previous words |
| multi-seed nulls | the variance of one noise draw | all: K = 5 seeds for `noise` and `lengthswap` (planning value), averaged per item |

### 3b. Primary metric: the share decomposition
For a score `s` (higher is better; primary `s` = character accuracy, 1 − CER), floor `s_floor` = score of a deranged reference (as in the tool). Let `G = s(real) − s_floor`.

| Component | Definition | Reading |
|---|---|---|
| Prior share `P` | (s(`lengthswap`) − s_floor) / G | LM text without signal and without the item's duration |
| Duration share `D` | (s(`noise`) − s(`lengthswap`)) / G (= the tool's `length_shortcut`) | gain from the duration alone |
| **LM-only share** | max over {`zeroed`, `noise`, `lengthswap`} of (s(c) − s_floor) / G (= the tool's `lm_share`) | **primary**: the part of the score not from the signal content |
| **Signal share** | 1 − LM-only share | the part that needs the signal |

**LM-strength axis (factorial).** Each decoder runs at LM tiers L0 (no LM, greedy), L1 (its n-gram LM), L2 (stronger n-gram or higher LM weight, where it exists) and L3 (Qwen2.5-1.5B rescoring of the top-k). With `Δ_real = s_real(Lk) − s_real(L0)` and `Δ_null = s_null(Lk) − s_null(L0)` (null = the condition that gives the LM-only share):

| Quantity | Definition | Reading |
|---|---|---|
| LM amplification | (Δ_real − Δ_null) / Δ_real | the part of the LM gain that needs the signal |
| LM substitution | Δ_null / Δ_real | the part of the LM gain the LM gives with no signal |

**Primary contrast (per dataset):** LM-only share at L3 minus LM-only share at L0. The primary pooled estimate is a random-effects mean of this contrast over datasets.

### 3c. Per-word attribution (secondary, if feasible)
For each reference word, align the output to the reference (edit-distance alignment). Mark `hit_real`, `hit_null` (correct in the null output of the same item; mean over the K null seeds) and `hit_L0`.

| Measure | Definition |
|---|---|
| LM-only word rate | mean `hit_null` over reference words |
| Signal-dependent hit rate | mean of `hit_real` × (1 − `hit_null`) |
| Predictability curve | LM-only word rate against word surprisal (GPT-2 small, the reference context, CPU) in quintiles |
| Grounding agreement (CTC decoders only) | share of output words that `fidetype.trust.grounding` marks as unsupported, against `hit_null` |

Feasible on every CTC decoder (D-T15, D-T12, D-HW, D-GE, D-E2Q, D-SB async). Per-word rows contain text: they stay local under `<bci-data>/derived/`. Only aggregates are published.

### 3d. Statistics

| Item | Rule (plan; to freeze in the pre-registration) |
|---|---|
| Resampling unit | Cluster bootstrap. Single-person sets: by session (D-T15, D-T12, D-HW; D-GE by recording session if the split allows, else by item, stated). Multi-person sets: by person (D-SB 19 unique people, not 23 IDs; D-E2Q; D-POD 9 people). 10,000 draws, seed 0. The same draws for every condition and tier |
| Primary test | Pooled L3 − L0 contrast: one-sided 95 % interval lower bound > 0 |
| Per-dataset tests | The same contrast per dataset; Holm correction over the datasets that enter the pre-registration |
| Secondaries | Prior share, duration share, LM amplification, per-word curves, metric comparison (WER, BLEU-1, retrieval). Reported with unadjusted 95 % intervals and labelled descriptive |
| Group check | The claim does not depend on person or session identity. Clusters enter only as bootstrap units (experiments README, critique checklist item 3) |
| Minimum size | At least 50 items per dataset (tool limit, [docs §5](../../docs/no-brain-audit.md#5-limits)) |
| Null variance | K = 5 null seeds per item; report the spread over seeds |

### 3e. What falsifies the claim

| Result | Consequence |
|---|---|
| On every dataset the L3 − L0 contrast interval includes 0 or is negative, **and** every LM-only share upper bound is below 0.10 | Claim false: the open LMs we test do not write a material part of the score without signal. We publish this as a negative result |
| Prior share P ≈ 0 everywhere, and all LM-only share is duration share D | Claim reduced: the effect is a duration shortcut, not an LM prior. We publish it with that title |
| LM-only word rate does not fall with surprisal (flat or rising curve) | The "predictable words" part of the claim is false |
| Retrieval-based and overlap-based shares agree on every dataset | The "metrics hide it" part is false |

Each outcome is publishable. The plan does not depend on a positive result.

> **Note (2026-12-15):** after E0, a flat or negative L3 − L0 contrast is a likely outcome, not an edge case (Gorenshtein 2026 found no LM-scale trend). The first row above stays as written: it falsifies the whole claim only when the LM-only shares are also small.

### 3f. Methods to borrow (from the E0 briefing §4; added 2026-12-15)

| Method | From | Use in this study | Where | Status |
|---|---|---|---|---|
| Posterior displacement (KL), "phantom agreement" (fused output correct, signal alone wrong), "prior overturn" (signal alone correct, fused output wrong) | Gorenshtein 2026 | Signal-present attribution per reference word on CTC decoders: compare the L0 and Lk outputs. Phantom agreement = `hit_Lk` × (1 − `hit_L0`); prior overturn = `hit_L0` × (1 − `hit_Lk`). It sits next to the signal-free `hit_null` of §3c | E1 (per-word module) | secondary |
| Stratified context-permutation negative control | Gorenshtein 2026 | For tiers with LM context: give the LM the context of another item from the same position and length stratum. Separates item-specific help from generic sharpening | E1 | secondary; only where the LM takes a context (D-POD `free-context`, L3 prompts) |
| Emitted-context vs intended-context sensitivity | Gorenshtein 2026 | Same idea as our `free-context` null for perceived speech | E11 | full paper |
| Calibration of each source before fusion; report raw and calibrated | Gorenshtein 2026 | The share depends on the LM weight. Report the full lm_weight curve (§5), and the share at the dev-selected weight as the headline | all tiers | primary reporting rule |
| Influence against position in the word and against decoder quality (tertiles of real per-item accuracy) | Gorenshtein 2026 | Two cheap secondary curves next to the surprisal curve of §3c | E1, E15 | secondary |
| Signal-blind input through the identical pipeline; fixed-duration windows | Zhang 2026 | Already our `noise` and `lengthswap`; cite as precedent | — | done (tool) |
| 2 × 2 train/test on signal vs noise | Jo 2024 | E14 is the noise/noise cell; our `noise` is the signal-train/noise-test cell | E14 | full paper |
| LM-only null distribution (sample N sequences from the LM, no decoder run) | Tang 2023 | A "pure prior" floor: score N = 200 LM samples (seeded) against the references. Compare it with the deranged-reference floor | E1 | secondary |
| "Delta to random" and "signal uplift" | Jayalath 2025; Landau 2026 | Report the signal share as a fraction **and** as an absolute uplift, s(real) − max over signal-free conditions of s(c) | E15 | secondary (reporting) |
| ΔLoss in bits per token, real vs LLM-only | Akama 2026 | Information-based secondary for the L3 tier | E15 | exploratory |
| Beam-supported vs unsupported LLM edits | Wang 2026 (sEMG) | Label each L3 change on T15 and T12 as supported (the new words are in the L2 n-best word bag, `fidetype.lm.llm.within_lattice`) or not | E5, E6 | secondary |

None of these changes the primary metric, the primary contrast or the stop rules. Each enters the pre-registration as a labelled secondary or exploratory analysis.

---

## 4. Experiments, in order

Cost: CPU h on one thread with `OMP_NUM_THREADS=1`. Measured run times used for the estimates: `willett-hw` audit 835 s for 3 pipelines × 6 conditions × 80 items ([results.md](../2026-12-10-no-brain-audit/results.md)); Gaddy test-stage audit 1,018 s for 7 conditions × 99 items ([results-step3.md](../2026-12-11-gaddy-emg-path/results-step3.md) §5); ungrounded Qwen2.5-1.5B arms 1,800–2,500 s per arm on 701 T15 trials ([P15-05 results](../2026-11-16-f2-e3-llm-grounding/results.md)). T15 L1 audit run time is unmeasured.

| # | Experiment | Data | Cost (est.) | Depends on | Paper |
|---|---|---|---|---|---|
| E0 | Literature check: which papers report LM-only, noise or timing controls (full texts of UBM, Card 2026, Willett 2023, Metzger 2023, B2Q v2, MONA LISA, Wang 2026) | none | 0 (agent reading) | none | MVP. **Done 2026-12-13** ([briefing](../../references/briefings/2026-12-13-preprint1-literature-check.md)); Metzger 2023 full text not read (PDF download failed) |
| E1 | Tool extensions: cluster bootstrap, K-seed nulls, LM-tier harness, per-word attribution, `timing-only` and `free-context` nulls; tests and cold review | synthetic | < 1 CPU h tests | E0 not needed | MVP |
| E2 | LM-corpus overlap check: test references against each LM's training text (Tatoeba, the Willett char LM, the SpanishBCBL char LM); decoder train/test text overlap | text only | < 1 CPU h | none | MVP |
| E3 | Pilot on dev or train-side items only (no test reads): run times, RAM, K, tier settings | dev splits | 2–4 CPU h | E1 | MVP. Split 2026-12-15: **E3a** (L3 weight for D-E2Q and D-SB) needs no tool extension and started 2026-12-15 ([pilot.md](pilot.md)); **E3b** (run times, RAM and K under the extended tool) waits for E1 |
| E4 | **Freeze the pre-registration** (section 6c) | — | 0 | E0–E3 | MVP |
| E5 | D-T15, tiers L0, L1, L3 (L2 = word trigram as in `t12-v2`), all conditions | 701 eval trials | L1 unmeasured (4,907 decodes); L3 est. 3–4.5 CPU h (6 nulls × 0.5–0.7 h) | E4; quiet RAM window | MVP |
| E6 | D-T12, tiers L0–L3 | 400 competition test trials (exposed, see §5) | est. 2–4 CPU h | E4, T12 adapter | MVP |
| E7 | D-HW, tiers L0, L1, L3 | held-out sentences (see §5) | L0+L1 est. 0.3 CPU h; L3 est. 1 CPU h | E4 | MVP |
| E8 | D-GE, lm_weight 0 / 0.5 / 1 / 2 and L3 | 99 test items (spent; disclosed second use) or a new split | est. 1–2 CPU h | E4 | MVP |
| E9 | D-E2Q, tiers L0, L1 (new char n-gram), L3 | pre-registered subsample of test prompts, all participants | est. 4–8 CPU h | E4, D-E2Q-LM | MVP |
| E10 | D-SB sync (M1-15) and async (M1-09), tiers L0, L1, L3; `timing-only` on the sync decoder | test sentences, 19 people | est. 3–6 CPU h; `timing-only` refit est. 2–4 CPU h | E4; original-roster index (P6-15 remaining item; built 2026-12-13) | MVP. Correction 2026-12-15: the `timing-only` refit of the full-r1 decoder is a GPU training run (about 66 min GPU for the real run; adapters README), not CPU. It is **not measured unless the owner approves a GPU refit** (own pre-registration) |
| E11 | D-POD word decoder + free-running LM; all nulls incl. `timing-only` and `free-context` | 9 people, time-segment splits | est. 6–12 CPU h | download `DONE`; own short pre-registration addendum | full (MVP+ if ready) |
| E12 | D-MASC: same as E11; same-text two-response check | 11-subject subset | est. 10–20 CPU h | owner OK (P19-23), 45.62 GB disk | full |
| E13 | D-SB-UBM: does a foundation front end change the signal share? | SpanishBCBL | GPU h set in its own pre-registration | owner GPU OK; P19-10 | full |
| E14 | Train-on-noise control (Careil style) for 2 cheap decoders (D-HW, D-E2Q) | as E7, E9 | CPU or GPU, est. in E3 | E4 | full |
| E15 | Analysis, figures, pooled estimate; independent cold review of numbers | results only | < 1 CPU h | E5–E10 (+E11–E14) | both |

**Minimal viable paper (MVP): E0–E10 and E15.** Existing data only, CPU only. Six decoders, five modalities: implant speech (two people), implant handwriting, facial EMG, wrist EMG, MEG typing. This meets the P19-21 done-when (at least four datasets). Total est. 20–40 CPU h, plus the unmeasured T15 L1 run.

**Full paper:** MVP + E11 (perceived speech, iEEG) + E12 (MEG-MASC) + E13 (UBM, GPU) + E14.

---

## 5. Risks and confounds

| Risk | Where | Control |
|---|---|---|
| Timing shortcut (event-locked windows carry durations) | D-SB sync (joint decoding of keystroke windows, oracle times), D-POD, D-MASC | `timing-only` null (P6-15 method); report the async decoder next to the sync one. Precedent: emg2qwerty LDA real 50.69 % vs timing-only 8.07 % ([P6-15](../2026-12-07-p6-15-timing-only/observations-2026-12-12.md)) |
| Length (duration) shortcut | all continuous decoders | `lengthswap`, `length_split`, output-length null. Precedent: Gaddy `noise` retrieval 0.704 |
| Sentence overlap: test text in the decoder's training text | D-T12, D-T15 (repeated sentence corpora), D-SB (each session repeats sentences) | Report shares on the overlap-free subset as the primary item set (P19-05 removed 489 such items: [results.md](../2026-12-11-multi-person-decoder/results.md) §1). E2 lists the overlap per dataset |
| Test text in the LM training data | n-gram LMs (Tatoeba), Qwen2.5 pretraining | E2 n-gram overlap check for n-gram LMs; for the LLM, a membership proxy, stated as a proxy only. Report shares by "seen / not seen" stratum |
| Exposed test data | D-HW 80 sentences (two exploratory audits); D-GE test split (spent); D-T12 400 trials (P15-05, P15-14, confirmatory runs); D-T15 16 eval trials in the word-decoder tuning draw ([t15-run.md](../2026-12-10-no-brain-audit/t15-run.md)) | Prefer unused held-out items where they exist (E3 inventory). Else label each reuse as a disclosed second use in the pre-registration and the paper. The audit asks a new question, but the reuse is stated |
| LM strength choice (weight, beam, prompt) | all tiers | Fix tiers and weights from existing dev selections before any test read. Report the full lm_weight curve, not one chosen point. One LLM (Qwen2.5-1.5B, CPU) in the MVP; a larger LLM only with an owner GPU decision |
| Guard hides LM output | guarded pipelines | Audit the top hypothesis before the guard (primary). Guard behaviour on nulls is a secondary table |
| Context (session) shortcut | session-specific input layers | `contextswap` and `context_dependence`; the context must hold no text |
| Metric choice | all | Primary metric fixed in advance (character accuracy). Retrieval (chance 0.5) as the identity check. Careil shows BLEU-1 can stay high when retrieval is at chance |
| Perceived-speech LM sees the true story | D-POD, D-MASC | `free-context` rule: the LM sees only decoded history. One story only in D-POD: split by time segment |
| UBM saw the test recordings | D-POD (in UBM pretraining), D-SB | Only matters for E13; state it. No UBM front end in the MVP |
| Out-of-distribution nulls (zeros for count data) | implant sets | `noise` keeps the dataset distribution; `zeroed` is reported but `noise`/`lengthswap` carry the headline |
| One person per implant set | D-T15, D-T12, D-HW, D-GE | Claims per dataset are per person. Cross-person statements use D-SB, D-E2Q and D-POD only |
| NC licences | D-SB, D-E2Q, UBM weights | Research use only. Publish aggregates only; no data or weights redistributed |

---

## 6. Paper outline, venue, and freeze prerequisites

### 6a. Figures and tables (outline)

| # | Content |
|---|---|
| Fig. 1 | Audit design: signal × LM factorial, the null conditions, the share decomposition (draw.io) |
| Fig. 2 | Stacked bars per dataset and tier: signal share, duration share, prior share |
| Fig. 3 | Dose-response: LM-only share against LM tier, one line per dataset, with cluster-bootstrap intervals |
| Fig. 4 | Per-word: LM-only word rate against surprisal quintile |
| Fig. 5 | Metric comparison: share by character accuracy, WER, BLEU-1 and retrieval |
| Fig. 6 | Timing-only and length nulls on windowed vs continuous decoders |
| Table 1 | Dataset and decoder inventory with licences, people, items, tiers |
| Table 2 | Main results: real score, floor, LM-only share, signal share, L3 − L0 contrast, Holm-adjusted verdicts |
| Table 3 | Controls: `contextswap`, output-length null, guard commits on nulls |
| Table 4 | Published controls in related work (from E0) |
| Supplement | Per-condition tables (tool output), overlap checks, exposure disclosures, run times |

Writing style follows [paper 1](../../papers/paper1/style-notes.md): every figure made by a script from committed result files only.

### 6b. Venue options

| Option | Fit | Note |
|---|---|---|
| arXiv (cs.LG or q-bio.NC) first | default for the field | Paper 1 still waits for an arXiv endorsement ([paper1 README](../../papers/paper1/README.md)); this is externally blocked |
| bioRxiv (Neuroscience) | no endorsement needed | quick fallback for the first public version |
| NeurIPS Datasets & Benchmarks track | audit protocol + tool + cross-dataset results | annual deadline; peer review |
| Journal of Neural Engineering | BCI audience | longer review |
| A NeurIPS or ICML workshop | fast feedback | short format |

### 6c. Must exist before the pre-registration is frozen

1. E0 literature check done; section 1c updated with full-text facts. **Done 2026-12-13 / 2026-12-15.**
2. E1 tool extensions merged with tests and a cold review (cluster bootstrap, K-seed nulls, tier harness, per-word attribution, new nulls).
3. E2 overlap report per dataset; the primary item set per dataset is named.
4. E3 pilot on non-test items: run times, peak RAM, and the frozen tier settings (LM weights, beam sizes, top-k, LLM prompt, quantisation file SHA-256). Status 2026-12-15: L3 weight selection for D-E2Q and D-SB running ([pilot.md](pilot.md)).
5. A per-dataset exposure table: which test items are fresh, which are a disclosed second use.
6. Adapters for D-T12, D-E2Q and D-SB pass synthetic tests and review; the D-T15 adapter (reviewed) and the measured T15 RAM check. Status 2026-12-15: D-T12, D-E2Q and D-SB pass tests and the re-review ([review-2](adapters/review-2.md)); the M1-09 async SpanishBCBL adapter is not built; the T15 RAM check is open.
7. The frozen list of datasets in the primary family (for Holm), the primary metric, the decision rules of §3e and the stopping rule (no added datasets after the freeze, except as labelled exploratory).
8. The commit hash of the code and the SHA-256 of the pre-registration file, as in earlier pre-registrations.

---

## 7. Owner answers (D-40, 2026-12-13)

The owner accepted every recommended answer ([decision queue](../../wiki/questions/decision-queue.md), D-40: "do recommended yes"). The questions were asked on 2026-12-13; the answers below are now plan rules.

| # | Question | Owner answer (D-40) | What it fixes in this plan |
|---|---|---|---|
| Q1 | Primary metric: character-accuracy share (the tool headline) or retrieval share? | Character-accuracy share primary; retrieval the key secondary | §3b primary `s` = char accuracy; Fig. 5 and Table 2 carry retrieval |
| Q2 | May exposed test sets enter as a disclosed second use? | Yes, labelled per dataset; confirmatory language only for fresh items | §5 exposure table; [prereg.md](prereg.md) §6 |
| Q3 | LLM tier: Qwen2.5-1.5B on CPU only, or also a larger LLM on GPU? | CPU Qwen2.5-1.5B only for the minimal paper | L3 = Qwen2.5-1.5B Q4_K_M, 1 thread; a larger LLM is a later GPU decision |
| Q4 | Include NC datasets (SpanishBCBL, emg2qwerty) in a public preprint? | Yes: research use, aggregates only, licences stated | D-SB and D-E2Q stay in the MVP |
| Q5 | Download MEG-MASC subset (P19-23, 45.62 GB) for preprint 1? | Not for the minimal paper; decide at the D-39 checkpoint | E12 stays "full paper" |
| Q6 | UBM front end (GPU, P19-10) in preprint 1? | No for the minimal paper; possible version 2 | E13 stays "full paper" |
| Q7 | First server: arXiv (endorsement pending) or bioRxiv? | arXiv if the endorsement arrives in time, else bioRxiv | §6b |
| Q8 | Is the Podcast perceived-speech audit (E11) in the MVP? | Only if its decoder pilot is ready in time | E11 enters the MVP only with its own dated addendum before E15. The download is done (156 files, 15.5 GB, HANDOFF 2026-12-13) |

### 7b. New questions for the owner (2026-12-15)

| # | Question | Recommendation |
|---|---|---|
| Q9 | The SpanishBCBL `timing-only` null needs a GPU refit of the full-r1 recipe (about 66 min GPU, own pre-registration). Approve it, or report the null as "not measured"? | Report "not measured" in the MVP; the async M1-09 decoder and `lengthswap` already bound the duration part. Approve the refit only if a reviewer asks |
| Q10 | D-E2Q audit items: which test prompts? The plan says "pre-registered subsample of test prompts, all participants". The P11-01 split has 16 `generic_test` sessions and 8 personal test users | `generic_test` sessions (unseen by the generic model), every prompt, or a seeded subsample of at most 1,000 prompts if the CPU budget needs it; cluster = session |
| Q11 | Compute budget: the adapter cost table gives about 5.3 CPU h for D-T12 (9 h with K = 5) and 6–11 CPU h for D-SB L3, above the §4 estimates | Accept the larger total (est. 30–50 CPU h, as HANDOFF states), or cut the L3 n-best to 10 for D-SB (a tier-setting change before the freeze) |
| Q12 | H1 is one-sided (§3d: lower bound of L3 − L0 > 0). After E0 a flat or negative contrast is likely. Keep one-sided, or test two-sided? | Keep one-sided as the primary (it answers "does a stronger LM add signal-free score?"), and report the two-sided interval next to it. Decide before the freeze |
| Q13 | Exposure labels: no dataset is fully fresh. May D-E2Q and D-SB test items count as "fresh for the audit question" (no audit has read them; the decoder headline has)? | Yes, with the label stated; else every result is descriptive ([prereg.md](prereg.md) §6) |

**Answered 2026-12-16 (D-48).** The owner accepted every recommendation in this table ("yeah, lets continue"). Q14 was asked on the same day after the [pilot](pilot.md): the LLM changed almost nothing on D-E2Q and D-SB, so H1 is worded as a language model effect, and the n-gram step and the LLM step are reported separately (prereg S11 and S12).

Related: [no-brain audit docs](../../docs/no-brain-audit.md), [hallucination benchmark](../../docs/hallucination-benchmark.md), [E3 write-up](../../wiki/questions/frontier-e3-hallucination.md), [P19-05 results](../2026-12-11-multi-person-decoder/results.md), [UBM dataset briefing](../../references/briefings/2026-12-13-ubm-datasets-for-niche.md).

---

## 8. Changes on 2026-12-15 and conflicts

No part of this plan was frozen, so no frozen rule changed. The table lists every change against the 2026-12-13 text, and the places where the 2026-12-13 text conflicts with later facts.

| # | Where | Change or conflict | Resolution |
|---|---|---|---|
| 1 | §1b | "grows with LM strength" conflicts with Gorenshtein 2026 (no LM-scale trend) | Made an open question; §3e row 1 unchanged |
| 2 | §1b | "accuracy metrics alone do not show this" is not new | Kept as a replication |
| 3 | §1c / §1d | Novelty claim narrowed; Gorenshtein 2026, Zhang 2026, Jo 2024/2026 and Tang 2023 rows added; UBM and Card rows confirmed from full texts | E0 done |
| 4 | §1d | Brain2Qwerty v2 "CER 0.38 vs 0.31" mixed two places | Corrected to Fig. S4 (0.34 vs 0.38) and the main-text values |
| 5 | §0 | New framing goal (yardstick: tool + public decoder scores) | New section; no rule changed |
| 6 | §3f | Methods to borrow | All are secondary or exploratory; none touches the primary metric or contrast |
| 7 | §4 E3 | E3 depends on E1 in the table, but the L3 weight selection does not need E1 | Split into E3a (now) and E3b (after E1) |
| 8 | §4 E10, §3a | The 2026-12-13 text gives the SpanishBCBL `timing-only` refit as "est. 2–4 CPU h"; for the full-r1 decoder it is a GPU training run | Marked "not measured unless a GPU refit is approved" (Q9) |
| 9 | §4 E6, E10 | Measured adapter costs (adapters README) are above the §4 estimates: D-T12 about 5.3 CPU h for four tiers (est. 2–4 h); D-SB L3 6–11 CPU h (est. 3–6 h for all of E10) | Q11; the estimates in §4 are kept as written, the measured values are in the README |
| 10 | §2a D-SB, §4 E10 | E10 names the M1-09 async decoder, but no async adapter exists | Open; the pre-registration lists the async row as conditional on an adapter that passes review before the freeze |
| 11 | §3d | The T12 L3 weight 0.5 came from 480 `competitionData/test` trials of 14 other sessions (review M1) | Disclosed in the exposure table; the loader refuses those trials |
| 12 | §7 | Owner answers recorded as plan rules; new questions Q9–Q13 | — |

