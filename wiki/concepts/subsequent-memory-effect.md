---
title: Subsequent-memory effect (Dm)
type: concept
tags: [memory, encoding, subsequent-memory, dm, erp, theta, alpha, beta, eeg, ghost-layer, mattered]
sources: []
updated: 2026-12-21
---

# Subsequent-memory effect (Dm)

The **subsequent-memory effect** is a difference in brain activity at study between items that a person **later remembers** and items that the person **later forgets**. The ERP form is called **Dm** ("difference due to memory"). It is the basis of the ghost-layer "mattered" state (`fidetype.ghost.contract`, state `"mattered"`; roadmap item G2).

The sources below have no local copy and no source page yet. We read the primary pages on 2026-12-21. A row marked **(secondary)** comes from a review, not from the original paper.

## The paradigm

```
study phase:  item 1   item 2   item 3 ...   (EEG recorded per item)
                 |        |        |
test phase:   later memory test (recall, or recognition with remember / know / new)
                 |        |        |
label:       remembered forgotten remembered  -> sort the study EEG by this label
```

- The key contrast is remembered vs forgotten study items. Paller & Wagner (2002, *Trends Cogn. Sci.* 6:93–102) call it the "subsequent memory paradigm". They say the differential activity is "sometimes referred to as Dm".
- Hanslmayr, Spitzer & Bäuml (2009, Introduction) trace the paradigm to Sanquist et al. 1980 and Paller et al. 1987 **(secondary for the 1980 and 1987 papers)**.

## Timing and sites

| Effect | Timing (from item onset) | Site | Source |
|---|---|---|---|
| ERP Dm: more positive for later-remembered words | **400–800 ms** | posterior (parietal maximum) | Paller & Wagner 2002, citing Paller et al. 1987 **(secondary for 1987)** |
| Early ERP components more positive for later-remembered items | from about **250 ms** | not given | Hanslmayr et al. 2009, Introduction, citing Paller et al. 1987 **(secondary)** |
| Dm larger after semantic than after non-semantic study tasks | 400–800 ms | posterior | Paller & Wagner 2002 |
| Frontal Dm when people relate items to each other | not given | frontal | Paller & Wagner 2002 |
| Intracranial rhinal Dm: negative peak larger for later-recalled words | **400–500 ms** | rhinal cortex; hippocampal Dm after the rhinal peak | Paller & Wagner 2002 **(secondary for the intracranial papers)** |
| Frontal positivity (Fz) larger for later high-confidence hits than misses | **200–1000 ms** | Fz | Fukuda & Woodman 2015, *Psychol. Sci.* 26:1026–1037, Exp. 1: t(19) = 5.75, p < .001, 95 % CI of the difference 1.30–2.78 µV |
| Single-trial ERP features used for decoding | **400–800 ms** | left and right parietal-superior and mid-parietal channel groups | Noh, Herzmann, Curran & de Sa 2014, *NeuroImage* 84:712–723 |

### Remember vs know

- Paller & Wagner (2002) report one ERP study (their ref. 35, Friedman & Trott 2000, *Neuropsychologia* 38:542–557): ERPs were "larger positive" for later "remember" items than for later "know" items or for items not recognised, "with no ERP differences between the latter two conditions" **(secondary)**.
- They also say Dm analyses are more reliable when the test uses confidence or remember / know judgements. Such tests restrict the analysis to the memory extremes and reduce the effect of guessing.
- Noh et al. 2014 trained on "recollect" vs "unfamiliar" and left the "familiar" responses out of training.

## Frequency effects

