---
title: "Detecting machine errors from observers' EEG in unseen people across cursors, an orthosis and robots (Al Kork et al. 2026, Zenodo package)"
type: source
tags: [errp, eeg, cross-subject, human-robot-interaction, repair-policy, dataset-pool, firewall, prior-art]
sources: [al-kork-2026-observer-errp-unseen-people]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Observer ErrP in unseen people, six displays (Al Kork et al. 2026)

## Citation and links
- Samer Al Kork, Houda Chakiri, Khalid Sendide (Al Akhawayn University), Mohammad Salman (American University of the Middle East), Hasan Abu Hilal, Maher Waheeb (Higher Colleges of Technology). "Detecting machine errors from observers' EEG in unseen people across cursors, an orthosis and robots: analysis code, result tables and robot demonstration." Zenodo, version 2.2, 2026-12-17. doi:[10.5281/zenodo.25321331](https://doi.org/10.5281/zenodo.25321331) (concept DOI 10.5281/zenodo.25195731; earlier versions 2.0 and 2.1, 2026-12-14, title "A Robot Is Not a Cursor").
- **Licence:** code MIT; result tables, figures and the robot recording CC BY 4.0 (README, LICENSE.txt; Zenodo licence field `cc-by-4.0`).
- **Paper:** the record says the manuscript is "submitted to Scientific Reports". **No preprint found** (Zenodo record has no related identifiers; web search 2026-12-23 found none). We read the README, the Supplementary Information PDF (Tables S1–S10) and the result CSV files. The main text (Tables 1–4, Figures 1–5 captions) is **not available** to us.
- **Local raw copy:** `references/papers/al-kork-2026-robot-not-cursor-supplementary.pdf` (7 pages) + `.txt`. The code/results zip (8,602,561 bytes, MD5 `25122c9139d6ce9178a0c015c5e06f28`) was read in a scratch folder and not stored in the repo.
- **No EEG and no per-trial scores** are in the package, "because one of the source datasets does not permit derived data to be redistributed" (Zenodo description).

## TL;DR
One pipeline, six public observation-ErrP datasets, 63 people. Leave-one-person-out ("unseen person") detection depends strongly on how the error is shown: orthosis 0.93, cursors 0.83–0.85, a robot that reveals its choice with a light 0.76, a robot head movement 0.60, a virtual robot hand 0.57. The package adds a three-action repair policy (continue / ask / repair) driven by two thresholds on the detector score, with a turn-cost model.

## The six source datasets
| Setting (display of the error) | Source | People | Trials / errors | Licence per Al Kork README | Licence we checked |
|---|---|---|---|---|---|
| Cursor, controlled ("Munich cursor") | Ehrlich & Cheng 2019, [GitHub dataset-ErrP-HRI](https://github.com/stefan-ehrlich/dataset-ErrP-HRI) | 12 (M02–M13) | 483 / 165 per person (mean) | MIT | **No licence file**; GitHub API `license: null` (2026-12-23). All rights reserved by default |
| Robot head turn ("Munich robot") | same dataset, robot scenario, same 12 people | 12 | 480 / 169 | MIT | as above |
| Cursor, monitored | Chavarriaga & Millán 2010, [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) | 6 | 1,072 / 220 | CC BY-NC-ND 4.0 | CC BY-NC-ND 4.0 |
| Powered orthosis | Kueper et al. 2024, [Zenodo 8345429](https://zenodo.org/records/8345429) (IJCAI'23 IntEr-HRI) | 8 | 311 / 62 | "see record" | CC BY 4.0 (Zenodo API, 2026-12-23); 2,665,546,775 bytes |
| Virtual robot hand | Alati, Meattini, Palli 2025, [AMS Acta 8527](https://amsacta.unibo.it/id/eprint/8527) (INTELLIMAN) | 5 | 876 / 290 | CC BY-NC 4.0 | CC BY-NC 4.0 (record page) |
| Cursor deflected, three sizes (graded) | Iwane et al. 2023, [Zenodo 6415455](../entities/iwane-2023-errp-multisession.md) | 16 | — | CC BY 4.0 | CC BY 4.0 |
| Robot reveals its choice (LED) | Ehrlich & Cheng 2018, [GitHub dataset-ErrP-coadaptation](https://github.com/stefan-ehrlich/dataset-ErrP-coadaptation) | 16 (S03–S18) | 141–300 per person | "see record" | **No licence file**; GitHub API `license: null` (2026-12-23) |

People: 12 + 6 + 8 + 5 + 16 + 16 = 63 (the 12 Munich people appear in two settings). Sources: `results/p11_unified_table.csv`, `results/p11_coad.csv`, Table S6.

> **Contradiction:** Al Kork's README gives "MIT" for Ehrlich & Cheng 2019. The GitHub repository shows no licence file and the API reports none. Our [multi-session candidates page](../questions/ghost-errp-multisession-candidates.md) also recorded "no licence file". We follow the repository: no reuse without written permission.

## Per-display results (AUC, mean over people)
| Setting | Within person | Unseen person [95 % interval] | Source |
|---|---|---|---|
| Orthosis | 0.980 | **0.934** [0.888, 0.973] | p11_unified_table.csv |
| Cursor, controlled | 0.952 | 0.846 [0.789, 0.895] | p11_unified_table.csv |
| Cursor, monitored (BNCI) | 0.897 | 0.829 [0.791, 0.865] | p11_unified_table.csv |
| Robot reveals its choice (LED) | 0.814 | 0.758 (0.728 with calibration) | p11_coad.csv (16 rows, our mean) |
| Robot head | 0.716 | 0.595 [0.563, 0.624] | p11_unified_table.csv |
| Virtual robot hand | 0.645 | **0.567** [0.545, 0.588] | p11_unified_table.csv |
| Graded cursor, 20° / 40° / 60° (decoder trained on the same size) | 0.758 / 0.853 / 0.898 | 0.73 / 0.82 / 0.88 | Table S8 diagonal; p11_errmag.csv |

- Unseen-person p vs chance: virtual hand 0.03125, p within vs unseen 0.1875 (p11_unified_table.csv).
- At the decoder's own boundary, unseen person: orthosis recall 0.70, precision 0.90; robot head recall 0.24, precision 0.47; virtual hand recall 0.23, precision 0.43 (Table S5).
- Decoders tuned on training data only (12 Munich people): EEGNet unseen 0.87 (cursor), 0.62 (robot); reference linear 0.85 / 0.60 (Table S1).
- EOG channels only: 0.78 / 0.67 (cursor), 0.57 / 0.54 (robot) (Table S2): eye activity carries part of the cursor signal.
- Orthosis without the sensorimotor strip (44 ch): 0.97 / 0.93 at 0–0.8 s; frontal only (9 ch) 0.88 / 0.83 (Table S3).

## Repair policy (Tables S4, S10)
- Three actions per robot turn: **continue**, **ask**, **repair** (apologise and rephrase). Two thresholds on the detector score.
- Costs in extra turns: repair 1 (error) / 2 (no error); ask 2 / 1; continue c_miss (3 or 5) / 0 (Table S10).
- With 20 % errors and c_miss = 3: orthosis generic detector saves 43 % of lost turns and catches 76 % of errors; robot head generic 0 %; virtual hand personal −2 % with 4 of 5 people worse off (Table S4).
- With c_miss = 5: orthosis generic saves 58 %, personal 67 %; robot head generic 2 %; virtual hand generic 1 % (Table S4).
- A Furhat demo video shows the policy on recorded scores. "No person took part and no EEG was recorded with this robot" (Supplementary Video S1).

## Limitations
- Main manuscript not public; we cannot check methods text, Tables 1–4 or the statistics.
- All datasets are offline observation tasks; no agent, no tool calls.
- Two sources have no licence file; one source is NC-ND.

> **Our take:** two findings matter for the [firewall](../questions/firewall-science-roadmap.md). (1) The error display decides whether an ErrP veto works in a new person: 0.93 for a felt orthosis error, about 0.57–0.60 for robot-like displays. An agent-action preview is a new display type, so we cannot assume cursor-level AUC; F5 must measure it, and F9 stays the honest test. (2) The continue / ask / repair policy is the closest published thing to our "do / confirm / undo after an ErrP". It is a cost-based two-threshold rule on an ErrP score, for a social robot. It has no risk tiers, no reversibility, no decoder-confidence input, no no-signal block and no tool actions. So "ErrP score → continue / ask / repair" is **not** new in general; our claim must be the combination with graded tiers and an enforced gate. Licence-clean parts of the pool for F2.2.4 and F5.4.1: Iwane (CC BY), Kueper orthosis (CC BY). BNCI and Alati are NC; the two Ehrlich sets need permission.

## Feeds
- [Observation-ErrP source datasets (Al Kork pool)](../entities/observation-errp-pool-datasets.md)
- [Firewall science roadmap](../questions/firewall-science-roadmap.md) (F1.1.3, F2.2.4, F5.4)
- [Error-related potentials](../concepts/error-related-potentials.md)
- [Iwane ErrP detector results](../questions/ghost-iwane-fresh-results.md), [Ghost ErrP results](../questions/ghost-errp-results.md)