| Band | Direction for later-remembered items | Timing | Source |
|---|---|---|---|
| Alpha 8–12 Hz | decrease | 0.5–1.0 s (semantic task) | Hanslmayr et al. 2009, *Cereb. Cortex* 19:1631–1640, abstract |
| Beta 12–20 Hz | decrease | 0.5–1.5 s (semantic task) | Hanslmayr et al. 2009 |
| Gamma 55–70 Hz | increase | semantic task | Hanslmayr et al. 2009 |
| Theta 4–7 Hz | **increase** | 0.5–1.0 s (shallow, non-semantic task only) | Hanslmayr et al. 2009 |
| Theta 3–8 Hz | **decrease**, late window | 1000–1500 ms (scalp, t(101) = 4.4, p < .0001) | Long, Burke & Kahana 2014, *NeuroImage* 84:488–494 |
| Theta | brief **increase** near 500 ms in left DLPFC, bilateral anterior and right posterior insula (intracranial) | about 500 ms | Long et al. 2014 |
| Gamma | increase in intracranial EEG; **not significant over the full encoding interval in scalp EEG** (present in the early window only) | 0–500 ms (scalp) | Long et al. 2014 |
| Low frequencies ("LFA") | decrease; 10–30 Hz power decrease in the re-sampled analysis | 250–1350 ms | Li, Pazdera & Kahana 2024, *Nat. Commun.* 15:2981 |
| High frequencies ("HFA"), frontal theta | increase (all-events analysis only) | 250–1350 ms | Li et al. 2024 |
| Occipital alpha (O2, 8–12 Hz) | lower for later high-confidence hits | 400–1250 ms; t(19) = 2.80, p = .01 | Fukuda & Woodman 2015, Exp. 1 |
| Alpha 7–12 Hz | 400–800 ms: stronger desynchronisation for **forgotten** items (left central); 1000–1400 ms: stronger desynchronisation for **remembered** items (posterior) | as given | Noh et al. 2014 |
| Pre-stimulus beta 19–30 Hz and low gamma 30–40 Hz | positive SME (parietal) | −300 to 0 ms | Noh et al. 2014 |

Study details for the rows above:
- Hanslmayr et al. 2009: 25 people (13 semantic task, 12 shallow task) after exclusions from 40; 62 scalp channels plus 2 EOG; 500 Hz; incidental learning; high-confidence hits vs misses.
- Long et al. 2014: 102 scalp-EEG volunteers; 93 intracranial patients; delayed free recall; word on screen 1600 ms; bands theta 3–8, alpha 10–14, beta 16–26, low gamma 28–42, high gamma 44–100 Hz.

> **Contradiction (theta direction):** Hanslmayr et al. 2009 report a theta **increase** for later-remembered items (shallow task, 0.5–1.0 s). Long et al. 2014 report a late theta **decrease** in scalp EEG (1000–1500 ms) and broad theta decreases in intracranial EEG, with a short frontal increase near 500 ms. Li et al. 2024 find decreased low-frequency power, but increased frontal theta when all events are used. Long et al. say the different directions could come from "global cortical" vs "deeper subcortical" effects. We keep both claims. The direction seems to depend on the task, the time window and the site.

## Single-trial decodability

| Study | Recording, people | Task, label | Split | Result |
|---|---|---|---|---|
| Noh et al. 2014 | EEG 128-ch net (73 used), 250 Hz; 18 analysed of 61 recorded | pictures (cars, birds), 2 s each; "recollect" vs "unfamiliar" | **within each person** (cross-validation over that person's trials) | accuracy: pre-stimulus **57.16 %**, during-stimulus **57.88 %**, combined **59.64 %** (chance 50 %); combined range over people 51.77–71.10 %; 13 of 18 people above chance (combined). AUC not reported. |
| Li et al. 2024 | scalp EEG, 129-ch EGI (53 people) or 128-ch BioSemi (35 people); 98 people, 576 lists, 24 sessions each | delayed free recall of words; recalled vs not recalled | **within each person** (leave one session out), L2 logistic regression, class-balanced, log power at 29 frequencies 4–128 Hz, 250–1350 ms | AUC **0.60** (SE 0.004, all events; 88 of 88 people significant); **0.59** (SE 0.004) after re-sampling that equalises recalled and not-recalled items at each serial position (87 of 88). No across-person classifier is reported. |
| Fukuda & Woodman 2015 | EEG; 20 people (Exp. 1), 20 (Exp. 2) | pictures; recognition with confidence | trials binned by signal size per person | not a classifier AUC. The recognition AUC (memory performance) rose from 0.79 to 0.84 over pentiles of the frontal positivity. In Exp. 2, items with weak signals at study gained more from restudy: high-confidence rate 44 % → 80 % vs 52 % → 80 % (interaction F(1,19) = 13.48, ηp² = .42). The paper's own text and table give different gain numbers ("27 % versus 35 %"). |

- Li et al. 2024 excluded face and neck electrodes (27 on Geodesic caps, 18 on BioSemi caps) to reduce muscle artefacts.
- Noh et al. 2014 excluded people with fewer than 64 trials per class after rejection. So their 18 people are a selected subset.

> **Our take:** single-trial Dm decoding in scalp EEG is weak. The best large study (Li 2024, about 22 sessions of training data per person) reaches AUC about 0.60. Noh 2014 reaches about 60 % accuracy with per-person training. Both train **within** one person. We found no published across-person scalp-EEG number. So a detector that is trained on other people and tested on a new person (the ghost-layer case) should expect AUC well below 0.60. A gain of 0.02 AUC over a no-brain baseline is a realistic target, not a modest one.

> **Our take:** the published effects overlap with artefact bands. Alpha and beta decreases also follow eye movements and attention. Gamma and "HFA" increases at the scalp also follow muscle activity. A "mattered" detector must therefore be tested against artefact-only and stimulus-only models, as in card C5. The spoken ("aloud") study condition of [ds009147](../entities/ds009147-production-effect-memory.md) adds speech muscle activity inside the study window.

> **Our take:** two non-EEG predictors are strong in these tasks: serial position (Li 2024 needed re-sampling to remove it) and the word itself (some words are easier to remember). A fair "EEG gain" test needs both in the baseline.

## Use in Fidetype

- Ghost state `"mattered"`: [science roadmap](../questions/ghost-science-roadmap.md) G2.2.
- Dataset: [ds009147](../entities/ds009147-production-effect-memory.md) (CC0, 38 people, remember / know / forgotten). One of its authors (G. Herzmann) is also an author of Noh et al. 2014.
- Pre-registration: [`experiments/2026-12-21-ghost-mattered/prereg.md`](../../experiments/2026-12-21-ghost-mattered/prereg.md). Results: [ghost "mattered" results](../questions/ghost-mattered-results.md) (FAIL: EEG gain +0.017 AUC over artefact + word/position features, rule ≥ 0.02).

## References (primary pages read 2026-12-21)

- Paller K.A., Wagner A.D. (2002). Observing the transformation of experience into memory. *Trends Cogn. Sci.* 6(2):93–102. doi:10.1016/S1364-6613(00)01845-3. https://faculty.wcas.northwestern.edu/paller/TICS2002.pdf
- Hanslmayr S., Spitzer B., Bäuml K.-H. (2009). Brain oscillations dissociate between semantic and nonsemantic encoding of episodic memories. *Cereb. Cortex* 19(7):1631–1640. doi:10.1093/cercor/bhn197.
- Long N.M., Burke J.F., Kahana M.J. (2014). Subsequent memory effect in intracranial and scalp EEG. *NeuroImage* 84:488–494. https://pmc.ncbi.nlm.nih.gov/articles/PMC3849113
- Noh E., Herzmann G., Curran T., de Sa V.R. (2014). Using single-trial EEG to predict and analyze subsequent memory. *NeuroImage* 84:712–723. https://pmc.ncbi.nlm.nih.gov/articles/PMC3874086
- Fukuda K., Woodman G.F. (2015). Predicting and improving recognition memory using multiple electrophysiological signals in real time. *Psychol. Sci.* 26(7):1026–1037. https://pmc.ncbi.nlm.nih.gov/articles/PMC4643667
- Li Y., Pazdera J.K., Kahana M.J. (2024). EEG decoders track memory dynamics. *Nat. Commun.* 15:2981. doi:10.1038/s41467-024-46926-0. https://pmc.ncbi.nlm.nih.gov/articles/PMC10998865
- Secondary only (cited through the papers above, not read): Sanquist et al. 1980; Paller, Kutas & Mayes 1987; Friedman & Trott 2000.

Related: [EEG](eeg.md) · [Error-related potentials](error-related-potentials.md) · [ds009147](../entities/ds009147-production-effect-memory.md)
