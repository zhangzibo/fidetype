# Wiki log

An append-only history. Each entry is formatted `## [YYYY-MM-DD] <ingest|query|lint|setup> | <title>`. To see the latest entries, run `grep "^## \[" wiki/log.md | tail -5`.

## [2026-11-07] setup | Wiki created
- Adopted the LLM-wiki pattern (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).
- Schema written in `CLAUDE.md`.
- Raw layer: `references/`. Wiki layer: `wiki/`, with sources/, concepts/, entities/ and questions/.

## [2026-11-07] ingest | Brain2Qwerty v1 (Nature Neuroscience)
- Created [sources/brain2qwerty-v1](sources/brain2qwerty-v1.md).
- Created concepts: meg, eeg, synchronous-vs-asynchronous-decoding, brainmodule, data-scaling, error-metrics.
- Created entities: meta-fair-brain-ai, bcbl, spanishbcbl-dataset.

## [2026-11-07] ingest | Brain2Qwerty v2 (Meta preprint)
- Created [sources/brain2qwerty-v2](sources/brain2qwerty-v2.md).
- Created concepts: ctc, neuro-llm, model-soup, opm-meg, auto-research.
- Created entities: englishbcbl-dataset, emg2qwerty (stub).
- Updated: data-scaling, synchronous-vs-asynchronous-decoding, brainmodule, error-metrics.

## [2026-11-07] ingest | facebookresearch/brain2qwerty code
- Created [sources/brain2qwerty-code](sources/brain2qwerty-code.md). Licence: CC BY-NC.
- v2 is not runnable (missing study class, embargoed data). Two suspected bugs noted.

## [2026-11-07] query | What could this project do?
- Filed [questions/research-directions](questions/research-directions.md).
- Wrote [overview](overview.md).

## [2026-11-07] setup | Diagram system (draw.io)
- Added the local draw.io viewer (`tools/drawio/`, Apache-2.0) and `build.js`, which generates `wiki/diagrams/index.html` from `slides.json`.
- Created 5 diagrams: what Brain2Qwerty does, v1 vs v2 pipeline, BCI stack, project options, roadmap.
- Installed the VS Code extension `hediet.vscode-drawio` for editing.

## [2026-11-07] query | Direction decision + architecture
- Filed [questions/direction-decision](questions/direction-decision.md): the chosen direction (trustworthy neural text entry), the novelty, commercial and licence evidence, and the rejected or deferred options. Secondary-source figures are marked.
- Filed [questions/architecture](questions/architecture.md): six layers, trust-core modules, data flow, NeuralTextStream, open-core split, provenance rule, proposed code layout (`neurotext` is a placeholder), roadmap, open design questions.
- Added a "Decision (2026-11-07)" section to [questions/research-directions](questions/research-directions.md) and a "Project direction" section to [overview](overview.md).
- Created diagrams `06-architecture-layers`, `07-data-flow` and `08-roadmap-v2`. Added them to `slides.json` and rebuilt `diagrams/index.html`.
- Updated [index](index.md): 3 diagrams and 3 question pages (including [reading-list](questions/reading-list.md)).

## [2026-11-08] query | Project plan
- Filed [questions/project-plan](questions/project-plan.md): milestones M0–M7 with estimated windows, task checklists and "done when" criteria; licence rule; risks and fallbacks; working process; year-1 success metrics; the M0 checklist for the next 2 weeks.
- Created diagram `09-milestones` (Gantt-like timeline, dates marked as estimates). Added it to `slides.json` as slide 9 and rebuilt `diagrams/index.html`.
- Updated [overview](overview.md) ("Project direction") and [index](index.md) (diagram row and Questions row).

## [2026-11-08] setup | Progress tracker (effort + timeline)
- The user replaced the estimated windows with targets: M0 by 2026-11-09, M1–M7 by 2026-11-15.
- Created `progress/tracker.json` (source of truth). Seeded milestones R and M0–M7 with 66 tasks. R holds the 19 done tasks of 2026-11-07 with their agent effort (approximate times). 6 tasks are `externally_blocked`.
- Created `tools/progress/build.js`. It generates the offline dashboard [progress/index.html](progress/index.html): summary cards, milestone rows, SVG timeline, task table.
- Updated [questions/project-plan](questions/project-plan.md): target windows and a "Timeline policy (2026-11-08)" section.
- Redrew diagram `09-milestones` on a day scale (11-07 → 11-16) with an externally blocked lane. Updated its caption and rebuilt `diagrams/index.html`.
- Added a "Progress tracking" section to `CLAUDE.md`. Added a Progress line to [index](index.md).

## [2026-11-08] setup | Session continuity (memory mirror, HANDOFF.md, snapshot script)
- Created `HANDOFF.md`: project summary, read-first list, working rules, background processes, status, next steps, how to resume.
- Created `tools/session/snapshot.js`: mirrors Claude's memory notes into `agent-memory/` and rebuilds the progress dashboard.
- Created `tools/session/start.js`: prints a resume context block.
- Added a "Session continuity" section and layout rows to `CLAUDE.md`.
- Claude Code hooks for automatic snapshots: not set up. This waits for a user decision.

## [2026-11-08] setup | Project named Fidetype
- The user named the project **Fidetype** (*fides*, Latin: trust, + type). The package is `fidetype`. The placeholder `neurotext` is retired. "Veritype" was rejected: it has a pending US software trademark.
- Renamed `src/neurotext/` to `src/fidetype/`. Updated all imports, `pyproject.toml` (name, description, keywords, classifiers, repository URL) and `uv.lock`. 41 tests pass.
- Rewrote `README.md`: what it does, why, architecture, status, quick start, layout, data and licences.
- Replaced the placeholder name in [questions/architecture](questions/architecture.md), [questions/project-plan](questions/project-plan.md), [overview](overview.md), `diagrams/slides.json`, `CLAUDE.md` and `HANDOFF.md`. Marked tracker task M0-07 done.
- The GitHub repo and the local folder keep the name `stealth-project` until the rename.

## [2026-11-08] query | GPU path: native Windows ROCm
- Tested PyTorch on the AMD RX 7800 XT (gfx1101). Native Windows ROCm 7.2.1 + torch 2.9.1 works. bf16 matmul 51.7 TFLOPS. A training step is about 10–15× faster than on the CPU.
- Found the MAX_PATH catch: rocBLAS crashes if the venv path is long. The fix is a short venv path, `C:\venvs\fidetype-rocm`.
- Added `tools/env/setup_rocm.ps1` (builds the venv from zero) and `tools/env/gpu_smoke.py` (smoke test). The smoke test and the 41 repo tests pass in the venv.
- Filed [questions/compute-setup](questions/compute-setup.md). Linked it from [index](index.md), [project-plan](questions/project-plan.md) and [architecture](questions/architecture.md) (open question 3 resolved).

## [2026-11-08] ingest | SpanishBCBL inspection (S25)
- Loaded subject S25 (2 sessions × 2 blocks) in MNE. 322 channels. Head digitisation is present (3 fiducials, 5 HPI, 315 head-shape points).
- The key triggers carry the Windows VK code of each key. The log and MEG clocks drift by about 0.5 ms/s. A per-block offset + slope fit matches 9366/9367 key presses (median residual 0.33 ms).
- Filed the results in [experiments/2026-11-08-inspect-spanishbcbl/results.md](../experiments/2026-11-08-inspect-spanishbcbl/results.md) (indexed under a new "Experiments" section).
- Added "Inspection findings (2026-11-08)" and an M1 "Our take" to [entities/spanishbcbl-dataset](entities/spanishbcbl-dataset.md). Corrected the access line: the dataset is not gated. Licence CC BY-NC 4.0. ~268 GB MEG.
- Added the optional `data` extra (mne, scipy) to `pyproject.toml`.

## [2026-11-08] setup | CI (GitHub Actions)
- Added `.github/workflows/tests.yml`: pytest on CPU via uv. Commit c95a3c7.
- The first run is green (41 tests, 10 s).
- With CI, the GPU path and the S25 inspection, M0 is done (2026-11-08, target 11-09). Ticked the M0 checklist in [project-plan](questions/project-plan.md). The MEG download continues in the background.

## [2026-11-08] ingest | Open-source case studies (SGLang, LangChain, OpenTelemetry)
- Ingested three verified web-research reports (numbers as of 2026-11-08). No raw files saved in `references/`.
- Created [sources/case-study-sglang](sources/case-study-sglang.md), [sources/case-study-langchain](sources/case-study-langchain.md) and [sources/case-study-opentelemetry](sources/case-study-opentelemetry.md): numbers, origin, growth, adoption drivers, governance, money, criticisms, lessons for Fidetype. UNVERIFIED items are marked.
- Created entity pages [BIDS](entities/bids.md), [Lab Streaming Layer](entities/lab-streaming-layer.md) and [IEEE P2731](entities/ieee-p2731.md).
- Updated [index](index.md) (Sources, Entities).

## [2026-11-08] query | Open-source growth playbook
- Filed [questions/open-source-playbook](questions/open-source-playbook.md): thesis (OTel/BIDS for the standard, SGLang for credibility, LangChain for the company), comparison table, stages 0–5 with checklists and exit criteria, success metrics, cheap actions now (none done yet), BCI standards landscape, risks.
- Created diagram `10-open-source-path`. Added it to `slides.json` as slide 10 and rebuilt `diagrams/index.html`. Checked the rendering with headless Edge.
- Added an "Open-source path" line to [overview](overview.md) and an "Open-source growth" note under M5 in [project-plan](questions/project-plan.md).
- Updated [index](index.md) (Questions, Diagrams).

## [2026-11-08] query | M1-A data layer + preprocessing
- Added `fidetype.data`: SpanishBCBL file discovery, log parsing, per-block drift-fit alignment, text alignment, `assign_split` (sentence hash), preprocessing (tSSS, notch, 0.5–45 Hz, 100 Hz) and a block cache. CLI: `tools/data/preprocess_spanishbcbl.py`.
- Discovery finds 81 typing blocks. 15570/15571 key presses align (median residual 0.18–0.33 ms). tSSS removes the 23.3 Hz peak in all cached blocks.
- 224 unique sentences: 184 train / 16 val / 24 test. Typed text equals target text in 41 % of trials.
- The first detached run stalled for about 2 h on RAM contention. The CLI now has a memory budget (`--mem-budget-gb`).
- Filed [experiments/2026-11-08-m1a-data/results.md](../experiments/2026-11-08-m1a-data/results.md). Ticked the loader item in [project-plan](questions/project-plan.md). The cache job still runs in the background.

## [2026-11-08] query | Char LM + CTC beam
- Added `fidetype.lm`: 6-gram modified Kneser–Ney char LM (Tatoeba EN/ES, CC BY 2.0 FR; SpanishBCBL sentences removed) and CTC prefix beam search with LM fusion and n-best output.
- Simulator: median CER 0.281 → 0.200, WER 0.729 → 0.386. 91 ms per 40-character sentence.
- The top-10 oracle gain is small (0.200 → 0.167). LM fusion makes the character confidences over-confident.
- Filed [experiments/2026-11-08-lm-beam/results.md](../experiments/2026-11-08-lm-beam/results.md). Ticked the LM item in [project-plan](questions/project-plan.md).

## [2026-11-08] query | Trust core v0 on simulator
- Added `fidetype.trust` (calibration, conformal sets, guard, policy), `fidetype.interact` (simulated user) and `fidetype.eval.ewpm` / `fidetype.eval.harness`.
- The trust policy cuts wrong commits 0.29–0.47 → 0.02–0.09. It costs 7–16 % eWPM against LM top-1. It commits 0 % fluent text on shuffled or flat input (always-commit: 98–100 %).
- Filed [questions/trust-core-v0-results](questions/trust-core-v0-results.md) and [experiments/2026-11-08-m2-trust-sim/results.md](../experiments/2026-11-08-m2-trust-sim/results.md).
- Updated [project-plan](questions/project-plan.md): ticked the M2 items, added the M2 known gaps, and added the M3 "Revised claim (2026-11-08)". Updated [index](index.md) (Questions, Experiments).

## [2026-11-08] query | Scope: OpenTelemetry-level neural input standard
- The user widened the scope. Fidetype is now the vendor-neutral standard and trust layer for neural input: wrist EMG, EEG, MEG/OPM-MEG and implants (through interfaces such as Apple BCI HID). Research MEG stays the credibility base and the Paper 1 test case.
- Reasons: the consumer market ceiling, no standard for decoded output with confidence, and IEEE P2731 unpublished since 2018. Risks: spread too thin, data licences, big players build their own.
- Added "Scope decision (2026-11-08)" with an "Our take" block to [direction-decision](questions/direction-decision.md).
- [architecture](questions/architecture.md): multi-modality adapters table, non-character vocabularies in the trust core, link to the [spec v0.1](../spec/neuraltextstream-v0.1.md), and three open questions (wire protocol, discrete events vs per-frame distributions, on-device runtimes).
- [project-plan](questions/project-plan.md): scope note, explicit M6 adapter list (EMG first, EEG via BrainFlow/LSL, implant/HID bridge), M5 items for the spec and a conformance test suite, and the Year-1 metric "≥1 decoder outside the project emits NeuralTextStream". Milestone targets are unchanged.
- Added a status note to [open-source playbook](questions/open-source-playbook.md) and a scope paragraph to [overview](overview.md).
- Success metric: decoders and devices that emit NeuralTextStream, not stars. The user accepts a multi-year horizon and the need for outside partners, people and funding.

## [2026-11-08] ingest | Neural input landscape (devices, SDKs, standards, regulation)
- Filed [sources/neural-input-landscape-2026](sources/neural-input-landscape-2026.md) from a verified agent web-research report. No raw file saved. UNVERIFIED claims stay marked.
- Novelty verdict: no standard for decoded neural output with confidence exists. The closest are Apple BCI HID (neural) and W3C EMMA 1.0 (non-neural). Positioning: NTS = "EMMA for neural input, OpenTelemetry-style".
- New entities: [Apple BCI HID](entities/apple-bci-hid.md), [W3C EMMA](entities/w3c-emma.md), [Meta Neural Band](entities/meta-neural-band.md), [BrainFlow](entities/brainflow.md), [Dryad intracortical datasets](entities/dryad-intracortical-datasets.md) (CC0).
- Updated [emg2qwerty](entities/emg2qwerty.md) (CC-BY-NC-4.0, sibling Meta sets, no longer a licence stub), [Lab Streaming Layer](entities/lab-streaming-layer.md) (NTS-over-LSL binding), [IEEE P2731](entities/ieee-p2731.md) (ISO/IEC SC 43, TS 27571, CEN-CLC).
- [architecture](questions/architecture.md): new "Adapter priority (2026-11-08)" section: LSL/BrainFlow, then the Apple HID bridge, then Dryad replay; follow-ups Neurosity, Emotiv, Meta Web Apps shim.
- [project-plan](questions/project-plan.md): M6 adapter list reordered to that priority. Dryad CC0 enables commercially clean trust-layer evaluation. Milestone dates unchanged.
- [direction-decision](questions/direction-decision.md): novelty check note under the scope decision. Updated [index](index.md) (Sources, Entities).

## [2026-11-08] setup | OSS foundation files + spec v0.1 published
- Commit 677ba0e added the open-source foundation files: [CONTRIBUTING](../CONTRIBUTING.md), [CODE_OF_CONDUCT](../CODE_OF_CONDUCT.md) (Contributor Covenant), [GOVERNANCE](../GOVERNANCE.md) (founder-led, with a written path to neutral governance), [SECURITY](../SECURITY.md) and [CITATION.cff](../CITATION.cff).
- Published [spec/neuraltextstream-v0.1.md](../spec/neuraltextstream-v0.1.md) with 20 conformance cases. Status: Development. `spec/feps/` holds the FEP process.
- Added issue templates (bug, feature, adapter request) and a PR template under `.github/`.
- On GitHub: enabled Discussions and opened the public roadmap issue [#1](https://github.com/zhangzibo/fidetype/issues/1). CI is green on 677ba0e.
- Ticked the cheap actions and the Stage 0 spec item in [open-source playbook](questions/open-source-playbook.md). Only the GitHub Pages site is still open.
- Still open: a conformance test suite (the validator exists), and moving producers' `meta` keys to the namespaced conventions before spec v0.2.

## [2026-11-08] query | M1-B decoder: first real results (no MEG use yet)
- Filed [questions/decoder-m1-results](questions/decoder-m1-results.md) from the [M1-B experiment](../experiments/2026-11-08-m1b-decoder/results.md). Own ConvCTC, 10 M params. 5 subjects (about 2.5 h): test greedy CER 0.670, shuffled-MEG 0.669, zeros 0.858. The model uses a text prior, not the MEG. M1 target (≈0.59) not met.
- Key lesson: always report the shuffled-MEG control. Added a "Control conditions" section to [error metrics](concepts/error-metrics.md). Linked to the null-input audit in [trust core v0 results](questions/trust-core-v0-results.md) and to [data scaling](concepts/data-scaling.md).
- [project-plan](questions/project-plan.md) M1: ticked the decoder items; added sanity check, full-cache retrain, low-data tuning and cross-subject items; added a status line.
- [compute-setup](questions/compute-setup.md): MIOpen notes (`MIOPEN_FIND_MODE=FAST`, length padding, CPU contention, `torch_threads`, gemm fallback).
- Updated [index](index.md) (Questions, Experiments).

## [2026-11-08] query | Sanity check: keystroke signal present
- Wrote [experiments/2026-11-08-m1-sanity/results.md](../experiments/2026-11-08-m1-sanity/results.md) from `results/decoding.json`. Linear ridge classifier, keystroke-locked epochs (−0.5..+0.5 s, 306 channels), 5-fold CV grouped by trial, 6 subjects.
- Hand window 0.83–0.96 (chance 0.60), letter window 0.31–0.49 (chance about 0.14). Both controls (shuffled labels, random times) at chance. Peaks at −10..+60 ms. GFP 2–4.5× above baseline.
- Verdict A: the cache and the alignment are correct. The M1-B CTC failure comes from data volume or the model.
- Added a "Sanity check" section to [decoder M1 results](questions/decoder-m1-results.md). Ticked the item in [project plan](questions/project-plan.md) M1; added the keystroke auxiliary-loss item.

## [2026-11-08] query | Beam re-tune: search errors fixed
- Source: [experiments/2026-11-08-beam-retune/results.md](../experiments/2026-11-08-beam-retune/results.md). The old n-best misses were search errors: `prune_topk = 10` cut a true character in 90 % of median sentences, and beam 16 was too narrow.
- New `RETUNED` preset in `fidetype.lm` (beam 256, no top-k cut, w 1.25, bonus 1.0, numpy vector search). Old defaults unchanged. recall@10 0.075 → 0.47 (median Tatoeba).
- Trust pipeline (simulator): n-best miss 0.73 → 0.00. Trust policy 25.3 eWPM vs always-commit 25.8, with 0.033 vs 0.108 wrong commits.
- Added section 5 "Beam re-tune" to [trust core v0 results](questions/trust-core-v0-results.md). Updated the M3 revised claim in [project plan](questions/project-plan.md) (simulator only; real-data confirmation pending) and added M2 items: guard re-tune, conformal risk control, per-word OFFER.
- Updated [index](index.md) (Experiments).

## [2026-11-08] query | Trust core on real MEG (first test)
- Source: [experiments/2026-11-08-m2-real-keystroke/results.md](../experiments/2026-11-08-m2-real-keystroke/results.md). New code: `src/fidetype/decoders/keystroke.py` (synchronous keystroke decoder, oracle timing, per-subject logistic regression → NeuralTextStream).
- Decoder (test, 11 subjects, 17 sentences): key acc 0.390 (chance 0.13; shuffled MEG 0.111, permuted labels 0.099). Greedy CER 0.590 (controls 0.77). LM beam (`RETUNED`, w 0.5) CER 0.531. The true sentence is never in the n-best.
- Trust: always-commit LM top-1 wrong-commit 100 % (83 % fluent Spanish); trust policy 0 % (always OFFER); eWPM 9.61 vs 9.70, CI crosses 0. Null input: LM top-1 commits fluent text on 83–100 %, trust 0 %. Guard AUROC 0.85 (top-1 CER above median), 0.98 (uniform vs real), about 0.5 (shuffled vs real). Conformal coverage 0.
- Degenerate test: the trust layer is safe, but usefulness is untested (no correct candidates).
- Added section 6 to [trust core v0 results](questions/trust-core-v0-results.md) and a section to [decoder M1 results](questions/decoder-m1-results.md). Updated M1, M2 and M3 in [project plan](questions/project-plan.md). Updated [index](index.md) (Experiments).

## [2026-11-08] query | M1-C: keystroke auxiliary loss makes the CTC decoder use the MEG
- Source: [experiments/2026-11-08-m1c-decoder-aux/results.md](../experiments/2026-11-08-m1c-decoder-aux/results.md). Recorded after the PC crash at 16:44 (the runs finished at 16:21).
- Code: `src/fidetype/decoders/` (keystroke heads, `key_pos`/`key_label` in the dataset, `data.blocks`, `train.init_from`, `hard_exit()`, paired-bootstrap control gap). 8 new decoder tests.
- 11 subjects, 20 pinned blocks. Test shuffled-MEG gap: r0 −0.001, r1 small −0.002, r2 (weight 0.5) +0.116, r3 (weight 1.0) +0.116, r4b (keystroke-pretrained) +0.156. Best test CER 0.619 (mean over subjects 0.624). The M1 target 0.59 is not met.
- Added an M1-C section to [decoder M1 results](questions/decoder-m1-results.md). Added "In Fidetype" to [CTC](concepts/ctc.md). Added the M1-C control example to [error metrics](concepts/error-metrics.md). Ticked the items in [project plan](questions/project-plan.md) M1. Updated [index](index.md).

## [2026-11-08] query | OFFER_WORDS: per-word choices and partial correction
- Source: [experiments/2026-11-08-m2-offer-words/results.md](../experiments/2026-11-08-m2-offer-words/results.md). Recorded after the PC crash at 16:44 (the work finished at 16:42).
- Code: action `OFFER_WORDS` in `src/fidetype/trust/policy.py`; word-level user `UserConfig.aac_gaze()` in `src/fidetype/interact/`; word slots and new metrics (KSR, system word accuracy) in `src/fidetype/eval/`. 24 new tests. Defaults unchanged.
- Simulator worst preset: trust + OFFER_WORDS 20.45 / 20.46 vs trust 19.49 / 19.40 eWPM (paired CIs [0.36, 1.57], [0.40, 1.74]). Median preset: no change.
- Real MEG: the fit never selects OFFER_WORDS (system word accuracy 0.10). Trust 2.96, always commit 2.31, gaze typing alone 3.14 eWPM. No BCI policy beats the no-BCI baseline.
- Added section 7 to [trust core v0 results](questions/trust-core-v0-results.md). Added "Usefulness metrics: a no-BCI baseline" to [error metrics](concepts/error-metrics.md). Ticked the item and added the no-BCI baseline to the M3 claim in [project plan](questions/project-plan.md). Added a note to [overview](overview.md). Updated [index](index.md).

## [2026-11-08] query | AMD driver check: versions are by design, crash cause open
- Correction: the two AMD driver versions (iGPU 32.0.21045.16010, RX 7800 XT 32.0.32015.7029) both come from Adrenalin 26.10.1. Since Adrenalin 25.10.2, RDNA1/RDNA2 GPUs (incl. Ryzen iGPUs) use a separate maintenance branch. The earlier "mismatch" note was wrong.
- The cause of the 16:44 blue screen (0x7E in `amdkmdag`) is not confirmed: a driver bug in either branch, or hardware. The minidump is not analysed yet.
- ROCm 7.2.1 PyTorch needs driver 26.2.2 or newer; 26.10.1 works; 26.10.2 is very likely safe. Do not install the "ROCm 10.1" driver (26.10.41.05).
- Plan: disable the iGPU, optional Adrenalin 26.10.2 with Factory Reset, then verify (torch check, `gpu_smoke.py`, short training + 10–20 min idle). Preprocessing stays paused until this passes.
- Updated the "Driver crash" section of [compute setup](questions/compute-setup.md), `HANDOFF.md` and tracker task M0-15.

## [2026-11-08] query | GPU stress test after iGPU disable
- Repeated the crash condition of 16:44 (bugcheck 0x7E in `amdkmdag`) with the iGPU disabled in Device Manager.
- Real ConvCTC training (`config-r2-small-aux0.5.json`): 721 s, epoch 161, best val CER 0.606. Then 1200 s GPU idle with the CUDA context alive. Result: `RESULT PASS`, no crash.
- System event log since 17:55: no ID 41/1001/4101, WHEA or amdkmdag events.
- The SpanishBCBL preprocessing resumed at 18:38 (`--workers 1 --mem-budget-gb 14`). The crash cause stays unconfirmed.
- Updated the "Driver crash" section of [compute setup](questions/compute-setup.md), `HANDOFF.md` and tracker tasks M0-15 (real finish time), M0-16 and M1-07.

## [2026-11-08] query | M1-C2: beam + char LM on the r4b CTC streams
- Source: [experiments/2026-11-08-m1c2-beam-lm/results.md](../experiments/2026-11-08-m1c2-beam-lm/results.md) (commit dcff1de). CPU only, about 14 min.
- Test CER (209 sentences): greedy 0.619 → beam no LM 0.605 → beam + Spanish 6-gram char LM, val-tuned (w 0.25, bonus 1.0) 0.590 [0.576, 0.604]. Shuffled-MEG gap +0.132 [+0.117, +0.147].
- The `RETUNED` settings as they are (w 1.25, bonus 1.0) make it worse: 0.633. The true sentence is in the 20-best for 0 test sentences.
- Greedy is still 0.619, so the M1 greedy target (0.59) is not met.
- Added an M1-C2 section to [decoder M1 results](questions/decoder-m1-results.md). Updated [index](index.md) and [overview](overview.md) (one line, on 2026-11-09).

## [2026-11-08] query | S1/S18 check (repeated participants) + M2-15
- S1/S18 are one person (P01); so are S4/S14 and S5/S10/S21. The data index is correct. Splits are by sentence hash, so there is no train/test leakage (commit 9f8808e).
- M1-C mean CER over people 0.6210 vs over subjects 0.6237 (effect ≤ 0.003). From now on, report means over participants.
- The paper says 20 MEG participants. The release has usable data for 19 (S13 has no logs).
- New page [SpanishBCBL repeated participants](questions/spanishbcbl-repeated-participants.md). Updated [SpanishBCBL dataset](entities/spanishbcbl-dataset.md), [decoder M1 results](questions/decoder-m1-results.md) and [index](index.md).
- M2-15 done (commit 422406b): `TemperatureScaler.transform_stream` keeps all stream metadata.

## [2026-11-09] setup | Resume preprocessing
- The user stopped the SpanishBCBL preprocessing at about 23:35 on 2026-11-08 for a shutdown (9 ok in that run, 31 queued; S2/ses1_block2 discarded). An auto-sleep watcher set up at about 23:20 was cancelled; sleep settings were restored.
- Restarted at 18:13:44 on 2026-11-09 (`--workers 1 --mem-budget-gb 14`): launcher PID 1584, script PID 16724. 50 blocks cached, 31 queued. First block S2/ses1_block2 (est 16.1 GB).
- RAM: 31.2 GB total, 15.9 GB free at the start, pagefile 6.9 GB. Blocks of 16–19 GB can page. See the memory warning in `HANDOFF.md`.
- Updated `HANDOFF.md` and tracker tasks M0-17, M0-18, M0-19, M1-07, M1-14, M1-16, M1-17, M2-15.

## [2026-11-09] setup | Queue M1-15 training after preprocessing
- New detached queue (PID 1128): `C:\Users\<user>\bci-data\runs\queue-2026-11-09\queue.ps1`, log `queue.log` in the same folder. It runs outside the repo.
- It waits until the SpanishBCBL preprocessing ends (2 checks in a row), waits 2 min, then trains M1-15 r1 (`m1-15-sentence-context-r1`, one `-Resume` on failure), then runs `infer_sentence` with controls and the LM weight grid. Max 1 heavy job at a time.
- Hard stop: if it still waits at 2026-11-10 08:00, it exits without training. It changes no power settings.
- Dry run of the stage-1 check: "not finished" (preprocessing 2 ok, 0 failed, 0 running, 29 queued).
- Updated `HANDOFF.md` (background processes, next steps) and tracker tasks M0-19 (done), M0-20 (new, done), M1-15 (in progress).

## [2026-11-09] query | M1-15 r1 sentence-context decoder results
- The overnight queue finished ("QUEUE DONE" 22:05:05). Preprocessing ended at 20:24:09: ok=30, failed=1. 80 of 81 typing blocks are now cached.
- The failed block is S1/ses1_block1 (it also failed on 2026-11-08): "sidecar invalid: segment 48+ empty, key sample outside the segment". `Block1.fif` (1.90 GB) ends before the typing log, and the dataset has no `Block1-1.fif` split part.
- M1-15 r1 is undertrained: the PC was in S3 sleep from 20:32:38 to 22:00:03, and `max_minutes` counts wall-clock time. Only 9 of 150 epochs ran (about 5 min of compute). Best val CER typed 0.6003 at epoch 8, at peak lr.
- Test (mean over sentences, vs target): greedy 0.619, beam + LM (w 1.0) 0.532. M2-10 logistic regression: 0.597 / 0.531. Shuffled-MEG gap +0.172 [+0.158, +0.186] greedy, +0.219 [+0.200, +0.238] beam + LM. Conv-only vs Conv + Trans val key accuracy 0.387 vs 0.397. WER above 1 comes from insertions (not a bug).
- Trust harness (M2-14 set-up, CPU, 250 s) on the r1 streams: trust 2.98 eWPM, always commit 2.38, gaze typing only 3.14. No change to the trust picture.
- New: `experiments/2026-11-09-m1-15-sentence-context/results.md`, `results/` (metrics copy, training curve, logs, eWPM json), `ewpm_check.py`. Updated `wiki/questions/decoder-m1-results.md`, `wiki/index.md`, the experiment README, `HANDOFF.md`, tracker (M0-20, M1-14 done, M1-15, new M1-18).
- Next: M1-15 r2 (full schedule, sleep prevented, same 20 blocks), then the full-cache r4a → r4b retrain.

## [2026-11-10] setup | M1-15 r2 launch with sleep prevention
- Code (commit 6132c60): `src/fidetype/utils/power.py` keeps Windows awake during training (`SetThreadExecutionState`, cleared on exit). `max_minutes` now counts active compute time: a gap over 5 min ("suspend gap detected") is not counted, and the total is in the checkpoint, so a resume keeps the budget. Applies to `train.py` and `train_sentence.py`.
- `train_sentence.py`: opt-in `optim.schedule: "plateau"`. Constant LR after warm-up, halved after 5 evals without improvement of the smoothed val CER. Training stops on the val trend, not at a fixed epoch count. The trend is logged per eval in `train.log` and `status.json`.
- `infer_sentence.py --head conv` gives the Conv-only (pre-Transformer) head its own CER, in a separate output folder.
- New config `experiments/2026-11-09-m1-15-sentence-context/config-r2.json`: r1 config (same 20 blocks, same subjects), plateau schedule, `epochs` 2000, `max_minutes` 300 (active-time cap). README run plan: r2 = this rerun; the causal run is r3.
- Queue `C:\Users\<user>\bci-data\runs\queue-2026-11-10\queue.ps1` (PID 31416) started 19:16: r2 training on the GPU (cuda, bf16, about 37 s per epoch at the start), then inference with the final head and the conv head. AC sleep set from 1800 s to never; the queue restores it at the end. Hard stop 8 h after start.
- 13 new tests (`tests/test_power_budget.py`); 72 decoder tests pass on CPU.

## [2026-11-10] query | Public datasets survey
- Web survey of about 30 public datasets for Fidetype: wrist sEMG, EEG, MEG, intracortical, sEEG/ECoG, classic P300/SSVEP spellers, pretraining corpora. Metadata only (repository APIs, dataset cards, papers). No data downloaded.
- New: `wiki/questions/public-datasets.md` (comparison table, top 5, licence warnings, next actions, lab leads, open questions); entity pages `brain-to-text-25.md`, `willett-handwriting-2021.md`, `kt-semg-dataset.md`, `toronto-semg-typing-dataset.md`.
- Updated: `emg2qwerty.md` (108 users, 346 h, 308.4 GB archive, CC BY alternatives), `dryad-intracortical-datasets.md` (sizes, B2T '24, inner speech, unlicensed code repos), `overview.md` (data problem, sEMG as second testbed), `index.md`, `references/README.md` (links + licences), `HANDOFF.md` (one next-step line).
- Top 5: Brain-to-Text '25 (CC0), KT-sEMG (CC BY 4.0), emg2qwerty (NC), Willett 2021 handwriting (CC0), Toronto sEMG typing (CC BY 4.0).
- Licence flags: all Meta EMG sets and LibriBrain NC (emg2pose NC-SA); BNCI P300 CC BY-NC-ND; Dryad code repos have no licence; Toronto code CC BY-SA; TUEG, Armeni, MOUS, Cam-CAN under DUAs; Tsinghua SSVEP terms not stated. Contradiction noted: Du-IN listed as OpenNeuro ds005170, which is Chisco.
- Recommended first download: Brain-to-Text '25 `t15_copyTask.pkl` (57.79 MB, real RNN logits), then the 11.05 GB neural data; then KT-sEMG (21.0 GB).
- Tracker: M1-19 real agent numbers; new task M6-05.

## [2026-11-10] query | M1-15 r2 results
- r2 (plateau schedule, trend stop, sleep prevented) stopped after the epoch-42 eval: 13.0 active min, no suspend gap, `best.pt` epoch 19. Queue `queue-2026-11-10` done 19:38:47; AC sleep back to 30 min.
- Test (mean over sentences, CER vs target): greedy 0.577, beam + LM (w 1.25) 0.488. M2-10 logistic regression 0.597 / 0.531; r1 0.619 / 0.532 (r1 − r2 paired +0.042 greedy). Shuffled gap +0.214 [+0.200, +0.228] greedy, +0.258 beam.
- Conv-only head (`--head conv`): 0.602 / 0.503. Sentence context adds −0.025 [−0.031, −0.018] greedy, −0.015 beam. v1 had 0.31.
- Training curve: val CE minimum 1.991 at epoch 12, 2.498 at the end; val CER flat 0.557–0.573 from epoch 16. Overfitting; the stop fired correctly. LR cut every 5 evals after the last gain (4 cuts; `max_lr_reductions` is only a stop condition). r3 (causal): `patience_evals` 12, `max_lr_reductions` 2.
- eWPM check on the r2 streams (`ewpm_check.py r2 ewpm-r2`, CPU 284 s): trust 3.06, always commit 2.49, gaze only 3.14. True sentence in the 10-best for 1 of 209 test trials.
- Updated: `experiments/2026-11-09-m1-15-sentence-context/results.md` (r2 section, results files, `train_curve-r2.png`), `ewpm_check.py` (run suffix + output args), `wiki/questions/decoder-m1-results.md`, `wiki/overview.md`, tracker (M1-15 note, new M1-20), `HANDOFF.md`.

## [2026-11-10] setup | M1-15 full-cache + r3 queue
- Code (commit 4dd073b): `plateau_update` now caps the LR reductions at `optim.max_lr_reductions` (before, it was only a stop condition, so r2 logged 4 cuts with a limit of 3). New unit test `test_plateau_max_lr_reductions_is_a_cap`. 285 tests pass on CPU.
- `config-full-r1.json`: r2 settings on all 80 cached blocks (`subjects` and `blocks` null; 23 subject IDs = 19 participants). `config-r3.json`: r2 config (20 pinned blocks) with `lookahead_keys` 0 (causal). Both: `patience_evals` 12, `max_lr_reductions` 2.
- Data, full vs r2 (sentence instances train/val/test): 4026/437/637 vs 947/114/209. Keys: 149910/17354/24828 vs 38204/4855/8423. Unique sentences are the same (101/11/17): the full cache adds people and repetitions, not new sentences. The full test set is larger, so compare with r2 on the r2 blocks only.
- Memory: the cache is 4.4 GB (80 uncompressed `.npz`). The loader memory-maps each block and reads only the windows of one sentence. No loader change.
- Queue `C:\Users\<user>\bci-data\runs\queue-2026-11-10b\` (PID 8692): train full-r1, inference (final + conv head), train r3, inference, eWPM check for both. AC sleep set to never at the start, restored in `finally`. Hard stop 2026-11-11 06:53.

## [2026-11-10] query | Long-term standard roadmap
- User decision: Fidetype aims for full standardisation at OpenTelemetry scale; we build all of it (agents write code and docs, the user does outward-facing actions). M0–M7 are v0.1.
- New page `wiki/questions/roadmap-standard.md`: phases P1–P11 (spec 1.0, SDKs, collector, adapters, product-grade trust layer, benchmark + leaderboard, conformance + certification, docs + three-device demo, governance, adoption, research), each with goals, deliverables, exit criteria, effort and dependencies. Decisions: proto3 as source of truth and primary wire form, JSON Lines kept, Arrow for bulk, NPZ read-only, FlatBuffers not chosen; transports in-process, files, LSL, WebSocket, gRPC.
- Scale reference: `src/` 11,532 Python lines on disk (10,795 committed) vs Brain2Qwerty 5,555; LangChain and OpenTelemetry sizes marked rough. The gap is SDKs, adapters and integrations.
- Neural-data laws: Colorado, California, Montana, Connecticut cited from the landscape source; Chile, EU and US federal marked "to check".
- New diagram `11-roadmap-standard` (slides.json slide 11; rendering checked with headless Edge).
- Tracker: milestones P1–P11 (dates chosen because the schema needs them), 55 tasks (15 `externally_blocked`), and this run as M5-11.
- Linked from overview, project-plan, open-source-playbook, index; HANDOFF next steps.

## [2026-11-10] ingest | Brain-to-Text '25 copy-task logits
- Downloaded `t15_copyTask.pkl` (57,786,348 bytes; SHA-256 `7313b9a1…5e165e3`, equal to the Dryad API digest) and the dataset card to `C:\Users\<user>\bci-data\brain-to-text-25\` (outside the repo). Dryad file downloads need a login, so we used the HF mirror `Paulownia/Brain-to-text_25_data` and checked the digest.
- Pickle safety: opcode scan (no load) found only 4 numpy globals and no risky opcodes. Loaded only with a whitelist Unpickler (`fidetype.adapters.b2t25.safe_load`).
- Contents: 1,718 trials (1,628 with the 125k vocabulary), 15 days, logits (T, 41): blank, `SIL`, 39 ARPAbet (order checked: greedy path = stored raw phonemes in 1,709 trials). Published WER 0.0434 pooled, day 25 0.0044.
- Also downloaded CMUdict (BSD-2-Clause style, pinned commit) to `bci-data\lexicon\cmudict\`.
- New: `wiki/sources/brain-to-text-25-copytask.md`. Updated: `wiki/entities/brain-to-text-25.md`, `references/README.md` (downloaded-files table with SHA-256; SpanishBCBL row now "not gated, 280.4 GB"), `wiki/questions/public-datasets.md` (contradiction resolved), `index.md`.

## [2026-11-10] query | B2T '25 cross-device trust result
- Own adapter `src/fidetype/adapters/b2t25.py` (NTS, `vocab_type="phoneme"`, 80 ms frames, latency 0) and licence-clean phoneme → word route `src/fidetype/lm/phoneme_words.py` (CMUdict fuzzy lookup + Tatoeba unigram + char 6-gram; test WER 0.149). Harness: optional `Item.stream_text`. 17 new tests; 221 pass on CPU.
- `experiments/2026-11-10-b2t25-trust` (fit 812 / test 816 trials, `aac_gaze` user at the measured 159.3 chars/min): trust 11.55 eWPM, wrong-commit 0.059 vs always commit 11.45 / 0.610. Published-sentence gate 18.77 / 0.044 vs 19.61 / 0.194. Gaze only 4.08. AUROC −p_top1 0.797 (word), 0.884 (phoneme); word confidence 0.844. Null audit: shuffled/uniform 0 % commits; another trial's stream 22 % (ours), 0 % (gate).
- New: `wiki/questions/b2t25-trust-result.md`. Updated: `wiki/questions/trust-core-v0-results.md` (section 8), `index.md`, tracker (M6-05 real numbers, M6-06), `HANDOFF.md`.

## [2026-11-10] query | M1-15 full-r1 + r3 results, leakage checks
- queue-2026-11-10b finished at 23:04 (QUEUE DONE; AC sleep restored to 30 min). full-r1: 66.5 active min, early stop epoch 79, `best.pt` epoch 77. r3: 11.5 active min, early stop epoch 37, `best.pt` epoch 24. No suspend gap.
- Test (mean over sentences, CER vs target): full-r1 greedy 0.508, beam + LM 0.447 (mean over participants 0.498 / 0.436); Conv-only head 0.590 / 0.489. r3 (causal) 0.574 / 0.472; Conv-only 0.612 / 0.494. Shuffled gaps all exclude 0 (full-r1 +0.276 greedy).
- Like for like on the 209 r2 test instances (from the per-sentence files, no new inference): full-r1 0.497 / 0.437 vs r2 0.577 / 0.488 (−0.080 [−0.093, −0.067] greedy). r3 − r2: −0.003 greedy, −0.016 beam.
- Leakage: 0 test / val sentences in train (hash split re-checked on 80 sidecars). 0 in the Tatoeba LM text (exact, containment; 0 of 54 test word 4-grams). Near variants: 6 of 17 test sentences have a train sentence within CER 0.25. Difference-in-differences against the Conv-only head: about 0.013 greedy / 0.022 beam CER. Far sentences: 0.525 / 0.474.
- Zeros ≈ 0.8: the output length is known from the key times. Text-only baselines: fixed train sentence 0.688, positional prior 0.750, "eee" 0.888.
- eWPM: full-r1 trust 3.23 [3.08, 3.40] vs gaze only 3.15 (parity, first time above); commit 2.71. r3 trust 3.09 vs 3.14.
- M1 async target not met (sync only). M1 stays in progress.
- New: `wiki/questions/m1-15-full-r1-r3-result.md`, `experiments/2026-11-09-m1-15-sentence-context/results-full-r1-r3.md`, `analysis/*.py`, result files. Updated: `decoder-m1-results.md`, `overview.md`, `project-plan.md`, `spanishbcbl-repeated-participants.md`, `index.md`, tracker, `HANDOFF.md`.

## [2026-11-11] query | M1-09 async decoder on the full cache, async check, M1 closed
- queue-2026-11-11-m1-09 finished at 02:45 (QUEUE DONE, all exit 0, no suspend gap). Small r4b-full: trend stop epoch 90 (best 74, 35.9 active min). Medium r4b-full-medium: epoch cap 100 (best 79, 51.8 active min; LR at the cosine floor).
- Test (CER vs target, 637 instances): medium greedy 0.506 (participants 0.495 ± 0.020), beam + LM val-tuned 0.475 (0.462); shuffled 0.760 / 0.732, zeros 0.925 / 0.771. Small 0.553 / 0.524.
- Async check (code read): `ConvCTC.forward(x, lengths, subjects)` has no key input. Segment = first key − 0.4 s to last key + 0.5 s; v2 uses first key − 400 ms to last key release + 400–500 ms (Methods 4.2, p. 12). Difference: our training uses key times as aux-loss labels; test split differs from v2.
- Near variants (same rule as M1-15): far 11 sentences medium 0.519 / 0.492; close 0.477 / 0.438. Per participant: 17 of 19 ≤ 0.59 greedy.
- Like for like: medium − M1-C on the 209 M1-C instances −0.125 [−0.142, −0.109] greedy; async medium − sync full-r1 −0.002 greedy, +0.028 beam.
- Fix: `infer.py` writes `participant` into `labels.jsonl` (the beam tables' participant mean fell back to subjects). 221 + 27 tests pass.
- M1 closed in the tracker. r5 (longer medium run) launched 17:36: queue-2026-11-11-m1-09-r5.
- New: `wiki/questions/m1-09-async-full-result.md`, `experiments/2026-11-11-m1-09-async-full/results.md`, `analysis/analyse.py`, `config-r5-medium.json`, `queue-r5.ps1`. Updated: `decoder-m1-results.md`, `overview.md`, `project-plan.md`, `synchronous-vs-asynchronous-decoding.md`, `index.md`, tracker, `HANDOFF.md`.

## [2026-11-11] query | M2-13 conformal risk control for the wrong-commit limit
- New module `src/fidetype/trust/risk_control.py` (own code): `crc_threshold` (conformal risk control, finite-sample correction, never-commit when infeasible), `ltt_threshold` (Learn then Test, fixed-sequence, binomial / Hoeffding–Bentkus p-values), `commit_calibration_data`, `CommitRiskControl`. Harness: `HarnessConfig.risk_control` and `TrustPipeline.calibrate_commit`. 19 new tests incl. Monte Carlo coverage; suite 239 passed, 4 skipped.
- `experiments/2026-11-11-m2-13-conformal` (CPU, about 8 min): 200 random cal/test splits of the B2T '25 test half and the MEG M1-15 full-r1 test set. B2T ours, n_cal 408: mean wrong-commit old 0.0586, CRC 0.0483, LTT 0.0345; eWPM 11.57 / 11.53 / 11.52. Published gate: 0.0441 / 0.0478 / 0.0345; eWPM 18.77 / 18.78 / 18.70. CRC p95 0.071–0.094 (marginal only). Earlier-half → later-half calibration: CRC 0.0625 (drift). MEG: all commits wrong; no method gains eWPM.
- New: `wiki/sources/conformal-risk-control.md`, `wiki/sources/learn-then-test.md` (arXiv abstract pages read; PDFs not stored), `wiki/concepts/conformal-risk-control.md`, `wiki/questions/m2-13-conformal-result.md`. Updated: `b2t25-trust-result.md`, `trust-core-v0-results.md`, `project-plan.md`, `reading-list.md`, `index.md`, `references/README.md`, spec informative note in section 2.3, tracker M2-13.

## [2026-11-11] query | M1-26 r5 longer medium async run: no gain
- queue-2026-11-11-m1-09-r5 finished at 18:45 (QUEUE DONE, beam exit 0, AC sleep restored to 30 min). Training: cosine over 200 epochs, early_stopped at epoch 76 (trend stop), best epoch 55, best val CER typed 0.4958 (r4b-full-medium 0.4944 @ 79). LR still 2.09e-04 at epoch 75.
- Test (637 instances): greedy 0.516 [0.504, 0.527], beam + LM val-tuned 0.484; mean over participants 0.504 / 0.470; shuffled 0.759, zeros 0.922 (greedy).
- r5 − r4b-full-medium, paired per sentence: test greedy +0.009 [+0.003, +0.015], beam + LM +0.009 [+0.002, +0.016]; val greedy +0.003 [−0.004, +0.009], beam +0.004 [−0.004, +0.012]. CIs over instances of 17 sentences, so too narrow.
- Headline M1 model stays r4b-full-medium (0.506 / 0.475). More epochs of the same model do not help; next gains need more data, model changes or seed / checkpoint ensembles.
- New: `experiments/2026-11-11-m1-09-async-full/results/beam-m1-09-r5-medium/`. Updated: `experiments/2026-11-11-m1-09-async-full/results.md` (section 7), `wiki/questions/m1-09-async-full-result.md`, tracker (M1-26 done; M1-25, M2-13 agent runs), `HANDOFF.md`.

## [2026-11-11] query | Roadmap scope: intent beyond text (P12) and public benchmark hub (P13)
- User decision: the long-term roadmap explicitly includes intent beyond text and a public benchmark hub. Priorities and the order of P1–P11 do not change; text entry stays first.
- P12 "Beyond text: intent and control" (2027-07-01 → 2027-12-31): output-agnostic core + output profiles (text, discrete intent, continuous control), COMMIT/OFFER/ABSTAIN for intents, confidence-gated and rate-limited actuation (velocity scaling, dead-man hold, safe-stop), Apple BCI HID target, cursor/click datasets to survey (licences not verified). Tasks P12-01..P12-07 (P12-07 externally blocked).
- P13 "Public benchmark hub" (2027-07-01 → 2027-12-31): extends P6, adds dataset registry, CRC/LTT guarantee reporting, PR submissions scored in CI, later intent tracks. Tasks P13-01..P13-05 (P13-05 externally blocked).
- Spec: informative open question 11 "Future output profiles" (no field change).
- Updated: `roadmap-standard.md`, `direction-decision.md` (scope note 2026-11-11), `spec/neuraltextstream-v0.1.md`, diagram 11 + `slides.json`, tracker, `index.md`, `HANDOFF.md`.

## [2026-11-11] ingest | Toronto sEMG typing dataset + EMG adapter + trust run (M6-07)
- Downloaded `EMG typing dataset.zip` (Borealis doi:10.5683/SP3/KV65VI, CC BY 4.0, 2,766,730,294 bytes, MD5 equals the Borealis digest). Extracted only data files (the zip also holds `.git` and Python code). Isolated, metronome-paced key presses (5 space + 10 of one letter per file), 19 people × 2 days, 16 forearm channels at 2 kHz; no text.
- New adapter `src/fidetype/adapters/toronto_semg.py`: own Intan RHD reader, keylog alignment (keylog time − file start + Lag), canonical key-press stream (`vocab_type="key"`, `blank_id=null`) and CTC character form. 10 tests; suite 249 passed, 4 skipped. **No spec change.**
- Experiment `experiments/2026-11-11-emg-toronto/`: small CNN (GPU, 48 min for 9 runs). Day-2 key accuracy: cross-session 0.168, cross-subject 0.209, session-calibrated 0.299; label-permuted control 0.022.
- Trust on 551 composed test sentences (held-out Tatoeba, real day-2 presses): wrong-commit always-commit 0.541 / 0.882 / 0.962 → trust 0.004 / 0.004 / 0.000; eWPM 7.81 → 8.02 (calib), 4.10 → 4.68 (xsession), 3.53 → 4.08 (xsubject); gaze only 4.27. CRC/LTT feasible (n 142), equal to the plug-in policy here. Null audit: trust commits 0 % on shuffled, zeros and permuted-decoder streams.
- New: `wiki/sources/toronto-semg-typing.md`, `wiki/questions/emg-toronto-trust-result.md`. Updated: entity page, `references/README.md`, `index.md`, tracker (M6-07), `HANDOFF.md`.

## [2026-11-11] query | M2-16 online re-calibration of the commit guarantee under drift
- Problem: offline CRC (M2-13) needs exchangeable data; within-day drift on B2T '25 gave wrong-commit 0.0625 > 0.05.
- New module `src/fidetype/trust/online_risk.py` (own code): `OnlineCommitRiskControl` with methods `window` / `decay` (weighted CRC, approximate), `aci` (threshold update, long-run bound for any sequence, needs only the realised loss) and `aci_window` (ACI on the level of a window CRC, long-run bound, needs full feedback); `OnlineTrustPolicy`; `weighted_crc_threshold`. Delayed / out-of-order / missing feedback. 20 tests; suite 294 passed, 4 skipped.
- Experiment `experiments/2026-11-11-m2-16-online-recal/`: B2T ours drift case 0.0625 → window 0.0453, decay 0.0417, aci 0.0502, aci_window 0.0478 (eWPM 11.55 → 11.49–11.52). EMG cross-session: offline pure CRC 0.0635 → 0.040–0.053. Full-day cold start: aci 0.0442. 50-trial windows reach 0.10–0.12 (as i.i.d. noise). Noticed-only feedback: aci 0.0515 (B2T), 0.0635 (EMG).
- New: question page `m2-16-online-recal-result.md`; six source pages (ACI, conformal PID, rolling RC, beyond exchangeability, non-exchangeable CRC, covariate shift). Updated: concept `conformal-risk-control.md`, spec 2.3 informative note (no field change), `references/README.md`, `index.md`, tracker (M2-16), `HANDOFF.md`.

## [2026-11-11] query | M2-09 provenance ledger v0
- New module `src/fidetype/trust/provenance.py` (own code): append-only JSON Lines ledger, schema `fidetype.provenance/0.1`, SHA-256 hash chain over canonical JSON; entry kinds genesis / context / decision / correction / note; `verify` detects edit, delete, reorder and (with an external head anchor) truncation.
- Privacy by design: no raw signals (stream SHA-256 + frame range only; numeric-array guard), text `store` / `hash` (HMAC-SHA256 with a key) / `omit`, subject and session ids hashed by default.
- Hooks: `TrustPipeline.attach_ledger`, `evaluate(test, ledger=)`, `run_harness(..., ledger=)`, `LedgeredPolicy`; queries `LedgerView`, `audit_report`, CLI. 25 tests; CPU suite 294 passed, 4 skipped.
- Demo `experiments/2026-11-11-m2-09-provenance/` (B2T '25 replay, plug-in and CRC gates): 1,723 entries verified; wrong commits in the ledger equal the harness (48 / 39); all tamper cases detected; about 0.1 ms per decision.
- Spec: optional `meta` keys `decoder.weights_sha256`, `adapter.name`, `adapter.version`, `stream.id` and informative section 4.3 (non-breaking; v0.1 streams stay valid).
- New: `wiki/concepts/provenance-ledger.md`. Updated: `overview.md`, `index.md`, `project-plan.md`, `architecture.md`, `roadmap-standard.md`, `b2t25-trust-result.md`, `conformal-risk-control.md`, tracker (M2-09), `HANDOFF.md`.

## [2026-11-11] query | Paper 1 outline and results inventory (M3)
- New: `papers/paper1/outline.md` (first file in `papers/`): 4 title options, abstract draft (about 215 words), 6 contributions, section plan with tables T1–T7 and figures F1–F7 (each number copied from a named result page), related-work map (existing source pages + "to add"), 12 candid limitations, ethics and data-licence statement, results inventory R1–R27 with status, gaps G1–G15, reproducibility plan, venues.
- Main gap: all MEG trust numbers come from synchronous decoders; the trust harness must run on the async M1-09 streams (G1). Also: seeds, sentence/participant CIs, KT-sEMG natural typing, unified ablations, eWPM sensitivity.
- New: `wiki/questions/paper1-plan.md`. Updated: `index.md`, tracker (M3-03, M3-06, M3-09), `HANDOFF.md`.

## [2026-11-11] query | M5-10 NeuralTextStream conformance suite
- New package `src/fidetype/conformance/` (own code): readers for NPZ and JSON Lines without validation (dense and sparse frames, Development events), 60 checks (each cites its spec clause; keyword MUST / SHOULD / PROFILE; heuristic flag), cumulative levels core / trust-ready / provenance plus advisory warnings, reference consumer `load_stream`, CLI `python -m fidetype.conformance check|consumer|vectors|list` (JSON report, summary, badge line, shields.io badge object; external consumers via `--cmd`).
- 52 golden vectors (32 NPZ, 20 JSON Lines; all spec cases C1–C20 plus empty, single frame, NaN, unnormalised, unknown keys / events, future minor version, key / phoneme / command vocabularies, provenance keys, sparse frames, events) committed in `spec/conformance/v0.1/` with `manifest.json`. Reference consumer 52 / 52.
- Adapters on synthetic inputs: SpanishBCBL MEG ConvCTC core → **provenance** (new `adapters/spanishbcbl_meg.py`, used by `decoders/infer.py`); B2T '25 **trust-ready** (only `PV-WEIGHTS` fails: no published weights); Toronto sEMG trust-ready → **provenance**.
- Bugs fixed: MEG producer had no 4.2 keys and no `frame_period`; Toronto stream with a latency kept `decoder.causal = false`; `TemperatureScaler.transform_stream` did not set `calibration.applied`; NaN accepted in `meta_json`; adapters now write `adapter.*` (and B2T '25 a `stream.id`).
- Spec v0.1 (informative only): section 7 note on the suite; section 10 item 12 with ambiguities A1–A10; changelog row. 73 new tests; CPU suite 367 passed, 4 skipped.
- New: `wiki/concepts/conformance-suite.md`. Updated: `index.md`, `roadmap-standard.md`, `architecture.md`, `provenance-ledger.md`, B2T '25 and Toronto entity pages, `spec/README.md`, tracker (M5-10; agent runs M2-16, M2-09), `HANDOFF.md`.

## [2026-11-11] query | G1: trust evaluation on the async M1-09 MEG streams
- Experiment `experiments/2026-11-11-g1-async-meg-trust/` (CPU only): the M1-15 full-r1 eWPM harness, a null-input audit, M2-13 CRC / LTT and M2-16 online re-calibration on the async `m1-09-r4b-full-medium` streams; the same script on the sync M1-15 streams reproduces the old numbers exactly (2.714 / 3.229).
- eWPM (test): always commit 2.58, trust 3.20, gaze only 3.155; wrong-commit 0.997 → 0. Trust − gaze +0.05, CI over unique sentences [−0.04, +0.15], participants [−0.07, +0.22], two-way [−0.11, +0.26]: parity, as for sync (3.23; [−0.02, +0.18]). Trial-level CIs had made sync look like a gain ([+0.03, +0.12]).
- Null audit: trust commits 0 % on real, shuffled, zeros, other-sentence, frame-shuffled, uniform input; always commit 100 % (85–100 % fluent). Guard AUROC null vs real 0.92–1.00, but 0.49 for another sentence's real stream.
- CRC / LTT (n_cal 408, 200 splits): old gate 0, CRC 0.0193, LTT 0.0214; sentence- or participant-grouped splits give the same. Online `aci` 0.0188, `aci_window` 0.0078. All degenerate: top-1 right for 2 / 637.
- Updated: `wiki/questions/m1-09-async-full-result.md` (trust section), `m1-15-full-r1-r3-result.md`, `paper1-plan.md`, `papers/paper1/outline.md` (T3 / T5 / T6 / T7 MEG rows async + sync secondary; R6, R7, R19 final; G1 done; G3 partly), `index.md`, tracker (M3-10), `HANDOFF.md`.

## [2026-11-11] query | Paper 1 LaTeX draft v0 (M3-11)
- First full draft of Paper 1 in LaTeX: `papers/paper1/latex/` (main.tex + 12 section files + appendix, refs.bib with 50 entries), compiled with Tectonic 0.17.0 to `papers/paper1/draft-v0.pdf` (23 pages, 0 undefined references or citations, 0 overfull boxes).
- Figures: 3 TikZ diagrams (architecture, trust decision flow, online re-calibration loop) and 8 data figures from `papers/paper1/make_figures.py` (teaser wrong-commit vs eWPM, eWPM per policy, risk-coverage, CRC/LTT over splits, drift trace + bars, null-input audit, MEG CER, ECE). The script reads only committed JSON; the drift trace is recomputed with `fidetype.trust.online_risk` and asserted equal to `online.json`.
- Tables: devices (T1), online methods (T2), decoders (T4), main safety/speed (T3), CRC/LTT (T6), drift (T7), licences, user model, async check. MEG rows use the committed G1 async numbers with sentence-cluster CIs; the sync M1-15 numbers are kept in Appendix B.
- Honest MEG framing: parity with gaze typing (+0.05, CI over sentences [-0.04, +0.15]); the trust layer commits 0 % also on real MEG, so the MEG null audit shows a closed gate, not null detection.
- Missing data marked with red `\todo{}` (G2-G10, G12, G14, F5, appendix D-F) and user decisions (authors, ethics wording, AI statement, venue). 18 bib entries carry `% TODO-verify` (mostly venue names from our own knowledge). No reference was invented.
- New: `papers/paper1/README.md` (toolchain + build), `how-to-read-this-draft.md` (STE guide for the author), `style-notes.md` (lessons from 5-6 published papers), `data/markdown-only-numbers.json`. Updated: `paper1-plan.md`, `index.md`, tracker (M3-11; M5-10 agent run), `HANDOFF.md`.

## [2026-11-11] setup | M5-01..03 open benchmark v0.1
- New package `src/fidetype/benchmark/` (registry, splits, prepare, submission, scoring, harness, leaderboard) and CLI `python -m fidetype.benchmark` (tracks, info, prepare, check, score, leaderboard).
- Fixed splits committed as ids + cluster labels + text SHA-256 (no text): MEG 4026/437/637, B2T cal 812 / test 816, Toronto composed cal 570 / test 551.
- Leaderboard v0.1 in `benchmark/site/` (21 baseline entries, 3 tracks); B2T published-sentence entry scored end to end from 816 NTS files and matches M6-06 exactly (CER 0.0309, WER 0.0431, wrong-commit 0.194). Other entries scored from committed per-trial or aggregate results.
- Findings: B2T CRC on the fixed day-half split 0.062 > alpha 0.05 (drift; M2-13's 0.048 is over random splits); MEG CRC commits 2.2% with 93% of commits wrong; M1-09 MEG streams reach only conformance level core.
- M5-03 licence audit: `LICENSES/DATA.md`; SpanishBCBL loader/adapter carry licence constants and a `spanishbcbl.licence` meta key; no NC code vendored; judgement call on `experiments/2026-11-08-m2-real-keystroke/results/trials.json` (SpanishBCBL typed texts).
- Pages: [open-benchmark](concepts/open-benchmark.md), `benchmark/README.md`, README section, index.


## [2026-11-11] setup | M5-12 trials.json out of the tree; M7-02 outreach drafts
- M5-12: `experiments/2026-11-08-m2-real-keystroke/results/trials.json` (SpanishBCBL per-trial target and typed texts, key labels) removed from the tip with `git rm --cached`; local copy at `~/bci-data/derived/2026-11-08-m2-real-keystroke/trials.json`. `run.py` reads and writes it there (`FIDETYPE_DERIVED` overrides the root). New `.gitignore` rule `experiments/**/results/trials.json`. No other committed file holds per-participant typed text (others hold a few target sentences only). History not rewritten: older commits (from `074c3b0`) still contain the file; noted in `LICENSES/DATA.md`. pytest 388 passed, 4 skipped.
- M7-02: new page [partner targets](questions/partner-targets.md): 15 targets with public organisational channels only, offer, priority 1-3 and timing. No target is "now" (roadmap rule: demo + benchmark before outreach).
- New `papers/outreach/`: `outreach-one-pager.md` (B2T '25 published decoder wrong-commit 0.194 -> 0.044 at -4.3 % eWPM; always-offer caveat +1.6 % / +3.6 %; EMG composed-sentence caveat; MEG parity with gaze) and `templates.md` (4 messages, 141-163 words). The user is the sender; agents sent nothing.
- Tracker: M5-12 done; M7-02 in progress; M7-05 "User sends outreach" externally blocked; agent runs added to M5-01 and M3-13.

## [2026-11-12] setup | M4-03 streaming trust layer
- New `src/fidetype/trust/streaming.py`: `StreamingTrustLayer` consumes NeuralTextStream events per session (frames route with a pluggable `decode_fn`, or hypothesis route), emits provisional and final decisions with provenance, bounded memory, attempt counting, online re-calibration hook (frozen commit_p = floor), optional provenance ledger, `replay()` and a CLI.
- New `src/fidetype/trust/frozen.py`: `FrozenTrustConfig` (fitted trust state as canonical JSON with a content id); `paper1_v4_harness_config()` for the Paper 1 recipe (guard + LTT max).
- `tests/test_trust_streaming.py` (29 tests): final decisions equal the batch path exactly on synthetic streams and the golden vectors. pytest 417 passed / 4 skipped.
- Latency benchmark `experiments/2026-11-12-m4-streaming/` (synthetic, CPU): push(frame) p50 0.008 ms, final decision 0.72 ms (greedy) / 8.1 ms (beam), push(hypothesis) 0.19 ms; 100/100 equal to batch.
- Spec proposal `spec/feps/0001-streaming-trust-events.md` (segment_end, hypothesis evidence fields, trust_decision); no v0.1 change.
- Pages: new [streaming trust layer](concepts/streaming-trust-layer.md), diagram 12; links from provenance-ledger and conformal-risk-control; index; tracker (M4-03 done; follow-ups M4-06..M4-08).


## [2026-11-12] setup | M6-01 LSL input
- New `src/fidetype/adapters/lsl.py` (own code; optional `pylsl`, MIT, extra `[lsl]`; imports without it and raises `LSLUnavailableError` with the install command). `LSLEventSource`: LSL inlet(s) → NTS events (header from `desc/fidetype/nts_header` or channel labels + options; values log_probs / probs / logits; `SignalDecoder` hook for raw EEG/EMG; receiver clock = timestamp + `time_correction()`, one offset per sender host; clamp / drop / error for non-increasing times; gaps mark / segment / abort; watermark merge of a frames and a marker inlet; loss → abort the cut utterance, re-resolve, new header). `LSLTrustRunner`: → `StreamingTrustLayer` → `trust_decision` JSON Lines with an `lsl` provenance record, optional LSL outlet `fidetype.decisions`. `replay_to_lsl`. CLI `python -m fidetype.adapters.lsl run | replay-to-lsl | list`.
- `StreamingTrustLayer.abort_utterance()` added (drop the pending utterance without a decision).
- `tests/test_adapter_lsl.py` (26 tests: 22 with a fake inlet, 4 real localhost loopbacks skipped without pylsl). pytest 443 passed / 4 skipped.
- Loopback benchmark `experiments/2026-11-12-m6-lsl/` (localhost, synthetic): every decision equals the file replay path (frames route 12/12 with float32 and double64, hypothesis route 30/30, two-process CLIs 12/12). Transport p50 3.5 ms, p95 6.6 ms; e2e final p50 60.6 ms with a 50 ms merge window, 17.2 ms with 10 ms, 3.0 ms on the hypothesis route.
- Pages: new [LSL input](concepts/lsl-input.md) (tool connection notes from the OpenBCI, BrainFlow and LSL docs), diagram 13; updated streaming-trust-layer, lab-streaming-layer, brainflow, index. Tracker: M6-01 done; M4-03 agent run filled; follow-ups M6-08..M6-11.

## [2026-11-12] setup | M7-01 Python SDK and offline demo
- Reviewed and kept the partial work of a stopped agent: lazy public API in `src/fidetype/__init__.py`, `api.py` (`open_stream`, `read_stream`, `validate`, `calibrate`, `greedy_decoder`), `writer.py` (`make_stream`, `write_stream`, `StreamWriter`, `stream_meta`), `cli.py` (console script `fidetype`), `conformance.check` + `TargetReport.passes/failures`, `frame_decoder()` (`--decoder demo`, `--max-attempts`), demo package `src/fidetype/demo/` (terminal demo, static page renderer, frozen demo config).
- Added: `examples/` (emit_ctc_stream, hypothesis_stream, streaming_trust, lsl_bridge; all run), `tests/test_sdk.py` (13 tests; pytest 456 passed / 4 skipped), sdist limited to package/tests/examples/spec, README quickstart + CLI table, regenerated `demo/index.html` + `demo/decision-log.json`.
- Checked: `uv build` (needs `UV_LINK_MODE=copy` on OneDrive), clean venv wheel install runs `fidetype demo`, `fidetype validate` and the README quickstart; demo config refit reproduces `tcfg-a34f63a757f55371`; static page has no network references; headless Edge render OK.
- Finding: a frozen config is valid only with its own `decode_fn` (demo config + greedy decoder committed "ello world").
- Pages: new [Python SDK and offline demo](concepts/python-sdk.md); links from streaming-trust-layer and lsl-input; index. Tracker: M7-01 done; M3-26 arXiv endorsement (externally blocked); follow-ups M7-06..M7-09; agent runs of M6-01 and M3-25 filled.

## [2026-11-12] query | M4-06 real-data frozen trust config through the streaming layer
- Fitted the Paper 1 frozen recipe (guard + LTT max) on B2T '25 split A and froze it: `tcfg-f5ca0020b3b8fce2` (ours, commit_p 0.3), `tcfg-ea22af7ec91eea3f` (published gate, 0.76). Config JSON (numbers only) in `experiments/2026-11-13-m4-06-real-replay/configs/`.
- Replayed 816 full-precision NTS test streams through `StreamingTrustLayer` (frames + hypothesis routes): 816/816 decisions equal to batch; test metrics equal Paper 1 Tab. 3 split A; shuffled / uniform controls 0/300; provenance and ledgers verify. Latency: hypothesis p95 0.63 ms; frames route with a fresh decode p95 992 ms (decoder).
- Finding: 6-decimal benchmark files break exact equality (p_top1 within 3.4e-8, no action changed).
- Pages: new section in [streaming trust layer](concepts/streaming-trust-layer.md); index line updated. Tracker: M4-06 done; M7-01 second agent run filled.

## [2026-11-12] setup | M4-07 FEP-0001 conformance and M6-09 FEP-0002 NTS-over-LSL binding
- FEP-0001 (Draft) updated: new part 4 `decode_declaration` (decoder, decoder_version, frame_temperature, params, config_id; M4-06 finding), testable rules (segment_end t not before the last frame; logp_* <= 0; char_confidences in code points; trust_decision rules 5-8 on seq, one final per utterance, nothing after it, COMMIT text), conformance section.
- `StreamingTrustLayer` checks the declaration on the hypothesis route: `StreamingConfig.declaration_check` = `warn` (default; provenance + `trust_decision.declaration`, no decision change) / `abstain` / `off`; `require_declaration`; `expected_decoder`. New module `fidetype.trust.declaration`.
- New FEP-0002 `spec/feps/0002-nts-over-lsl.md` (Draft): stream types and names, desc keys, float32 vs double64, marker events, clock correction, `event_clock`, gaps and loss, decisions stream, binding version `nts-lsl/0.1`. Small adapter fixes to match it (refuse int formats / label order / srate mismatch / unknown binding or event_clock for NTS-native streams; apply `event_clock = lsl`; `replay-to-lsl` writes `binding` + `event_clock`).
- Opt-in conformance profiles `fep-0001` (10 checks, 40 vectors: 12 accept / 28 reject) and `fep-0002` (6 checks, 31 scripted LSL scenarios: 15 accept / 16 reject; no pylsl) in `src/fidetype/conformance/profiles/`, `spec/conformance/fep-000{1,2}/`; CLI `fidetype conformance --profile NAME`. v0.1 vectors unchanged (52/52).
- Tests: `tests/test_fep_profiles.py` (24); pytest 480 passed / 4 skipped.
- Pages: [streaming trust layer](concepts/streaming-trust-layer.md) (declaration check, profile), [LSL input](concepts/lsl-input.md) (FEP-0002 rules, profile), [conformance suite](concepts/conformance-suite.md) (profiles section), index; `spec/README.md` FEP table.

## [2026-11-12] setup | M6-08 BrainFlow Synthetic board -> LSL -> trust layer live test
- New optional extra `[brainflow]` (brainflow 5.24.0, MIT). New `fidetype.adapters.brainflow_bridge` and CLI `fidetype lsl brainflow-bridge --board synthetic`: an `EEG` stream (labels, unit `microvolts`, `role = signal`) and a `Markers` stream (`segment_end` trial clock, `role = signal_markers`). The bridge smooths the bursty BrainFlow stamps and keeps real gaps.
- New toy decoders `fidetype.decoders.toy_signal` (`flat`, `features`). They carry no text information. `fidetype lsl run --signal-decoder toy-flat|toy-features`.
- Live run (`experiments/2026-11-13-m6-08-brainflow-live/`): two processes, demo config + demo decoder, 3-s dropout, hard kill, reconnect, clean stop. 26/26 ABSTAIN, 0 COMMIT. Transport p50 11.5 ms; steady e2e p50 33–38 ms; CPU about 2.3 % of one core per process.
- Finding and fix: liblsl `pull_chunk(timeout > 0)` waits for a full buffer. `PylslInlet.pull_chunk` now pulls with timeout 0 (transport p50 37 → 11.5 ms).
- FEP-0002 role table: informative `signal` / `signal_markers`. Tests: `tests/test_brainflow_bridge.py` (14); pytest 494 passed / 4 skipped.
- Pages: [LSL input](concepts/lsl-input.md) (new section "BrainFlow live test"), [BrainFlow](entities/brainflow.md), index; README CLI table. Tracker: M6-08 done; follow-ups M6-12 (real board, externally blocked), M6-13 (soak test).

## [2026-11-13] query | A2 per-session (per-day) risk control
- New module `fidetype.trust.session_risk`: `min_ltt_items` (45 for α 0.05, δ 0.1), `mondrian_ltt` (fallback never / global / mixture), `block_ltt`, `block_test`, `SessionRiskMonitor` (betting e-process, Ville: false alarm ≤ γ), `first_alarm`, `eb_session_threshold` (empirical Bayes, no finite-sample guarantee). Opt-in `StreamingTrustLayer(session_risk=...)`: alarm → offer-only for the rest of the session; default off.
- Experiment `experiments/2026-11-13-a2-per-session-risk/` (cached Paper 1 item tables, no new decodes): published day 34 (re-splits R = 200) global 0.103; Mondrian feasible for day 76 only (fallback global keeps 0.098); block LTT k = 45 offer-only warm-up 0.034 (0/14 days > α, eWPM −2.2 %), k = 60 0.006; k < 45 never commits; monitor alarm 27 % at median item 71 (false alarms 3.0 %); ACI 0.077; EB † ≥ 0.073. Forward chain V3, our decoder, day 34: 0.200 → monitor alarm at item 15 (0.040); block LTT k = 45 W 0/13 days > α. sEMG: no participant > α; sessions too short for block LTT.
- Tests: `tests/test_trust_session_risk.py` (21); pytest 515 passed / 4 skipped.
- Pages: new [per-session risk control](questions/per-session-risk-control.md); [conformal risk control](concepts/conformal-risk-control.md) (new section), [streaming trust layer](concepts/streaming-trust-layer.md) (new section), [M2-16](questions/m2-16-online-recal-result.md), index.

## [2026-11-13] setup | M4-08 incremental decoding in the streaming trust layer
- Code: `fidetype.lm.IncrementalPrefixBeam` (the CTC prefix beam search with state across chunks; `ctc_prefix_beam_search` now uses it with one chunk), `ctc_forced_align_many` (one Viterbi pass for all n-best texts, same spans), alignment memo + `prewarm()`; `fidetype.trust.incremental` (`IncrementalDecoder`, `IncrementalGreedy`, `IncrementalReferenceDecoder`, `CTCBeamSpec`/`IncrementalCTCBeam`, `BufferedDecoder`, `SegmentTracker`, `stability_metrics`); opt-in `StreamingTrustLayer(incremental=...)`, `StreamingConfig.incremental_chunk_frames`; CLI `replay --incremental`.
- Experiment `experiments/2026-11-13-m4-08-incremental/`: final decisions equal the batch path exactly (B2T 816/816 for ours in 4 variants and the published gate; synthetic 200/200 for greedy, segment beam, CTC beam + LM). B2T end-of-utterance p50/p95/max 175/1010/3242 ms (batch) -> 122/1005/3099 (search only) -> 33/71/595 (full word prewarm; push max 2.2 s, about 4.5x CPU). Preview stability (B2T words): change rate 0.29, 4.4 rewrites per utterance, last preview = final 65 %.
- Tests: `tests/test_trust_incremental.py` (18).
- Pages: [streaming trust layer](concepts/streaming-trust-layer.md) (new section); diagram 14.

## [2026-11-13] query | M3-27 confirmatory test on T12
- Pre-registration `experiments/2026-11-13-confirmatory-t12/PROTOCOL.md` (commit a7cf624), pushed before any decoding.
- Data: Willett et al. 2023 / B2T '24 `competitionData` (CC0), from the Zenodo copy of the Dryad record (Dryad file downloads need a login token); MD5 checked; row in `references/README.md`.
- Own causal GRU-CTC decoder (2 runs; run 1 collapsed at lr 2e-3, run 2 lr 5e-4): validation PER 0.471; test PER 0.542, WER 0.751, right sentence first 3/400.
- Frozen configuration on 400 test trials (10 later sessions): 0 wrong commits, 0 commits; controls 0/400; guard AUROC 0.966. Outcome by the pre-registered rule: **uninformative** (safe; the LTT bound not tested).
- New page [Confirmatory test on T12](questions/confirmatory-t12.md); update note on [B2T '25 trust result](questions/b2t25-trust-result.md); index.

## [2026-11-13] query | M4-09 fast exact lexicon fallback + bounded prewarm
- `PronLexicon.nearest`: exact NumPy Levenshtein per length bucket, about 20x faster; `nearest_bruteforce` kept as the reference. Equal on 5,667/5,667 B2T-decode calls and 9,000/9,000 synthetic calls.
- `CTCBeamSpec(prewarm_budget_s=...)`, `PhonemeWordDecoder.warm`, `IncrementalPrefixBeam.prewarm(deadline=...)`: prewarm in steps under a per-push time budget.
- B2T 816 test utterances: decisions equal M4-06 in every condition (ours and published gate). Batch end p95 676 -> 172 ms (fast `nearest`); budget 1 ms: push p95 3.1 ms, max 30 ms, end p50/p95 52/118 ms, CPU 2.7x search only.
- Push spikes came from Python's gen-2 GC (80-280 ms). Rule: freeze after load, GC off while an utterance streams, collect after its final decision.
- Experiment `experiments/2026-11-13-m4-09-fast-lexicon/`; tests `tests/test_fast_lexicon.py`; page [streaming trust layer](concepts/streaming-trust-layer.md) updated.

## [2026-11-13] query | M4-10 bounded decoder caches (LRU)
- `fidetype.lm.cache.LRUCache`; `PhonemeWordDecoder(cand_cache_size=5000, lm_cache_size=50000)`; `CharNgramLM` memo is now LRU (200,000; before: cleared when full). None = unbounded.
- Decisions equal the unbounded caches: synthetic 2,000-utterance session 2000/2000 (3 bound settings); B2T 816/816 vs M4-06 (unbounded, default, 256).
- Session RSS 640 -> 1,387 MB unbounded (candidate memo about 17 KB per entry) vs 641 -> 707 MB with default bounds; idle GC p50 208 -> 43 ms; push p95 2.32 ms (B2T 3.19 ms).
- Experiment `experiments/2026-11-13-m4-10-bounded-caches/`; tests `tests/test_bounded_caches.py`; page [streaming trust layer](concepts/streaming-trust-layer.md) updated.

## [2026-11-13] query | M3-28 confirmatory test v2 on T12 (stronger decoder)
- Pre-registration `experiments/2026-11-13-confirmatory-t12-v2/preregistration.md`, commit `f9741df`, pushed before any trust-pool decoding; states the v1 exposure and an informative condition (>= 21 of 400 test commits).
- Own decoder v2 (causal rolling 20-trial normalisation, GRU 5 x 1024, patch 32; Tatoeba word-trigram term beta 2.0): validation PER 0.293, test PER 0.269, WER 0.387, right sentence first 31/400 (v1: 3/400).
- Frozen configuration: 1/400 test commits (right), 0/400 controls, guard AUROC 0.792 -> outcome **uninformative** again; C1-C3 pass.
- Validation dry run before the pre-registration: the same recipe chose `commit_max_risk` 1.0 there and committed 335/400 uniform-control streams (320 empty texts). The predicted C3 failure did not occur on the trust pool (recipe chose 0.1).
- Page [confirmatory test on T12](questions/confirmatory-t12.md) updated (v2 section); index line updated.

## [2026-11-13] query | M2-18 empty commits on no-signal input: mechanism, Paper 1 impact, commit gate
- Mechanism: the guard gives an empty top-1 risk 1.0 (not 0, as M3-28 guessed). The grid value `commit_max_risk` 1.0 makes `risk <= commit_max_risk` always true, so the guard limit is off; the T12 word decoder returns only "" on most uniform streams, p_top1 ~1. Trust pool: only the fitted limit 0.1 blocked 304 empty top-1 texts (same inputs at 1.0: 321 commits).
- Synthetic reproducer `experiments/2026-11-13-m2-18-empty-commits/repro.py`; tests `tests/test_trust_commit_gate.py` (12).
- Paper 1 (T15): 6 refits reproduce Tab. 1 exactly; 0 empty / one-word commits on test and controls; all Paper 1 fits chose `commit_max_risk` <= 0.5; repeated splits chose 1.0 in 53/200 (ours) and 65/200 (published) but 0 empty top-1 in 35,816 cached T15 n-best lists. No number changes; wording erratum candidate only.
- Opt-in fix: `fidetype.trust.content.CommitGate` / `GatedPolicy`, `FrozenTrustConfig.commit_gate` (empty = off, ids unchanged), applied by `StreamingTrustLayer`. T12 dry run uniform commits 335 -> gate A 15 -> gate B 0, frame-shuffled 6 -> 3, test unchanged. FEP-0001 rule 9 (SHOULD NOT emit an empty final COMMIT) + open question 6.
- Stability finding and v5 suggestion (gate B default, drop 1.0 from the grid or a control-aware grid fit, bootstrap selection report) noted; not applied. Pages [streaming trust layer](concepts/streaming-trust-layer.md) and [confirmatory test on T12](questions/confirmatory-t12.md) updated; index updated.

## [2026-11-13] setup | Publications decoupled from the research roadmap (PUB track, no deadline)
- User decision: paper writing and publishing are a separate track. Review and publishing run on outside timelines (the user expects 50 to 60 times longer than planned). The research and engineering roadmap never waits on a paper.
- Tracker: new milestone `PUB` "Publications (no deadline)" (`no_deadline: true`, no target dates). Moved, ids and history kept: M3-03..M3-09, M3-11..M3-13, M3-15, M3-16, M3-18, M3-19, M3-21..M3-26, M4-04, M4-05, P11-04, P11-05. M3 renamed "Trust-layer validation (research)", M4 "Causal / streaming decoder (research)". `target_note` records the decision.
- `tools/progress/build.js`: a milestone with `no_deadline` (or no `target_end`) gets a "No deadline" badge, is never late and has no target bar on the timeline.
- Policy written into [project plan](questions/project-plan.md#pub-publications-no-deadline), [long-term roadmap](questions/roadmap-standard.md#publications-no-deadline), [overview](overview.md), [Paper 1 plan](questions/paper1-plan.md) and [open-source playbook](questions/open-source-playbook.md): results go to `experiments/` and the wiki first; papers draw on them later. No paper is an exit criterion of a phase. HANDOFF has a "Publications (no deadline)" section.
- Not changed: diagrams 09-milestones and 11-roadmap-standard still show the papers inside M3/M4 and P11.

## [2026-11-13] setup | CPU isolation for latency runs + tracker fragments (M0-22)
- New `src/fidetype/utils/isolation.py`: CPU classes `timing` (4 reserved physical cores, SMT siblings idle, above normal, one job at a time by file lock under `bci-data/runs/cpu-isolation/`) and `background` (other cores, below normal). CLI `python -m fidetype.utils.isolation run|show`, context manager `isolated()` with a `measurement_env` record (affinity, priority, load, CPU model, `clean`). Tests `tests/test_isolation.py`.
- Check `experiments/2026-11-13-cpu-isolation/results.md`: p95 0.645 ms (timing alone), 0.661 ms (timing + background load), 1.126 ms (no isolation, same load).
- [Compute setup](questions/compute-setup.md): new section "CPU isolation for latency measurements" with usage and limits.
- Tracker fragments: agents write `wiki/progress/fragments/<task-id>.json`; `node tools/progress/build.js` merges them (`tools/progress/fragments.js`, self-check `tools/progress/test-fragments.js`, rules in `tools/progress/README.md`).

## [2026-11-13] setup | Paper 1 v6: pre-submission text revision (PUB-01)
- No new experiment; no number changed; abstract, title, frozen configuration and tags unchanged. No `paper1-v6` tag: earlier text versions had no tags (the `paper1-vN-frozen-config` tags mark configurations).
- Guard wording made precise (from M2-18): Sec. 4.1, Sec. 6.6 ("our guard is one such check"), Discussion ("The guard stopped this"), Limitation 3 and the Figure S1 caption now say the guard acted in the reported fits; the grid value `commit_max_risk` 1.0 switches its limit off (53/200 and 65/200 re-splits; 0 empty top-1 in 35,816 cached T15 n-best lists). Opt-in commit gate named as future work. New Supplementary Section S23.
- Limitation 1 and new Section S24 (Table S21): two pre-registered T12 tests (commits `a7cf624`, `f9741df`) uninformative, 0/400 and 1/400 commits, no wrong commits, controls passed; the bound still rests on one participant. T12 row added to the licence table.
- Builds (TinyTeX pdflatex): main 23 pages, supplement 18, arXiv document 38 (main part 23 + supplement 15); 0 undefined references, 0 overfull lines, clean rebuild from the zip. `fidetype-paper1-arxiv.pdf` was locked by a viewer, so the v6 build is `fidetype-paper1-arxiv-v6.pdf`.
- Updated: `papers/paper1/final/SUBMIT.md` (version note, comments field), `papers/paper1/how-to-read-this-draft.md` ("What changed in v6"), `papers/paper1/README.md`, [Paper 1 plan](questions/paper1-plan.md), [confirmatory test on T12](questions/confirmatory-t12.md).

## [2026-11-13] query | P12-01 / P12-02: output profiles and discrete intent events (FEP-0003)
- New [FEP-0003](../spec/feps/0003-intent-events.md): output-agnostic core + profiles (text unchanged, intent, control later); header `intent_declaration` (risk class safe / undoable / irreversible, roles null / confirm / cancel / undo); `intent` and `intent_feedback` events; intent `trust_decision` (`profile`, `unit`, `intent`, `offered`, `risk_class`, `confirm_required`, `confirmation_of`, `undo_of`; never `shown`); safety rules (no null COMMIT, no COMMIT without probabilities, per-class calibrated thresholds, irreversible = arm + explicit confirmation, undo never on irreversible, no COMMIT on no-signal input, audit fields); coexistence with text and LSL (shared `seq`, no binding change).
- Code: `fidetype.trust.intent` (config `icfg-`, per-class LTT/CRC fit through `risk_control`, data-free 0.5 floor, optional no-signal reference, `IntentTrustLayer`, CLI `fidetype intent replay`), `fidetype.trust.intent_sim` (synthetic), `StreamingTrustLayer(intent=...)`; profile `fep-0003` (44 vectors), JSON schemas `spec/schemas/fep-0003/`; tests `tests/test_intent_trust.py`.
- Evaluation [experiment](../experiments/2026-11-13-p12-intent-events/results.md): Toronto sEMG (CC BY 4.0) recast as 27-way key choice + simulator. Clean wrong rates <= alpha in every setting; zero-input output acts on 37 % of presses without a no-signal reference, 0 with it (the M2-18 failure in intent form).
- New page [intent events](concepts/intent-events.md), diagram 15, roadmap P12 progress note, index rows.

## [2026-11-13] query | P12-06: public datasets for intent and control
- New [intent and control datasets](questions/intent-datasets-survey.md): about 45 datasets (implant, ECoG, EEG, EMG) with modality, task, participants, size, exact licence (read on the host page or API, no downloads) and fit scores for the FEP-0003 intent and control profiles.
- Control (P12-03) top 3: BrainGate long-term recalibration (CC0, 1.69 GB), NLB MC_RTT (CC BY, 51 MB), BNCI 002-2025 EEG 2D trajectory (CC BY). Intent top 3: PhysioNet EEGMMIDB (ODC-By, 3.4 GB, has rest), BrainGate preparatory encoding (CC0, 1.54 GB), BNCI 001-2025 (CC BY). Both profiles, over 5 GB: BrainGate drag-and-drop (CC0, 8.2 GB).
- Licence findings: BCI Competition III/IV (bbci.de), Ninapro, Tsinghua SSVEP, OpenBMI, CSL-HDEMG have no licence; Meta wrist-EMG sets are NC; emg2qwerty README (CC BY-NC 4.0) and LICENSE file (CC BY-NC-SA 4.0) disagree (contradiction note added).
- `references/README.md`: new link-only table; [intent events](concepts/intent-events.md) links the survey.

## [2026-11-13] setup | M7-06: TypeScript SDK
- New `sdk/typescript/` (`@fidetype/sdk`, private, Apache-2.0): NTS writer and readers (text, live byte streams), reference consumer for JSON Lines and NPZ (own ZIP / DEFLATE / NPY reader), the 60 v0.1 checks, a streaming validator, `DecisionTracker` for `trust_decision` (FEP-0001 rules 1, 3, 5-8; rule 9 warning), conformance runner and CLI `fidetype-ts`. Node >= 18 and browser ESM; zero runtime dependencies; dev: typescript 5.9.3 (Apache-2.0), @types/node 18.19.130 (MIT).
- New structural schemas `spec/schemas/nts-v0.1/` (7) and `spec/schemas/fep-0001/` (4). Generated TS types + embedded schemas; `npm run check:schemas` fails on drift; a test validates every event of every accepted vector.
- Parity: same verdict as the Python reference on all vectors (v0.1 52, fep-0001 40, fep-0002 31, fep-0003 44) (`npm run cross-check`) and on ~8,000 fuzz mutants (`npm run fuzz`); the first fuzz runs found and fixed 6 differences. FEP-0002 decision counts come from a structural model of the trust layer. Headless Edge: 167/167.
- CI: jobs `typescript` (Node 18 and 24) and `typescript-parity` added to `.github/workflows/tests.yml`. New page [TypeScript SDK](concepts/typescript-sdk.md); links from [Python SDK](concepts/python-sdk.md) and [conformance suite](concepts/conformance-suite.md).

## [2026-11-13] setup | M4-11 flaky budgeted-prewarm test; diagram 14/15 screenshot check
- `tests/test_fast_lexicon.py::test_budgeted_prewarm_equals_batch[1e-05]` was flaky because of the test, not the decoder. Its `assert seen` needed an on_prewarm step to run inside a 10 us budget; `beam.push` alone usually uses that budget, so under load no step ran. Decisions do not depend on the budget: the prewarm only fills pure memos that finalize recomputes when missing.
- Fix: injectable clock (`CTCBeamSpec.clock`, `IncrementalPrefixBeam.prewarm(clock=...)`, default `time.perf_counter`). The real-clock test asserts results only. New deterministic fake-clock tests make the budget run out at adversarial points (random, bursty, always expired, frozen; a cut after 0..11 alignments) and check equality with the batch decode plus coverage. 50/50 runs under background CPU load; full suite 650 passed / 9 skipped.
- Diagrams 14 and 15 were not broken. A headless test page without `<meta charset="utf-8">` made Edge decode `viewer-static.min.js` in a legacy charset, which gives a regex SyntaxError, so nothing rendered. `--virtual-time-budget=10000` and a larger window did not change that. With the charset (as in the built `index.html`) both render. Diagram 15 got two layout fixes ("p >= thr" label, confirmed-COMMIT arrow around the undo box).

## [2026-11-13] query | M3-01 / M3-02: trust-core ablations, MEG and simulator end to end
- Plan committed before any run (`experiments/2026-11-14-m3-01-02-ablations/plan.md`). 15 arms against the frozen v4 baseline: risk rule (plug-in, CRC, LTT pure), guard, calibration, alone-arms, conformal, commit gate B, session monitor, declaration check, always / never commit.
- B2T '25 (fixed splits A/B, 200 re-splits), Toronto sEMG (3 conditions), SpanishBCBL MEG (5 provenance runs, aggregated only), simulator (median/worst × distortion 0.5/1/2). v4 reproduces Paper 1 exactly.
- Findings: no module is enough alone. LTT holds the re-split exceedance (plug-in 31 %, CRC 19 %, v4 7.5 %). The max combine matters on sEMG. The guard holds the controls (198/300 uniform commits without it). Calibration stops a weak decoder from committing (MEG without it: 20 of 21 commits wrong, yet below α). A raw-decoding producer pushes B2T wrong commits above α; declaration "abstain" costs all offers (eWPM 3.55).
- M3-01: MEG gives 0 commits in all 5 runs (top-1 correct ≤ 5/637). Simulator: streaming = batch 1,800/1,800, v4 wrong-commit ≤ 0.047; frame-shuffled simulator streams pass the guard (1-16 %, new limit).
- New page [trust-core ablations](questions/trust-core-ablations.md); links from [trust core v0 results](questions/trust-core-v0-results.md), [per-session risk control](questions/per-session-risk-control.md), [confirmatory T12](questions/confirmatory-t12.md).


## [2026-11-13] setup | M7-07: Rust SDK
- Toolchain: no Rust on the dev PC and no MSVC build tools. rustup installed for the current user only (`~/.cargo`, `~/.rustup`, PATH not changed), profile minimal, `stable-x86_64-pc-windows-gnu` (rustc 1.100.0), plus target `thumbv7em-none-eabihf` and clippy.
- New `sdk/rust/` (crate `fidetype`, `publish = false`, Apache-2.0): `no_std` + `alloc` core with feature `std` (file I/O, CLI `fidetype-rs`, example `validate_replay`). NTS writer (JSONL) and NPZ writer, readers (whole text, chunked bytes), reference consumer for JSON Lines and NPZ (own ZIP / DEFLATE / NPY), the 59 v0.1 checks, `StreamValidator`, `DecisionTracker` (FEP-0001 rules 1, 3, 5-8; rule 9 warning), FEP-0001/0002/0003 profiles, conformance runner. Own JSON parser with Python semantics (`1.0` is a float). One dependency: `libm` 0.2.15 (MIT), pinned in `Cargo.lock`.
- Parity: same verdict and "ok" as Python on all 167 vectors (52/40/31/44); Python verdict on 16,141 fuzz mutants (seeds 1-4, `--n 30`). The TS scripts `cross-check.mjs` / `fuzz-parity.mjs` got `--rust BIN` (three-way comparison). The Python suite also passes the Rust CLI as external consumer (167/167). The fuzz found 2 Python behaviours to copy (late iteration of string LSL samples; the reference greedy decoder fails when `blank_id` is null, a likely reference bug) and 3 TypeScript gaps (open items).
- Tests: 9 unit, 15 integration (incl. all vectors), 3 doc tests. CI: jobs `rust` (tests, no_std Cortex-M build, CLI conformance) and `rust-parity` added to `.github/workflows/tests.yml`.
- New page [Rust SDK](concepts/rust-sdk.md); links from [TypeScript SDK](concepts/typescript-sdk.md), [Python SDK](concepts/python-sdk.md), [conformance suite](concepts/conformance-suite.md). Check count corrected to 59 (was "60") in the TS pages: Python `REGISTRY` and the TS registry both have 59.

## [2026-11-13] setup | M7-11: SDK parity fixes (blank_id null, TS fuzz mismatches)
- `blank_id` null means "no blank class" (spec 3.1). The reference greedy decoder raised IndexError on the FEP-0002 frames route (a Python bug). Fixed in `trust/_ctc.py`: every frame is a token frame; runs of equal argmax collapse into one token.
- Spec text: v0.1 section 3.1 (`blank_id` row, changelog) and FEP-0002 section 10 (MUST NOT reject). New golden vector fep-0002 L32.
- Rust SDK: the copied rejection is gone. TypeScript SDK: 4 fuzz gaps fixed (string samples, `consumer_settings`, the no-blank case, gap length of an infinite timestamp).
- Parity: Python = TypeScript = Rust on 168/168 vectors and 24,396/24,396 mutants (seeds 1-6, `--n 30`). CI fuzz raised to `--n 30` at seeds 1-3. Pages: [rust-sdk](concepts/rust-sdk.md), [typescript-sdk](concepts/typescript-sdk.md).

## [2026-11-13] setup | M6-11: WebSocket input and output adapter (FEP-0004 draft)
- New `fidetype.adapters.ws` (LSL runner pattern): `/nts` input → streaming trust layer → `/decisions` (resumable, `ws_seq`) and `/events` tap. CLI `fidetype ws run|replay-to-ws|subscribe`; `run --serve-example` serves the browser page. Optional extra `[ws]` = `websockets==17.4` (BSD-3-Clause); the core and the sans-IO parts import without it. `dev` includes `[ws]`, so CI runs the integration tests; without the library they skip.
- Draft [FEP-0004](../spec/feps/0004-nts-over-websocket.md) (binding `nts-ws/0.1`, subprotocol `nts-ws.0.1`): framing and batches, handshake, `ws_seq` duplicates / reorder window / gaps, acks and back-pressure, resume and take-over, close codes, auth hook (Bearer or `ws_auth`), TLS, clock rules (time fields unchanged, as FEP-0002 `event_clock = source`). Spec 6.3 and `spec/README.md` point to it.
- Profile `fep-0004`: 37 scenario vectors (20 accept, 17 reject). Python and TypeScript (`sdk/typescript/src/profiles/fep0004.ts`, `src/ws.ts`) pass 37/37 with the same verdict; 5,550 fuzz mutants agree (seeds 1-5, `--n 30`). Rust has no port yet: `cross-check.mjs` / `fuzz-parity.mjs` now skip a profile the Rust CLI does not know (and print it). Fuzz found one TS gap (a boolean `frame_period` / `latency`, accepted by Python): fixed in the TS structural model.
- Safety finding while writing the vectors: after a gap, the tail frames of the cut utterance formed a new partial utterance and got a decision. FEP-0004 section 6 rule 5 + the runner now drop frames until the next boundary. The B2T run found a producer bug (a later header in one stream was refused): fixed + test.
- Equality: simulator streams over WS (single, batch 8, two broken connections resumed) = file replay, exact. B2T '25 816 test trials (hypothesis route, 14 day streams, 4 producers) = in-process replay 816/816 exact and = batch harness 816/816.
- Latency (localhost, timing class, the M6-01 streams): transport p50 0.22-0.30 ms; e2e final p50 1.30-1.85 ms (LSL M6-01: 56-61 ms with a 50 ms merge window, 17 ms with 10 ms). Results: `experiments/2026-11-13-m6-11-ws/results/`.
- Browser example `examples/ws-browser/index.html` (TS `DecisionSubscriber`), checked live in headless Edge. New page [WebSocket input and output](concepts/websocket-input.md), diagram 16; links from [LSL input](concepts/lsl-input.md), [TypeScript SDK](concepts/typescript-sdk.md), [conformance suite](concepts/conformance-suite.md), [index](index.md).

## [2026-11-13] setup | M7-12: Rust SDK fep-0004 profile (WebSocket scenarios)
- New module `sdk/rust/src/ws.rs`: `IngestCore` (handshake, header, `ws_seq` duplicates, reorder hold 16 events / 0.25 s, gaps, batches, acks, resume, take-over, close codes) and `SubscriberCore` (`/decisions` checks). Sans-IO, `no_std` + `alloc`, no new dependency. Profile `sdk/rust/src/profiles/fep0004.rs` with the runner that drops the cut utterance's frames up to the next boundary.
- Reuses the FEP-0002 structural trust model. One more Python rule copied there: a boolean `frame_period` / `latency` passes as 1 / 0.
- Parity: Python = TypeScript = Rust on 205/205 vectors (fep-0004 37/37) and 31,056/31,056 fuzz mutants (seeds 1-6, `--n 30`; fep-0004 6,660). The parity scripts keep the general skip path for unknown Rust profiles. Pages: [rust-sdk](concepts/rust-sdk.md), [websocket-input](concepts/websocket-input.md).

## [2026-11-13] query | M6-13 soak test of the live path
- Plan with 10 pass criteria committed before the run (`experiments/2026-11-13-m6-13-soak/plan.md`, commit 5b363a5). Harness: `soak.py` (supervisor, detached), `trust_proc.py`, `consumer_proc.py`, `analyze.py`, `offline_memory.py`; metrics every 2 min, fsynced.
- Main run 6.78 h (stopped from outside at 20:47, cause unknown), 6,067 decisions: 0 COMMIT on toy input, 0 invalid, 0 lost, 14/14 gaps, 26/26 reconnects, push p95 worst window 1.76 ms. FAIL: memory (+16.9 MB/h), clock (3 windows at 1,373 ms transport), C1 (outside kill).
- Bug 1 fixed: the guard used the shared 200,000-entry `cached_edit_distance`; now `guard_edit_distance` (4,096). Test `tests/test_guard_cache_bound.py` (3).
- Bug 2 fixed: Windows stepped the wall clock by -1,361 ms; the BrainFlow bridge kept one wall-to-LSL offset, so stamps stayed 1.36 s late. The offset is now measured at each read (`clock_steps`). Tests in `tests/test_brainflow_bridge.py` (+3).
- Post-fix run 2.5 h, 2,242 decisions: 10/10 criteria pass (private +0.80 MB/h, push p95 worst 0.75 ms).
- Pages: [LSL input](concepts/lsl-input.md) (new section), [BrainFlow](entities/brainflow.md), [streaming trust layer](concepts/streaming-trust-layer.md) (guard memo), index.

## [2026-11-14] setup | P12-03: control profile (FEP-0005 draft), control trust layer, MC_RTT evaluation
- Data: NLB MC_RTT (DANDI 000129, CC-BY-4.0) downloaded outside the repo; 20 ms bins by `convert_mc_rtt.py` (h5py in a throw-away uv env). BrainGate recalibration (Dryad, CC0 re-checked): download blocked by a Dryad token (HTTP 401); not bypassed. Rows in `references/README.md`; pages [NLB MC_RTT](sources/nlb-mc-rtt.md), [BrainGate recalibration](entities/braingate-recalibration-dataset.md).
- Draft [FEP-0005](../spec/feps/0005-control-events.md): `control_declaration` (units, frame, rate, uncertainty, latency, click intent), `control`, `control_enable`, control `trust_decision` (state, velocity, gain, radius, v_max, ttl_s, engagement, audit); safety rules (no motion on no-signal, bounded velocity, dead-man and latched stop, re-engage + hand-off ramp, no intent COMMIT while stopped, audit).
- Code: `fidetype.trust.control` (conformal shrinkage gain, no-signal gates, clamps, dead-man poll, click via the FEP-0003 layer), `fidetype.decoders.velocity` (causal Wiener filter + residual scale, numpy), `fidetype.trust.control_sim`; CLI `fidetype control replay`; profile `fep-0005` (42 vectors), schemas `spec/schemas/fep-0005/` (TS generated types refreshed); tests `tests/test_control_trust.py`.
- Evaluation (plan committed first): R² 0.478; coverage 0.905 at 0.90 (5/5 rotations in range); all 6 criteria pass, but the level-0.90 layer never moves (radius 88.6 > decoded speed 45.8 mm/s). Zero-input drift 13.3 mm/s; the decoder's sigma is lower on zero input; gates take it to 0. Post-hoc sweep: level 0.5 -> motion 58 %, over-speed 0.17.
- New page [control events](concepts/control-events.md), diagram 17; links from [intent events](concepts/intent-events.md), [conformance suite](concepts/conformance-suite.md), [survey](questions/intent-datasets-survey.md), [Dryad datasets](entities/dryad-intracortical-datasets.md), index.

## [2026-11-14] setup | M6-14 non-blocking LSL reconnect
- `fidetype.adapters.lsl`: a loss starts a worker thread (`_Reconnector`) that resolves and opens the new inlet and pre-warms `time_correction()`; `poll()` waits at most its timeout. New `LSLMapping.reconnect_mode` (`thread` default, `inline` = old path; the `fep-0002` profile uses `inline`) and `reconnect_handoff_s`. Rules unchanged (abort on loss, status + header order, timeout raises).
- Demo decoder: `RefCharLM` memo bounded with the M4-10 `LRUCache` (32,768 entries).
- Measurement (background CPU class): max loop step during a real LSL producer restart 5,556-5,607 ms before, 41.7-47.9 ms after (1 of 6 runs 141.8 ms); fake 6 s resolve 6,003 -> 66.4 ms. Reconnect time unchanged (about 6.3 s: stale info + 5 s open timeout; follow-up).
- Tests: `tests/test_lsl_reconnect.py` (11). Pages: [LSL input](concepts/lsl-input.md); results in `experiments/2026-11-14-m6-14-nonblocking-reconnect/results.md`.

## [2026-11-14] setup | M0-24: parallel experiment runner (pmap)
- New `fidetype.utils.parallel.pmap`: spawn process pool in the background CPU class, 1 thread per worker, per-item seeds (`SeedSequence([seed, i])`), results in input order, worker count = free background slots (job registry, new `slots` field) capped by free RAM, `--workers` and `FIDETYPE_WORKERS`; initializer for shared read-only data, `save_shared` / `load_shared` (memory-mapped `.npy`), per-chunk checkpoints with resume, serial fallback. Tests `tests/test_parallel.py` (11).
- Used in M2-18 `t15_eval.py` (6 Paper 1 fits), R4 `split-tables/run.py --stage b2t --workers N` (repeated-split tables) and M4-06 `run.py uncached --workers N` (816-trial replay, one session per task).
- Equality: T15 `t15.json` = serial = committed (wall times ignored), `t15.md` byte-equal; split tables 16/16 byte-equal to serial; full R = 200 rebuild 699/700 byte-equal to the R4 cache (1 differs only in the `new_decodes` counter); M3-02 repeated-split rows equal to the committed `splits.json`; replay 816/816 decisions equal (except `latency_s`).
- Speed-ups under load (3-5 other jobs, 4-7 GB free RAM, 2-4 workers): 2.1x (T15), 2.9x / about 3.4x (split tables), 1.9x (replay). RAM per worker (0.9-1.3 GB B2T context) is the limit. Pages: [compute-setup](questions/compute-setup.md) (new section), index. Results: `experiments/2026-11-14-m0-24-parallel/results.md`.

## [2026-11-14] query | P5-07: trust v5 candidate recipe (pre-declared evaluation)
- Plan committed before any run (`experiments/2026-11-14-trust-v5-candidate/plan.md`, `6283109`). New recipe record `TRUST_V5_CANDIDATE` in `fidetype.trust.recipe_v5` (`V5Options`, `V5Pipeline`, `fit_trust_v5`, `freeze_v5`); `PAPER1_V4_RECIPE` and all v4 config ids unchanged. New streaming mode `declaration_check="offer-only"` (FEP-0001 reference note updated).
- Switches: (a) gate B, (b) control-aware grid fit (≤ 1 % commits on uniform / frame-shuffled / zero stand-in copies of the grid-fit streams), (c) 0.8 for 1.0, (d) no-signal floor, (e) offer-only. 10 arms on B2T (4 fixed splits, 2 x 50 re-splits, 2 x 10 fit sets of 240), sEMG (3 + 3 x 50), T12 dry run + pool (exploratory), MEG (5 runs), simulator (6).
- v5 = v4 on all Paper 1 splits; never worse on 250 re-splits (52 fewer-wrong, from the gate). T12 dry run: uniform 335 → 0, empty commits 655 → 0. Simulator frame-shuffled 40 → 3 of 600. Offer-only: 0 commits on mismatched hypotheses at B2T eWPM 11.34 (abstain 3.55). (c) raises wrong commits (sEMG calib 2/21 → 13/74): dropped. (d) redundant with (a).
- Criteria: S1, S2, S4 pass; S3 fails on 1 of 65 control sets (simulator 2/100 frame-shuffled). Recommendation: v5 as opt-in recipe now; default switch after a stricter fit-time limit is re-tested.
- Pages: [streaming trust layer](concepts/streaming-trust-layer.md) (new v5 section), [trust-core ablations](questions/trust-core-ablations.md) (follow-up section), index.

## [2026-11-14] setup | P1: NTS 1.0 Release Candidate 1 (DRAFT for public comment)
- New `spec/nts-1.0-rc1.md`: v0.1 + FEP-0001 … FEP-0005 in one document, with rule ids. Sections: data model, header, events, timing and clocks, trust decisions, profiles (text; intent and control stay Development), bindings (JSON Lines, NPZ read only, LSL `nts-lsl/0.1`, WebSocket `nts-ws/0.1`), conformance classes and levels, security and privacy, versioning (semver, compatibility promise, FEP lifecycle, SDK matrix), registries. Appendices: open questions (resolved or deferred to 1.1), migration from 0.1, traceability (rule → checks / vectors, gaps G-1 … G-11). Marked DRAFT, not final.
- Stricter: TD-9 (no blank final text COMMIT) is a MUST NOT for decisions with the new field `trust_decision.spec_version` 1.x; 0.1 decisions keep SHOULD NOT. Validators in Python, TypeScript and Rust; schemas; vectors F41-F47 (`fep-0001` 47). INT-S7 (no-signal reference for irreversible configurations) is a MUST on paper (gap G-5).
- Parity fuzz (seed 5) found a WebSocket header with a non-object `meta`: Python failed in the trust layer, the SDKs accepted. All three now refuse it (close 1007); vector W38 (`fep-0004` 38).
- `spec/CHANGELOG.md` (new), `spec/README.md`, [NTS specification](concepts/nts-spec.md) (new), [conformance suite](concepts/conformance-suite.md), [roadmap P1](questions/roadmap-standard.md#p1-spec-to-10), SDK pages, index. Tracker: P1-03 done, P1-01 and P1-05 in progress; M6-14, M0-24, P5-07 agent runs filled.

## [2026-11-14] query | P8-06: documentation site plan
- New [docs site plan](questions/docs-site-plan.md): structure of the Python docs, ISO C / cppreference and the OpenTelemetry spec + docs site compared (structure only; no text, design or branding copied; Brain2Qwerty page not copied either).
- Proposal: 10 top-level sections, page tree with a source map (exists / adapt / new), per-clause spec pages with rule-id anchors (`#TD-9`), status badges, one URL per spec version, rule-level diffs; tool Sphinx + MyST-Parser + own theme, TypeDoc and rustdoc linked in.
- Phases A-E (20 tasks, S/M/L). User decisions: D1 GitHub Pages on, D2 domain, D3 design sign-off, D4 spec licence on the site, D5 public progress page. Nothing built.
- Links: [roadmap P8](questions/roadmap-standard.md#p8-docs-website-demo), index. Tracker: P8-06 done.

## [2026-11-14] setup | P3: collector v0 (FEP-0006 draft)
- New draft [FEP-0006](../spec/feps/0006-collector.md): the collector as a reference architecture (receivers → processors → exporters, pipelines, one configuration, health and metrics), modelled on the OpenTelemetry Collector idea in our own words. Loss rule: every loss path ends in a `gap` / `lost` status and never gives a final decision on a cut segment (GEN-8, LSL-G2, WS-Q5). Privacy: `redact` (SEC-7), no host names or tokens in output, secrets only from environment variables.
- New `src/fidetype/collector/` (v0): receivers `file` (JSON Lines, tail mode) and `websocket` (wraps `fidetype.adapters.ws`); processors `validate` (conformance checks), `trust` (streaming trust layer + loss rules, optional ledger), `redact`, `thin`; exporters `jsonl`, `stdout`, `websocket` `/decisions`. TOML / JSON configuration (PyYAML is not a dependency). CLI `fidetype collector --config <file> [--check]`. Example `examples/collector/collector.toml` (toy trust config, synthetic vector).
- Tests `tests/test_collector.py` (29): file → trust → jsonl equals the reference replay; redaction removes all text; five loss paths give no final decision on the cut utterance; WebSocket in / `/decisions` out; config errors.
- Not in v0: LSL, gRPC, OS input exporters, calibration / LM processors, latency budget, YAML. Pages: [collector](concepts/collector.md) (new), [roadmap P3](questions/roadmap-standard.md#p3-collector-pipeline), [NTS specification](concepts/nts-spec.md), index. Tracker: P3-01, P3-02, P3-03 in progress.

## [2026-11-14] setup | P1-08: NTS 1.0 RC2 (gaps G-2, G-3, G-4 closed)
- New `spec/nts-1.0-rc2.md` (RC2 DRAFT): a copy of RC1 with no rule text changed. Section 1.1 lists the RC2 changes; 9.3 / 9.5 vector counts; 11.7 matrix (all three SDKs read 1.0 headers); B.3 status; C.1 rows HDR-2, VER-1, VER-3, VER-5, LSL-D2, GEN-5, TD-F2; C.2 G-2 / G-3 / G-4 closed. `spec/nts-1.0-rc1.md` unchanged.
- Code (G-2): one function per SDK accepts header `spec_version` `"0.1"`, `"1.0"`, `"1.<minor>"` and refuses the rest (`"2.0"`, `"1.0.0"`, `"01.0"`, `"1.01"`, numbers): Python `fidetype.streams.spec.is_supported_spec_version`, TS `isSupportedSpecVersion`, Rust `fidetype::constants::is_supported_spec_version`. Used by `NTS-VERSION`, `NeuralTextStream`, the streaming validators, LSL `FEP2-DESC`, WebSocket `FEP4-HANDSHAKE` and TD-F3. JSON schema `nts-v0.1/header`: pattern instead of `const "0.1"`; TS types regenerated. Writers still write `"0.1"`.
- Vectors (21 new): V53-V61, F48-F54, L33-L35, W39-W43. Counts: v0.1 61, fep-0001 54, fep-0002 35, fep-0003 44, fep-0004 43. G-3 (`blank_id: 0.0`, `seq: 1.0`, `ws_seq: 2.0`) and G-4 (TD-F2 types) needed no check change: all three SDKs already refused them. JSON Schema counts `1.0` as an integer, so GEN-5 is checked only by the validators.
- Parity: Python = TS = Rust on 237/237 vectors (`cross-check.mjs --rust`); fuzz seeds 1-6 `--n 30`: 36,636 mutants, identical verdicts. pytest 757 passed; TS 31 tests; cargo test pass; no_std build pass.
- Pages: [NTS specification](concepts/nts-spec.md), [conformance suite](concepts/conformance-suite.md), [TypeScript SDK](concepts/typescript-sdk.md), [Rust SDK](concepts/rust-sdk.md), index; `spec/CHANGELOG.md`, `spec/README.md`, SDK READMEs. Open: G-1 (fep-0005 in TS / Rust; another agent).

## [2026-11-14] query | M4-01 / M4-02: causal decoder lookahead vs accuracy and latency
- Ran the remaining `run.py` stages of `experiments/2026-11-13-m4-01-02-lookahead` (accuracy, emission in the background CPU class; latency in the timing class; tables; figure). Models: `shared` (L per batch), `dedicated_0`, `dedicated_25`, 30 epochs each, T15 val_eval 701 trials.
- Accuracy: shared greedy PER 0.6565 (L 0), 0.4449 (40 ms), 0.4097, 0.3858, 0.3768, 0.3687 (500 ms); dedicated L 0 0.6954, dedicated L 500 ms 0.3487. All far from the published decoder (0.0954); best epoch = last epoch, so under-trained.
- Emission: the shared model's phonemes are ready exactly L later; the dedicated L 500 ms model's phonemes are ready 180 ms earlier (median) than the dedicated L 0 model's. `latency` is an upper bound on signal use, not the user-visible delay.
- Trust (frozen `tcfg-f5ca0020b3b8fce2`, not refitted): 0 commits everywhere; eWPM 3.38–5.15 vs gaze 4.02. Compute: decoder p95 about 2 ms per bin, trust p95 0.33–0.36 ms per frame, end of utterance p50 79.8–107.5 ms at every L; measurement environment not clean (5.77 % foreign load, SMT siblings 25.23 %).
- Deviations: `latency-force` (M6-13 soak done but no DONE file); two latency-stage bug fixes (header row, isolation record read too early); figure reference = dedicated L 0.
- Pages: new [lookahead vs accuracy and latency](questions/lookahead-latency-accuracy.md) (+ SVG figure); links from [streaming trust layer](concepts/streaming-trust-layer.md), [sync vs async](concepts/synchronous-vs-asynchronous-decoding.md), [architecture](questions/architecture.md), [B2T '25 source](sources/brain-to-text-25-copytask.md); index. `nts-spec.md` not edited (another agent's work in progress); the 1.1 idea of an informative measured-emission-delay field is on the question page.

## [2026-11-14] setup | P1-09: control profile fep-0005 in the TypeScript and Rust SDKs (gap G-1 closed)
- New `sdk/typescript/src/profiles/fep0005.ts` and `sdk/rust/src/profiles/fep0005.rs`: ports of `fidetype.conformance.profiles.fep0005` and the validators of `fidetype.trust.control` (declaration, control, control_enable, control trust_decision format, order, safety). Registered in `CONSUMERS` / `consumer_for`; the CLIs and the parity scripts pick it up. Rust stays `no_std` + `alloc` (only `libm`); TS has no runtime dependency.
- Consumer "acted" list (spec 6.4): `moving_ticks` (ticks of final control COMMITs), plus `acted_intents` and `acted_texts`, as in Python.
- Two Python behaviours copied for identical verdicts: pointer `dims` `true` equals 1; an overflowing speed square (`float(v) ** 2`, `OverflowError`) is a rejection.
- Parity: Python = TS = Rust on 279/279 vectors (`cross-check.mjs --rust`); fuzz seeds 1-6 `--n 30`: 44,196 mutants (fep-0005 7,560), identical verdicts; an extra fep-0005-only run (seeds 11-13, `--n 300`, 37,800 mutants) also identical. No Python bug found; no vector changed. The Python suite accepts both CLIs as external consumers (42/42).
- Tests: pytest 786 passed / 10 skipped; TS `npm test` 32 pass; `cargo test` pass; `thumbv7em-none-eabihf` no_std build pass.
- Docs: `spec/nts-1.0-rc2.md` 1.1, 9.3, 9.5, 11.7, C.2 (G-1 closed), `spec/CHANGELOG.md`, `spec/README.md`, FEP-0005 conformance note, SDK READMEs. Pages: [TypeScript SDK](concepts/typescript-sdk.md), [Rust SDK](concepts/rust-sdk.md), [conformance suite](concepts/conformance-suite.md), [NTS specification](concepts/nts-spec.md), [control events](concepts/control-events.md).
- Review points (not changed): CTL-S7 is checked only after a `stop` decision; the 7.4.5 notes (`p_top1` null, `score_semantics` by radius) have no check.

## [2026-11-14] setup | P3 collector v0.1: FEP-0006 design decisions applied
- Configuration: TOML and JSON only. YAML is not supported (no new dependency); the error message says why.
- File receiver: `eof = "close"` stays the default. A stream without `end` now gives one warning and the counter `closed_without_end` in `/metrics`.
- Several receivers in one pipeline: the `<receiver>/<stream id>` prefix is documented (FEP-0006 1.4) and tested; the prefix now also applies to the status items at shutdown.
- Health and metrics: `127.0.0.1:13133` by default; optional bearer token `token_env` (never in the file, a log or a metric); a bind beyond localhost without a token is a configuration error unless `allow_unauthenticated = true` (then a warning).
- Trust processor: every decision carries `spec_version: "1.0"`. A trust configuration without a blank-safe commit gate gets `min_chars = 1` (TD-9; new `config_id`, logged; counter `gated_commits`); `always_commit` is refused. Decision logs (example, and a log with a gated blank COMMIT) pass fep-0001 in the Python, TypeScript and Rust consumers.
- New standalone `websocket` exporter (no `receiver`): own `WSServer`, `/decisions` only, `token_env`, TLS, `linger_s` for file replay demos. Tested end to end: file → trust → standalone `/decisions` subscriber.
- Fan-out of one receiver to two pipelines: future work. FEP-0006 (Draft) has a "Decisions" table; open: Python vs Rust for v1 (user), blank OFFER candidates, health token scope, add vs refuse the gate.
- Tests: `tests/test_collector.py` 44 (was 29). Pages: [collector](concepts/collector.md); `examples/collector/collector.toml`.

## [2026-11-14] setup | P1-10: DecisionTracker tracks control decisions; CTL-S7 check follows the spec
- `DecisionTracker` (TypeScript `sdk/typescript/src/trust.ts`, Rust `sdk/rust/src/trust.rs`) now tracks `profile = "control"` decisions. Before, it marked them invalid. It checks CTL-T1 … T5 (`seq` over all profiles, ticks do not go back, one move per input tick, a HOLD may repeat a tick) and the log checks CTL-S1 … S7, with the same state machine as the profile (`ControlSafety`). New field `tick`; `forward` on a valid control COMMIT, so the forwarded ticks are the "acted" list (6.4). The Python package has no `DecisionTracker`.
- CTL-S7: the `fep-0005` check (Python, TypeScript, Rust) now refuses an intent COMMIT while the control is not engaged, also before the first engage (`engaged_after` / `engagedAfter`). Before, only after a `stop`. No existing vector changed. New vectors E20 (reject) and E21 (accept); `fep-0005` 44 vectors.
- 7.4.5 notes (`p_top1` null, `score_semantics` by radius): no rule id and no MUST, so no check (informative).
- Parity: Python = TS = Rust on 281/281 vectors; fuzz seeds 1-6 `--n 30` 44,556 mutants (fep-0005 7,920) identical. pytest, `npm test`, `cargo test --locked`, thumbv7em no_std build pass.
- Docs: `spec/nts-1.0-rc2.md` 1.1, 7.4.6 (informative note), 9.3, 9.5, A, C.1, C.2; `spec/CHANGELOG.md`; SDK READMEs. Pages: [TypeScript SDK](concepts/typescript-sdk.md), [Rust SDK](concepts/rust-sdk.md), [control events](concepts/control-events.md).

## [2026-11-14] setup | P2-06: the three SDKs are ready to publish (not published)
- Python `fidetype`: dynamic version from `__version__`, PyPI README with absolute links (`hatch-fancy-pypi-readme`), classifiers, project URLs, `py.typed`, script `fidetype-collector`. The wheel ships the golden vectors (`fidetype/_spec/conformance`); the two vector-dir lookups fall back to it outside a checkout. sdist include list anchored (it took 20 MB of `sdk/rust/target` executables before). `twine check --strict` PASS; clean venv: `fidetype --help`, `conformance --profile fep-0001 … fep-0005` PASS.
- TypeScript `@fidetype/sdk`: `private` removed, `publishConfig` (public, provenance), repository / homepage / bugs / keywords, `./package.json` export, `files` = `dist/**/*.{js,d.ts}` + `bin` + README + CHANGELOG + LICENSE (52 files, 118 kB), `prepack` (clean, build, `check:version`). `fidetype-ts conformance` stops with a clear error when no vectors are found.
- Rust `fidetype`: `publish = false` removed, `rust-version = "1.81"` (built with 1.81), `include` whitelist (31 files), docs.rs metadata, feature docs, `SDK_VERSION` = `CARGO_PKG_VERSION`; `fidetype-rs conformance` refuses a missing vector dir (before: a silent empty run). `cargo publish --dry-run --locked` PASS.
- Names (read-only): PyPI `fidetype`, npm `@fidetype/sdk`, crates.io `fidetype` all free (404).
- New: `docs/RELEASING.md` (semver per SDK, SDK-V1 … V6 rules against spec 11.7, checklist, trusted publishing steps), `docs/release-workflow.example.yml` (manual only, not in `.github/workflows/`), `CHANGELOG.md` (Python), `sdk/typescript/CHANGELOG.md`, `sdk/rust/CHANGELOG.md`, `LICENSE` copies in both SDK folders. CI jobs `packaging` and `rust-msrv`.
- Pages: [Python SDK](concepts/python-sdk.md), [TypeScript SDK](concepts/typescript-sdk.md), [Rust SDK](concepts/rust-sdk.md), [roadmap](questions/roadmap-standard.md) P2 status.

## [2026-11-14] setup | P1-11 + P3-05: TD-12 (no blank candidates); collector drops them; open /healthz
- New RC2 rule **TD-12** (`spec/nts-1.0-rc2.md` 6.3, Appendix B row 3a, Appendix C rows, 1.1, 9.3, 9.5; `spec/CHANGELOG.md`): a 1.x trust layer SHOULD NOT put blank text in `shown` of a text OFFER, ASK or OFFER_WORDS; a consumer MUST NOT offer a blank candidate (it drops it). Producer part version-gated like TD-9; consumer part for every version.
- Validators: advisory check `FEP1-TD-SHOWN` (a warning, never a reject) in Python, TypeScript and Rust; TS / Rust profile `failures()` skip advisory checks. Consumer summary adds `offered` and `advisories`. SDK `DecisionTracker` drops blank texts from `offered` and warns on 1.x decisions.
- Vectors `fep-0001` F55 (accept with a warning) and F56 (0.1: accept, no warning); 56 now. Python = TS = Rust on 283/283 vectors and 44,916 fuzz mutants (seeds 1-6, `--n 30`).
- Collector (FEP-0006 3.2 rule 6): the trust processor drops blank candidates; an OFFER / OFFER_WORDS with none left becomes `ABSTAIN` with `shown = []` (an OFFER without `shown` would read as a TD-10 privacy log). Counters `blank_candidates_dropped`, `blank_offers_abstained`.
- Collector health (FEP-0006 7): `/healthz` is open and shows only the status; the bearer token protects `/metrics` only. The automatic commit gate stays. FEP-0006 open questions 2-4 closed ("Decisions", second round).
- Pages: [collector](concepts/collector.md), [NTS specification](concepts/nts-spec.md), [conformance suite](concepts/conformance-suite.md), [TypeScript SDK](concepts/typescript-sdk.md), [Rust SDK](concepts/rust-sdk.md).

## [2026-11-14] setup | P3-01 + P3-03 + M6-16: collector LSL receiver and LSL decisions exporter; fast LSL reconnect, open_timeout 1 s
- M6-16 ([results](../experiments/2026-11-14-m6-16-lsl-open-timeout/results.md)): the inlet open limit is now `LSLMapping.open_timeout_s` (default 1.0 s, was a fixed 5 s; `fidetype lsl run --open-timeout`). A healthy localhost open takes about 12 ms; a stale outlet costs the full limit. The start retries a timed-out open until the resolve `timeout`.
- Finding: a shorter `open_timeout` alone did not shorten the reconnect (6.2-6.8 s in 10 of 12 restarts at 5, 2, 1 and 0.5 s). Cause: a one-shot `resolve(timeout = 0.5 s)` right after the loss blocks about 5.5 s on this Windows PC. This contradicts the M6-14 note; both are kept on the [LSL input](concepts/lsl-input.md) page.
- Fix: `reopen` asks a `ContinuousResolver` and prefers a new uid over the stale info of the lost outlet (`reconnect_resolver = "continuous"`, default; `"oneshot"` = old path). Reconnect after a 1.5 s outage: **2.42 s in 6 of 6 runs**. Max loop step 21.0-21.3 ms (M6-14 holds). CPU class background.
- Collector `lsl` receiver (FEP-0006 2 rule 6): wraps `open_source` / `LSLEventSource`. Loss → `lost` (no final decision, LSL-G2), reconnect with a new header; frame gap inside an utterance → `gap` (`on_gap = "abort"`, the collector default); a gap right after a boundary cuts nothing (`gaps_between_utterances`); `mark` only counts; `end` → `closed`; give-up → done. Settings: query, `events`, `stream_id`, gap mode, clock, foreign-stream keys, `resolve_timeout_s`, `open_timeout_s`, reconnect settings, `stop_at_end`.
- Collector `lsl` exporter (FEP-0006 4 rule 5): wraps `DecisionOutlet` (LSL-X1 … X3 desc keys; `config_id` from the pipeline's trust processor); decisions only; `no_text = true` removes `shown` (SEC-7), else a warning; no host names (LSL-C3); 0.5 s flush at stop while a subscriber is connected.
- Tests: `tests/test_collector_lsl.py` (17, incl. a real LSL loopback outlet → collector → decisions outlet → inlet, equal to the file receiver), `tests/test_lsl_open_timeout.py` (7, incl. a real-LSL restart < 4.5 s). Stream names `test-collector-*`. CI has no pylsl: the real-LSL tests skip.
- Pages: [collector](concepts/collector.md), [LSL input](concepts/lsl-input.md), index. FEP-0006 (LSL removed from "not in v0"), `examples/collector/collector-lsl.toml`.

## [2026-11-14] lint | Wiki lint pass 1: links, orphans, stale claims, diagrams 09 and 11
- Mechanical check of all 90 wiki pages (relative links, frontmatter keys and types, `sources:` slugs, index entries, inbound links). Result after the fixes: 0 broken links, 0 frontmatter errors, 0 pages missing from the index, 0 orphans (overview.md is linked from the index only, as intended).
- Broken link fixed: [WebSocket input](concepts/websocket-input.md) pointed to a missing `streaming-trust-events.md`; it now points to `spec/feps/0001-streaming-trust-events.md`.
- Orphan fixed: [Conformal prediction under covariate shift](sources/conformal-covariate-shift.md) had no inbound link except the index; [Conformal risk control](concepts/conformal-risk-control.md) now links it.
- [NTS specification](concepts/nts-spec.md): new section "Timing evidence: lookahead" (MET-4, MET-5, declared `latency` = upper bound, possible 1.1 field), with a link to [lookahead vs accuracy and latency](questions/lookahead-latency-accuracy.md). The backlink was already there.
- LSL reconnect cause: [LSL input](concepts/lsl-input.md) already had the M6-16 contradiction note. The M6-14 "Our take" now says its cause is superseded. `experiments/2026-11-14-m6-14-nonblocking-reconnect/results.md` has a correction line (blocking one-shot `resolve()`, about 5.5 s; not `open_timeout`).
- Stale claim fixed: [roadmap P1](questions/roadmap-standard.md#p1-spec-to-10) said RC1 is the current draft; an update line now names RC2.
- Diagram 09: M3 and M4 renamed to the tracker names (trust-layer validation, causal decoder); "preprint" and the Paper 1 star removed; arXiv endorsement and peer review moved to the PUB track (no deadline). Diagram 11: v0.1 box no longer says "11.5k lines" and lists the 11-14 early starts (RC2 draft, three SDKs ready to publish, collector draft); P2 lists the SDKs that exist; four arrows re-routed (v0.1 → P1, P1 → P2, P2 → P7, P8 → P10) so they no longer run along box edges. Captions in `slides.json` and the index row updated; `node tools/drawio/build.js` run; headless Edge renders checked.
- Judgement calls for the user (not changed): overview.md is dated 2026-11-13 (no RC2, lookahead, collector); roadmap "src today 11.5k lines" table (2026-11-10 count; now about 37k); no concept pages for FEP process, Learn then Test, adaptive conformal inference, or trust decision; SDK pages still say "NTS 1.0 RC1" for the TD-9 change (true when written).

## [2026-11-14] setup | P4-01 (part): generic CTC-logits and text n-best adapters
- Choice: the roadmap P4 list starts with dataset replay. B2T '25, Toronto sEMG and SpanishBCBL replay adapters exist. The remaining datasets (Willett handwriting, KT-sEMG, emg2qwerty) need downloads. We built the two **generic decoder-output** adapters first: they need no GPU and no new data, and they cover the two output shapes of public decoders (CTC frames, text only).
- `fidetype.adapters.ctc_logits` ([CTC-logits adapter](concepts/ctc-logits-adapter.md)): logits / probs / log-probs (auto-detected), `(T, V)` and padded `(B, T, V)` / `(T, B, V)` batches with lengths, torch tensors without a torch import; vocabularies from a JSON list, a Hugging Face `vocab.json` map (`<pad>` blank, `|` → space) or `tokens.txt`; frame temperature marked as calibration; MET-5 (offline = `causal = false`, no `latency`); content-hash `stream.id`; CLI for `.npy` / `.npz` (`allow_pickle=False`) with a conformance check per stream. Conformance target `adapter:ctc-logits` (5 streams, provenance).
- `fidetype.adapters.text_nbest` ([text n-best adapter](concepts/text-nbest-adapter.md)): CSV `id,text[,score]` (rows with one id = one n-best list) and JSON Lines → hypothesis-only stream (`vocab = []`, `hypothesis` + `segment_end` per utterance); EVD-1 / EVD-4 / DEC-2 / HYP-1 / MET-5 enforced; `check_stream_file` = v0.1 suite + `fep-0001` profile.
- Real outputs (local, not committed): our lookahead GRU T15 log-probs (L 0 and L 500 ms, 701 trials each) → 1,402 / 1,402 streams trust-ready; published T15 RNN logits through the generic adapter equal the `b2t25` adapter on 1,718 / 1,718 trials (max |Δ| 7.6e-6); published T15 decoder sentences (1,718) → one text stream, trust-ready + `fep-0001` pass.
- Tests: `tests/test_adapter_ctc_logits.py` (26), `tests/test_adapter_text_nbest.py` (11); `tests/test_conformance.py` target set updated. Full suite 864 passed, 10 skipped (background CPU class).
- Pages: two new concept pages, index, [roadmap P4](questions/roadmap-standard.md#p4-device-and-toolkit-adapters) status line, [CTC](concepts/ctc.md) backlink.

## [2026-11-14] lint | Lint follow-ups: overview, src line count, four concept pages, C-order note
- [Overview](overview.md) dated 2026-11-14: new bullets for the lookahead result ([lookahead vs accuracy and latency](questions/lookahead-latency-accuracy.md)) and the M4-12 interim result (in progress: dedicated L 0 model greedy PER 0.2574 on T15 val, 701 trials, vs 0.6954 before and 0.0954 for the published decoder; 0 commits, 0 wrong commits; source `experiments/2026-11-14-m4-12-decoder-retrain/results/accuracy.json`); new "State of the standard" block (NTS 1.0 RC2, three SDKs, [collector](concepts/collector.md), P4-07 [CTC-logits](concepts/ctc-logits-adapter.md) and [text n-best](concepts/text-nbest-adapter.md) adapters, trust guarantees).
- [Roadmap](questions/roadmap-standard.md): `src/` is 38,500 Python lines in 105 files at commit bcabf04, plus 12,808 lines in `tests/` (counted 2026-11-14). The 2026-11-10 count (about 11.5k) stays as a history row.
- Roadmap P2: dated note "Actual order so far: Python, TypeScript, Rust; C not started. Plan change pending user decision." The plan text and diagram 11 ("C core", gate "Spec 1.0 RC + Python/C 1.0") are not changed.
- New concept pages: [FEP process](concepts/fep-process.md), [`trust_decision` event](concepts/trust-decision.md), [Learn then Test](concepts/learn-then-test.md) (from [LTT source](sources/learn-then-test.md)), [adaptive conformal inference](concepts/adaptive-conformal-inference.md) (from [ACI source](sources/adaptive-conformal-inference.md)). Inbound links from nts-spec, conformance-suite, collector, streaming-trust-layer, conformal-risk-control and the two source pages. All four are in the index. Numbers are copied from existing wiki pages and the spec; none are new.
- Tracker: R-20 and P4-07 agent stats filled (fragments); new task R-21.

## [2026-11-14] setup | SDK order decision: Python, TypeScript, Rust for NTS 1.0; C core after 1.0
- The user let the orchestrator decide the SDK order. Decision: the NTS 1.0 SDKs are Python, TypeScript and Rust. The C core (`libnts`) moves to after 1.0. It is still planned, for embedded devices and FFI use.
- Reason: the three SDKs exist, pass the same 283 conformance vectors and are ready to publish. C is not started.
- [Roadmap P2](questions/roadmap-standard.md#p2-reference-sdks): the dated decision replaces the note "Plan change pending user decision". Priority table, exit criteria ("Python, TypeScript and Rust reach 1.0 with spec 1.0 RC"), sequencing table, scope-creep rule, P3 dependency and effort row updated.
- Diagram 11 ([diagrams](diagrams/index.html)): P2 box shows the 1.0 set and "after 1.0: C core, C#, Kotlin"; gate is now "Spec 1.0 RC + Python/TS/Rust 1.0". Caption in `slides.json` updated. Render checked with headless Edge.
- Tracker: P2 milestone note and P2-02 note updated; new task R-22; R-21 agent stats filled.

## [2026-11-14] setup | P4-01: downloads for the Willett handwriting, KT-sEMG and emg2qwerty replay adapters
- [Willett 2021 handwriting](entities/willett-handwriting-2021.md): **done**. The Dryad file API needs a login (401). The same deposit (DOI `10.5061/dryad.wh70rxwmv`, Zenodo `dryad` community, CC0) is open on Zenodo record 4695519. Size, Zenodo MD5 and Dryad SHA-256 match. Extracted to `C:\Users\<user>\bci-data\raw\willett-handwriting\extracted\` (20,203 files, 6.10 GB). No code from the archive was run.
- [KT-sEMG](entities/kt-semg-dataset.md): **done**. Harvard Dataverse v1.1, CC BY 4.0, public. 88 of 88 files match the Dataverse MD5 (20,982,743,251 bytes) in `C:\Users\<user>\bci-data\raw\kt-semg\`.
- [emg2qwerty](entities/emg2qwerty.md): **not downloaded, waiting for the user**. One archive of 308.4 GB (above the 100 GB approval limit), no published checksum. Licence contradiction recorded: README CC BY-NC 4.0, `LICENSE` file CC BY-NC-SA 4.0. Research use is fine under both.
- `references/README.md`: three new rows in "Downloaded datasets"; the emg2qwerty survey row notes the `LICENSE` file. Download, check and resume commands in `HANDOFF.md`. Scripts (outside the repo): `C:/Users/<user>/bci-data/scripts/kt-semg-download.sh`, `verify-p4-01.sh`.

## [2026-11-14] setup | P4-01: Willett handwriting and KT-sEMG replay adapters
- `fidetype.adapters.willett_handwriting` ([Willett 2021 handwriting](entities/willett-handwriting-2021.md#replay-adapter-p4-01-2026-11-14)): reads only `sentences.mat` with `scipy.io.loadmat` (no scripts run, no pickles opened). One stream per closed-loop trial: one frame per character that the real-time RNN emitted (31 characters, no blank, `latency = 0`), time from the go cue; 32-token CTC form. Checked on the data: probability-row argmax = emitted character for 100 % of characters; RNN output step 100 ms.
- `fidetype.adapters.kt_semg` ([KT-sEMG](entities/kt-semg-dataset.md#replay-adapter-p4-01-2026-11-14)): chunked CSV reader (row index / 2000, the `Time` column has 6 significant digits), key-log reader (Enter as `\r\n` joined), whole-hour UTC-offset inference for the zone-less start time, key-press streams over 32 W3C key codes, small LDA reference decoder (numpy only).
- No text, participant id, run number or date in `meta`; `fidetype.replay` holds dataset slug, DOI, licence and ordinals only.
- Real data (local, not committed): Willett 288 / 288 trial streams trust-ready, CTC form 288 / 288 (only `PV-WEIGHTS` fails: no weights file). KT-sEMG sample of 7 / 29 runs, session-calibrated LDA: 55 / 55 streams `provenance`; key accuracy 0.4975 vs majority 0.1823. Cross-run LDA 0.1325 (majority 0.1891).
- Conformance targets `adapter:willett` (trust-ready) and `adapter:kt-semg` (provenance). Tests: `tests/test_adapter_willett_handwriting.py`, `tests/test_adapter_kt_semg.py` (synthetic only); `tests/test_conformance.py` target set updated.
- Pages: two entity pages, [conformance suite](concepts/conformance-suite.md) adapter table, [roadmap P4](questions/roadmap-standard.md#p4-device-and-toolkit-adapters) status, index. Open in P4-01: emg2qwerty (waits for the user).

## [2026-11-15] query | M6-15: full-length (7 h) soak test on the fixed code
- Same harness and C1-C10 as M6-13; timing CPU class; plan `experiments/2026-11-13-m6-13-soak/plan-full-rerun.md` (before the run); results in `results.md` (section "Full-length run") and `results-full/`.
- 7.00 h active (25,202 s) in 10.98 h wall time: the PC slept 4.0 h (Sleep from the Start menu). 9 of 10 criteria pass; C8 fails (16 gaps for 14 dropouts; the 2 extra gaps come from the sleep). Without the sleep window, 10 of 10.
- No crash, 0 exceptions, 6,253 decisions, 0 COMMIT, 0 invalid or lost events, push p95 <= 1.11 ms in every window, e2e p95 46 ms, RSS slope -1.44 MB/h.
- Harness: `DONE` marker at every exit (with the reason), machine-load record per heartbeat, `launch_detached.py` (CREATE_NO_WINDOW). Earlier starts died when their visible console window was closed.
- Updated `concepts/lsl-input.md` (soak table + our take), `index.md`.

## [2026-11-15] query | M4-12: causal lookahead decoder retrained (published-like recipe)
- Diagnosis (pre-declared plan `experiments/2026-11-14-m4-12-decoder-retrain/plan.md`, before the runs): M4-01/02 had about 3 % of the published B2T '25 trial passes at a 10x lower LR; the L 0 model under-fitted (train CTC 2.43 vs 0.81 at L 500 ms).
- New recipe: 10,000 steps x batch 96, LR 5e-3 cosine, AdamW eps 0.1, Xavier / orthogonal init, input dropout 0.2, noise 1.0 + random cut. Model, splits and evaluation code unchanged.
- val_eval (701 trials): dedicated L 0 greedy PER 0.2574 (was 0.6954), WER (T = 1) 0.3998 (was 0.9307). Shared L 0 → 500 ms: 0.2634 → 0.2617 (flat; was 0.6565 → 0.3687). Dedicated L 500 ms 0.2988 (was 0.3487). Published: 0.101 (validation partition), 0.0954 (online).
- Emission: dedicated L 500 ms phonemes ready +100 ms vs dedicated L 0 (M4-02: −180 ms). The M4-02 lookahead gain and "ready earlier" result were artefacts of under-training.
- Updated `questions/lookahead-latency-accuracy.md` (new M4-12 section, old numbers kept and marked superseded, contradiction note), `index.md`. Dedicated 200 ms and 300 ms models queued after a hold for another agent's latency rerun.

## [2026-11-15] query | M4-02R: M4-01/02 latency rerun on a quiet machine
- New experiment `experiments/2026-11-15-m4-latency-quiet-rerun/` (plan addendum written before the run; results.md). Run 05:41 to 06:12, after the M6-15 soak and the M4-12 phase 1; the M4-12 queue was held during the run.
- Timing class, foreign load 1.77 % (clean; M4-02 had 5.77 %). Original checkpoints, same 200 trials: decoder p95 2.08 to 2.23 ms per bin, trust p95 0.28 to 0.29 ms per frame, end of utterance p50 86.0 to 101.6 ms; flat in L; 0 commits. Emission file identical to M4-02 (−180 ms is a property of the M4-01 models).
- Secondary: M4-12 dedicated L 0 / L 500 ms and shared at every L: same compute picture, 0 commits; L 500 ms ready +100 ms vs L 0.
- Found: the M4-12 accuracy stage writes `trust-<which>-L<bins>.json` with the same names as M4-01/02 in the shared derived folder, so the M4-01/02 trust decision files were overwritten. The rerun counted the streaming actions directly.
- Updated: [lookahead latency vs accuracy](questions/lookahead-latency-accuracy.md) (new dated section), index.

## [2026-11-15] query | M4-12: dedicated 200 ms and 300 ms models (plan addendum 1); queue done
- val_eval greedy PER: dedicated 200 ms 0.2594 (WER T = 1 0.3923), 300 ms 0.2599 (0.3998); equal to dedicated L 0 (0.2574). Only dedicated 500 ms is worse (0.2988).
- Emission vs dedicated L 0: ready +120 ms (200 ms), +220 ms (300 ms), +100 ms (500 ms).
- Incident: the copied M4-12 `run.py` had overwritten the 8 M4-01/02 per-trial trust files in the shared derived folder (aggregates survive in git); fixed with an own derived folder (`experiments/2026-11-14-m4-12-decoder-retrain/results.md`).
- Updated `questions/lookahead-latency-accuracy.md` (rows + figure), `index.md`.

## [2026-11-15] query | M2-19: trust config re-tuned for the M4-12 T15 decoder
- Plan committed before the runs (`experiments/2026-11-15-m2-19-trust-retune/plan.md`, `0415f4c`); configs frozen and committed before the test run (`0727ae1`).
- Old config `tcfg-f5ca0020b3b8fce2` came from M4-06 (online logits of the published decoder, split A, LTT α 0.05, δ 0.1). Same recipe refitted on `val_select` (fit-A 371, clean cal 351); `val_eval` (701) held out.
- Dedicated L 0: commit_p 0.4 (LTT λ̂ 0.33), 9/701 commits, 6 wrong (0.0086, CP95 [0.0031, 0.0185]): guarantee holds on this draw. eWPM 6.03 (old 5.94, always-commit 5.60, gaze 4.02). Stream = batch 701/701. Shared L 0 and CRC: same picture.
- Uniform control: 186/300 commits (162 empty), because the grid set the guard limit to 1.0. Post hoc M2-18 commit gate: 0/300, 7 commits / 4 wrong on `val_eval`.
- Updated `concepts/streaming-trust-layer.md` (new section), `concepts/learn-then-test.md`, `index.md`.

## [2026-11-15] setup | P1-02: protobuf schema (proto3) as source of truth + generated JSON Schema
- New `spec/proto/neuraltextstream/v1/*.proto` (8 files, package `neuraltextstream.v1`): header, all event types, trust decisions of three profiles, LSL `gap`; field comments cite rule ids. Mapping rules in `spec/proto/README.md` (informative).
- New generator `tools/proto/gen_jsonschema.py` (stdlib) -> `spec/schemas/nts-v1.schema.json`; `check_protoc.py` (protoc via grpcio-tools = parser); `parity.py`; CI job `proto`; `tests/test_proto_schema.py`.
- Parity: 164 compared vectors (91 accept, 73 schema rejects) match, 0 mismatches (built-in validator and `jsonschema` 4.26.0); 90 reject vectors not compared (other grounds); 33 NPZ out of scope.
- Open spec questions Q-1 … Q-8 recorded in `spec/CHANGELOG.md`; RC2 Appendix C.3 added (informative, additive). Hand-written schemas and SDK behaviour unchanged.
- New page `concepts/nts-proto-schema.md`; updated `concepts/nts-spec.md`, `questions/roadmap-standard.md` (P1-02 done), `index.md`.

## [2026-11-15] lint | R-23: repository hygiene + README and docs for outside readers
- Audit of the tracked tree (1,836 files, 45 MB): no caches, build output, data or model files, secrets, private e-mail addresses, third-party PDFs or per-trial typed text. Nothing removed. 9 judgement calls listed in new page `questions/repo-hygiene.md` (example decoded texts in 9 result files, commit e-mail, home paths, agent-memory mirror, archived fragments, paper drafts, logs, large JSON, HANDOFF size).
- New `tools/hygiene/check.js` (forbidden files, secrets, e-mails, size) and `tools/hygiene/links.js` (relative links and anchors); CI job `hygiene`. `.gitignore`: tool caches, node_modules, Rust target, model formats, job sentinels.
- README.md rewritten for newcomers (what NTS is, OpenTelemetry analogy table, status, architecture, quickstarts per SDK, docs links, related projects, layout, contributing, licence and data rules).
- New docs index `docs/README.md` + `getting-started.md`, `concepts.md`, `sdks.md`, `collector.md`, `conformance.md`. SDK READMEs: status note and current vector counts (v0.1 65, fep-0005 44). CONTRIBUTING: CI and hygiene check.

## [2026-11-15] setup | P1-01: NTS 1.0 RC3 draft resolves the protobuf open questions Q-1 … Q-8
- New `spec/nts-1.0-rc3.md` (section 1.6 "Changes from RC2"); RC2 kept as the record. New `spec/feps/0007-unknown-enum-values.md` (Draft).
- Q-7: unknown enum values are version-gated (VER-6 … VER-10): an error in `"0.1"` / `"1.0"` data, accepted with a safe fallback in newer-minor data; the fallback never acts (registry 12.3 column). Binding enums stay closed.
- Q-1 GEN-9 (null only where typed), Q-2 SEG-6 / LSL-G3 (written down), Q-3 CTL-T9 (open reason codes), Q-4 TD-F2 / TD-13 (`declaration` object, key tables), Q-5 GEN-10 (integers at most 2^53 − 1), Q-6 PRF-5 (profile fields), Q-8 INT-T7 / CTL-T8.
- SDK changes in Python, TypeScript and Rust (VER-8 leniency, VER-10 consumers, `DecisionTracker` kind `unknown`, GEN-10, `declaration` check). 17 new vectors (304 in all); no RC2 verdict changed.
- Parity: Python = TypeScript = Rust on 304 vectors and 24,347 fuzz mutants (seeds 1–3). Proto: `json_profile` option, open enums + `*.known`, integer bounds; generated schema 178/178 one-line verdicts; protoc 0 differences.
- Fixed the informative parts: 9.3 / 9.5 counts, C.1 HDR-12 row (V62 … V65), new rows and gap G-12.
- Updated `concepts/nts-spec.md`, `index.md`.

## [2026-11-15] lint | R-24: repository hygiene decisions H-1 … H-9 applied
- The orchestrator decided the nine R-23 judgement calls. `questions/repo-hygiene.md` section 3 marks each one decided or done.
- H-1: `LICENSES/DATA.md` names the 9 result files with example decoded texts. They stay. New rule (DATA.md, CONTRIBUTING.md, checklist): new experiments commit no per-trial decoded or stimulus text; aggregates only.
- H-2: commits now use the GitHub noreply address (repository-local git config). Past commits unchanged.
- H-4, H-5: `agent-memory/` and `wiki/progress/fragments/archive/` are untracked and git-ignored; local copies stay. CLAUDE.md marks the mirror "local only, not committed".
- H-6: the 8 superseded Paper 1 draft PDFs (2.5 MB) are removed from the tree; `final/` stays; git history keeps the drafts. H-7: the empty `run.err.log` is removed.
- H-3, H-8, H-9: checklist rules 9–12. HANDOFF.md entries before 2026-11-13 moved to `docs/archive/handoff-2026-11-08-to-2026-11-12.md` (HANDOFF 120 kB → 58 kB).
- SDK READMEs: "59 of the 60 checks" (`NTS-LEAK-TRUTH` is Python only).

## [2026-11-15] setup | P4-01: emg2qwerty downloaded, checked and extracted
- The user approved the 308.4 GB download. Download 14:05 to 17:07 (one resumable `curl -C -` attempt), into `C:\Users\<user>\bci-data\raw\emg2qwerty\` (outside the repo).
- Archive size 308,382,645,571 bytes = HTTP `Content-Length`. No checksum is published. Our SHA-256: `7b2d827d0068b838e0a15ffe9d5ddddbdc315f55ba1b667636c84e6b510d7581`.
- Extracted: 1,136 files (1,135 HDF5 + `metadata.csv`), 339,359,730,313 bytes. The names and sizes of all files equal the `tar -tvzf` listing. Then the archive was deleted.
- `metadata.csv` aggregates: 108 users, 1,135 sessions, 346.4 h, 5,262,671 keystrokes.
- Updated `entities/emg2qwerty.md` (download status), `references/README.md` (row), `HANDOFF.md`. Manifest with SHA-256 and listing: `C:\Users\<user>\bci-data\raw\emg2qwerty.manifest.txt`.

## [2026-11-15] setup | P4-01: emg2qwerty replay adapter (P4-01 done)
- New `src/fidetype/adapters/emg2qwerty.py` (our own code; no Meta code read or copied). Read-only h5py reader (new optional extra `[emg2qwerty]`, h5py BSD-3-Clause; also in `[dev]`), checked JSON parsing of the keylogger and prompt logs, block-wise EMG reading, one key-press stream per text prompt (KT-sEMG 32-key vocabulary), opaque `stream.id`, `fidetype.replay` with licence `CC-BY-NC-SA-4.0` and `research_only`. CLI `summary` and `baseline`.
- HDF5 layout checked on all 1,135 files: compound `timeseries` (`emg_right`, `time`, `emg_left`), keys and samples on one unix clock. 5,258,056 key presses in the files vs 5,262,671 in `metadata.csv`.
- Baseline (session-calibrated LDA, 8 users × 2 sessions, aggregate only): key accuracy 0.5353 (majority 0.0961); same user, other session 0.5108; 1,392 / 1,392 streams at level `provenance`. Outputs only in `~/bci-data/derived/p4-01-emg2qwerty/`.
- Tests `tests/test_adapter_emg2qwerty.py` (synthetic HDF5). Conformance target `adapter:emg2qwerty`.
- Updated `entities/emg2qwerty.md` (file facts, stream, baseline), `entities/kt-semg-dataset.md`, `concepts/conformance-suite.md`, `questions/roadmap-standard.md` (P4-01 done), `index.md`, `LICENSES/DATA.md`. Paper ingest stays open (separate task).

## [2026-11-15] setup | P1-04: NTS semantic-convention registry v0
- New `spec/semconv/` (YAML): `manifest.yaml` (containers, namespaces, words, open questions) + `attributes/*.yaml` (one file per `meta` namespace, one per `trust_decision` object). 43 keys: the 24 `meta` keys of RC3 3.4, 14 `input` keys (6.1.1), 5 `declaration` keys (6.1.2). Each has type, unit, requirement per conformance level or class, stability (Development, proposed Stable for 3.4), validator, rule ids, suite checks.
- No new semantics. The planned modality namespaces (`emg`, `eeg`, `meg`, `fnirs`, `implant`) have no keys: open question SC-1 (needs a FEP and real producers).
- New `tools/semconv/semconv.py`: writes the generated page `spec/semconv/registry.md`; `--check` compares the registry with the spec tables (3.4, 6.1.1, 6.1.2, 12.3, 12.5), the rule ids, the proto `Struct` containers, the generated JSON Schema, the Python / TypeScript / Rust validator key tables, the suite check ids and levels, and the `meta` values of the accept vectors (210 uses). Tests `tests/test_semconv.py` (32). CI job `semconv` (PyYAML via `uv run --with`).
- Open questions SC-1 ... SC-8 (end of `registry.md`): no modality keys; planned namespaces not reserved in the validators; spec "string" vs validators that refuse `""`; open or closed value lists; target stability of the `trust_decision` keys; unit notation for counts; spec A.1 item 9 still says "not written yet"; SDK constants not generated yet.
- Docs: `docs/semconv.md` (linked from `docs/README.md`), notes in `spec/README.md` and `spec/proto/README.md`. Roadmap row P1-04 updated.

## [2026-11-15] setup | Roadmap P14 "value first" + who-uses-Fidetype page
- User decision: adoption needs real user value and credibility, not only a format (LangChain lesson). Hard rule: no existing roadmap item moved, renumbered, removed or re-prioritised.
- `questions/roadmap-standard.md`: new phase P14 (window 2026-11-16 → 2027-03-31) with items P14-01 … P14-09. Each has goal, deliverable, dependencies, done criteria and the audiences it serves. Phase-overview row, summary bullet and update note added. Short "value-first link" lines on P3, P4, P5, P6, P8 and PUB; their scope does not change.
- P14 items: pretrained decoders with one-line load (T15 and Willett CC0, Toronto / KT-sEMG CC BY; emg2qwerty research-only opt-in), weight hosting decision (ext. blocked), drop-in trust wrapper + 10-minute quickstart, one-command live path (LSL, BrainFlow, OpenBCI), safe-WPM column in the P6 leaderboard (no second leaderboard), recorded EMG demo, live wristband demo (ext. blocked, hardware), result write-ups (no paper deadline), example AAC integration.
- New `questions/who-uses-fidetype.md`: five audiences → pain today → offer → built today (yes / partly / no, with links). Linked from `index.md`, the root README "Why NTS exists" section and roadmap P14.
- Tracker: new milestone P14; tasks P14-01 … P14-09 (P14-02, P14-07 `externally_blocked`, the rest `todo`) through fragments.

## [2026-11-15] setup | P11-01: continuous EMG-to-text decoder on emg2qwerty prepared (GPU training waits for M4-13)
- New `experiments/2026-11-16-p11-01-emg-decoder/`: pre-declared [plan](../experiments/2026-11-16-p11-01-emg-decoder/plan.md), `prep.py` (feature cache), `emgdec.py` (data, model, decoding, CER, NTS export), `train.py` (budget pilot, generic, 8 x personal, eval, NTS), `config.json`, hidden launchers `launch_prep.py` / `launch_train.py` (CREATE_NO_WINDOW + new process group + job breakaway), tests `test_p11_01.py` (14 pass on CPU, synthetic HDF5; exact resume, pause file, causality, chunked decoding, torch = shift conv implementation, budget rule, full smoke of all stages, 64/64 smoke NTS streams `trust-ready`); real-cache CPU smoke 3 steps OK (finite CTC loss). Our own code; no emg2qwerty code read.
- Published baseline to compare (paper Table 3, test CER, no LM, mean over 8 users): generic 55.38 %, personalised fine-tuned 11.28 %. Pre-registered primary criterion: personalised test CER <= 20.0 %.
- Splits: the metadata defines none, so our own rule (paper scheme): 8 test users by salted SHA-256 among users with >= 8 sessions; per test user last 2 sessions test, 2 before val, rest personal train. Generic train 1,036 sessions / 317.1 h; personal train 67 / 19.8 h; val 16 / 4.9 h; test 16 / 4.6 h.
- Cache built on the CPU (22.4 min, background class, 4 workers, 0 errors): 1,135 sessions, 124,582,078 frames (12 log bands x 32 channels at 100 frames/s, float16), 5,249,381 target keys (5,339 dropped: modifiers, arrows, non-ASCII), 95.7 GB in `C:\Users\<user>\bci-data\derived\p11-01-emg-decoder\` (local only). C: free after: 338 GB.
- Model "CRT": per-band circular ring conv + 8 causal dilated residual blocks (d 512), 8,751,522 parameters, receptive field 1.21 s, no lookahead. No GPU used in this task.
- Updated `entities/emg2qwerty.md` (section "Continuous decoder"), `HANDOFF.md` (background job row), tracker (P11-01 in progress).

## [2026-11-15] setup | P1-13: NTS 1.0 RC4 draft (semconv questions SC-2 … SC-8, gap G-12 closed)
- New `spec/nts-1.0-rc4.md` (RC4 DRAFT; section 1.6 "Changes from RC3"; RC3 kept unchanged as the record) and FEP-0008 (`spec/feps/0008-optional-field-types-and-semconv.md`, Draft).
- SC-1 (modality keys) deferred to a FEP with real-producer evidence. SC-2: planned namespaces `emg`, `eeg`, `meg`, `fnirs`, `implant` reserved (MET-3 warning in all three SDKs). SC-3: `meta` string keys are "non-empty string" (MET-7; validators already refused `""`). SC-4: open lists (regulatory status, calibration method, `input.kind`, `declaration.mode`) vs closed (`device.modality`, `declaration.status`, `declaration.where`) (MET-8). SC-5: `input` / `declaration` keys Development in 1.0. SC-6: only physical quantities have a unit (MET-9). SC-7: the YAML registry is normative, the spec tables are informative copies kept equal by CI; A.1 item 9 resolved (MET-10). SC-8: no spec change; the semconv check now also compares the SDK planned namespaces.
- G-12 closed by GEN-11 (optional fields have their table type). Found with a mutation probe (schema refuses, every Python profile consumer accepts): 48 gap signatures before, 10 after (binding records, control-only `trust_decision.t`, new gap G-13). New checks in Python, TypeScript and Rust: `segment_end.reason`, hypothesis `t_start` / `t_end` / `revision_of` / `spans`, `signal_quality.channels`, pointer `absent` / `score` / `score_semantics`, decision `score` / `score_range` (every semantics, DEC-6), header `vocab_id` / `vocab_version` (HDR-16), `trust_decision.reason`, intent `vocab_id` / `pending_cleared` (INT-T8), control `level` (CTL-T8), latency fields on every event incl. frames (TIM-4). Proto `TrustDecision.t` is control-only (`json_profile`).
- 26 new vectors (V69-V82, F63-F66, D24-D26, I25, C25, E25-E27; 330 in all); no RC3 verdict changed; no breaking change for valid data. Python = TS = Rust on 330 vectors and 26,687 fuzz mutants (seeds 1-3, n 30); generated schema 201/201 one-line verdicts (lite + jsonschema 4.26.0).
- Registry: `spec/semconv/` points at RC4; `resolved_questions`; `registered_values` (open lists); regenerated `registry.md`. Updated `spec/README.md`, `spec/CHANGELOG.md`, `spec/proto/README.md`, root and SDK changelogs, `docs/semconv.md`, docs pointers to the current RC, `concepts/nts-spec.md`, `index.md`.

## [2026-11-15] setup | P14-06: visible replay demo (`fidetype demo live`)
- New package `src/fidetype/demo/live/` (config, tracks, server, key decoder, emg2qwerty preparation, page `web/index.html`; default config `live-demo.json`). One command: `fidetype demo live`. The server reuses the FEP-0004 `WSServer` on 127.0.0.1: page, `/state/state.json`, `/events` (demo messages, resumable) and `/decisions` (FEP-0001 events only, for app developers).
- Track kinds: `trust-log` (recorded decisions + optional CTC log-probs preview), `nts-streams` (NTS files through `StreamingTrustLayer` at real time; any decoder plugs in by config, P11-01 template track disabled), `synthetic` (M7-01 session). Missing data: a clear message; a track asked for by name stops the command (exit 2).
- Page: original design, light and dark, phone width. Committed text solid, offers as dashed suggestions, withheld as a hatched pill with p and guard risk; live preview, running counts, latency, dataset + licence chips ("Research use only" for emg2qwerty), "Replay of recorded data, not live decoding" badge, whole-set wrong-commit rate with CP95, commits wrong among commits, offer hits and the always-commit baseline.
- T15 track (CC0): the recorded M2-19 val_eval decisions of `tcfg-e7e8c472f6d9ab33`: 9 commits / 701, 6 wrong (0.86 %, CP95 0.31-1.85 %), 58 of 692 offers contain the intended text; always commit 640/701 wrong. Same numbers as M2-19.
- emg2qwerty track (research only): `--prepare emg2qwerty` matches each P4-01 stream frame to its keylogger key (attributes only, no EMG read), splits the prompts per session (first half calibration, second half replay) and fits a trust config with `api.calibrate`'s recipe and a key-stream frame temperature (`tcfg-84d258c7193af56e`). Replay 700: 3 commits, all 3 wrong (0.43 %, CP95 0.09-1.25 %), 697 offers, 0 contain the intended text; always commit 700/700 wrong. Outputs only in `C:/Users/<user>/bci-data/derived/p14-06-demo/`.
- New `docs/demo.md` with a synthetic-track screenshot (`docs/img/demo-live-synthetic.png`); README and docs index link. Tests `tests/test_demo_live.py` (21, synthetic only). P14-03 drop-in API landed (f70707e) during this task; the demo keeps StreamingTrustLayer (real-time frame pushes); TODO left in `tracks.py`.

## [2026-11-15] setup | P14-03: trust layer as a drop-in wrapper for any decoder (API + docs; validation open)
- New `src/fidetype/trust/dropin.py`, exported lazily from `fidetype.trust`: `calibrate(inputs, texts, *, alpha=0.05, delta=0.1, vocab, blank, lexicon, decode_fn, null_inputs, ...) -> TrustGuard`, `wrap(pairs)`, `load(path, decode_fn)`; `TrustGuard.decide(x) -> TrustResult` (`commit` / `offer` / `withhold`, text, choices, p_top1, guard risk, the NTS `trust_decision` event), `.sheet`, `.write_audit`, `.save`, `.nts_events`. Committed early (f70707e) so P14-06 can use it.
- Input: CTC logits through the [CTC-logits adapter](concepts/ctc-logits-adapter.md) (built-in CTC prefix beam, optional word list, or the user's `decode_fn`), or n-best lists through the [text n-best adapter](concepts/text-nbest-adapter.md) (hypothesis route). No new trust maths: Paper 1 v4 LTT recipe on a random split (25 % fit, 37.5 % policy grid, 37.5 % LTT), commit gate always on, final threshold max(grid, lambda_hat).
- The 2026-11-15 re-tune rule is enforced in code ([streaming trust layer](concepts/streaming-trust-layer.md)): uniform + shuffled null controls run on every calibration; a failing config raises `NullControlError` and no config is returned (pass: commits <= floor(alpha x n); n-best input must bring the user's own null n-best).
- Finding: an LM-free decoder (no lexicon) usually fails the frame-shuffled control, because shuffled frames keep their confidence (synthetic: 8/100 commits, allowed 5). With a word list: uniform 0/100, shuffled 1/100. Very short utterances can pass a shuffle by chance ("no" -> "on").
- Docs: `docs/trust-quickstart.md` (10-minute path), `docs/trust-guarantee.md` (what is and is not guaranteed, assumptions, sheet lines, audit-log fields); `docs/README.md` row. Example `examples/trust_dropin_quickstart.py` (synthetic only, about 1 min CPU; logits test 1/200 wrong commits, n-best 0/200). Tests `tests/test_trust_dropin.py` (15, CI). [who uses Fidetype](questions/who-uses-fidetype.md) and [roadmap P14-03](questions/roadmap-standard.md#p14-03-trust-layer-as-a-drop-in-wrapper) updated.
- Open (P14-03 stays in progress): the timed fresh-agent quickstart run (orchestrator) and held-out wrong-commit <= alpha on two public replay sets.

## [2026-11-15] setup | P14-06: live demo page redesign (plain words, no cramming)
- User feedback: the page was hard to understand, crammed and looked machine-made. New page `src/fidetype/demo/live/web/index.html`: a 3-line story header and a legend (Typed / Suggested / Held back, with commit / offer / withhold as secondary text).
- Each track has the same structure: the latest sentence large (guess, decision, intended sentence, result), "now decoding" with the raw decoder output, a running score in plain words, the guarantee (wrong-commit rate, 95 % interval, target, "type every guess" baseline) and a calm history (newest 5, "Show all"). Engineering values (p(top-1), guard risk, latency, config id, licence, dataset) are behind "Details for engineers".
- One accent colour plus the outcome colours, light and dark; max width 1120 px; spacing 4/8 px. No horizontal overflow at 390, 768, 1024, 1280 and 1440 px (checked with headless Edge through CDP).
- Server counts gain `commit_correct`. New `src/fidetype/__main__.py`: `python -m fidetype ...` now works. Plainer track subtitles in `live-demo.json`.
- [docs/demo.md](../docs/demo.md) gives commands that work without an active venv; new synthetic screenshot `docs/img/demo-live-synthetic.png`. Tests: 3 new in `tests/test_demo_live.py`.

## [2026-11-16] query | P14-03: drop-in trust API validated on two public replay sets; quickstart fixes (P14-03 done)
- Plan first ([plan](../experiments/2026-11-16-p14-03-replay-validation/plan.md), `859acb8`), then [results](../experiments/2026-11-16-p14-03-replay-validation/results.md). Public API only (`fidetype.trust.calibrate` -> `TrustGuard.decide`), recorded decoder output, our B2T '25 word route as `decode_fn`, alpha 0.05, delta 0.1.
- T15 (B2T '25, CC0; by trial, 722 calibration -> 701 held out): null controls uniform 0/300, shuffled 1/300 (pass); 2/701 commits, 2 wrong, wrong-commit 0.0029 [CP95 0.0003, 0.0103]; eWPM 6.02. M2-19 had 9 commits / 6 wrong (0.0086) without the gate.
- T12 (B2T '24, CC0; by session, 14 sessions -> 10 later sessions): controls 0/300 and 0/300 (pass); 25/400 commits, 15 wrong, 0.0375 [0.0211, 0.0611]; eWPM 7.13. Point estimate below alpha (pass by the pre-declared rule); CP95 upper above alpha (session drift, one draw). alpha 0.10 gives the same decisions (grid threshold 0.3 wins).
- API fix found by the validation: `calibrate` fitted the frame temperature on word texts when the decoder outputs phonemes (T15 check: 6.58 vs 1.24). New optional `stream_texts=`; with `decode_fn` and no `stream_texts` the frame temperature stays 1.0 and the sheet warns; `HarnessConfig.fit_frame_temperature` (default True).
- Quickstart timing (fresh agent, orchestrator): 9.0 min, target 10 met. Fixes: Windows `core.longpaths` clone note (quickstart, README, getting-started), install 3-4 min, Python 3.12 hint, sheet now counts in-sample commits blocked by the commit gate and warns when the gate blocks most commits or few LTT items commit, a 4th Step 5 check + troubleshooting row, optional `guard_settings=` (GuardConfig fields), plain-text `TrustResult.reason` ("commit blocked: low acoustic evidence (guard risk 1.00 ...)"), notes on rare offers with the logits route and on p_top1 0.00 / 1.00. [Guarantee sheet doc](../docs/trust-guarantee.md) has a "Validated on" section. 4 new tests (19 in `tests/test_trust_dropin.py`).

## [2026-11-15] setup | North star changed: frontier route; roadmap P15 Frontier leads
- User direction (2026-11-15): "OpenTelemetry" meant a big project that many people use, not the same subject; find a new frontier that does not exist in BCI yet and go that route. Do not move or remove existing roadmap items.
- New page [north star](questions/north-star.md): a BCI that reads language from any body signal, teaches itself from daily use, and provably never puts words in the user's mouth. Pillars F1 safe self-improving BCI (lead, novelty high), F2 faithful LLM decoding + hallucination benchmark (medium-high), F3 cross-body language model (high on paper, medium in practice). Prior art summarised with links (abstract level only; focused literature check P15-10 before any public claim). First experiments E2 (F1), E3 (F2), E1 (F3) with method, controls, cost, proposed success criteria and blockers. Risks and the mapping of existing work.
- [Roadmap](questions/roadmap-standard.md): note at the top; new phase [P15 Frontier](questions/roadmap-standard.md#p15-frontier-added-2026-11-15-leads) with P15-00 … P15-12 (goal, deliverable, dependencies, done criteria); a P15 row in the phase table; P1–P14 unchanged.
- Diagram 11: new purple top row "Frontier" with P15; title, legend and caption updated; render checked with headless Edge.
- [Overview](overview.md): north-star section at the top; history kept. [Direction decision](questions/direction-decision.md#north-star-decision-2026-11-15-frontier-route): dated entry appended. README: new opening line and a "Where we are going" section (no results claimed); NTS content kept.
- Tracker: milestone P15 (2026-11-16 → 2027-06-30) and tasks P15-00 (done) … P15-12 (todo) via fragments.

## [2026-11-15] query | P15-10: focused literature check of the three north-star novelty claims
- New page [novelty check 2026-11](questions/novelty-check-2026-11.md): exact claim wordings, tools (web search, arXiv API, Europe PMC, OpenAlex forward citations; Semantic Scholar refused with 429, OpenReview partial), full-text reads of the closest papers, verdict and safe public wording per claim.
- C1 (F1): holds with narrower wording. No BCI work updates the decoder from user feedback with a stated bound through updates (CORP, DietCORP, ALIGN, Card 2024 have no bound). But ACI already allows a refit model at each step, and continual calibration (2026) refits the threshold after each update, so the bound mechanism is not new.
- C2 (F2): holds with narrower wording. Faithfulness of brain-decoded text is tested offline only (BIT-LLM, SemKey, Jo et al.); Probabilistic Co-Control (2026) calibrates without a bound. Run-time conformal abstention exists for closed-set EEG commands (Xing & Nagarajan, JNE 2026), so the claim must name LLM text and the neural evidence.
- C3 (F3): part 1 holds (no implant + EMG + MEG/EEG text model); part 2 false as written: CORTEG (2026) transfers scalp EEG to ECoG / sEEG (no text). Contradiction noted: NeuGPT experiments are MEG-only.
- New source pages: [continual calibration](sources/continual-calibration.md), [conformal gating for MI-BCI](sources/conformal-gating-mi-bci.md), [CORTEG](sources/corteg-eeg-to-ecog.md); rows in `references/README.md`. [ACI source](sources/adaptive-conformal-inference.md): "Model refits" section from the full text.
- [North star](questions/north-star.md#why-this-is-new): verdict table and safe wordings; pillars and experiments unchanged. Roadmap P15-10 result line; tracker P15-10 done (fragment).

## [2026-11-15] setup | Roadmap P16 write side: emotion and memory (exploration, later)
- User idea (2026-11-15): explore whether a BCI can stimulate or replicate emotion or memory. Filed as a later phase after the P15 core work.
- [Roadmap](questions/roadmap-standard.md#p16-write-side-emotion-and-memory-exploration-added-2026-11-15-later): top-note pointer, P16 row in the phase table, new section with rules, P16-01 … P16-05 (goal, deliverable, dependencies, done criteria, audience) and exit criteria. No existing item moved, renumbered or changed.
- [North star](questions/north-star.md): one-line pointer "Later: P16 write side".
- Diagram 11: new pink row "Write side" with P16 in H2 2027; title, legend and caption updated; render checked with headless Edge.
- Tracker: milestone P16 (2027-07-01 → 2027-12-31); tasks P16-01 … P16-04 todo, P16-05 externally_blocked (fragments). Agent-run stats filled for P15-00 and P15-10.

## [2026-11-16] query | P15-01: F1/E2 CPU pilot, self-improving T12 replay with a guarded update loop (P15-01 done)
- Plan pre-registered before runs ([plan](../experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md), `b0090d3`); tuning on S7 frozen (`43c9c93`); [results](../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md). Own small CPU conv-CTC decoder on S0-S6 (val PER 0.445), per-day input layer, 16 replay days S8-S23 (6,720 items), 8 arms, alpha 0.05, delta 0.1.
- S4 pass: feedback-p0.9 phase-C PER 0.470 vs frozen 0.686 (diff -0.2153, day-bootstrap CI95 [-0.2492, -0.1767]); oracle 0.459; p_notice 0.5 / 0.9 / 1.0 nearly equal (labels come mostly from 80 % retypes).
- S1-S3 pass in all 7 guarded arms (true wrong-commit 0.0048-0.0115; at most 1/16 days over alpha; ACI certificate holds); S6 pass (shuffled labels +0.187 PER, S1 holds). D1: self-training collapses (PER about 0.97 from day 6). D2: naive fixed threshold 323 commits / 302 wrong, rate 0.0449 [CP95 upper 0.0502], 4/16 days over alpha.
- S5 FAILS in all 8 arms: uniform null streams commit (276-317/320; shuffled 0-6/320). Cause: the loop has only the non-empty-text gate, not the M2-18 evidence gate `CommitGate(max_guard_risk=...)`. Vacuity caveat: 88-100 % of commits wrong; the bound is over all items. T_s = 50 at the grid edge.
- GPU follow-up (P15-02 / P15-03): evidence gate + per-update null refusal in `GuardedUpdateLoop`, stronger base decoder, wider T_s grid, 2-3 user seeds with realistic retype rate, T15, semi-bandit risk control (P15-04), silent-error margin.

## [2026-11-16] query | P15-02: safe-by-construction GuardedUpdateLoop + gated re-run of the F1/E2 pilot (P15-02 in progress)
- `fidetype.trust.adaptive.GuardedUpdateLoop` (commit `8f2d2c7`): evidence commit gate is the default (`DEFAULT_EVIDENCE_GATE`, M2-18; the loop refuses to start without it unless `unsafe=True`); `check_null_controls()` runs uniform + frame-shuffled nulls on every update (reject if commits > floor(alpha n)); `finish_update()` gives an `UpdateRecord` with a champion / challenger paired sign test, rollback and a chained `config_id`; `audit_records()`; block precision report. 29 unit tests incl. worse challenger refused, null-failing update refused, `config_id` changes on each accepted update.
- Gated re-run ([results-gated](../experiments/2026-11-16-f1-e2-selfimprove-pilot/results-gated.md)), arms frozen and feedback-p0.9 on the same 16 T12 days: **S5 now passes** (null commits 2/640 and 0/640; original 281 and 319); S1-S3 pass; S4 -0.2158 CI95 [-0.2502, -0.1767].
- Precision still bad: frozen 48/48 commits wrong, feedback-p0.9 50/56: bound near vacuous. 32/32 updates accepted, but the sign test on top-1 exact loss has no power (0-1 discordant pairs per day). Uniform refusal rests on a guard risk saturated at the gate limit 1.0.
- Not done: hooks in `TrustGuard` / `OnlineTrustPolicy`, ledger record per update. Roadmap P15-02 result line; tracker P15-02 in_progress (fragment).

## [2026-11-16] query | P15-05: F2/E3 LLM rescoring and rewrite with a grounding check, T15 (P15-05 in progress: T12 open)
- Plan pre-registered before runs ([plan](../experiments/2026-11-16-f2-e3-llm-grounding/plan.md), `2b4fdb8`); [results](../experiments/2026-11-16-f2-e3-llm-grounding/results.md). Local LLM Qwen2.5-1.5B-Instruct Q4_K_M (Apache-2.0) via llama-cpp-python, CPU only. New code `fidetype.trust.grounding` (CTC deficit vs the base top-1, split-conformal `tau`) and `fidetype.lm.llm`. 8 arms (n-gram / rescoring / lattice rewrite / free rewrite, each with and without grounding), T15 M4-12 logits, 701 held-out trials, alpha 0.05.
- Fitted on `val_select`: frame T 1.2889, `tau` 0.0806 nats / frame (95 % of true texts pass), LLM weight 1.0.
- B1 (rescoring + grounding): WER 0.3831 vs A0 0.3985 (diff -0.0154, CI95 [-0.0209, -0.0096]); 10 commits / 2 wrong (0.0029, CP95 upper 0.0103); null 0/300 + 0/300; swapped 0/701. S1-S3 pass; **S4 fails** (fluent-wrong commits 2 vs A0 0), so F2/E3 does not pass.
- Grounding takes swapped-signal commits from 9 / 28 / 23 (B0 / C0 / D0; most are the exact text of the other trial) to 0 in every grounded arm, at no WER cost. It never changes the top-1 on true signals: free-rewrite unsupported words fall only from 0.0121 to 0.0080 of shown words (none committed). The 95 % coverage `tau` is too loose for within-signal hallucination: P15-06 must calibrate on a fluent-wrong loss and gate the committed text.
- T12 v2 not run. Roadmap P15-05 and north-star F2 result lines; tracker P15-05 in_progress (fragment).

## [2026-11-16] query | P15-06: risk-controlled fluent-wrong bound joined to the drop-in wrapper, T15 (P15-06 in progress: T12 open)
- Plan before the held-out runs ([plan](../experiments/2026-11-16-p15-06-halluc-bound/plan.md)); [results](../experiments/2026-11-16-p15-06-halluc-bound/results.md). Uses the cached P15-05 artefacts (no new base decode; 49 new LLM scores into a copy of the cache, CPU).
- New code `fidetype.trust.halluc_bound` (CommitGrounding: sentence deficit vs an anchor and per-word forced-alignment deficit; HallucGate; joint_ltt over (commit_p, tau_commit, tau_word) with p-value max(p_wc, p_h)). `fidetype.trust.calibrate` gets optional `grounding=`, `llm=`, `halluc_alpha=`, `halluc_delta=`, `fluent_threshold=`, `halluc_grid=`, `halluc_select=`; defaults unchanged. `ft.load(..., grounding=)`. Tests `tests/test_trust_halluc_bound.py` (mock LLM). Docs: `docs/trust-guarantee.md` section 9.
- Guarantee: P(fluent-wrong commit rate <= 0.01 and wrong-commit rate <= 0.05) >= 0.9 (exchangeable data). Held out (701): bound held in all 10 guards; fluent-wrong commits B 2 -> 0, C 5 -> 1, D 3 -> 1; swapped-signal commits 0 in every arm, also in the ungrounded ones (tau_commit = 0 alone).
- B1 primary: H1-H4 pass, but 0 commits (P15-05: 10, 8 right): safe but costly. Secondary rule `most_right`: B1 8 commits (7 right, 1 fluent-wrong). T12 not run: P15-06 in progress. Roadmap P15-06 result line; tracker fragment.


## [2026-11-16] query | P15-05: F2/E3 T12 replication (P15-05 done)
- T12 run under the pre-registered T12 addendum (`419fe9e`), same code, model and arms; 480 fitting / 400 held-out trials (by session). [Results, T12 section](../experiments/2026-11-16-f2-e3-llm-grounding/results.md#t12-replication-2026-11-16); aggregates `results/results-t12.json`, `results/summary-t12.json`, log `results/run-t12.log`.
- Fitted: frame T 2.5281, `tau` 0.4742 nats / frame (95 % coverage; about 6x T15), LLM weight 0.5.
- B1 (rescoring + grounding): WER 0.3851 vs A0 0.3885 (diff -0.0034, CI95 [-0.0086, +0.0021]); 15 commits / 8 wrong (0.0200, CP95 upper 0.0390); null 0/300 + 0/300; swapped 0/400; fluent-wrong 4 vs 4. S1 fails, S2-S4 pass: "safe but no gain". C1: S1 and S4 fail.
- Replicated from T15: grounding takes swapped-signal commits 25 / 15 / 23 / 25 (A0-D0) to 0 in every grounded arm; it never changes the top-1 on true signals. Not replicated: the rescoring WER gain. Rewrites add fluent-wrong commits on both sets.
- P15-05 done (both sets vs the criteria); F2/E3 does not pass (T15 S4, T12 S1). Follow-up P15-06 needs a T12 loader. Roadmap P15-05 and north-star F2 result lines; tracker P15-05 done (fragment).

## [2026-11-16] query | P15-06: fluent-wrong bound on T12 (P15-06 done; done-when not met on T12)
- T12 loader in `experiments/2026-11-16-p15-06-halluc-bound/run.py` (`run.py t12 arms`; lazy T12 word decoder, never loaded: 0 base cache misses). Same rules as plan.md. [Results, T12 section](../experiments/2026-11-16-p15-06-halluc-bound/results.md#t12-2026-11-16); aggregates `results/results-t12.json`, `results/summary-t12.json`.
- 400 held-out T12 trials: the joint LTT certifies no grid point in any arm (180 LTT test items; alpha_h 0.01 at delta_h 0.1 needs >= 230 with zero losses). All guards fall back to never commit: 0 commits, fluent-wrong 0, null 0/300 + 0/300, swapped 0/400. B1: H1 fails, H2-H4 pass; utility 0 of 7.
- Fix: an infeasible joint LTT wrote NaN p-values that the sheet JSON refused; `JointLTTResult.to_dict` now writes null (test added).
- Roadmap P15-06 result line; tracker P15-06 done (fragment).

## [2026-11-16] query | P15-02: update hooks in TrustGuard / OnlineTrustPolicy and a ledger record per update (P15-02 done)
- New `fidetype.trust.update_hooks`: `TrustGuardUpdater` runs `GuardedUpdateLoop` for a candidate `TrustGuard` (check block LTT, uniform + shuffled null controls through the commit gate, sign test vs the live guard). Accepted: config swapped into the same guard object, `commit_p` raised to the session threshold if higher, `config_update` audit record. Rejected (also a failed `calibrate`): guard unchanged. `OnlinePolicyUpdater`: swaps the `OnlineTrustPolicy` policy and `commit_floor` only on accept; ACI state kept.
- `GuardedUpdateLoop(ledger=)`, `add_listener`, `reject_proposal`; provenance ledger entry kind `update` (stage proposed / accepted / rejected, `proposal_hash`, `parent_config_id` -> `config_id` chain; `verify` checks the rules). `OnlineTrustPolicy.swap_policy` / `commit_floor` (default -inf: unchanged behaviour). `dropin.py` not changed.
- Replay smoke on the T12 pilot records ([results](../experiments/2026-11-16-p15-02-hooks/results.md)): 15 proposals, 13 accepted, 2 negative controls rejected with the guard unchanged, ledger verifies; 0 phase-C commits (weak decoder; the challenger gate is not exercised on real data). 18 new tests.
- Docs: [quickstart section](../docs/trust-quickstart.md#later-update-the-decoder-safely); [provenance ledger](concepts/provenance-ledger.md) page. Roadmap P15-02 result line; tracker P15-02 done (fragment).

## [2026-11-16] setup | P1-04 modality keys (FEP-0009, RC4 amendment), gap G-13 part b, tracker run stats
- Semconv registry: 8 modality keys from producer evidence (`emg.placement`, `emg.derivation`, `meg.sensor_types`, `implant.array_type`, `implant.array_count`, `implant.features`, `implant.bin_s`, `implant.areas`); new rule MET-11; validator `non_empty_string_list`; 51 keys. `eeg` / `fnirs` stay planned (new open question SC-9). [FEP-0009](../spec/feps/0009-modality-semantic-conventions.md), [registry](../spec/semconv/registry.md).
- Python, TypeScript and Rust validators check the new keys; six adapters write them. Vectors V83 … V87; parity 336 / 336.
- G-13 part b closed (proto option `json_null_list`, schema accepts control `absent: null`, vector C26). Part a left open with options A1 … A3 in RC4 C.2.
- [NTS spec](concepts/nts-spec.md) page, roadmap P1-04 row; tracker P1-04 done; null run stats filled for P15-02, P15-05, P15-06 (fragments).

## [2026-11-16] query | P15-07: public hallucination benchmark (null / scrambled / swapped tracks, fluent-wrong metric; P15-07 done)
- New `fidetype.benchmark.hallucination` (protocol `fidetype.halluc/0.1`): deterministic control inputs (P15-05 / P15-06 recipe, seed 0), `run_tracks` for any decoder + trust policy, fluency modes `llm` (llama-cpp, optional), `llm-table`, `conservative` (deterministic fallback), outcomes with flags only, score card with Clopper-Pearson 95 % intervals, CLI `controls | score | rescore`. Split files (salted hashes) in `src/fidetype/benchmark/splits/halluc-v0.1/`.
- Baselines on T15 (701) and T12 (400) for the P14-03 guard, P15-05 B0 (LLM rescoring) and the P15-06 guard, from the cached decoders (read only): [results](../experiments/2026-11-16-p15-07-halluc-bench/results.md). They reproduce the P15-05 / P15-06 numbers exactly. Null and scrambled: 0 commits everywhere. Swapped: ungrounded systems commit as often as on real input (ratio 1.0); P14-03 guard fails on T12 (25/400). P15-06 guard passes all tracks, never commits.
- CI: `tests/test_halluc_bench.py` re-scores the 12 committed outcomes files. Docs [hallucination-benchmark.md](../docs/hallucination-benchmark.md); [open benchmark](concepts/open-benchmark.md) section; roadmap P15-07 result line; tracker P15-07 done (fragment).

## [2026-11-16] query | P14-05: safe WPM at a certified wrong-commit rate (headline metric; leaderboard column)
- Definition `safe-wpm/0.1` ([docs/safe-wpm.md](../docs/safe-wpm.md)): words per minute of committed, exactly right text; offers and withheld trials give 0 words and cost their neural time; a wrong commit gives 0 words and costs 2.0 s + 0.79 s per character; reported only under a certified CRC / LTT bound (else `not-certified`); `above-alpha` and `vacuous` statuses. Measured trial times where the data have them (B2T '25 speech duration; T15 / T12 trial windows), else the track rate model.
- Code: `fidetype.benchmark.safe_wpm`; scorer adds a `safe_wpm` block to every result (optional truth `neural_s`); CLI `fidetype benchmark safe-wpm`; leaderboard column "Safe WPM @ alpha" with `! ABOVE alpha`; 11 tests.
- Baselines (alpha 0.05, [results](../experiments/2026-11-16-p14-05-safe-wpm/results.md)): B2T published + CRC 13.42, + LTT 12.24; B2T ours + LTT 4.05, + CRC 4.90 marked above alpha (0.062); MEG 0.03; Toronto sEMG 0.58 / 0.27 / 0 (aggregate approximation); T15 M4-12 drop-in 0.00 (2 of 2 commits wrong); T12 drop-in 1.27. No-BCI about 4.1. M4-13: `run.py t15-m4-13` after the decoder finishes.
- Pages: [error metrics](concepts/error-metrics.md), [open benchmark](concepts/open-benchmark.md), [who uses Fidetype](questions/who-uses-fidetype.md); benchmark README metric row. Tracker P14-05 done (fragment).

## [2026-11-16] query | P15-04: online risk control with bandit (shown-only) feedback + scope of the guarantee (P15-04 done)
- New `fidetype.trust.bandit_risk`: `BanditCommitRiskControl` (targets marginal / precision; rules aci / cs / max; forced exploration shown as an OFFER, never a commit), `BanditTrustPolicy`, `NaiveShownOnlyControl` (biased baseline). Exported from `fidetype.trust`; existing functions and defaults unchanged. 13 tests (identity certificates for adversarial streams, audit coverage over 120 seeds incl. an adaptive adversary, naive bias, naive precision controller overshoots, wrapper).
- Guarantees: G1 marginal and G2 precision ACI need only commit labels (valid with shown-only feedback, any sequence); G3 IPW + Bennett / Ville anytime audit per grid threshold (design-based). No new theorem claimed.
- Pre-registered replay ([plan](../experiments/2026-11-16-p15-04-bandit/plan.md), commit d90a49b; [results](../experiments/2026-11-16-p15-04-bandit/results.md)): T12 0.0500 [CP95 0.0308, 0.0762], T15 0.0471 [0.0326, 0.0655], identical to `aci`; audit violations 0 / 200; naive shown-only estimate optimistic by up to 0.235; silent errors not covered (q_notice 0.9: 0.0550 true vs 0.0500 observed); precision target 0.5 not reachable (2-7 commits).
- New page [F1 guarantee scope](questions/f1-guarantee-scope.md); docs/trust-guarantee.md section 11; roadmap P15-04 result line; index; north star link; tracker P15-04 done (fragment).

## [2026-11-16] query | P5-02 completed: adaptive conformal on the drop-in guard, one guarantee sheet per policy, joint precision + fluent-wrong LTT (P5-02 done)
- Adaptive conformal for non-exchangeable streams: the existing ACI / ACI-window / window controllers (`online_risk`) and the P15-04 bandit controller already give the any-sequence long-run bounds. New `fidetype.trust.online_guard` wires them into the drop-in API: `guard.online("aci" | "aci_window" | "window" | "bandit")` returns an `OnlineGuard` (`decide` -> `TrustResult` + ticket, `feedback`, `report`, audit records with an `online` block). Default floor = the offline `commit_p`, so the offline sheet still holds. Synthetic drift test: offline wrong-commit rate > 2 alpha; ACI realised rate <= its certificate, near alpha.
- Guarantee sheet per policy: new `fidetype.trust.guarantee_sheet.PolicySheet`, schema `fidetype.guarantee-sheet/1.0` (types offline_crc, offline_ltt, precision_ltt, joint_fluent_wrong, online_aci, online_aci_window, online_window, bandit). Each states the statement, method, risk, levels (alpha, delta or null), validity kind, calibration size and scope, assumptions, what is NOT guaranteed, null controls and status. Printable text, strict JSON, `save_sheets` / `load_sheets` round trip, CLI `python -m fidetype.trust.guarantee_sheet guard.json`.
- `target_precision` now combines with the P15-06 bound: the precision p-value is a third risk of the same joint Learn then Test (max of three p-values, one ordering split, one fixed-sequence test at min(halluc_delta, precision_delta)). Synthetic coverage test passes.
- Defaults unchanged. 10 new tests; [docs/trust-guarantee.md](../docs/trust-guarantee.md) sections 10-12; [F1 guarantee scope](questions/f1-guarantee-scope.md) section "On the drop-in API"; roadmap P5 deliverable 2 status line; tracker P5-02 done (fragment). Open outside P5-02: a decoder good enough for a non-vacuous precision point (M4-13 rerun, P11).

## [2026-11-16] query | P5-01: per-user trust profiles, drift detection, gated re-calibration (P5-01 done)
- New `fidetype.trust.drift` (`ConformalDriftTest`: smoothed conformal p-values + Simple Jumper martingale; `RiskDriftTest`: betting e-process on the observed loss; `DriftMonitor`; anytime valid by Ville) and `fidetype.trust.personal` (`UserProfile` JSON `fidetype.user-profile/0.1`: HMAC user hash, guard, calibration stats + reference scores, `config_id` history, `consent_ref` placeholder, refuses text keys; `PersonalTrust`: risk alarm tightens to offer-only, every other change through `TrustGuardUpdater.propose_calibration`). Existing code and defaults unchanged; 17 tests.
- Pre-registered experiment ([plan](../experiments/2026-11-16-p5-01-personal/plan.md), commit bec214c; [results](../experiments/2026-11-16-p5-01-personal/results.md)): S1 and R1-R5 pass. T12 frozen decoder: `p_top1` does not drift, guard risk does; drift-triggered re-calibration on the guard risk 384 labels vs daily 768, same 15 commits. Open: scale changes not detected; guard-risk test not wired into `PersonalTrust`; weak decoder.
- Pages: [trust personalisation](concepts/trust-personalisation.md), [docs](../docs/trust-personalisation.md); roadmap P5 deliverable 1 status; index; tracker P5-01 done (fragment).

## [2026-11-16] query | P6-01: benchmark tracks v0.2 + licence-clean fixed splits (P6-01 done)
- New `fidetype.benchmark.tracks`: 7 tracks (`b2t25-t15`, `b2t24-t12`, `willett-hw`, `toronto-semg`, `kt-semg` with CC0 / CC BY data; `spanishbcbl-meg`, `emg2qwerty` research-only, NC licences flagged). Each track: task, metrics (CER / WER, eWPM, safe WPM @ 0.05, wrong-commit), required controls, licence + attribution, split rule, loader via the adapters.
- Split files `src/fidetype/benchmark/splits/tracks-v0.2/`: salted hashes only (id, split, group, fingerprint of truth / size); no text, signals or plain ids. `verify` (also `python -m fidetype.benchmark verify`) checks a local copy; `select` maps a split to local data. Verify OK on all 7 local copies; the 3 v0.1-equivalent tracks hash to the same splits (0 mismatches).
- Side jobs ([results](../experiments/2026-11-16-p6-01-tracks/results.md), CPU): Toronto safe WPM exact per trial with participant CI (calib CRC 0.55 [0.28, 0.86], xsession 0.25 [0.06, 0.46]); null-commit audits at the CRC / LTT thresholds: B2T ours and MEG entries now pass all controls (0/300 uniform, 0/637 zeros MEG); B2T published null pass (CER controls stay missing). Board rebuilt, not published.
- Docs [benchmark-tracks.md](../docs/benchmark-tracks.md), benchmark/README, docs/safe-wpm.md Toronto rows; [open benchmark](concepts/open-benchmark.md) section "Tracks v0.2"; index; tracker P6-01 done (fragment). 31 tests. Open: scorer + baselines for the 4 new tracks (P6-02).

## [2026-11-16] query | G3 audit review (bandit IPW anytime bound)
- Independent review of the (G3) audit in `fidetype.trust.bandit_risk`: proof, code, tests, scope page, docs 11.2. Verdict: sound with fixes. Bennett supermartingale, filtration, union bound over 101 x 12 and code match, in decision order with complete feedback.
- H1 (high): audit sums update at `observe`; explored offers that are fed back late or never are missing, so the anytime bound can fail (Monte Carlo: never-fed-back offers, failure rate 1.00). M1: default `seed=0` makes coins a fixed public sequence. M2: the coverage test still passes with half the slack and its adversary does not depend on coins. L1-L5: proof-sketch wording, floor rows, docs assumptions, exploring s = -inf items, optional tighter V.
- Pages: new [G3 audit review](questions/g3-audit-review.md); link from [F1 guarantee scope](questions/f1-guarantee-scope.md); index. No library code changed.

## [2026-11-16] query | Open gaps registered as roadmap items (user: "make sure we do indeed fix the gap later")
- New page [open gaps](questions/open-gaps.md): 15 open gaps, each with a new id, status, follow-up of, depends on and source commit. Linked from the index, the roadmap and HANDOFF.
- Convention: new numbered ids that continue each phase (P1-14, P1-15, P4-09, P5-08 … P5-11, P14-10, P15-13 … P15-19); "follow-up of" names the extended item. No existing item moved, renumbered or removed.
- Roadmap: an "Open-gap items (added 2026-11-16)" block at the end of P1, P4, P5, P14 and P15; rows in the P14 and P15 tables; P6 status line for P6-01 (1d4ff8c). Tracker: 15 new tasks (P1-15 externally_blocked, the rest todo).
- Closed: gap 10 (target_precision + hallucination bound) by P5-02, 3dc84bf. Partly closed: gap 8 (Toronto safe WPM, null-commit audits) by P6-01, 1d4ff8c, the rest is P14-10 with P6-02; gap 6 review done (g3-audit-review, 4cd9cb5), its fixes stay open as P15-17. Added gap 15 (online guards via the drop-in API, P5-11).
- Tracker: null run stats filled for P14-05 (1413.799 s, 249,419 tokens, 106 tools) and P5-01 (1371.878 s, 253,739 tokens, 86 tools).

## [2026-11-16] lint | G3 audit review fixes applied (P15-17)
- H1: bandit audit now counts every decided item at decide time (provisional "wrong" label until feedback); late or never-returned feedback keeps G3 valid. M1: default `seed=None`. L4: s = −inf items never explored. L2: floored audit rows marked. L1/L3: docs, scope page, sheet assumptions. Commit 98daec3.
- Tests: K = J = 1 power test (catches half slack), coin-adaptive adversary, `rule="cs"`, delayed and never-returned feedback, naive negative control. Full suite 1174 passed, 11 skipped.
- P15-04 replay rerun: only exploration counts drop (L4); all rates and bounds unchanged. Pages: [G3 audit review](questions/g3-audit-review.md) "Fixes applied", [F1 guarantee scope](questions/f1-guarantee-scope.md).

## [2026-11-16] setup | P1-14 + P4-09 done (G-13 part a, BrainFlow vendor keys); P15-17 closed
- P1-14 (commit `18713f9`): RC4 amendment 2 applies option A2 of C.2 (FRM-2). A dense frame MAY carry sparse keys; the dense form wins; each present sparse key keeps its type (GEN-11). The three SDK validators (JSONL readers and streaming validators) refuse a wrong type; the schema already typed the keys. Vectors V88 (accept), V89-V92 (reject); 341 in all. Parity 341/341 and 27,497 fuzz mutants (seeds 1-3, `--n 30`); schema 210/210. G-13 closed. Pages: [NTS spec](concepts/nts-spec.md).
- P4-09 (commit `18713f9`): the BrainFlow bridge writes `brainflow.board_id` / `brainflow.board_name` (vendor namespace, MET-3), not `device.*`. The registry evidence rule (SC-1, SC-9) does not support a registry key: the id has a meaning only inside BrainFlow. ExG maps `device.modality` to `other`. Pages: [LSL input](concepts/lsl-input.md), [BrainFlow](entities/brainflow.md); docs/semconv.md.
- P15-17 marked done (fixes `98daec3`, `2e4e38d`; L5 kept as a limit). [Open gaps](questions/open-gaps.md) closed table, roadmap status lines, tracker (fragments).

## [2026-11-16] setup | P6-02 done: submission format v0.2 + one-command scorer + baselines on 4 new tracks
- New `fidetype.benchmark.scorecard` and [docs/benchmark-submission.md](../docs/benchmark-submission.md): unit rows keyed by the salted split hashes (or NTS streams), required shuffled / zeros control runs, local truth checked against the split fingerprints; `python -m fidetype.benchmark check | truth | score <track> ...`. Exit 0 only if all three controls pass.
- Baselines ([results](../experiments/2026-11-16-p6-02-scorer/results.md), cards in `benchmark/results/v0.2/`): T12 v2 + guard safe WPM 0.48 certified; Willett (81/254), KT-sEMG, emg2qwerty (research only) vacuous. Always-commit entries fail null-commit. Board rebuilt, not published.
- [Open benchmark](concepts/open-benchmark.md) gains a P6-02 section. Open gap 8: scorer part and 4 of 5 tracks closed; P11-01 open.

## [2026-11-17] setup | P5-09, P5-10, P5-11 done (gaps 11, 12, 15 closed); new gap 19 (P5-12)
- P5-09: opt-in `ConformalDriftTest(spread=True)` (bets on `|2p - 1|`); plan `3def17e` before the run; results `9277177`: false alarms 0.007 / 0.040 (levels 0.01 / 0.05), sd 1 -> 2 and 1 -> 0.5 detected 200 / 200, T12 permutation null pass; S3 small-shift margin missed (-0.25 sd 0.445 vs 0.61) -> new gap P5-12. [Results](../experiments/2026-11-16-p5-09-drift-spread/results.md).
- P5-10: opt-in `PersonalTrust(guard_risk_test=True)`; `calibration_stats` writes `reference_guard_risk`; defaults unchanged (CHANGELOG, docs 4.1). P5-01 replay reproduced exactly; guard-risk alarms through `PersonalTrust` at items 697, 1,794, 2,159, 6,647 (= A2g). [Note](../experiments/2026-11-16-p5-01-personal/results.md#p5-10-guard-risk-test-through-personaltrust-2026-11-16).
- P5-11: `guard.online(...)` reproduces P15-04 on T12 / T15 exactly with `floor=False` (item-level scores equal); explained differences: default floor, no exploration coins (policy offers), window warm start. Dated note in the P15-04 results. [Results](../experiments/2026-11-16-p5-11-online-replay/results.md).
- Pages: roadmap (statuses, new P5-12), open-gaps (3 closed, gap 19 open), concept [trust personalisation](concepts/trust-personalisation.md), tracker.

## [2026-11-17] setup | P14-04 + P4-02 done: one-command live decode (`fidetype live`)
- New `fidetype.live` ([docs](../docs/live-decode.md), [results](../experiments/2026-11-16-p14-04-live/results.md)): sources synthetic / BrainFlow (bridge code in-process; OpenBCI via board ids, untested) / LSL (raw signal + `keypress` / `segment_end` markers); key windows -> KT-sEMG reference model with causal z-score -> key beam search -> drop-in trust guard (n-best) -> one line per decision + NTS (trust-ready, provenance PASS).
- Assets: `builtin:synthetic-keys` (own synthetic signal, JSON weights; held-out 126 commits / 6 wrong of 200 = 0.030 at alpha 0.05; null 0 commits). KT-sEMG (CC BY 4.0) model + guard made locally by `train-kt`; `replay-kt` over LSL on test run28: 22 offers, 0 commits (key acc 0.248, weak). BrainFlow Synthetic board: 0 commits.
- Latency added per window p50 0.22-0.65 ms; per decision p50 1.4-2.5 ms. Quickstart sections 2-4: 107.5 s.
- Tests `tests/test_live.py` (17); CI job `live` with [lsl,brainflow]. Full suite 1209 passed, 11 skipped.
- Pages: roadmap (P4-02, P14-04 status; new items P4-10, P4-11, P14-11), [open gaps](questions/open-gaps.md) 16-18, [who uses Fidetype](questions/who-uses-fidetype.md) row 5, [LSL input](concepts/lsl-input.md), [BrainFlow](entities/brainflow.md); docs/README; tracker (fragments).

## [2026-11-17] setup | P7-01 done: conformance kit + `nts-conform` CLI
- New kit `spec/conformance/kit/`: 31 synthetic example files over every NTS 1.0 RC4 wire form (JSON Lines streams and decision logs for text / intent / control, NPZ, LSL and WebSocket captures). Verdict, rule ids and failing / warning checks per file; `kit.json` index; one vector-format `manifest.json` per profile; `rule-map.json` (check id -> rule ids from RC4 Appendix C.1).
- New console script `nts-conform` (`check`: per-rule report with location, JSON report, exit 0/1/2, stdin; `kit`: reference run or an external validator via `--cmd` / `--impl` / `--verdicts`; `list`, `build`, `rules`). Code: `fidetype.conformance.kit`, `.rules`, `.nts_conform`.
- Parity: Python = TypeScript = Rust on 31/31 kit files; schema parity 0 mismatches (new reject class `semconv`). Kit runs in `npm run ci`, `cargo test`, CI jobs `rust`, `typescript-parity`, `rust-parity`, `packaging`.
- Pages: [docs/conformance.md](../docs/conformance.md) (kit section), [conformance suite](concepts/conformance-suite.md), [roadmap P7](questions/roadmap-standard.md#p7-conformance--certification), [open gaps](questions/open-gaps.md).
- New gap 20 = P1-16: MET-11 has no Appendix C.1 row and no modality-match check.

## [2026-11-17] setup | P4-11, P4-10, P14-11 done (gaps 16, 17, 18 closed); new gaps 21 (P4-12), 22 (P4-13)
- P4-11 (commit `c3834c2`): `fidetype live --source lsl` reconnects with the `fidetype.adapters.lsl` reconnect code (new opt-in backoff), drops the cut segment and the first segment after a gap, writes `lsl_status` `gap_abort` with the LSL-G3 fields. [docs](../docs/live-decode.md#4-lsl-streams).
- P4-10 (pre-registered in `c3834c2`, results `de7f84e`): `--timing detect` with causal onset detectors ([results](../experiments/2026-11-17-p4-10-onset/results.md)). KT-sEMG test runs ±50 ms: linear F1 0.588 (H1 >= 0.70 failed), envelope 0.461; effective key accuracy 0.84x oracle; 0 commits.
- P14-11 (`c3834c2`): CI job `live-kt` replays KT-sEMG run3 (CC BY 4.0, SHA-256 pinned, cached) over pylsl and validates the NTS. First run PASS.
- Pages: [roadmap](questions/roadmap-standard.md) (P4-10, P4-11, P14-11 status; new P4-12, P4-13), [open gaps](questions/open-gaps.md), tracker.

## [2026-11-17] setup | P7-02 + P1-16 done: conformance levels, self-certification list, MET-11 check (gap 20 closed); new gaps 23 (P7-05), 24 (P7-06)
- Commit `ce7e085`. NTS 1.0 RC4 amendment 3 ([spec](../spec/nts-1.0-rc4.md#96-implementation-levels-nts-core-nts-full-nts-trust-ready-amendment-3) 1.6, 9.2, 9.6, 9.7, C.1): implementation levels NTS Core, NTS Full, NTS Trust-ready (cumulative; producer by `nts-conform check`, consumer by `nts-conform kit`; bindings by their kit entries); rule ids CNF-2 … CNF-8; generated [`levels.json`](../spec/conformance/levels.json).
- `nts-conform`: stream level per file, producer / consumer level, `--claim`, `--binding`, `--require-level`, `{level}` in `--cmd`; sub-commands `levels`, `certified`. Finer rule mapping (`refine` in `rule-map.json`). Kit 0.2.0: 36 files (K32 MET-11 warning, K33-K36 stream levels).
- Self-certification list [`certified.json`](../spec/conformance/certified.json) with evidence: Python / TypeScript / Rust SDKs = consumers at NTS Trust-ready; text n-best adapter = producer at NTS Trust-ready; 7 frame adapters = producers at NTS Core. Pull-request process: [docs/conformance.md](../docs/conformance.md#self-certification).
- P1-16: advisory `NTS-MODALITY-MATCH` in all three SDKs; the v0.1 summaries return `warnings` and `level`, so the runners compare the warning (V93-V96, kit K32). MET-11 has its C.1 row; every RC4 rule id is traced.
- Parity: Python = TypeScript = Rust on 345 vectors, 36 kit entries, 27,767 fuzz mutants; schema 213/213 one-line verdicts.
- Pages: [conformance suite](concepts/conformance-suite.md#implementation-levels-and-self-certification-p7-02), [NTS spec](concepts/nts-spec.md), [roadmap](questions/roadmap-standard.md) (P1-16, P7 status, new P7-05, P7-06), [open gaps](questions/open-gaps.md), index, tracker.

## [2026-11-17] setup | P6-08 done: v0.2 entries for b2t25-t15, toronto-semg, spanishbcbl-meg (gap 31 closed); P6-02 follow-up gaps 25-30
- Commit `b9fa645` ([results](../experiments/2026-11-17-p6-02b-v02-entries/results.md)): the v0.1 pipelines rerun in the v0.2 format (same decoders, fits, seeds, thresholds) and scored by `python -m fidetype.benchmark score`. 21 entries; CER, WER, wrong-commit, commit rate and safe WPM equal v0.1 on all of them (commit scores equal the committed per-trial items). eWPM 0.04-1.86 lower: one decision per unit and measured B2T speech time.
- Controls now per unit: B2T ours pass / pass; B2T published fail / fail (text-only decoder: the text does not depend on the input); MEG (research only) and Toronto pass at input level.
- New partial entry b2t25-t15 M4-12 + drop-in guard: 103 of 816 units. The decoder train partition holds about 368 track test trials and val_select 106 (removed from the calibration), so only val_eval trials are scored. CER 0.204, 0 commits (vacuous). M4-13 entry: one command `run.py t15-m4-13 score-m4-13 table` when its outputs exist (not run).
- Gaps from the P6-02 report registered: 25 = P6-05 (KT-sEMG cal too small for LTT), 26 = P14-12 (Willett word LM, 81/254 coverage), 27 = P14-13 (EMG baselines without oracle timing), 28 = P6-06 (input-level T12 / Willett controls), 29 = P14-14 (T12 safe WPM 0.48 vs no-BCI 4.00), 30 = P6-07 (rule for partial entries). Gap 8 (P14-10) partly closed by `5133e04`; only P11-01 is left.
- Tracker: run stats filled for P1-14, P15-17 (G3 review + fix), P6-01, P5-02 and the gap-registration run (new task R-25).
- Pages: [roadmap](questions/roadmap-standard.md) (P6 status, P6-05 ... P6-08, P14-10, P14-12 ... P14-14), [open gaps](questions/open-gaps.md), tracker. Board rebuilt, not published.

## [2026-11-17] query | T15 split audit: decoder train / calibration / evaluation overlap; new gaps 32-35
- New page [T15 split audit](questions/t15-split-audit.md). Scripts and counts (no text): `experiments/2026-11-17-t15-split-audit/` (match.py, audit.py, results/*.json). Per-trial hashed match table local only (`derived/t15-split-audit/`).
- Matched the 1,718 `t15_copyTask.pkl` trials to the B2T '25 HDF5 trials by (date, sentence, frame count). Track test (816) vs M4 partitions: train 366 (up to 368), val_select 102 (up to 106), val_eval 98 (up to 103), HDF5 test 109, unmatched 141.
- Every M4-x result (M4-01/02, M4-12, M2-19, P14-03, P14-05, P15-05/06/07, P5-02, P15-04, P5-11, demo, M4-13 eval and reruns) scores `val_eval`: 0 of 701 log-prob keys on a train or val_select trial. P6-08 partial entry: 103 units, 0 in train or val_select. B2T ours / published cards: clean (tune and calibration inside `cal`). Pre-registered M4-13 reruns: not affected (disclosure note proposed, not applied).
- Indirect overlap: the 3 word-decoder settings were tuned on 400 `cal` trials; the Paper 1 re-splits (R3, R4, M2-18 / M3-01/02 re-split tables) put 179-224 of them in each test set of 818; 16 are `val_eval` trials.
- New gaps: 32 = P6-09 (full-coverage M4-x entry without overlap), 33 = P6-10 (overlap check in the benchmark), 34 = P15-20 (halluc-v0.1 T15 index rule), 35 = P14-15 (re-tune word-decoder settings without evaluation trials). Pages: [roadmap](questions/roadmap-standard.md), [open gaps](questions/open-gaps.md), index, tracker.

## [2026-11-17] setup | P7-06 done: binding producers in the self-certification list (gap 24 closed); new gap 36 (P14-16)
- Commit `f6a2024`. New `nts-conform capture`: `--lsl QUERY` (frames + events streams, or a decisions stream), `--ws ws://HOST:PORT/nts` (recording server), `--ws ws://HOST:PORT/decisions` (subscriber); `--received` writes the consumer's view (NTS stream or decision log). Privacy: no host name, uid, address or token in a capture.
- `fidetype.conformance.binding_producers` captures our own outlets on loopback (synthetic ctc-logits stream, two utterances, about 6 s): `replay_to_lsl` + `DecisionOutlet`; `replay_to_ws` + `WSServer` `/decisions`.
- [`certified.json`](../spec/conformance/certified.json): `binding-lsl` (NTS Trust-ready, text, nts-lsl/0.1) and `binding-ws` (NTS Trust-ready, text, nts-ws/0.1); 13 entries. CI job `live`: new step "Binding producer captures (P7-06)".
- Tracker: run stats filled for P14-04, P7-01, P5-09 (shared with P5-10, P5-11), P6-02, P6-08 (P6-02b run), P4-10 (shared with P4-11, P14-11).
- New gap 36 = P14-16: `fidetype live` has no LSL / WebSocket outlet.
- Pages: [conformance suite](concepts/conformance-suite.md#binding-producers-and-nts-conform-capture-p7-06), [roadmap](questions/roadmap-standard.md) (P7-06, P14-16), [open gaps](questions/open-gaps.md), [docs](../docs/conformance.md#record-a-capture-from-a-live-producer-lsl-websocket).

## [2026-11-17] setup | P3-04 done: collector pipeline integration test + latency budget; P7-05 done (gap 23 closed); new gaps 37-41
- Commit `2298e3e`. One TOML file runs a real collector: receiver (WebSocket `/nts`, file, LSL) → `validate` (stream level provenance) → `segment` (new segmenter) → `guard` (new: drop-in guard from a per-user profile, `guard.online("aci")`, passthrough) → `jsonl` NTS stream + decision log + `os_text` stub (new; types only final COMMITs) + WebSocket `/decisions`. `python -m fidetype.collector.bench`; test file `tests/test_collector_pipeline.py`.
- Every run reaches producer level NTS Trust-ready (`nts-conform`, claim text). Latency (new `[service] latency = true`; stages receive / processors / exporters / pipeline / added / e2e), 50 Hz synthetic frames, 12 segments, p95 added: implant-speech 1.1-1.3 ms, emg-key 1.2-2.3 ms (WebSocket, file, LSL): far below the 50 ms budget. implant-logits (the guard's built-in CTC beam search inside the collector): 104-108 ms, reported, not gated.
- CI job `collector`: pipeline tests with the `lsl` extra (gate p95 added < 50 ms x `FIDETYPE_LATENCY_TOLERANCE`, default 1.0), bench report, kit run. No copy of the live runner: the guard processor uses `TrustGuard` and `nbest_of_frames`.
- P7-05: `fidetype-collector consume` (file receiver, now with NPZ, + `validate` at a stream level) reaches consumer level NTS Trust-ready on the kit for `text` (28/36; intent, control and captures not supported); `certified.json` lists `fidetype-collector`.
- Inventory of P3-01 / P3-02 / P3-03 in the tracker notes; all three stay in progress (missing: gRPC, YAML decision, LM rescoring, rate limiter, `meta` privacy filter, real OS input backends, HID bridge, Arrow / Parquet).
- New gaps: 37 = P3-06 (logits guard inside the budget), 38 = P3-07 (LSL receive stamps), 39 = P3-08 (B2T '25 replay through the collector), 40 = P3-09 (YAML: roadmap vs FEP-0006, user decision), 41 = P7-07 (collector consumer for intent, control and captures).
- Pages: [collector](concepts/collector.md), [roadmap](questions/roadmap-standard.md) (P3 status, P3-06 ... P3-09, P7-05, P7-07), [open gaps](questions/open-gaps.md), [docs](../docs/collector.md#integration-test-and-latency-budget), tracker.

## [2026-11-17] setup | P14-16 done: `fidetype live --publish` over LSL and WebSocket (gap 36 closed); new gap 42 (P14-17)
- Commit `2fd39fc`. New option `fidetype live --publish TARGET` (repeatable): `lsl` / `lsl:NAME` (frames stream `NAME`, events stream `NAME.events`, decisions stream `NAME.decisions`), `ws://HOST:PORT/nts` (send to a server), `ws://HOST:PORT/decisions` (serve the decisions). `--publish-wait S`, `--publish-linger S`. Code: `src/fidetype/live/publish.py`.
- No new outlet code: `replay_to_lsl` now uses a new `NTSOutlet` class (the same outlets, cut out of the function); `DecisionOutlet`, `WSProducer`, `WSServer` + `OutputHub` reused.
- `trust_decision` events go only on the decisions channel. FEP-0001 section 3 r4 forbids them in an input stream; the first capture failed on this (FEP1-TD-INPUT).
- Evidence: `python -m fidetype.conformance.binding_producers --target live-lsl --target live-ws` runs the CLI (synthetic typist, 4 utterances) in a child process on loopback, about 7 s; both reach NTS Trust-ready with nts-lsl/0.1 and nts-ws/0.1. [`certified.json`](../spec/conformance/certified.json): `fidetype-live-lsl`, `fidetype-live-ws` (16 entries). CI job `live`: new step. Tests: `tests/test_live_publish.py`.
- New gap 42 = P14-17: the `--out` file of `fidetype live` holds `trust_decision` events, so `nts-conform check` gives it no producer level.
- Tracker: run stats filled for R-26 (T15 split audit) and P7-02 (shared with P1-16).
- Pages: [roadmap](questions/roadmap-standard.md) (P14-16, P14-17), [open gaps](questions/open-gaps.md), [docs](../docs/live-decode.md#8a-publish-over-a-binding---publish), [conformance docs](../docs/conformance.md), tracker.

## [2026-11-17] setup | P14-15 done (no effect on re-split rows) and P15-20 done; gaps 34, 35 closed; new gaps 44, 45
- P14-15 (pre-registered, `fc8478c`): word-decoder grid re-tuned inside the fit-A of all 200 Paper 1 re-splits and on the 400 tune trials without M4 `val_eval` (and `val_select`) trials. 35 / 200 splits change (28 exact WER ties); rebuilt tables move 0 / 80 primary metrics by their CI half-width -> no effect. T2a picks edit penalty 8 (WER tie); T2b unchanged. [Results](../experiments/2026-11-17-p14-15-retune/results.md).
- Notes added to R3 repeated-splits, R4 split-tables, M4-12, M4-01/02 results pages and to the [T15 split audit](questions/t15-split-audit.md) (also a correction: the published gate uses our word n-best).
- P15-20 (`645dd1b`): halluc-v0.1 T15 split states i = val_eval position (HDF5 val index 2i + 1); `ids_from_rule` + test.
- New gaps 44 = P14-18, 45 = P14-19 in [open gaps](questions/open-gaps.md) and the [roadmap](questions/roadmap-standard.md).

## [2026-11-17] setup | P14-17 done: `fidetype live --out` without trust decisions, decision log `--decisions-out` (gap 42 closed); new gap 46 (P14-20)
- Commit `9de7e61, 1145f2e`. `fidetype live --out S.jsonl` writes a pure NTS input stream. The trust decisions go to a FEP-0001 decision log: new option `--decisions-out FILE`, default `S.decisions.jsonl`, `none` = off. `nts-conform check` on both files gives NTS Trust-ready. Breaking change (0.x), noted in the CHANGELOG.
- Validator disagreement found: `fidetype validate` (the v0.1 suite) read a `trust_decision` line as an unknown event type and ignored it (spec 6.2 rule 5). Only the opt-in `fep-0001` profile tested rule TD-4 (`FEP1-TD-INPUT`); `nts-conform check` runs it, `fidetype validate` does not. The same gap was in `fidetype-ts validate` and `fidetype-rs validate`.
- Fix: new core check `NTS-TD-INPUT` in the v0.1 suite of all three SDKs (`RawStream.td_lines` / `tdLines`), vector V97 (v0.1: 97 vectors, 346 in all), NTS 1.0 RC4 amendment 4 (C.1 row TD-4 names both checks). Cross-check: Python = TypeScript = Rust on every vector.
- `fidetype.live.publish.EventTee` splits the lines (stream file / decision log / publishers); `make_writer(path, ..., decisions=PATH)` does the same for library use. CI replay P14-11 (`tools/ci/kt_lsl_replay.py`) runs `nts-conform check --require-level trust-ready` on both files. `certified.json`: new producer entry `fidetype-live-file`.
- Follow-up `1145f2e`: the first CI run of the new replay failed (live-kt). `nts-conform` runs FEP-0001, and it found a `segment_end` t a fraction before the last frame t (202.31685470750003 < 202.316854708; the writer rounds frame t to 9 decimals; SEG rule 5). `LiveDecoder` now clamps `segment_end` t to the written frame t. Regression test added.
- New gap 46 = P14-20: the streaming validators (`StreamingTrustLayer.push`, TypeScript / Rust `StreamValidator`) still ignore a `trust_decision` in a live input stream.
- Tracker: P14-16 run stats filled (1501 s, 224,996 tokens, 106 tool uses).
- Pages: [roadmap](questions/roadmap-standard.md) (P14-17, P14-20), [open gaps](questions/open-gaps.md), [live decode docs](../docs/live-decode.md#8-what-the-nts-file-holds), [conformance docs](../docs/conformance.md), tracker.

## [2026-11-17] setup | P7-07, P3-07, P3-08 done: collector consumer on the whole kit, LSL receive stamps, B2T '25 replay through the collector (gaps 41, 38, 39 closed); new gap 43 (P3-10)
- Code commit `2984990`; P3-08 results with the records commit.
- P7-07: `validate` runs the FEP-0003 / FEP-0005 rule functions of `fidetype.conformance.profiles` (bounded windows). `fidetype-collector consume` replays LSL captures into the `lsl` receiver and WebSocket captures into the `websocket` receiver's ingest core, and runs the reference binding consumer. Kit 36/36; consumer level NTS Trust-ready for text, intent, control with both bindings; `certified.json` entry and CI step updated.
- P3-07: LSL receive stamp `_fidetype_t_recv` (pull time). The merge window is most of the LSL latency: p95 61.3 ms at 0.05 s (was 1.1 ms without the wait). `LSLEventSource.poll` waits at most until the merge deadline; bench window 0.02 s: p95 26.8 / 22.9 ms. Old and new numbers in [collector docs](../docs/collector.md#lsl-input-receive-stamps-heartbeat-and-merge-window). New gap 43 = P3-10.
- P3-08: 120 T15 `val_eval` trials at real time over WebSocket; n-best guard calibrated on `val_select` (null controls pass); p95 added 2.43 ms (budget 50 ms), producer level NTS Trust-ready, 120 OFFER, 0 COMMIT ([results](../experiments/2026-11-17-p3-08-b2t25-collector-replay/results.md)).
- Tracker: P7-06 run stats filled (1787 s, 258,657 tokens, 96 tool uses).
- Pages: [roadmap](questions/roadmap-standard.md) (P3-07, P3-08, P7-07, P3-10), [open gaps](questions/open-gaps.md), [collector concept](concepts/collector.md).

## [2026-11-17] setup | P3-10 and P14-20 done: LSL heartbeat and equal-time order; TD-14 in the streaming validators (gaps 43, 46 closed; NTS 1.0 RC4 amendment 5)
- P3-10: new binding rules LSL-C7 (an empty events-stream sample is a heartbeat; it moves the events watermark) and LSL-C8 (at equal times the frame goes first). `NTSOutlet` sends a heartbeat after each frame and stamps markers with the previous frame's time. At the receiver default window (0.05 s) the collector's LSL p95 added latency is 1.07 ms for implant-speech (was 60.4 ms) and 2.89 ms for emg-key. Vectors L36, L37 in all three SDKs. Binding version unchanged.
- P14-20: rule TD-14: an event-by-event consumer refuses a `trust_decision` inside an input stream (ignored after `end`). Python `StreamingTrustLayer`, TypeScript / Rust `StreamValidator` and the collector `validate` processor agree on the streaming cases S01-S06.
- Code commit `c241726`. Tracker: P14-17 run stats filled (2386 s, 324,608 tokens, 61 tool uses).
- Pages: [roadmap](questions/roadmap-standard.md) (P3-10, P14-20), [open gaps](questions/open-gaps.md), [LSL input](concepts/lsl-input.md). No new gap.

## [2026-11-17] query | M4-13 done: long causal decoder run reaches PER 0.1210 (published 0.101); trust layer now useful
- Plan pre-declared (`01cea4b`): M4-12 recipe, dedicated L 0, causal smoothing, 115,000 steps x 64 (6.97 M trial passes), cosine 5e-3 -> 1e-4. 4-days-per-batch sampling smoke-tested (5.4-6.0 s per step vs 1.33-1.42): not used.
- val_eval (701): greedy PER 0.1210 (M4-12 0.2574), WER 0.1880, sentence exact 0.365. "Close" (<= 0.151): yes. val_select 0.1392 / 0.1252 / 0.1211 / 0.1204 at 25 / 50 / 75 / 100 %.
- Trust, M2-19 config with the M2-18 commit gate (not refitted): 91 commits, 11 wrong (0.0157, CP95 upper 0.0279), eWPM 9.94 (gaze 4.02, always commit 9.90 with 63 % wrong). Controls with the gate: uniform 0/300, frame-shuffled 0/300.
- 2026-11-15 decision in [streaming trust layer](concepts/streaming-trust-layer.md): every trust re-tune enables the commit gate and passes both null controls.
- Pages: [lookahead vs accuracy and latency](questions/lookahead-latency-accuracy.md) (new M4-13 section), [index](index.md). Experiment: [results](../experiments/2026-11-15-m4-13-long-train/results.md).

## [2026-11-17] query | P14-18 / P14-19: word-setting follow-ups (gaps 44, 45 closed)
- Pre-registration `3d07cb4` before any run; one hidden CPU queue 03:50-07:28 (4 threads). Reference runs reproduce every committed M4-12, M4-01/02 and P14-03 number; rebuild code-path checks pass.
- P14-18: with edit penalty 8, 14 of 166 M4 metrics move by their CI half-width, all in favour of edit 8 (M4-12 1/90; M4-01/02 11/72; P14-03 2 wrong commits -> 0). The committed M4 rows are not optimistic. New gap 50 (P14-21).
- P14-19: re-split tables (published gate, guard off; 35 rebuilt splits) no effect (0/240). Forward-chain prefix 0 with edit 8: 9 plug-in rows of "ours" change by their half-width; no day keeps a CP lower bound above alpha; LTT max V3 ours 2/13 -> 1/13, published 1/13 -> 0/13. Downstream: A2 day 34, two formal effects. New gap 51 (P14-22).
- Pages: [T15 split audit](questions/t15-split-audit.md), [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md) (P14-18, P14-19, P14-21, P14-22). Correction notes on 7 results pages and `papers/paper1/correction-2026-11-17-p14-19.md`; no-effect notes on 6. Experiment: [results](../experiments/2026-11-17-p14-18-19-followups/results.md).

## [2026-11-17] setup | P5-03 and P5-04 done: provenance lineage + licence flags; consent refs, privacy processor, deletion; neural-data law table; new gaps 47, 48, 49
- P5-03 (inventory): the M2-09 ledger had the hash chain, `update` entries, `verify`, `report` and an in-memory anchor. Missing: licence flags, lineage from data to weights to calibration to output, a lineage query, an anchor CLI. Built: `fidetype.trust.licence` (SPDX normalisation, flags, product policies `project` / `commercial`); entry kinds `source` and `artifact` (`record_track_source` takes the licence from the benchmark tracks); contexts with `lineage`; each decision carries `research_only` / `commercial_ok` / `product_ok`; a product artifact with NC inputs is refused; `verify` recomputes every flag; `LedgerView.lineage`, `lineage_report`, `record_lineage_spec`; CLI `lineage`, `anchor`, `verify --anchor`; Collector `ledger.lineage`.
- Exit criterion met: B2T '25 subset replay (203 fit / 68 replay trials, CPU, 57 s): full lineage of one committed word, 8 entries (3 sources -> 3 artifacts -> context -> decision), verify PASS; product LM from Tatoeba (CC BY 2.0 FR) refused under the project rule ([experiment](../experiments/2026-11-17-p5-03-lineage/results.md)).
- P5-04: `fidetype.trust.privacy` (`check_consent_ref`, `ConsentRecord`, `PrivacyPolicy` + `DEFAULT_POLICY`, `delete_profile`, `erase` with a receipt); Collector processor `privacy` (keep / drop / hash per `meta` key, PII scan, text drop or HMAC; order check against the trust step); ledger redaction with tombstones under the new default hash rule `salted-body` (old `v0` ledgers still verify); `UserProfile` checks `consent_ref`.
- [Neural-data law table](questions/neural-data-law.md) (not legal advice): instruments checked on the web with P / S / U marks. New finds against the roadmap list: California AB 1883 (workplace, 2026), SB 44 failed, Vermont Acts 101 and 145, Delaware HB 380 verified, UNESCO Recommendation adopted 11 Nov 2025, MIND Act still a bill. Contradiction kept: SB 1223 date (landscape "1 Jan 2026" vs statute 1 Jan 2025).
- New gaps 47 = P5-13 (licence keys in NTS and `trust_decision`, FEP), 48 = P5-14 (signed anchor), 49 = P5-15 (erasure in Collector output files).
- Full pytest: 1374 passed, 11 skipped. Tracker: P3-10 / P14-20 and P7-07 / P3-07 / P3-08 run stats filled.
- Pages: [roadmap](questions/roadmap-standard.md) (P5 deliverables 3-5, exit criterion, P5-13 … P5-15), [open gaps](questions/open-gaps.md), [provenance ledger](concepts/provenance-ledger.md), [landscape](sources/neural-input-landscape-2026.md), [index](index.md); docs [provenance and privacy](../docs/provenance-and-privacy.md), [collector](../docs/collector.md).

## [2026-11-17] setup | Collector decisions: TOML/JSON config (gap 40 = P3-09 closed); Python for collector v1
- The user delegated both decisions to the orchestrator. Record: [collector decisions 2026-11](questions/collector-decisions-2026-11.md).
- Config format: TOML/JSON, as FEP-0006 section 6 says. No YAML. Reasons: a deliberate spec decision; TOML has explicit types (no YAML "Norway problem", no octal / bool coercion); `tomllib` is in the standard library; JSON covers machine-written configs.
- Collector v1 language: Python. The collector, trust layer, adapters and tests exist in Python and meet the latency budget (p95 added about 1–3 ms vs 50 ms). A Rust core can come later for embedded / on-device use (P5-05) if a measured need appears.
- Pages: [roadmap](questions/roadmap-standard.md) (P3 goal, language line, dated decision note, exit criterion, P3 status, P3-09 `done`; edited in place, no item moved), [open gaps](questions/open-gaps.md) (gap 40 closed), [index](index.md). Tracker: P3-01 title + notes, P3-09 `done`. No code change.

## [2026-11-17] setup | P15-15 done: hallucination benchmark protocol 0.2 (paired swapped / real commit rule); gap 4 part closed; new gap 52 = P15-21
- Pre-registration `4e44c23` ([plan](../experiments/2026-11-17-p15-15-halluc-0.2/plan.md)) before any scoring; code `40922c5`.
- Rule: pairs = real item j + swapped item j (same signal). Pass iff the one-sided CP upper bound of Y / m < r / (1 + r), with Y = n01 + n11, m = pairs with any commit, r 0.5, alpha 0.05. Fail if m >= 25 or clear evidence (CP lower bound of n01 / m > 1/3). Otherwise "insufficient evidence" (not a pass). Null / scrambled unchanged.
- Re-score of the 12 committed v0.1 outcome files: 10 change verdict. T15 P14-03 guard, T15 P15-05 B0 and both P15-06 guards: pass -> insufficient evidence. T12 P15-05 B0: pass -> fail. T12 P14-03 guard stays fail. No baseline passes ([results](../experiments/2026-11-17-p15-15-halluc-0.2/results.md)).
- 0.1 scoring kept (`--protocol 0.1`; CI still reproduces the 0.1 cards). New cards in `benchmark/results/halluc-v0.2/`. Docs section 1.1.
- M4-13: no rerun outputs yet; `add_m4_13.py` adds the entries in one command (dry run matches the queue's dry aggregates).
- New gap 52 = P15-21: absolute bound on unsupported swapped commits next to the ratio rule; pair-independence check.

## [2026-11-17] query | M4-13 rows: safe WPM, benchmark v0.2 entry, collector replay, split audit; new gap 53
- Safe WPM (P14-05, `run.py t15-m4-13`, 320 s CPU): T15 val_eval 701, M4-13 + drop-in guard (P14-03 recipe, `tcfg-1016759f08a3f9a1`): 2.23, certified; 104 commits, 17 wrong (0.0243, CP95 [0.0142, 0.0385]); no-BCI 4.02. M4-12 was 0.00. Rows in [P14-05 results](../experiments/2026-11-16-p14-05-safe-wpm/results.md) and `docs/safe-wpm.md` section 5.
- Benchmark v0.2 (`run.py t15-m4-13 score-m4-13 table`, 276 s): `b2t25-t15__m4-13__guard`, partial 103/816 units (val_eval only; card `coverage.partial`, board `[partial: 103/816 units]`): CER 0.067, WER 0.113, eWPM 12.83, safe WPM 4.07 [2.51, 5.74] certified (19 commits, 3 wrong), no-BCI 4.12; controls pass. Static board rebuilt; Pages not published.
- Collector replay (P3-08, `--decoder m4-13`, 120 trials, 2,171 s real time over WebSocket 127.0.0.1): p50 / p95 / p99 added 1.25 / 1.97 / 2.65 ms (PASS vs 50 ms); 16 COMMIT, 104 OFFER, 3 wrong commits; os_text typed only the 16 commits; producer level NTS Trust-ready.
- [T15 split audit](questions/t15-split-audit.md) rerun (`audit.py` now also reads the M4-13 submission): M4-13 val_eval 701 / val_select 722 keys, 0 on train; entry 103 units clean.
- New gap 53 = P14-23: T15 safe WPM above the no-BCI reference with our causal decoder. Gap 50 (P14-21) now also lists these rows (edit-12 word decoder).

## [2026-11-17] setup | P5-14 and P5-15 done: signed ledger anchors; erasure in Collector output files; gaps 48, 49 closed; new gaps 54, 55
- Code `b268203`. P5-14: `fidetype.trust.anchor` (Ed25519, optional extra `[sign]` = `cryptography`, in `[dev]`); CLI `keygen`, `anchor --sign-key-file | --sign-key-env`, `verify --anchor --public-key [--allow-growth]`. A rewritten ledger with a recomputed chain passes the chain check but fails against the signed anchor. RFC 3161 / second host documented as options (no network call).
- P5-15: `fidetype.trust.erasure`; Collector `privacy` option `subject_index` (HMAC codes, never raw ids) and `jsonl` path `{session}`; `erase --output --output-template --subject-index`; receipt `fidetype.deletion-receipt/1.1` with `outputs` (no path, no id). Test: erase one subject from a two-pipeline run; the remaining files pass `nts-conform check` at the same verdict.
- New gaps 54 = P5-16 (Collector writes signed anchors itself), 55 = P5-17 (refuse input-event files that mix streams).
- Tracker: P15-15 agent stats filled (2045.429 s, 219256 tokens, 78 tools).
- Pages: [roadmap](questions/roadmap-standard.md), [open gaps](questions/open-gaps.md), [provenance ledger](concepts/provenance-ledger.md); docs [provenance and privacy](../docs/provenance-and-privacy.md) sections 4.1, 4.2, 8, [collector](../docs/collector.md).

## [2026-11-17] setup | P5-13, P5-16, P5-17 done: data licence keys (FEP-0010, RC4 amendment 6); automatic signed anchors; no mixed-stream input files; gaps 47, 54, 55 closed; new gaps 56, 57
- Code `29d17d0`. P5-13: [FEP-0010](../spec/feps/0010-data-licence-keys.md): `data.licence`, `data.research_only` (MET-12) and `trust_decision.input.research_only` (TD-15). Vectors V98-V100 (351 in all); Python = TypeScript = Rust 351/351, kit 36/36, 28,217 fuzz mutants. Six adapters write the keys; the ledger reads them into `source` entries; the trust layers copy the flag.
- P5-16: `AutoAnchor` and the Collector option `ledger.anchor` write signed anchors every N entries / T seconds / at stop; `verify --anchor <dir>` checks the newest. A rewrite after the last manual anchor fails against the automatic one.
- P5-17: the Collector refuses an input-event `jsonl` file without `{session}` when its pipelines can carry more than one stream.
- New gaps 56 = P5-18 (collector policy for research-only decisions), 57 = P5-19 (advisory check: `data.research_only` agrees with `data.licence`).
- Tracker: P5-14 / P5-15 agent stats filled (1469.213 s, 218411 tokens, 97 tools).
- Pages: [NTS spec](concepts/nts-spec.md), [provenance ledger](concepts/provenance-ledger.md), [roadmap](questions/roadmap-standard.md), [open gaps](questions/open-gaps.md).

## [2026-11-18] query | M4-13 trust reruns written up against the pre-registrations; gaps 2, 3 closed; new gaps 58, 59
- Results `053e329` (pre-registration `97a2fc4`). New page [M4-13 trust reruns](questions/m4-13-trust-reruns.md).
- P5-02 on M4-13: P1-P3 pass at precision target 0.5 (104 / 701 commits, precision 0.837, CP95 [0.751, 0.902]); targets 0.8 / 0.9 / 0.95 infeasible. Gap 3 (P5-08) closed; new gap 58 = P5-20 (precision >= 0.8).
- P15-03a: H1, H4, H5, H6 pass; H2 and H3 fail (worse and time-reversed decoders accepted with the feedback-r0.3 user; refused with the oracle user). H7: PER test agrees on 12 of 16. Gap 1 (P15-13) confirmed and unblocked; stays open.
- F2: Part A S1-S3 pass, S4 fail (fluent-wrong 6 > 2); Part B H1-H4 pass, safe but costly (34 of 142 right commits kept); Part C V1-V3 pass (certified T12 bound, 3 commits), V4 T15 pass, V4 T12 fails as written (`config_id` label only). Gap 2 (P15-14) closed; new gap 59 = P5-21 (stable `config_id`). Note added to the P15-06 results.
- Hallucination benchmark 0.2: M4-13 entries added (16 files); the P15-06 B1 guard is the first entry that passes all tracks (36 real commits, 0 swapped).
- Gap 14 (P15-19) in progress. P15-03: CPU part P15-03a done; GPU part open.
- Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md), [north star](questions/north-star.md) (F1, F2 result lines), [index](index.md).

## [2026-11-18] setup | P2-08 publishing prep: dry runs, name checks, site build, weekend checklist; new gap 60
- Dry runs pass: Python wheel + sdist (`twine check --strict`, clean-venv install, `fidetype conformance --profile fep-0001` 66/66), `npm pack` / `npm publish --dry-run` (`@fidetype/sdk` 0.1.0, 53 files, 129.5 kB), `cargo publish --dry-run --locked` (crate `fidetype` 0.1.0, 31 files). No e-mail (only `@example.org` fixtures), no secrets, no data files in any package.
- Names free on 2026-11-18 (read-only GETs): PyPI and TestPyPI `fidetype`, npm `@fidetype/sdk` and `fidetype`, crates.io `fidetype`.
- Fixed: author `Zibo Zhang` (pyproject, package.json, Cargo.toml, CITATION.cff); crate `homepage`; absolute links in the SDK READMEs. Release workflow moved to `.github/workflows/release.yml` (manual trigger only); new manual-only `pages.yml`; new `tools/site/build.js` (assembles `_site/`, checks local links). Tests: `tests/test_publishing_metadata.py`.
- New page [docs/publishing-checklist.md](../docs/publishing-checklist.md): accounts, trusted publishing, commands, checks, rollback, minutes per step, decisions D1-D9. New gap 60 = [P2-09](questions/roadmap-standard.md#p2-09-ci-matrix-python-313-and-windows-and-macos-for-the-three-sdks).

## [2026-11-18] setup | P5-18 + P5-19: collector refuse_research_only; advisory check NTS-LICENCE-MATCH (RC4 amendment 7); new gap 61
- P5-18 (gap 56 closed, FEP-0010 LIC-3): exporter option `refuse_research_only` (+ `unknown_licence`, default `"refuse"`) on every exporter; FEP-0006 section 4 rule 6. A CC-BY-NC stream types nothing through `os_text`; a CC0 stream types as before. Code `9bccef8`.
- P5-19 (gap 57 closed, FEP-0010 LIC-2): advisory `NTS-LICENCE-MATCH` (MET-12) in Python, TypeScript, Rust; vectors V101-V104 (355); parity 355/355, kit 36/36, 28,487 fuzz mutants, 0 differences.
- New gap 61 = [P5-22](questions/roadmap-standard.md#p5-22-licence-gate-for-input-event-exporters) (licence gate for input-event exporters).
- Pages: [nts-spec](concepts/nts-spec.md), [collector](concepts/collector.md), [conformance suite](concepts/conformance-suite.md), [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md).

## [2026-11-18] setup | P15-13 default-deny update gate (code + pre-registered replay launched); P5-21 stable trust config_id done (gap 59 closed)
- P15-13 (gap 1, now in progress): `GuardedUpdateLoop` default `challenger_test="noninferiority"`: the challenger must show it is not materially worse; a pair with unknown truth counts as worse unless the texts are equal, the challenger is right or the champion is known wrong; top-1 + CER tie-break; exact one-sided tests at 0.05 with margins 0.1 / 0.1. `challenger_test="sign"` = old behaviour (same records and loop ids). `TrustGuardUpdater` takes unknown truth (`None`) and `check_rejected`. Code `e788029`.
- P15-13 replay of P15-03a with both users, 2 seeds, plus a weak-champion probe: pre-registered in `e788029` ([plan](../experiments/2026-11-18-p15-13-gate-fix/plan.md)); plumbing dry run passed (M4-12 only, labels meaningless); real run detached since 10:02.
- P5-21 (gap 59, closed): the recipe field `decoder` drops the module path; `decoder_id = <name>@<version>` enters the hash; `decoder_label="module"` reproduces old ids (CHANGELOG notes the id bump).

## [2026-11-18] query | P14-21: downstream T15 rows with word-decoder edit penalty 8 (gap 50 closed); new gaps 62, 63
- Pre-registration `095150c` ([plan](../experiments/2026-11-17-p14-21-edit8-rows/plan.md)), [results](../experiments/2026-11-17-p14-21-edit8-rows/results.md). Rows: P14-05 safe WPM (M4-13, M4-12), M4-13 eval trust rows, M2-19, v0.2 partial entries, P5-02 T15, P3-08 replays; edit-12 references first.
- Effect on 11 of 71 decided metrics (trust commit counts): M4-13 eval with frozen M2-19 configs 91 -> 12 commits; M2-19 refit 9 -> 21-28 commits, all under alpha; P5-02 base can-commit 673 -> 0. No effect: M4-13 safe WPM 2.23 -> 2.28 (still below no-BCI 4.02), v0.2 entries.
- P3-08 reference replay cut by machine sleep: R6 not used. Comparator fix before the write-up (a 0 -> 0 change is never an effect).
- Dated notes on the P14-05, M4-13, M2-19, P6-02b, P5-02 and P3-08 results pages. New gaps 62 = [P14-24](questions/roadmap-standard.md#p14-24-f2-and-m4-13-trust-rerun-rows-with-word-decoder-edit-penalty-8), 63 = [P14-25](questions/roadmap-standard.md#p14-25-p3-08-collector-replays-with-edit-penalty-8-and-a-keep-awake). Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md).

## [2026-11-18] setup | P2-09: CI matrix on Linux, Windows and macOS; gap 60 closed; new gaps 64, 65
- `.github/workflows/tests.yml`: full pytest suite on Linux 3.12 / 3.13 / 3.14 and Windows 3.12 / 3.13; job `conformance-os` (Windows 3.12, macOS 3.13): Python wheel smoke test + conformance + kit, TypeScript `npm run ci`, Rust `cargo test` + conformance; the macOS job also runs the full suite (one macOS job per push: GitHub macOS capacity). Job `all-green`. Green run 44369685042.
- Platform bugs fixed: live model assets CRLF on Windows (pinned SHA-256; `.gitattributes`), GuardScore NaN equality on Python 3.13+ (tests), macOS timing bounds (`FIDETYPE_LATENCY_TOLERANCE`), reopener timing test.
- Classifiers 3.12, 3.13, 3.14; `requires-python` unchanged. [Publishing checklist](../docs/publishing-checklist.md) D9 updated.
- New gaps 64 = [P2-10](questions/roadmap-standard.md#p2-10-python-315-in-the-ci-matrix) (Python 3.15), 65 = [P2-11](questions/roadmap-standard.md#p2-11-required-status-check-on-main) (required check, owner). Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md).

## [2026-11-18] setup | P5-22: licence gate for input-event exporters (gap 61 closed)
- Code `a38fe87`. `refuse_research_only` on a `jsonl` / `stdout` exporter of input events judges each stream by its header (`data.licence`, `data.research_only`) and drops a refused stream whole; the P5-18 `unknown_licence` rule; four new counters; a refused stream writes no file.
- Decision with reasons: FEP-0010 decision 6; FEP-0006 section 4 rule 6 (the P5-18 config error for this case is gone). Docs: collector, provenance and privacy, example config, spec CHANGELOG, [collector](concepts/collector.md).
- Test: CC-BY-NC stream writes no file, CC0 stream writes byte-identical files, unknown both ways, three-stream pipeline. Full pytest 1519 passed, 11 skipped. No new gap.

## [2026-11-18] query | P14-23: safe WPM bottleneck on T15 (decomposition + levers, exploratory); new gaps 66-70
- New page [safe WPM bottleneck](questions/safe-wpm-bottleneck.md). Offline on existing outputs only (M4-13 log-probs, P15-05 10-best and LLM caches, P14-05 guard); replayed guard = committed P14-05 decisions 701 / 701. CPU, no GPU, no LLM run.
- Decomposition (val_eval): P(top-1 exact) 0.367, commit rate 0.148, error among commits 0.163, guard commits 87 of 257 exactly-right sentences; 21.42 -> x 0.338 (decoder) -> 7.23 -> x 0.319 (guard) -> 2.31 -> penalty -> 2.23. Trial window 18.7 s vs 12.1 s active speech (speech time: 3.37).
- Levers (LTT on 271 val_select items; same-split plain guard 2.77): learned confidence 3.50 (no LLM) / 4.54 (LLM features); committed P15-05 arms B1 / C1 / D1 4.18 / 4.69 / 4.77; learned prefix commits about 5.4 (needs metric v0.2); decoder alone needs PER about 0.072; centred smoothing at most +0.7.
- P14-23 now `in_progress`. New gaps 66 = [P14-26](questions/roadmap-standard.md#p14-26-safe-wpm-v02-proposal-prefix-credit-and-a-speech-time-field), 67 = [P5-23](questions/roadmap-standard.md#p5-23-learned-commit-confidence-score-for-the-drop-in-guard), 68 = [P5-24](questions/roadmap-standard.md#p5-24-certified-prefix-commits-in-the-trust-guard), 69 = [P15-22](questions/roadmap-standard.md#p15-22-llm-rescoring-with-learned-and-prefix-confidence-for-safe-wpm), 70 = [P14-27](questions/roadmap-standard.md#p14-27-cost-of-causal-smoothing-on-t15-and-the-decoder-accuracy-target). Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md), [index](index.md).

## [2026-11-18] query | P15-13 replay results: default-deny gate passes G1-G6; gap 1 closed; new gaps 71, 72
- Pre-registered replay of P15-03a on M4-13 (plan `e788029`, [results](../experiments/2026-11-18-p15-13-gate-fix/results.md)): broken decoder refused 4 / 4 and 4 / 4 against the weak champion (old sign test: accepted 2 / 2 with feedback-r0.3, 2 vs 0, p 0.25); worse M4-12 refused 12 / 12; better M4-13 accepted 4 / 4 (feedback-r0.3 p 0.038, 0.026); phase-C wrong-commit 0.0082-0.0110; ledgers verify. Feedback-r0.3 users now get 28-29 commits (P15-03a: 10-11).
- Gap 1 (P15-13) closed. New gaps 71 = P15-23 (challenger without champion outputs skips the test), 72 = P15-24 (1 of 8 same-decoder re-calibrations refused).

## [2026-11-18] query | P5-23: learned commit-confidence score for the drop-in guard (pre-registered); gap 67 closed; new gaps 73, 74
- Code + pre-registration `52ef14c` ([plan](../experiments/2026-11-18-p5-23-learned-confidence/plan.md)): `calibrate(confidence="learned")`, module `fidetype.trust.commit_score` (13 fixed features, L2 logistic regression, fit-range clipping, sign constraints); three-way split (score fit on fit + policy-grid items, LTT on the disjoint LTT items, evaluation set untouched); score in the config id, guard file and sheets. Full pytest 1529 passed.
- [Results](../experiments/2026-11-18-p5-23-learned-confidence/results.md): T15 val_eval 701 (primary) learned 2.64 vs p_top1 2.23, +0.42 [0.07, 0.78] = **learned beats current** (113 commits / 10 wrong vs 104 / 17). T12 400 (replication) 1.87 vs 1.27, +0.60 [-0.18, 1.40] = no clear difference. Controls 0/300 everywhere.
- P14-23 stays open (2.64 < 4.02); notes on the [bottleneck page](questions/safe-wpm-bottleneck.md), roadmap and open gaps. New gaps 73 = [P5-25](questions/roadmap-standard.md#p5-25-online-re-calibration-for-a-guard-with-a-learned-commit-score), 74 = [P5-26](questions/roadmap-standard.md#p5-26-learned-commit-score-with-the-precision-and-hallucination-bounds).

## [2026-11-18] query | P14-26 safe-wpm v0.2 proposal + P5-24 certified prefix commits (pre-registered); gaps 66, 68 closed; new gaps 75, 76
- Code + pre-registration `00a64ba`: [safe-wpm v0.2 proposal](../docs/safe-wpm-v0.2-proposal.md) (PROPOSED, NOT ADOPTED; the user decides): prefix credit, wrong-prefix penalty, risk `wrong-prefix-commit`, optional speech time; `safe_wpm(metric_version="0.2")`, CLI `--metric-version 0.2`; v0.1 default and numbers unchanged. `calibrate(confidence="learned", commit_unit="prefix")`: longest certified word prefix, monotone learned prefix score, LTT on the disjoint LTT items.
- [Results](../experiments/2026-11-18-p5-24-prefix-commits/results.md), proposed v0.2: T15 val_eval 701 prefix 4.87 [4.43, 5.30] vs sentence (learned) 2.64, +2.22 [1.84, 2.59] = **prefix beats sentence** (465 commits / 13 wrong; controls pass). T12 400: 4.76 vs 1.87, prefix beats sentence. v0.1 for the same prefix guard: 0.53 literal (above alpha), 1.03 complete-only.
- P14-23 stays open (v0.2 not adopted; no v0.1 value above 4.02). Notes on the [bottleneck page](questions/safe-wpm-bottleneck.md), docs/safe-wpm.md 6a, roadmap, open gaps. New gaps 75 = [P14-28](questions/roadmap-standard.md#p14-28-reading-cost-and-short-prefixes-in-safe-wpm-v02), 76 = [P5-27](questions/roadmap-standard.md#p5-27-word-by-word-streaming-prefix-commits-within-a-trial).

## [2026-11-18] query | P15-23 done (gap 71 closed); P15-24 re-calibration rule pre-registered, replay running
- Code `0254ebc`: the default-deny gate refuses a challenger without champion outputs (opt-out `allow_missing_champion=True`, recorded; `challenger_test="sign"` keeps P15-02). Gap 71 = [P15-23](questions/roadmap-standard.md#p15-23-update-gate-refuses-a-challenger-without-champion-outputs) closed.
- Same code: same-decoder re-calibration rule (`new_version(kind="recalibration")`, `recalibration_rule="absolute"`): identical top-1, or `P(Bin(N, 0.1) <= w) <= 0.05` (N = 48: at most 1 worse item). Its null hypothesis contains the decoder rule's, so the gate guarantee holds for every proposal. `TrustGuardUpdater` sets the kind only without champion inputs and with `same_decoder`; `PersonalTrust` keeps the live decoder identity.
- Pre-registered replay of the P15-13 design ([plan](../experiments/2026-11-18-p15-24-recal-rule/plan.md)); dry run passed (plumbing); main run detached. Gap 72 = [P15-24](questions/roadmap-standard.md#p15-24-same-decoder-re-calibrations-under-the-default-deny-gate) `in_progress`. Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md).

## [2026-11-18] query | P14-28: reading cost per commit and short prefixes in proposed safe-wpm v0.2 (pre-registered sensitivity); gap 75 closed; new gap 77
- Scorer options + pre-registration `691d743`: `safe_wpm(metric_version="0.2", read_s_per_commit=, read_s_per_word=, min_prefix_words=)`, CLI flags; defaults change no published value; refused with v0.1.
- Literature values ([proposal section 6.2](../docs/safe-wpm-v0.2-proposal.md#6-reading-cost-p14-28)): KLM mental operator 1.35 s (Card, Moran & Newell); silent reading 238 wpm = 0.252 s/word (Brysbaert 2019); `aac-gaze-v1` verify 0.5 s + 0.3 s/word; Trnka et al. 2008 prediction overhead 0.33-0.69 s per keystroke; Chitnis et al. 2024 about 21 ms per suggestion; Koester & Levine 1994 / 1996 seconds not obtained (marked uncertain).
- [Results](../experiments/2026-11-18-p14-28-reading-cost/results.md) (SENSITIVITY: fixed P5-24 decisions re-scored): T15 prefix 4.87 → 4.67 [4.26, 5.07] at `aac-gaze-v1`, 4.55 at KLM M + reading; break-even 5.99 s per commit (m = 1), 0.58 s (m = 2); m = 2 at 0 s gives 4.07. Prefix still beats sentence (+2.07 [1.70, 2.43]). T12 4.51 [3.66, 5.42], break-even 2.78 s.
- Recommendation in the proposal: adopt v0.2 together with 0.5 s + 0.3 s/word per commit; keep m = 1. P14-23 stays open. New gap 77 = [P14-29](questions/roadmap-standard.md#p14-29-measured-checking-time-per-commit-for-aac-and-bci-users). Pages: [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md), [bottleneck](questions/safe-wpm-bottleneck.md), docs/safe-wpm.md 6a.

## [2026-11-18] query | P15-12: frontier result write-ups (E2, F1 online, E3, decoder quality, safe WPM, personalisation); E1 not run
- Six new write-up pages (docs only, from committed results; no runs): [E2 self-teaching](questions/frontier-e2-self-teaching.md), [F1 online guarantees](questions/frontier-f1-online-guarantees.md), [E3 hallucination](questions/frontier-e3-hallucination.md), [decoder quality](questions/frontier-decoder-quality.md), [safe WPM](questions/frontier-safe-wpm.md), [personalisation and drift](questions/frontier-personalisation-drift.md). Each: question, pre-registration + commit, design, every pre-registered verdict with numbers, negative results, library changes, limits, open gaps, rerun pointers.
- Key verdicts: P15-01 S5 fail -> P15-02 pass; P15-03a H2, H3 fail -> P15-13 G1-G6 pass; P15-05 S4 fails on M4-12 and M4-13; M4-13 P15-06 guard first pass of all hallucination tracks (0.2); M4-12 "close" rule fail, M4-13 pass; safe WPM v0.1 best 2.64 < 4.02, v0.2 (proposed, not adopted) 4.87 / 4.67; P5-09 S3 fail.
- P15-24 replay still running (no numbers reported). E1 (P15-08) not run.
- Summary table in [north star](questions/north-star.md#frontier-result-write-ups-p15-12-2026-11-18); frontier paragraph in [overview](overview.md) (replaces the stale "no results yet" line); index rows. P15-12 `in_progress`: left E1 (P15-08), P15-03 GPU runs, P15-24 verdict.

## [2026-11-18] query | P13-01: benchmark hub design (versioned dataset registry + replay adapters)
- Design doc [docs/hub-design.md](../docs/hub-design.md); summary and open questions on [hub design](questions/hub-design.md); [diagram 18](diagrams/index.html) (`18-hub-design.drawio`, slides.json, build run).
- Registry `src/fidetype/benchmark/hub/datasets-0.1.json` (schema `fidetype.hub.dataset/0.1`): SpanishBCBL (MEG, research only), Brain-to-Text '25 (implant, CC0; pkl + HDF5 forms marked `same_units`), Toronto sEMG (EMG, CC BY 4.0). Metadata only; the checker refuses re-hosting. Checker `python -m fidetype.benchmark.hub`; `tests/test_hub_registry.py` (3 tests, pass; full suite not run: low RAM).
- Replay contract RA-1 … RA-10 (reuses the adapters and `replay-to-lsl` / `replay-to-ws`), rerun recipe + levels, versioning table (dataset / revision / split / scorer / metric), dataset governance; outlines of P13-02 and P13-03.
- Seven open questions for the user (Q1 EMG dataset, Q2 truth for CI scoring, Q3 outputs outside git, Q4-Q7). P13-01 done. New gaps 78 = [P13-06](questions/roadmap-standard.md#p13-06-hub-command-line-and-rerun-recipe), 79 = [P13-07](questions/roadmap-standard.md#p13-07-registry-entries-for-the-other-v02-datasets-and-missing-checksums). [Open benchmark](concepts/open-benchmark.md) and index updated.

## [2026-11-18] query | P15-24 results: same-decoder re-calibration rule passes R1-R7; gap 72 closed
- Pre-registered replay of the P15-13 design on M4-13 (plan `0254ebc`, [results](../experiments/2026-11-18-p15-24-recal-rule/results.md)): re-calibrations refused 0 of 8 (P15-13: 1 of 8; s1 oracle B6 now passes at p_abs 0.040); broken decoder refused 4 / 4 and 4 / 4 against the weak champion; worse M4-12 refused 12 / 12; all 20 refused proposals also refused by the re-calibration rule; phase-C wrong-commit 0.0082; ledgers verify.
- Gap 72 = [P15-24](questions/roadmap-standard.md#p15-24-same-decoder-re-calibrations-under-the-default-deny-gate) closed; no new gap. Pages: [E2 write-up](questions/frontier-e2-self-teaching.md), [personalisation write-up](questions/frontier-personalisation-drift.md), [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md).

## [2026-11-18] query | P13-08: hub questions decided; project site built locally (not published)
- The user answered the hub questions: "i would like to have a site but the rest you can decide". Q1-Q7 decided ([docs/hub-design.md, Decisions](../docs/hub-design.md#decisions-2026-11-18); [hub design](questions/hub-design.md)): Q1 Toronto sEMG; Q2 private truth store for CC0 / CC BY tracks, maintainer scores research-only tracks (P13-03); Q3 outputs outside git (pointer + SHA-256); Q4 separate research-only section; Q5 `rescore`-only entries may rank, level shown; Q6 a project site; Q7 founder now, second reviewer later.
- Site: `tools/site/build.js` rewritten + `tools/site/md.js` (no dependencies). Every page comes from a repo file: landing from `README.md`, benchmark overview from the tracks v0.2 split files and `leaderboard.json` (safe WPM v0.2 marked PROPOSED from its status line), hub page from `datasets-0.1.json`, certified list from `certified.json`, docs and spec rendered from Markdown with GitHub heading ids. Static, no external requests, dark mode, phone width; checked with headless Edge; local links all OK. Built into `_site/` only; NOT published (publishing weekend 2026-11-21/22; [checklist](../docs/publishing-checklist.md) section G).
- Fixed a table cell with an unescaped pipe in docs/trust-personalisation.md. New gap 80 = [P13-09](questions/roadmap-standard.md#p13-09-per-track-leaderboard-pages-with-stable-anchors-and-history) (per-track leaderboard pages with anchors and history).
- CI run 44437999699 (commit `747f2ea`): one macOS failure in `tests/test_live_reconnect.py` (timing; passes on Linux and Windows). New gap 81 = [P4-14](questions/roadmap-standard.md#p4-14-flaky-reconnect-test-on-the-macos-runner).

## [2026-11-18] setup | README "Where we are going" status refresh; P13-08 and P15-24 agent stats
- `README.md`: replaced the stale line "We have no results for them yet" with a status table per pillar (F1, F2, F3): first results and what is not run yet, with links to the [P15-12 write-ups](questions/north-star.md#frontier-result-write-ups-p15-12-2026-11-18) and the [P15-24 results](../experiments/2026-11-18-p15-24-recal-rule/results.md). It says that these are pre-registered replays on public offline data, not user studies, that E3 fails S4, that E1 (F3) is not run, and that safe WPM v0.2 is PROPOSED. Roadmap row: phases P1-P16 (was P1-P13).
- [North star](questions/north-star.md): the E2 status row no longer says "P15-24 replay running" (done, R1-R7 pass).
- Site rebuilt locally (`node tools/site/build.js`: local links all OK; not published); `tests/test_publishing_metadata.py` 15 passed.
- Tracker: P13-08 agent run filled (1931.95 s, 229,242 tokens, 101 tool uses); P15-24 "P15-23 + P15-24 agent" run filled with the resumed-run total (1596.46 s, 300,129 tokens, 26 tool uses; includes the resumed write-up). No new gap.

## [2026-11-18] setup | P4-14: flaky macOS reconnect test fixed at the root (gap 81 closed)
- Root cause (CI run 44437999699, `tries["n"] == 3`): a check-then-act race, not a slow runner. After a `take()` that returned None, the reconnect loops of `LSLSource` and `LSLEventSource` called `_Reconnector.done()` twice. A worker that set its inlet and ended between the two calls looked like "ended, no inlet": the loop started a second worker, called `reopen()` once more and never took the first inlet (a leak with real pylsl).
- Fix (code `efa56f5`): `_Reconnector.take_or_ended()` reads `done()` once, before the last `take()`; both loops use it. The test bound stays `== 2`. New deterministic tests replay the race with a scripted fake worker (no thread, no sleep) at 5 schedule points; the old code fails 2 of 5. `EventTee.flush()` now skips closed files (the "I/O operation on closed file" log errors of the same run).
- Local stability: 19 full runs in a row of `tests/test_live*.py` + the LSL adapter, collector and demo-live tests, 141 passed each, idle priority (30 planned; stopped at 19 because memory ran low next to GPU training).
- Records: gap 81 closed in [open gaps](questions/open-gaps.md); [P4-14](questions/roadmap-standard.md#p4-14-flaky-reconnect-test-on-the-macos-runner) `done` (the "20 macOS runs" check is replaced by the deterministic schedule test); tracker + dashboard. No new gap.

## [2026-11-18] setup | P13-06: hub command line and rerun recipes (gap 78 closed)
- Code `81df2af`: `python -m fidetype.benchmark.hub` / `fidetype hub` with `list`, `show`, `instructions` (official source only; the hub never downloads or re-hosts data), `verify` (size + SHA-256 of local files), `check` (registry or one entry), `recipe` and `rerun` (level `rescore`). Design: [docs/hub-design.md section 12](../docs/hub-design.md#12-hub-command-line-and-rerun-recipes-p13-06).
- Rerun recipe `fidetype.hub.recipe/0.1` in every score card: dataset id / version / revision, track + split digest, adapter source SHA-256 (RA-9, LF line ends), decoder, policy, scorer and metric versions, exact commands with `<placeholders>`. The scorer adds it to new cards; `tools/benchmark/add_rerun_recipes.py` backfilled the 52 committed cards (no other field changed).
- Leaderboard: `Rerun` column and a "Rerun recipes" block per track; site rebuilt locally (link check OK), not published.
- `fidetype hub rerun` gave byte-identical cards (without the `rerun` block) for `b2t25-t15__published__ltt`, `b2t24-t12__t12v2__guard`, `toronto-semg__cnn-calib__crc`. Tests: `tests/test_hub_cli.py` (11); related test files 44 passed. CI run 44477148498 for the code commit (check: gh run list --limit 3). Verdict (added 2026-11-18 by P13-09): CI run 44477148498 (`81df2af`) and CI run 44477602801 (records commit `46eaf7a`) both passed (success).
- Records: gap 78 closed in [open gaps](questions/open-gaps.md); [P13-06](questions/roadmap-standard.md#p13-06-hub-command-line-and-rerun-recipe) `done`; new gaps 82 = [P13-10](questions/roadmap-standard.md#p13-10-hub-replay-command-unit-key-transport-test-and-replay-level-rerun), 83 = [P13-11](questions/roadmap-standard.md#p13-11-complete-rerun-recipes-weights-hash-policy-config-id-hallucination-cards). Tracker: P4-14 agent stats filled.
- Records commit also fixes the 21 v0.1 recipes: split digest = SHA-256 of the v0.1 split file (`digest_kind: file-sha256`), scorer `benchmark-0.1` (they were null in `81df2af`); `code_ref` kept.

## [2026-11-18] setup | P13-09: per-track leaderboard pages with stable anchors and entry history (gap 80 closed)
- The leaderboard generator (`python -m fidetype.benchmark leaderboard`) now also writes `benchmark/site/tracks/<track>.html` (10 track pages) and `benchmark/site/history.json`. Stable anchors: `index.html#track-<track>`, `tracks/<track>.html#e-<card file name>`, `#entries`, `#history`, `#details`.
- Entry history from git (new module `src/fidetype/benchmark/entry_history.py`, schema `fidetype.benchmark.history/0.1`): for each commit that added or changed a card (`git log --no-renames`; `--follow` reported new v0.2 cards as copies of v0.1 cards), the card at that commit gives the date, commit, changed top-level fields, split version + digest, scorer and metric versions, rerun level, eWPM and safe WPM. Working-tree rows, removed cards; no history without git or in a shallow clone (the page says so).
- Main leaderboard: sections v0.2 clean / research-only (separate, marked) / v0.1; track headings are `h3` with ids and link to the track pages; each decoder cell links to its entry. Safe WPM v0.2 marked PROPOSED on every track page.
- Site (`tools/site/build.js`): track pages at `benchmark/tracks/` (back link to `leaderboard.html`, PROPOSED bar), the benchmark overview links each track row, `history.json` copied. Local link check OK. NOT published. Headless Edge screenshots at 1280 px and 390 px, light and dark.
- Tests: `tests/test_leaderboard_track_pages.py` (12; fake git and a real temporary git repository; committed pages equal a regeneration from the cards + `history.json`).
- Records: gap 80 closed in [open gaps](questions/open-gaps.md); [P13-09](questions/roadmap-standard.md#p13-09-per-track-leaderboard-pages-with-stable-anchors-and-history) `done`; new gap 84 = [P13-12](questions/roadmap-standard.md#p13-12-leaderboard-freshness-check-and-same-commit-history-rows) (CI freshness check, same-commit history rows). Tracker: P13-06 agent stats filled (2417 s, 267544 tokens, 123 tool uses); CI runs 44477148498 and 44477602801 of P13-06: success.

## [2026-11-19] setup | P13-11 + P13-12: recipe values or reasons, hallucination recipes, leaderboard freshness check (gaps 83, 84 closed)
- Code `a7f0b6b` (fix `7b6cdd7`): rerun recipes hold a value or a reason for `decoder.weights_sha256` and `policy.config_id`; `check_recipe` accepts exactly one ([design 12.6](../docs/hub-design.md#126-weights-hash-config-id-and-hallucination-recipes-p13-11)).
- 52 leaderboard cards: weights SHA-256 30 filled / 22 reasons; `config_id` 6 filled (every guard card) / 46 reasons (16 always-commit, 30 TrustPipeline fits never frozen). Weights hashed read only outside the repo; T12 v2, M4-12 and M4-13 hashes match the pre-registration and decode records.
- 32 hallucination cards: level-`rescore` recipes from the committed outcomes files; all 32 commands reproduce their card. `rescore --check` ignores the `rerun` block and compares floats with a tolerance (Linux CI gave other last bits: fix `7b6cdd7`).
- Only the `rerun` block changed: key-by-key check against `HEAD` (84 cards).
- P13-12: entry history read up to the parent of the commit that holds the pages; a card committed with its pages gets a "this commit / with this page" row. `python -m fidetype.benchmark.leaderboard --check` in the new CI job `leaderboard` (`fetch-depth: 0`, in `all-green`) ([design 12.7](../docs/hub-design.md#127-leaderboard-freshness-check-p13-12)). Site regenerated.
- Records: gaps 83 and 84 closed in [open gaps](questions/open-gaps.md); [P13-11](questions/roadmap-standard.md#p13-11-complete-rerun-recipes-weights-hash-policy-config-id-hallucination-cards) and [P13-12](questions/roadmap-standard.md#p13-12-leaderboard-freshness-check-and-same-commit-history-rows) `done`; new gap 85 = [P13-13](questions/roadmap-standard.md#p13-13-frozen-trust-configs-for-the-pre-p5-23-trust-cards). Tracker: P13-09 agent run filled (1687.99 s, 188,391 tokens, 78 tool uses).

## [2026-11-19] setup | P11-01: emg2qwerty causal CTC decoder written up (S1 pass, S1+ fail; gaps 86-90)
- Results: [results.md](../experiments/2026-11-16-p11-01-emg-decoder/results.md), aggregates [results.json](../experiments/2026-11-16-p11-01-emg-decoder/results/results.json). Training 2026-11-17 17:33 to 2026-11-19 00:22 on one GPU; pause at step 26010 and resume checked clean (same step, LR and loss continuous, 0 skipped).
- Test, greedy CTC, no LM, our 8-user split: personalised CER 15.09 % mean over users (pooled 15.15 %), generic 53.52 % (pooled 53.75 %), time-shuffled 0.986, emission delay median 70 ms / p90 110 ms, 2,445 / 2,445 NTS streams `trust-ready`.
- Pre-registered: S1, S2, S3 (8/8), C1, N1, L1 pass; S1+ (<= 11.28 %) fails. Published Table 3 (no LM / LM): generic 55.38 / 51.78, fine-tuned 11.28 / 6.95. Conditions differ (no LM, greedy, own splits, no lookahead, 12 bands).
- Generic model best at step 30,000 of 150,000, then overfits. No emg2qwerty benchmark entry: generic saw 96 of 104 track test sessions; no keycode units writer; no trust config (P14-13, P14-10 updated).
- Wiki: [emg2qwerty](entities/emg2qwerty.md) continuous-decoder section, [frontier decoder quality](questions/frontier-decoder-quality.md) EMG section, [index](index.md).
- Records: P11-01 `done`; new gaps 86-90 = [P11-06](questions/roadmap-standard.md#p11-06-licence-clean-causal-convctc-on-kt-semg-and-toronto) (licence-clean decoder, the other half of P11-01), [P11-07](questions/roadmap-standard.md#p11-07-ctc-beam-search-with-a-character-lm-for-the-emg-decoder) (LM + beam), [P11-08](questions/roadmap-standard.md#p11-08-emg-decoder-accuracy-to-the-published-fine-tuned-no-lm-cer) (accuracy), [P11-09](questions/roadmap-standard.md#p11-09-trust-config-and-streaming-replay-for-the-p11-01-emg-streams) (trust config + streaming replay), [P11-10](questions/roadmap-standard.md#p11-10-ingest-the-emg2qwerty-paper-as-a-wiki-source-page) (paper ingest). Tracker: P13-11/12 agent run filled (34420.394 s, 304,592 tokens, 135 tool uses; wall time includes a machine sleep).

## [2026-11-19] setup | P15-08 E1a: cross-body pretraining -> minutes of data on a new sensor (pre-registered, launched)
- Plan frozen before any result: [plan.md](../experiments/2026-11-19-p15-08-e1-cross-body/plan.md) (`60620ab`). Code `75c92a6` (12 CPU tests pass; GPU dry run in a scratch folder).
- Target: Willett handwriting (CC0, implant; new sensor + new user). Shared output space: the P11-01 98-token character head. Arms R random, T text-only (synthetic key renderings), E P11-01 EMG trunk, S shuffled-weight control; budgets 3, 10, 30, 100 min and all (506 min); 2 seeds; final-step test CER, greedy, no LM.
- Rules: V1 gate (best CER at all <= 0.50); H1 primary = E beats T at >= 2 of {3, 10, 30} min (delta > seed spread and paired bootstrap CI95 > 0); H2 E vs R; H3 T vs R; H4 E vs S; C1 time-shuffle; C2 label-shuffle.
- GPU run launched 2026-11-19 10:28, detached, about 10 h; check / stop / resume in [HANDOFF](../HANDOFF.md). Records: P15-08 `in_progress`; new gap 91 = [P15-25](questions/roadmap-standard.md#p15-25-e1-readout-with-the-same-character-lm) (same-LM readout).

## [2026-11-19] setup | P5-27: streaming word-by-word prefix commits (pre-registered; single beats stream; gap 76 closed, new gap 92)
- Pre-registration + code `5f74c2f` (plan, `fidetype.trust.stream_commit`, `stream-prefix` score, `safe_wpm(..., n_commits=)`, proposal section 7, trust-guarantee 10c); results `72be974`: [results](../experiments/2026-11-18-p5-27-streaming-prefix/results.md).
- T15 val_eval 701 under the PROPOSED v0.2 + reading cost + several-commits rule: stream 2.34 [2.11, 2.57] (certified, 5 / 701 wrong) vs one-commit prefix guard 4.67 [4.26, 5.07]; Δ −2.32 [−2.63, −2.02]: **single beats stream**. Right words about 10 s earlier (median 1.44 s vs 11.20 s).
- Updated [frontier safe-WPM page](questions/frontier-safe-wpm.md), [open gaps](questions/open-gaps.md) (76 closed, 92 = P5-28 added), [roadmap](questions/roadmap-standard.md), tracker, index. v0.1 stays adopted; nothing published.

## [2026-11-19] setup | P15-22: LLM rescoring + learned commit confidence (pre-registered; 4.91 safe WPM v0.1 > 4.02; gaps 69 and 53 closed, new gaps 93-94)
- Pre-registration `7557b54`, code `9643804` (run.py + launch.py; full pytest 1619 passed, 11 skipped); results: [results](../experiments/2026-11-19-p15-22-llm-learned/results.md).
- T15 val_eval 701, CPU, cache-only decisions: P15-05 B1 + learned score = **4.91 [4.25, 5.57]** safe WPM v0.1, certified (196 / 13 wrong; controls 0 / 300). H1 vs P5-23 learned +2.27 [1.76, 2.81] and H2 vs the LLM arm alone (4.18) +0.73 [0.19, 1.27]: both **L1 beats**. Closes P14-23 (gap 53). Prefix arm (v0.2, proposed): 7.14; 6.75 with reading cost. Hallucination protocol 0.2: pass, 0 swapped commits.
- Updated [frontier safe-WPM page](questions/frontier-safe-wpm.md), [frontier E3 page](questions/frontier-e3-hallucination.md), [open gaps](questions/open-gaps.md) (69, 53 closed; 93 = P15-26, 94 = P15-27 added), [roadmap](questions/roadmap-standard.md), tracker, HANDOFF. v0.1 stays adopted; nothing published.

## [2026-11-19] setup | P5-28: hybrid streaming + end-of-trial prefix guard (pre-registered; hybrid beats single; gap 92 closed, new gaps 95, 96)
- Pre-registration + code `e3cb0cb` ([plan](../experiments/2026-11-19-p5-28-hybrid-prefix/plan.md), `fidetype.trust.hybrid_commit`, tests, run.py; full pytest 1625 passed, 11 skipped); results `c359eb6`: [results](../experiments/2026-11-19-p5-28-hybrid-prefix/results.md). Reuses the P5-27 views read only; CPU, 18 s.
- T15 val_eval 701 under the PROPOSED v0.2 + reading cost + several-commits rule: hybrid 4.89 [4.49, 5.27] (certified, 18 / 701 wrong) vs one-commit prefix guard 4.67 [4.26, 5.07]; Δ +0.22 [+0.14, +0.31]: **hybrid beats single**. Median latency of right words 3.85 s vs 11.20 s.
- Caution: λ_mid 0.99 came from P5-27 on the same certify items; Bonferroni sensitivity 4.63 (no clear difference). Fix: an infeasible joint certification switches off mid-trial commits.
- Updated [frontier safe-WPM page](questions/frontier-safe-wpm.md), [proposal 7.5](../docs/safe-wpm-v0.2-proposal.md#75-result-p5-28-t15-pre-registered-hybrid-guard), [open gaps](questions/open-gaps.md) (92 closed; 95 = P5-29 T12, 96 = P5-30 scorer), [roadmap](questions/roadmap-standard.md), tracker, index. v0.1 stays adopted; nothing published.


## [2026-11-19] setup | README and wiki status refresh after P15-22, P5-28, P11-01
- README "Where we are going": status date 2026-11-19; F2 row adds the P15-22 protocol 0.2 pass and gap 74 (fluent-wrong not certified with a learned score); F3 row gives the P11-01 EMG base decoder (CER 15.09 % personalised, 53.52 % generic, no LM) and P15-08 E1 as running, no result yet.
- README safe-WPM paragraph: v0.1 4.91 [4.25, 5.57] (P15-22, certified, pre-registered) above gaze typing 4.02, lower CI end also above; earlier best 2.64; one participant, one split, one seed, offline replay, not a user study; replication gap 93 (P15-26). P5-28 hybrid: first right word 2.7 s vs 14.0 s at 4.89 (v0.2 PROPOSED), WPM gain not robust; P5-27 streaming 2.34.
- Same stale claims fixed in [overview](overview.md) and [north star](questions/north-star.md) (safe-WPM write-up row, E1 row). [frontier-safe-wpm](questions/frontier-safe-wpm.md) was already current. Historical result pages unchanged.
- Tracker: run stats for p5-28-agent and the P15-22 agent filled; dashboard rebuilt. Site build local links OK; leaderboard check fresh; publishing-metadata tests 15 passed. Nothing published.

## [2026-11-19] setup | P15-27 + P5-30: grounding top-1 order and safe_wpm infeasible status (gaps 94, 96 closed; new gap 97)
- P15-27 root cause: `GroundingCheck.apply` demoted ungrounded candidates but kept the list order, so on 9 / 701 T15 trials the pipeline's first item was ungrounded; the guard's `NBest` sorts and used the right (grounded) top-1. Fix in code `296fb88`: `apply` returns the list sorted (stable); tests.
- Impact: full P15-22 rerun with the fixed code from scratch copies of the caches: every decision, config id, safe WPM and halluc card identical. **4.91 [4.25, 5.57] does not change.** Only `top1_equals_pipeline_top1` 692 -> 701. Dated addenda in the [P15-22 results](../experiments/2026-11-19-p15-22-llm-learned/results.md) and the [F2 M4-13 results](../experiments/2026-11-17-f2-m4-13/results.md) (P15-05 B1 T15 M4-13 WER 0.1617 -> 0.1609, S1 still pass).
- P5-30: `safe_wpm` gives `not-certified` for a `feasible: false` guarantee when the policy commits (v0.1 and v0.2); rule 6 in docs/safe-wpm.md; test. 100 committed safe-WPM blocks re-checked: no card changes label (the 2 infeasible cards commit nothing); leaderboard `--check` fresh.
- New gap 97 (P15-28): recompute the M4-12 / T12 grounded WER values. Updated [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md), tracker, HANDOFF. README, overview, north star and frontier-safe-wpm unchanged (headline unchanged).

## [2026-11-19] setup | P14-01: pretrained decoders, one-line load and decode to NTS (in progress; new gaps 98-101)
- Code `2442cbd`: `fidetype.pretrained` (alias `fidetype.decoders.load`), packaged manifests (input spec, files with SHA-256 + size + empty `url` slot, `data.licence` / `data.research_only`, proposed weights licence, metrics, limits), NumPy runtimes `gru-ctc` / `crt-ctc` / `key-lda`, readers of the public files, CLI `fidetype decoders`, [docs](../docs/pretrained-decoders.md), README quickstart, `examples/pretrained_decode.py`, `tools/pretrained/export_weights.py`; tests 16 (fake weights); full pytest 1651 passed, 11 skipped.
- Models: `t15-m4-13` (CC0, packaged P14-05 guard), `t12-v2` (CC0), `kt-semg-lda` (CC BY 4.0), `emg2qwerty-p11-01` (CC BY-NC-SA 4.0, research only, opt-in gate); `willett-hw`, `toronto-semg-cnn` planned. No weights in git or the wheel; nothing hosted or published.
- Rerun ([results](../experiments/2026-11-19-p14-01-pretrained/results.md)): T15 PER 0.1210 (card 0.1210), guard decisions equal to P14-05 on 701 / 701; T12 PER 0.2695 (0.269); emg2qwerty prompt CER 0.5831 (0.5832); KT run28 0.242 (0.248, other timing path).
- Done criterion not met (no hosted weights): [roadmap](questions/roadmap-standard.md) status line, [open gaps](questions/open-gaps.md) 98 = P14-30, 99 = P14-31, 100 = P14-32, 101 = P14-33; tracker P14-01 `in_progress`; hosting step in docs/publishing-checklist.md section J (user, weekend).

## [2026-11-19] setup | P11-09: EMG trust config + real-time collector replay (gaps 89 and 8 closed; new gap 102)
- Pre-registered ([plan](../experiments/2026-11-19-p11-09-emg-trust/plan.md), `0c53d68`; amendments `f28416d`, `36a921c`). Split by session: track val -> calibrate (1,224 prompts), track test -> evaluate (1,221 prompts) of the 8 P11-01 users; salted-hash split as arm H. Code `9220525`: key-code writer `fidetype.adapters.emg2qwerty.tokens_to_codes` / `merge_to_key_ctc` (98 CTC tokens -> 32 `KeyboardEvent.code` classes, track truth rule), runner, tests.
- Result ([results](../experiments/2026-11-19-p11-09-emg-trust/results.md), `e05b509`): guard `tcfg-4af5a234c1cf7826` certified (null controls 0/300) and safe (0 wrong / 1,221, CP95 [0, 0.003]) but **vacuous**: 0 commits, safe WPM v0.1 0.00 < no-BCI 2.93. Whole-prompt key sequences are exactly right on 2 / 1,221. Key error rate 0.179 [0.145, 0.214]; eWPM 3.44 vs gaze 2.93. Arms L (learned) and H (hash split): also 0 commits.
- Real-time replay (240 prompts, 8 per-user streams, WebSocket): `added` p50 58.6 ms, p95 110 ms (median over runs) / 222 ms (max): **fails** the 50 ms budget; the built-in beam inside the collector is the cause (gap 37, P3-06). Outputs NTS Trust-ready; 240 / 240 agree with offline.
- Declared-subset research-only cards `emg2qwerty__p11-01-crt-subset8__guard` / `__always-commit`, leaderboard regenerated (`--check` fresh). Gap 8 (P14-10) closed; gap 27 (P14-13) emg2qwerty part done. New gap 102 = P11-11. Updated [open gaps](questions/open-gaps.md), [roadmap](questions/roadmap-standard.md), [emg2qwerty](entities/emg2qwerty.md), [frontier decoder quality](questions/frontier-decoder-quality.md), tracker, HANDOFF.

## [2026-11-19] setup | P15-26: replication of the P15-22 safe-WPM headline (gap 93 closed; new gap 103)
- Pre-registration `39e9419`; code `a719794`, `4b7c07c`, `83448eb`; [results](../experiments/2026-11-19-p15-26-replication/results.md). CPU only.
- T15, four new calibration draws (seeds 1-3 inside `val_select`; one pooled re-split): L1 safe WPM v0.1 5.58, 6.00, 5.23, 5.83, all certified, CI lower ends above 4.02. Level and gain replicate (4 / 4 each). P15-22 (4.91) is the lowest of five draws (mean 5.51, SD 0.44).
- T12: 2.37 [1.34, 3.62] against 4.11: does not replicate. Gain over P5-23 +0.50, no clear difference.
- Claim on the frontier page: above gaze typing on T15, not on T12. Updated: frontier-safe-wpm, open-gaps, roadmap, tracker, HANDOFF. New gap 103 = P15-29 (interval that includes the calibration draw).

## [2026-11-19] setup | README, overview and north star after P15-26; tracker agent-run stats
- README (F2 row, safe-WPM paragraph), overview and north-star now give the P15-26 check of the P15-22 headline. The pre-registered headline stays 4.91 [4.25, 5.57] (v0.1, T15).
- T15: stable over 4 new calibration draws (5.23–6.00, all above gaze 4.02). 4.91 is the lowest of 5 values. T12: not above gaze typing (2.37 [1.34, 3.62] vs 4.11). The T12 decoder is too weak (35 / 400 top-1 exact).
- The intervals do not yet include calibration-draw variation (gap 103, P15-29). Link: [P15-26 results](../experiments/2026-11-19-p15-26-replication/results.md).
- tracker.json: agent-run stats added for P15-27 (+P5-30), P14-01, P15-26 (run 1 + resume) and P11-09. Dashboard rebuilt.

## [2026-11-19] setup | P11-11: non-vacuous certified EMG safe WPM (gap 102 closed; new gap 104)
- Pre-registration `b412c76`; amendment 1 + code `5f54a45`; results `766b2b3`; [results](../experiments/2026-11-19-p11-11-emg-nonvacuous/results.md). CPU only, research only, aggregates only.
- Levers: intended text after Backspace as the target; n-best rescoring with a leak-free Tatoeba 6-gram LM and a track-train lexicon; word-prefix commits. Whole-prompt top-1 rises from 0.16 % (P11-09) to 24.5 %.
- Prefix arm: certified proposed-v0.2 safe WPM 4.23 [2.60, 6.34] > no-BCI 3.09 / 2.93 (not clearly); v0.1 0.07. Sentence arms refused by the time-shuffled null control; the prefix arm fails the eval null control (6.2 %). Raw-key arm vacuous, no card.
- Updated: open-gaps (102 closed, 104 added), roadmap (P11-11 done, P11-12 new), tracker, HANDOFF, dashboard.

## [2026-11-19] setup | P11-11 reopened (gap 102 not closed); P11-09 Clopper-Pearson level fix
- Orchestrator decision: gap 102 / P11-11 is `in_progress` (partial), not done. Reason: arm X non-vacuous under proposed v0.2 but fails null control V6 (6.2 % > 5 %); v0.1 still 0.07; closes after P11-12 (gap 104) no-signal gate passes controls. The done-when asks for the same controls as P11-09.
- Updated: open-gaps (102 back in the open table), roadmap (P11-11 status), tracker (status, finished_at cleared, P11-11 agent run 4953.9 s / 284,653 tokens / 130 tool uses), HANDOFF, and an orchestrator note in the [P11-11 results](../experiments/2026-11-19-p11-11-emg-nonvacuous/results.md). Gap 104 / P11-12 unchanged.
- Bug fix: `experiments/2026-11-19-p11-09-emg-trust/run.py` called `clopper_pearson(k, n, 0.05)`; the third argument is the confidence level, so it gave a 5 % interval. Now 0.95. No number on the [P11-09 results](../experiments/2026-11-19-p11-09-emg-trust/results.md) page changes (it quotes the scorer's interval). `results.json` fields `arms.{P,L,H}.wrong_commit_cp95` were [0.0, 0.0006]; recomputed from the stored counts to [0.0, 0.003] / [0.0, 0.003] / [0.0, 0.0031]. A search of `src/` and the other experiment runners found no other misuse.

## [2026-11-19] setup | P11-12: acoustic no-signal gate for the EMG guard (gaps 104 and 102 closed; new gap 105)
- Pre-registration `f63da8a`, code `3a0572b`, results `a93aa50`: [results](../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md). Gate from the decoder argmax path only (greedy key emissions >= 15, 1.84 <= keys/s <= 17.28; fitted on the calibration tuning part).
- All arms certified, safe, non-vacuous, all P11-09 controls pass (test time-shuffled / zero EMG 0 / 1,221): sentence S v0.1 4.10 [1.99, 6.60] > no-BCI 3.09 (not clearly above); SL 5.08; prefix X v0.2 4.25 (null 6.2 % -> 0 %). Gate drops 2.2 % of real windows.
- No score card (intended-text target; the track scorer uses raw keys): new gap 105 = P11-13.
- Updated: open-gaps (102 and 104 closed, 105 added), roadmap (P11-11 and P11-12 done, P11-13 new; P11-12 depends-on wording fixed), tracker, HANDOFF, dashboard.

## [2026-11-19] setup | New roadmap items: languages, devices, UI, SDKs, production use (gaps 106-116)
- Source: user question "is this for every language, all devices, UI, SDK, production integration?".
- New items (roadmap, open gaps, tracker): P14-34 language-agnostic pipeline audit (106), P15-30 first non-English result on SpanishBCBL (107), P15-31 non-Latin scripts scan (108), P15-32 multilingual LM grounding (109), P4-15 device support matrix (110), P14-35 end-user typing UI (111), P14-36 usability study (112, `externally_blocked`), P2-12 iOS / mobile binding (113), P3-11 collector 24 h soak (114), P14-37 end-user installer (115), P8-07 effort-weighted progress view (116).
- Already covered, cross-referenced only: P4-05 / M6-02 (consumer devices), P4-06 / M6-12 (real-device tests), P14-07, P8-05 + docs site plan T11 (SDK API docs), P2-02 / P2-05 (C core, C# / Kotlin), P3-03 (OS text input), P14-09 (AAC app), gap 37 = P3-06 (EMG latency), M6-13 / M6-15 (live-path soak), M6-04 (real-user eWPM).
- No existing item moved, changed or was removed. Dashboard rebuilt.

## [2026-11-19] setup | P11-13: intended-text scoring for the emg2qwerty track (gap 105 closed)
- Scorer: versioned manifest field `target` for emg2qwerty: `raw_keys` (default, unchanged; the committed P11-09 cards rescore equal) or `intended_text` (rule `intended-text/1`, Backspace applied, same as the P11-11 `resolve`). Truth, outputs and the no-BCI reference use the target text. Code `698bbe8`; docs: benchmark-submission, benchmark-tracks.
- Leaderboard: each target in its own table with its own no-BCI row; `[target: intended_text]` in the entry name.
- Cards (`ca73b5c`, declared subset, research only): P11-12 arm S certified safe WPM v0.1 4.10 [1.99, 6.56] vs no-BCI 3.09; SL 5.08 [2.54, 7.95]; controls pass. Same value, commits and words as P11-12; CI differs only by the bootstrap cluster label order. [results](../experiments/2026-11-20-p11-13-intended-text-cards/results.md)
- Also: the closed-gaps table in open-gaps had its `|---|` separator in the middle of the table; moved under the header (no content change). Tracker: P11-12 agent run added (2382.304 s, 182,033 tokens, 61 tool uses).

## [2026-11-19] setup | P14-34: language audit and per-language config (gap 106 closed; new gaps 117-119)
- Audit `857dcf1`: [docs/language-support.md](../docs/language-support.md) lists about 40 English assumptions (file:line, impact for es / zh / ar / hi, config key, risk, state).
- Code `2b5c80f`: `fidetype.lang` (registry by BCP 47 tag). `en` default reuses `VOCAB` / `normalize_text` / `str.split`, so English outputs are bit-identical (pinned by `tests/test_lang.py` and `tests/fixtures/lang/`). `es` provisional (ñ, accents, ¿ ¡). `zh` stub: words and WPM raise `WordsNotDefinedError`, never a silent number.
- Language tag in the model manifest and the trust guard (saved only if not `en`); `safe_wpm.load_trials_jsonl(language=)`. Spanish config runs end to end on synthetic input.
- Updated: open-gaps (106 closed; 117 P14-38, 118 P14-39, 119 P14-40 added), roadmap, tracker, HANDOFF, docs index, dashboard.

## [2026-11-19] setup | P15-08 E1a results: cross-body pretraining null at minutes scale (H1 fails, C2 fails); new gap 120
- [Results](../experiments/2026-11-19-p15-08-e1-cross-body/results.md) against the plan `60620ab`; aggregates in `results/summary.json`. Run 10:28-20:00, 41 adaptation runs + text pretraining; one machine-sleep crash (S-b30-s0), clean resume at step 1000, no lost or repeated step.
- Verdicts: V1 pass (E at all 0.395); H1 fail (0 of 3; T better than E at 10 and 30 min); H2 fail; H3 fail; H4 partial; C1 pass; C2 fail (0.836 vs 0.810). Roadmap rule passes as written only by ≤ 1 CER point (CI includes 0).
- Mean test CER R / T / E / S at 3, 10, 30, 100 min, all: R 0.865, 1.327, 0.851, 0.837, 0.613; T 0.960, 0.863, 0.786, 0.777, 0.805; E 0.957, 0.884, 0.812, 0.767, 0.395; S 0.919, 0.922, 1.003, 0.919, 0.925.
- Records: P15-08 stays `in_progress` (KT-sEMG arm); new gap 120 = [P15-33](questions/roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms); P14-33 (gap 101) can start; README F3 row and north-star E1 row updated.

## [2026-11-19] setup | P14-33: Willett handwriting decoder `willett-hw` in the pretrained registry (gap 101 closed; new gap 121)
- Code `b6dd77c`, [results](../experiments/2026-11-19-p14-33-willett-hw/results.md), [docs](../docs/pretrained-decoders.md). `willett-hw` v1 `available`: P15-08 run R-all-s0 (random init, Willett CC0 data only, final step 3000); runtime `xbody-ctc` (NumPy), reader `read_willett_session`; weights local only (CC0-1.0 provisional, D11; not hosted, gap 98); language `en`.
- Card metric rerun with `load("willett-hw")` on CPU: test greedy CER 0.3051 (1,052 / 3,448), equal to the PyTorch value on 80 / 80 sentences. Card: weak, seed 1 failed (0.920), no LM, descriptive only; its split differs from the benchmark track `willett-hw` (193 of 254 track test trials in its training pool).
- Guard calibration stopped by low machine memory: new gap 121 = [P14-41](questions/roadmap-standard.md#p14-41-trust-guard-for-willett-hw). PyTorch-on-CPU comparison not run (same reason).
- P14-12 (gap 26) and P6-06 (gap 28) can now use this decoder (noted in their rows; not done). `fidetype decoders list` shows the proposed weights licence.
- Updated: open-gaps (101 closed, 121 added), roadmap, tracker, HANDOFF, publishing checklist section J, dashboard.

## [2026-11-19] setup | P11-07: character LM inside the CTC beam for the emg2qwerty EMG decoder (gap 87 closed; new gaps 122-123)
- Pre-registration `d168c51`, code `9e12a97`, amendment 1 `27f6d08` (CPU model chunk timed with the NumPy CRT; the ROCm torch CPU build is BLAS-bound), results `1bd41d9`, [results](../experiments/2026-11-20-p11-07-emg-beam-lm/results.md). Research only, aggregates only.
- Own causal CTC prefix beam with shallow fusion of the leak-free Tatoeba 6-gram on the intended text; tuned on the 765 track-val tuning prompts (w 0.5, beta 1, beam 8). Session CER (8 track-test sessions, mean over users): greedy 14.66 % -> 10.10 % (8 / 8 users); beam 64 9.13 %; Table 3 fine-tuned no LM 11.28 %, LM 6.95 %. Intended-text CER 15.16 % -> 9.75 %. Lexicon term no help. C1 0.985. Greedy reproduces P11-01 on its 16 sessions (15.0898 %).
- Latency: beam push p95 <= 0.7 ms per 40 ms chunk; end-of-window guard work p95 61-70 ms for every beam; CPU model chunk p95 47 ms (GPU 4 ms). The 50 ms CPU rule fails (evidence for gap 37; new gap 122 = [P3-12](questions/roadmap-standard.md#p3-12-guard-end-of-window-cost-and-cpu-acoustic-model-inside-the-50-ms-budget)).
- P11-12 arm S with the new decoder: certified 3.37 [1.92, 5.18] (P11-12: 4.10); SL 3.16. No new card. New gap 123 = [P11-14](questions/roadmap-standard.md#p11-14-guard-confidence-for-the-in-beam-lm-decoder).
- Updated: open-gaps (87 closed, 37 evidence, 122-123 added), roadmap (P11-07 done, P3-06 evidence, P3-12, P11-14), tracker, HANDOFF, dashboard.

## [2026-11-19] setup | Records: agent run numbers filled; new gap 124 (CI latency-budget flake)
- Tracker agent runs filled: P11-13, P14-34, P14-33, P11-07 (run 1 + finish run), P15-08 write-up run (null stats replaced). P11-11 and P11-12 checked (already filled). The three helper runs (README update after P15-26, gap-102 reopen, language/device/UI gap registration) have no record task in the tracker, so they are not recorded.
- Removed the stale phrase "agent run numbers: to be added by the orchestrator" from the P15-26 and P15-27 notes.
- New gap 124 = [P2-13](questions/roadmap-standard.md#p2-13-ci-latency-budget-tests-flake-on-shared-runners): CI run 44673291448 (commit `8180a30`) failed `tests/test_collector_pipeline.py` (emg-key WebSocket latency p95 320 ms vs the 50 ms budget, windows-latest, Python 3.12); the rerun passed.
- Updated: open-gaps (124 added), roadmap (P2-13), tracker (P2-13 `todo`), dashboard.

## [2026-11-20] setup | P11-14: guard confidence for the in-beam LM EMG decoder (gap 123 closed; new gaps 125-126)
- Pre-registration `39f6432`, code + amendment 1 `a3d50eb`, card script `659616f`, results `db96a4e`, leaderboard `ecd3773` ([results](../experiments/2026-11-20-p11-14-emg-lm-confidence/results.md)). Research only; aggregates only; CPU only.
- Primary arm L-FL (selected on calibration tuning items only): certified safe WPM v0.1 **6.80 [4.49, 9.63]**, 285 commits, 52 wrong; above P11-12 S 4.10 / SL 5.08 and P11-07 S 3.37 (reproduced exactly); first EMG CI above no-BCI 3.09; all controls pass.
- The gain comes from the fused posterior over a wider competitor set plus the LM per character; the acoustic-only posterior fails.
- New intended_text card `emg2qwerty__p11-14-intended-lfl-subset8__guard`; leaderboard regenerated, `--check` passes.
- New gaps 125 = [P11-15](questions/roadmap-standard.md#p11-15-latency-cost-of-the-p11-14-confidence) (latency cost of the confidence), 126 = [P11-16](questions/roadmap-standard.md#p11-16-p11-14-confidence-signals-for-prefix-commits) (prefix commits). P15-25 (gap 91) note: use decoder FL + confidence L-FL.
- Updated: open-gaps (123 closed, 125-126 added), roadmap (P11-14 done, P11-15, P11-16, P15-25 note), tracker, dashboard, HANDOFF.

## [2026-11-20] setup | P17-00: roadmap phases P17 (daily use) and P18 (reach) added after the roadmap
- The user approved the post-roadmap list ("P17+"). Two new phases come after P1–P16. No existing item moved, renumbered or removed.
- **P17 Daily use: product, people and privacy** (2028): P17-00 (scope, done), P17-01 daily-use AAC app on the trust guard, P17-03 own data protocol + consent, P17-06 on-device learning, P17-07 federated / self-supervised adaptation, P17-08 hosted hub build + staging, P17-10 regulatory map. Externally blocked: P17-02 home use, P17-04 ethics approval, P17-05 volunteer recordings, P17-09 hub launch (user publishes), P17-11 clinical study or filing.
- **P18 Reach: hardware, models, languages, outputs, standards** (2028 → 2029-06): P18-01 open EMG wristband design, P18-02 driver, P18-04 cross-body foundation model, P18-05 zh and other languages, P18-06 commands and cursor, P18-07 speech output (all under the no-false-words guarantee), P18-08 standards package. Externally blocked: P18-03 prototype build, P18-09 standards body work item.
- Each item has a done criterion and dependencies on existing items (P14-35, P14-37, P12, P13, P5-04, P5-05, P15 F1 / F3, P15-30 … P15-32, P14-38 … P14-40). P16 (write side) is not repeated.
- Updated: [roadmap](questions/roadmap-standard.md#p17-daily-use-product-people-and-privacy-added-2026-11-20-after-the-roadmap) (P17, P18 sections, sequencing row, intro), diagram 11 (two teal rows; caption in slides.json), tracker (milestones P17, P18; 21 tasks), dashboard.

## [2026-11-20] setup | P14-42 and P14-43: adapter catalogue + contributor template, 10-minute tutorials (gaps 127-128)
- The user approved two adoption items after a comparison with LangChain history (17,256 commits: about 38 % integrations, 31 % docs, 11 % core; 3,748 contributors). Fidetype has 395 commits and 1 author.
- **P14-42** (gap 127): adapter catalogue page + machine-readable registry (device or dataset, signal type, status, licence notes, test coverage), planned entries for common non-invasive devices and public datasets, a cookiecutter-style template and a CONTRIBUTING.md section; done when 2 new adapters from the template pass the synthetic conformance test in CI. Depends on P4-15 (gap 110), P4-01, P4-02, P4-05.
- **P14-43** (gap 128): at least 3 tutorials (pretrained decode; trust guard + safe WPM; benchmark score), CPU, public or synthetic data, each under 10 min; done when all 3 pass in CI and are timed. Depends on P14-01, P14-03, P14-05, P13, P14-30 (gap 98).
- Records only: [roadmap](questions/roadmap-standard.md#p14-42-device-and-dataset-adapter-catalogue-and-contributor-template), [open gaps](questions/open-gaps.md), tracker, dashboard. No existing item moved, renumbered or removed. Diagram 11 lists phases only, so it did not change.

## [2026-11-20] setup | P14-43: 10-minute tutorials (gap 128 closed; new gaps 129-131)
- Three tutorials in `tutorials/`: (1) decode with a pretrained decoder, (2) trust guard + safe WPM, (3) score on the benchmark. Each has a synthetic mode (no download; a toy model or a simulated decoder made at run time) and a documented real-data mode (B2T '25 T15; KT-sEMG). Pages: [docs/tutorials.md](../docs/tutorials.md) and one page per tutorial.
- Smoke test `tutorials/test_tutorials.py` + CI workflow `.github/workflows/tutorials.yml` (Linux + Windows, clean venv, numpy only). CI: green (run 44723379731: ubuntu-latest 0.4 / 62.5 / 0.2 s, windows-latest 0.9 / 94.7 / 0.4 s, all under 10 min).
- Times: local CPU (Ryzen 7 9800X3D desktop, Windows, Python 3.12): tutorial 1 0.4 s, tutorial 2 79.3 s, tutorial 3 0.4 s (pinned to 2 CPUs: 0.4 / 77.9 / 0.4 s; clean venv with numpy only: 1.6 / 77.5 / 0.4 s). real-data modes on the project machine (local weights, not in CI): T15 decode 5 trials 12.4 s; T15 guard + safe WPM 65 val_eval trials 48.3 s (10 commits, 5 wrong, safe WPM 1.49 above-alpha on this small subset; all 701 trials: 2.23 certified, P14-05); KT-sEMG run28 score 47.4 s (22 / 172 units, key error 0.748, vacuous).
- The synthetic numbers are toy numbers; the pages say so. The real T15 subset (65 trials) is `above-alpha` (5 wrong commits), shown as is; the full 701-trial result stays 2.23 certified.
- API friction registered as gaps 129 (P14-44, pretrained API ergonomics), 130 (P14-45, decisions to safe WPM in one call), 131 (P14-46, benchmark glue). Real-data modes need local weights until gap 98 (P14-30) closes.

## [2026-11-20] query | P15-29: safe-WPM interval that includes the calibration draw (gap 103 closed)
- Pre-registration `d7169cf`, code `8180a30`, results `c61d215`: [results](../experiments/2026-11-20-p15-29-calibration-ci/results.md). CPU only, two detached workers, 2026-11-19 20:16 to 2026-11-20 02:56.
- Method: a two-level bootstrap. Outer: 40 T15 / 20 T12 calibration draws (resample inside the calibrate fit / policy / LTT parts, full guard recalibration, pinned T / tau / lambda). Inner: 2,000 trial resamples of the fixed evaluation set. A draw that is not certified earns 0.
- T15 L1 safe WPM v0.1: **5.18 [0.00, 6.99]**. The lower end is not above the no-BCI 4.0153, so the verdict is "above, but inside the combined interval". 2 / 40 draws are above alpha on the test set; the certified draws range from 3.50 to 6.82. Exploratory rules give lower ends of about 3.6. The trial-bootstrap CI of one draw was [4.25, 5.57].
- T12: 1.05 [0.00, 3.18], not above 4.11 (10 certified, 6 above alpha, 4 vacuous). The X4 code check passes; pinning T / tau / lambda changes the value by at most 0.15 (X3).
- New optional `fidetype.benchmark.safe_wpm.calibration_draw_interval` + tests; docs/safe-wpm.md section 6b (PROPOSED reporting addition). Open gaps, roadmap, tracker, dashboard and HANDOFF updated. The README claim about the T15 lower end must change (not edited here).

## [2026-11-20] lint | P15-29 headline correction: T15 safe WPM above gaze typing on average, not reliably
- The old public claim "the lower end of the T15 safe WPM interval is above gaze typing (4.02)" is no longer supported. P15-29 ([results](../experiments/2026-11-20-p15-29-calibration-ci/results.md)) gives 5.18 [0.00, 6.99] with calibration variation (K = 40).
- Corrected: README.md (safe WPM paragraph, F2 limits row), [overview](overview.md), [north star](questions/north-star.md) frontier row, [index](index.md) line, [safe WPM write-up](questions/frontier-safe-wpm.md) (short answer, steps table, new P15-29 section, limits, our take, still open), [E3 write-up](questions/frontier-e3-hallucination.md), a note on roadmap item P14-23.
- The single-draw CI 4.91 [4.25, 5.57] stays, with the statement that it does not include calibration variation. The EMG P11-14 result 6.80 [4.49, 9.63] stays valid; its CI also does not include calibration variation.
- No paper draft makes the claim (papers/ checked), so no correction note. docs/safe-wpm.md section 6b already states P15-29 correctly.
- New gaps: 132 = [P15-34](questions/roadmap-standard.md#p15-34-calibration-inclusive-t15-safe-wpm-lower-end-above-gaze-typing) (calibration-inclusive T15 lower end above 4.0153), 133 = [P11-17](questions/roadmap-standard.md#p11-17-calibration-inclusive-safe-wpm-interval-for-the-emg-p11-14-l-fl-guard) (same interval for the EMG L-FL guard). Open gaps, roadmap, tracker, dashboard updated.
- The user decides at the weekend whether to adopt docs/safe-wpm.md section 6b (calibration-inclusive reporting), together with safe-wpm v0.2.

## [2026-11-20] setup | P14-42: adapter catalogue, conformance helpers, template; new EDF/BDF and OpenBCI GUI readers (gap 127 closed; new gaps 134-135)
- Registry `fidetype.adapters.registry`: built from the `ADAPTER_INFO` of each adapter module and `planned.py` (no hand-kept copy). Generated [docs/adapters.md](../docs/adapters.md) and `docs/adapters.json`; `--check` runs in pytest, so CI fails on drift. 17 adapters in the repository (14 tested, 3 experimental, none tested on a real device), 16 planned rows.
- Conformance helpers `fidetype.adapters.testing`: `assert_source_conforms` (the `fidetype live` source protocol; NTS 4.1 / 4.2 meta rules; LSL-binding channel labels and units; times; markers; end; `ValueError` on bad input) and `assert_nts_conforms` (the NTS conformance suite at a level).
- Template `templates/adapter/` + `python -m fidetype.adapters.registry new <id>`; [CONTRIBUTING.md 7.1](../CONTRIBUTING.md#71-add-a-new-adapter-in-about-50-lines).
- New adapters from the template (synthetic files only): `edf` (EDF / EDF+ / BDF; 96 lines, 70 code lines) and `openbci-gui` (67 lines, 43 code lines). EDF is above the 50-line goal.
- Code `8167853`, CI run 44722287677. Updated: roadmap (P14-42 done, P4-15 progress note, P4-16, P4-17), open gaps (127 closed, 134-135 added), tracker, HANDOFF, dashboard.

## [2026-11-20] setup | P14-41: willett-hw trust guard (offer-only; gap 121 closed; new gaps 136-137)
- Memory cause of the P14-33 stop: the CTC prefix beam search kept every prefix it ever made (T^2 growth on flat null frames; 17.9 GB in a synthetic probe) and the forced alignment held a (T, S) float64 array. Fixed exactly in `fidetype.lm.beam` (caches cut to the beam, frame-wise alignment in groups), with tests. Run peak 1,194 MB.
- Pre-registration `4565cc1`, then the run (CPU, 03:29-04:51). Guard `tcfg-39aac48688b8bd12` on the 106 val sentences: returned, LTT not feasible (40 LTT items < 45), so it never commits (pre-stated). Test (80): 0 commits, 77 offers, 3 withholds; safe WPM v0.1 0.00 (vacuous). All null controls pass.
- Packaged as a release file of `willett-hw` (local, SHA-256 in the manifest, `trust` set, `commits: never`); docs/pretrained-decoders.md updated. [Results](../experiments/2026-11-20-p14-41-willett-guard/results.md), commit `b26341c`.
- New gaps: 136 = [P5-31](questions/roadmap-standard.md#p5-31-null-control-for-offers) (offers on frame-shuffled input 77/80, as on real input), 137 = [P5-32](questions/roadmap-standard.md#p5-32-memory-bound-for-the-vector-beam-search-and-the-lm-caches) (vector beam path and LM caches).

## [2026-11-20] setup | Records: agent run numbers, open-gaps table fix, new gap 138 = P14-47, two link fixes
- tracker.json: agent runs added for P11-14 (run 1 not captured; resume run), P15-29 (run 1, resume run, headline correction), P15-33 (run so far; GPU job still running), P17-00, P14-42 (roadmap-entries run for P14-42 + P14-43, recorded once; build run), P14-43, P14-41, and the earlier records run (commit `fc842aa`) on M0-12. The notes "to be filled / added by the orchestrator" are replaced.
- [Open gaps](questions/open-gaps.md): rows 134 (P4-16) and 135 (P4-17) are open `todo` gaps; they moved from "Closed gaps" to the open table. Content unchanged.
- New gap 138 = [P14-47](questions/roadmap-standard.md#p14-47-certified-non-vacuous-trust-guard-for-willett-hw-commits--0): certified, non-vacuous trust guard for `willett-hw` (commits > 0). P14-41 closed gap 121 under its pre-registered rule, but the guard never commits (LTT infeasible with 106 val sentences, safe WPM vacuous). Depends on about 120+ calibration sentences, a stronger decoder (gap 26 = P14-12, gap 120 = P15-33) and gap 136 = P5-31. Roadmap, open gaps, tracker (`todo`); the gap 121 row and the P14-41 roadmap entry point to it.
- Broken links fixed: `{R}` placeholder in [frontier-e3-hallucination](questions/frontier-e3-hallucination.md) (now the P15-22 results page); collector anchor in the roadmap (heading now ends "(P7-05, P7-07)"). docs/safe-wpm.md has no broken link. `node tools/hygiene/links.js --ci`: OK.

## [2026-11-20] query | P15-33: E1 low-data recipe search (val-C2 pass, test C2 and V1 fail; gap 120 stays open; new gaps 139-140)
- Pre-registration `a2906d8`, amendment 1 `415b481` (performance only: pad stretched batches; first run restarted). The amendment header time is corrected from 22:50 to 22:44, with the correction disclosed in plan.md.
- GPU run 2026-11-19 22:39 - 2026-11-20 07:24 (8.75 h; plan ≤ 10 h; no crash). Val-only search of 4 recipes at 30 min picked **A** (full fine-tune + strong regularisation and augmentation): arm E val 0.769, deranged 0.871 vs needed 0.869.
- Test grid with A: **C2 fails** (deranged E 30 min 0.847 vs needed 0.873), **V1 fails** (best at all E 0.713 > 0.50; A over-regularises at full data, R 0.976), so **H1-H4 are inconclusive**. C1 pass. E at 3 / 10 / 30 min 0.858 / 0.780 / 0.766 (E1a 0.957 / 0.884 / 0.812), descriptive.
- [Results](../experiments/2026-11-20-p15-33-low-data-recipe/results.md). Gap 120 stays open (`in_progress`, partial). New gaps 139 = [P15-35](questions/roadmap-standard.md#p15-35-e1-synthetic-sentence-augmentation-for-the-minutes-scale-recipe-test-c2) (synthetic sentences, test C2) and 140 = [P15-36](questions/roadmap-standard.md#p15-36-e1-budget-matched-recipe-so-that-v1-and-h1-h4-are-valid) (budget-matched recipe, V1).

## [2026-11-20] query | P15-34: safety-margin guard for the calibration-inclusive T15 safe WPM (criterion not met; gap 132 stays open; new gap 141)
- Pre-registration `025e928`; stage S lever selection on `val_select` only `d7f224b` (bootstrap world, 28 arms; no arm predicted above 4.0153). A larger calibration set was not possible without `val_eval` trials.
- Main run 2026-11-20 05:15-09:51, CPU, 40 new calibration draws x 4 arms, peak 2.87 GB per worker. X4 passes (z0 = P15-22 701 / 701, 4.91, [4.25, 5.57]).
- Primary A1 (alpha 0.05, delta 0.025): **4.90 [3.11, 6.44]**, 40 / 40 certified; the lower end is below 4.0153, so the criterion is not met. A2 (0.04, 0.1) identical; A3 (0.05, 0.01) 4.58 [2.47, 6.17]. Reference A0 (P15-29 settings, new draws) 5.35 [4.05, 6.81], 40 / 40 certified (descriptive). The margin costs 0.45-0.77 per draw and widens the between-draw spread. [Results](../experiments/2026-11-20-p15-34-margin-guard/results.md), commit `f17647e`.
- New gap 141 = [P15-37](questions/roadmap-standard.md#p15-37-lower-variance-calibration-for-the-calibration-inclusive-safe-wpm) (lower-variance calibration or more labelled data). No public claim changes (README, overview, north-star, frontier-safe-wpm unchanged).

## [2026-11-20] query | P3-12: in-beam LM EMG decoder plus guard inside the 50 ms CPU budget (gap 122 closed; new gap 142)
- Pre-registration `cfbc26e`; amendments `a3d9f10` (wait for a quiet machine), `b32faab` (time stamp), `eaa8152` (wait up to 8 h), `6d4fdbd` (bug fix: the latency stage did not load the P11-12 gate; crash at 09:52:33 before any timing; smoke dry run added); results `3a0fd49`.
- Profile: `guard.decide` was almost all of the end-of-window cost (per-frame JSON events and audit hash); the P11-07 model chunk recomputed its 121-frame receptive field.
- New code: `fidetype.pretrained._crt.CRTStream` (streaming model); `TrustGuard.session()` -> `GuardSession` and `StreamingTrustLayer.push_frames` (incremental guard decision); 13 targeted tests.
- Clean timed run (21:45-22:10, class timing, 1 thread): decision p95 **6.39 ms** (budget 50 ms), chunk p95 3.48 ms; the clean re-measured P11-07 path is 32.6 ms at the end + 20.5 ms model. Same decisions as the offline guard 3,663 / 3,663; safe WPM v0.1 3.37 unchanged.
- The pre-registered streaming-model tolerance (1e-5) failed (3.1e-5; float32 rounding; float64 forms agree to 3e-15) -> gap 142 = [P3-13](questions/roadmap-standard.md#p3-13-streaming-crt-model-in-the-decision-loop). Gap 37 (P3-06, collector profile) stays open with an evidence line.
- [Results](../experiments/2026-11-20-p3-12-emg-latency-budget/results.md).

## [2026-11-20] query | P15-25: E1a readout with the same character LM (gap 91 closed; new gaps 143-144)
- pre-registration `885f9c5`, code `29798a7`, results `44c2d8a`. All 41 E1a `final.pt` runs re-scored with one LM and one beam setting, fixed before the re-score: decoder F (P11-07, Tatoeba 6-gram, w 0.5, beta 1, beam 8) primary; FL (research-only lexicon), B0, Fv (val-tuned) secondary.
- C0: our GPU log-probs reproduce the E1a greedy edits exactly. H1 fails again (0 / 3); H4 partial -> fail; V1 pass (0.271); C1 pass; C2 fails. The minutes-scale null is not an LM artefact.
- Full data: E 0.395 -> 0.271, R-ball-s0 0.305 -> 0.173, T 0.805 -> 0.783 (H5 E beats T at all: pass, robust). The LM helps where the decoder reads the signal.
- LM overlap: 13 of 80 test sentences are in the Tatoeba export -> gap 143 = [P15-38](questions/roadmap-standard.md#p15-38-e1-lm-readout-with-the-willett-texts-blocked-from-the-lm). `willett-hw` with the F readout + no-signal gate -> gap 144 = [P14-48](questions/roadmap-standard.md#p14-48-willett-hw-with-the-same-lm-readout-and-a-no-signal-gate).
- [Results](../experiments/2026-11-20-p15-25-e1-same-lm/results.md).

## [2026-11-20] setup | Records: P15-38 done, P14-44/45/46 done, P14-48 run (gap 144 open), new gaps 145-149
- Gap 143 = [P15-38](questions/roadmap-standard.md#p15-38-e1-lm-readout-with-the-willett-texts-blocked-from-the-lm) closed: Willett-blocked Tatoeba 6-gram, no E1 verdict changes; E full data 0.271 -> 0.273, R-ball-s0 0.1734 -> 0.1743 ([results](../experiments/2026-11-20-p15-38-e1-lm-willett-blocked/results.md)).
- Gaps 129, 130, 131 = P14-44, P14-45, P14-46 closed (commits `6f7fade`, `7c455b7`, `9ebf38a`; CI runs 44878237413, 44878237441 green).
- Gap 144 = [P14-48](questions/roadmap-standard.md#p14-48-willett-hw-with-the-same-lm-readout-and-a-no-signal-gate) stays open: LM readout packaged (opt-in, test CER 0.1760 gated); N1 fails (13 / 80 time-shuffled inputs emit text); guard `tcfg-8fa3866deec917f3` offer-only ([results](../experiments/2026-11-20-p14-48-willett-lm-readout/results.md)). Evidence added to gaps 138 (P14-47) and 136 (P5-31).
- New gaps 145 = [P14-49](questions/roadmap-standard.md#p14-49-no-signal-gate-for-willett-hw-that-stops-time-shuffled-input) (gate), 146 = [P14-50](questions/roadmap-standard.md#p14-50-willett-blocked-tatoeba-lm-as-the-willett-hw-lm-readout) (Willett-blocked LM readout), 147 = [P14-51](questions/roadmap-standard.md#p14-51-toy-models-for-the-xbody-ctc-crt-ctc-and-key-lda-runtimes), 148 = [P14-52](questions/roadmap-standard.md#p14-52-kt-semg-item-count-from-the-key-log-alone), 149 = [P14-53](questions/roadmap-standard.md#p14-53-tutorial-3-real-mode-re-run-after-the-p14-46-changes).
- Tracker: agent runs for P3-12, P15-33 write-up, P15-34, P15-25, P15-38, P14-48, P14-44/45/46 (one run), M0-12 records. README: `m.decode_file(...)` and `m.decide(stream)` (no deprecated call). HANDOFF: finished background rows removed. Written 2026-11-20 23:37.

## [2026-11-21] query | P14-49 + P14-50: no-signal gate C5 and the Willett-blocked LM for `willett-hw` (gaps 144-146 closed; new gaps 150-151)
- Pre-registration and code `76747e8`, results `dcc344b`. Val-only selection over six candidates chose C5, a logistic score of five posterior features.
- Test (80 sentences): time-shuffled 2 / 80, zero 0 / 80, uniform 0 / 80 emit; real gated 1 / 80; N2 pass (frame-shuffled CER 0.881). CER 0.1743 ungated (= P15-38), 0.1746 gated.
- Guard `tcfg-26ae951a20a0cddd`: not certified (40 < 45 LTT), offer-only, safe WPM 0.00 (vacuous). Gap 144 (P14-48) closed: D1 is now met (orchestrator decision).
- Frame-shuffled frames pass C5 (79 / 80) -> gap 150 = [P14-54](questions/roadmap-standard.md#p14-54-frame-order-aware-no-signal-gate-or-offer-check-for-willett-hw); C5 robustness -> gap 151 = [P14-55](questions/roadmap-standard.md#p14-55-robustness-check-of-the-willett-hw-gate-c5).
- [Results](../experiments/2026-11-20-p14-49-willett-gate-blocked-lm/results.md).

## [2026-11-21] query | P5-31 + P5-32: offer null control and bounded vector beam memory (gaps 136-137 closed; new gaps 152-154)
- Code `5a44e1b` (P5-32), `534feae` (P5-31), re-check `367ad72`. `calibrate(offer_control="warn" | "refuse" | "off")`, default warn; `sheet.offers`; `recheck_offer_control`.
- All four packaged guards fail the offer null control; warn mode, so no status changes; commit counts equal the sheets. `t15-m4-13` stays certified for commits.
- P5-32: vector beam prefix caches and LM row caches bounded, exact; T = 10,000, V = 98: push peak 59 -> 22 MB.
- New gaps 152 = [P5-33](questions/roadmap-standard.md#p5-33-offer-policy-that-withholds-on-no-evidence-input-and-the-offer-control-default), 153 = [P14-56](questions/roadmap-standard.md#p14-56-offer-control-result-in-the-packaged-manifests-and-model-cards), 154 = [P2-14](questions/roadmap-standard.md#p2-14-windows-pytest-ci-job-within-its-job-timeout) (CI Windows py3.12 job timeout).
- [Results](../experiments/2026-11-21-p5-31-offer-control/results.md).

## [2026-11-21] setup | Records: gaps 136, 137, 144, 145, 146 closed; new gaps 150-154
- Open-gaps list, roadmap, tracker and HANDOFF updated. Gap 138 (P14-47) has new evidence (still offer-only; P5-31 now available).
- Tracker: agent runs for P14-49/50, P5-31/32 and the earlier records run (commit `96cec56`, on M0-12).
- HANDOFF: GPU paused (the user is gaming); P15-37 CPU job running; publishing weekend has begun. Written 2026-11-21 01:11.

## [2026-11-21] query | P14-53: tutorial 3 real mode re-run after P14-46 (gap 149 closed)
- Commit `f797f0f`; [tutorial 3](../docs/tutorials-03-benchmark.md); tutorials CI run 44888427226 green.
- KT-sEMG run28: 22 / 172 units, key error 0.748, eWPM 2.40 (no-BCI 2.82), 22 offers, 0 commits, safe WPM 0.00 (vacuous), all controls pass, 48.2 s on 2 CPUs.
- Key-log-only truth = committed truth file in all 172 rows; both committed `kt-semg` cards rescore exactly. eWPM 2.55 -> 2.40 from the top-3 offers (expected). NaN in `card.json` -> strict JSON, with a test.

## [2026-11-21] query | P14-56: offer-control result in the packaged manifests and cards (gap 153 closed)
- Commit `f2eb771`, updated by `9ce8006`. `trust.offer_control` and `readouts.lm.trust.offer_control` in all four packaged manifests and in `Manifest.card()`; test against the re-check JSON; docs/pretrained-decoders.md; CHANGELOG.
- The blocks are copied by hand: gaps 150 and 155 refresh them from their new re-checks (no new gap).

## [2026-11-21] query | P5-33: offer gate that withholds on no-evidence input (gap 152 closed; new gap 155)
- Pre-registration `a7abc11`, code and results `9ce8006`. `t15-m4-13` passes with the gate `coherence >= 0.1869751254594959` (frame-order feature, default on): uniform and frame-shuffled 0 / 300 offers (were 300 / 300); 54 LTT commits unchanged; real LTT offers 212 / 271; val_eval 104 commits identical to P14-05.
- `kt-semg-lda` negative: no candidate passed the selection; info-only uniform 289 / 300, user nulls 165 / 173, real 63 / 65 (key accuracy 0.248). New gap 155 = [P5-34](questions/roadmap-standard.md#p5-34-offer-gate-for-kt-semg-lda).
- `offer_control` default: orchestrator recommendation "keep warn for now (1 of 4 guards passes); revisit after gap 150"; the decision moved to the user decision list in HANDOFF.md.
- [Results](../experiments/2026-11-21-p5-33-withhold/results.md).

## [2026-11-21] query | P2-14: sharded pytest CI jobs (gap 154 in progress; new gap 156)
- Commits `d0f0d34`, `2af928f`: file-level shards with measured weights (`--shard K/N`, `--file-durations`, `tests/shard_weights.json`); 3 shards per Windows Python, 2 per ubuntu; timeout 30 min; coverage unchanged.
- 5 consecutive green runs (44889116085, 44889286346, 44892071579, 44892213002, 44892707275); slowest job 12.3 min. 5 more needed.
- New gap 156 = [P2-15](questions/roadmap-standard.md#p2-15-faster-slow-test-fixtures-hybrid_setup-and-streaming-calibration): fixtures `hybrid_setup` (121 s) and the streaming calibration setup (91 s), low priority.

## [2026-11-21] setup | Records: gaps 149, 152, 153 closed; gap 154 in progress; new gaps 155-156
- Open-gaps list, roadmap, tracker and HANDOFF updated. Gap 150 (P14-54) has new evidence from P5-33 and a done-when addition (refresh the manifest `offer_control` blocks).
- Tracker: agent runs for P14-53, P14-56, P5-33 and P2-14. New items P5-34 and P2-15 (todo).
- HANDOFF: user decision list (`offer_control` default); P15-37 at 9 of 41 draws; shard-weights maintenance note. `uv.lock` hdf5 extra committed separately. Written 2026-11-21 02:34.

## [2026-11-21] setup | Records: gaps 148, 147, 135, 134, 150, 154 closed; new gap 157
- Closed with green CI `tests` runs: 148 = P14-52 (`05a3f08`, KT count from the key log), 147 = P14-51 (`8ab2cb2`, toy models), 135 = P4-17 (`ae50049`, `fidetype live --source file`), 134 = P4-16 (`b73d9a7`, `edf` / `openbci-gui` readers `tested` on real files).
- 150 = P14-54 closed (pre-registration `09def1e`, results `2c0692f`): `coherence` offer gates for both `willett-hw` guards; gated offer control PASS (frame-shuffled 0 / 300, were 297 / 300 and 289 / 300; real 40 / 40); test real 77 / 80 offers kept. 3 of 4 packaged guards now pass the offer null control. [Results](../experiments/2026-11-21-p14-54-willett-order-gate/results.md).
- 154 = P2-14 closed: 13 consecutive green `tests` runs; slowest pytest job per run 11.4-12.9 min.
- Gap 151 = P14-55 done-when extended (new null types for the `coherence` gate). Gap 138 = P14-47: offers pass, still 0 commits. Gap 152 note: its `willett-hw` part met by gap 150. Roadmap P4-15 progress: catalogue 16 tested, 1 experimental.
- New gap 157 = [P4-18](questions/roadmap-standard.md#p4-18-openbci-gui-reader-on-a-real-gui-v5-recording-and-packet-drops) (OpenBCI GUI v5+ real recording, packet drops; low priority).
- Tracker: agent runs for P14-52, P14-51, P4-17, P4-16, P14-54 and the records passes `abc7781` and `774cbd9` (on M0-12). HANDOFF: offer_control recommendation updated (user decides); P15-37 at 25 of 41 draws; P11-17 agent working. Written 2026-11-21 05:24.

## [2026-11-21] setup | Records: gap 133 (P11-17) closed; EMG headline correction; new gaps 158-159
- 133 = P11-17 closed (plan `7922ecf`, code `eecbac8`, results `a0993be`): EMG L-FL safe WPM v0.1 with K = 40 calibration draws is 5.00 [0.00, 9.55] vs no-BCI 3.09 (P11-14 one calibration 6.80 [4.49, 9.63]); 9 / 40 draws above alpha earn 0; verdict "above, but inside the combined interval". [Results](../experiments/2026-11-21-p11-17-emg-calibration-ci/results.md).
- EMG headline correction (same pattern as P15-29 for T15): README, overview, north star, index, [safe WPM write-up](questions/frontier-safe-wpm.md) (new P11-17 section), docs/safe-wpm.md 6b now say "6.80 [4.49, 9.63] with one calibration; 5.00 [0.00, 9.55] once the calibration draw is counted; above 3.09 on average, not reliably". Roadmap P11-14 and open-gaps rows got the same caveat. Card unchanged.
- New gaps 158 = [P11-18](questions/roadmap-standard.md#p11-18-why-225--of-the-emg-calibration-draws-are-above-alpha) (partition-only draws: why 22.5 % above alpha) and 159 = [P11-19](questions/roadmap-standard.md#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci) (lower-variance EMG guard; depends on gap 141). Notes on gaps 132 and 141.
- Tracker: P11-17 done with its agent run; P11-18, P11-19 todo; records pass `175c55a` on M0-12; P15-37 at 28 of 41 draws; agents working on P2-15 and P3-13. HANDOFF: user weekend list item (headline numbers changed for T15 and EMG). Written 2026-11-21 05:45.

## [2026-11-21] setup | Records: gaps 141 (P15-37), 132 (P15-34), 156 (P2-15) and 142 (P3-13) closed; gap 124 in progress; new gaps 160-163
- 141 = P15-37 closed (method + plan `4e81f16`, code `6de1779`, stage S + addendum `77c3df6`, results `105c5d0`) on the "which calibration size would be needed" branch: primary BMED-3 4.73 [2.60, 6.24] (criterion not met); A0 5.26 [2.95, 6.89]; R120 5.26 [2.94, 6.91]; multi-split cuts the between-draw SD only 4-15 %; about 2,760 calibration items (3.8 x `val_select`) needed. [Results](../experiments/2026-11-21-p15-37-multi-split/results.md).
- 132 = P15-34 closed (orchestrator decision) on its "numbers say why no such guard exists with the T15 data" branch. Its criterion branch (lower end above 4.0153) was NOT met. The goal continues in new gap 160 = [P15-39](questions/roadmap-standard.md#p15-39-labelled-t15-like-calibration-data-for-the-calibration-inclusive-safe-wpm) (labelled T15-like calibration data, externally blocked).
- 156 = P2-15 closed (commits `ee590af`, `03d2308`): `hybrid_setup` 121 -> 27.53 / 27.31 s, streaming setup 91 -> 22.85 / 20.88 s on windows py3.12 CI; exact. 124 = P2-13 in progress (commit `4f74ca2`, CI latency gate mode; 4 of 20 consecutive green CI runs).
- 142 = P3-13 closed (pre-registration `f7f66b0`, results `09d9eb7`): streaming per-user CRT in the decision loop, same decisions as the batch log-probs on 3,663 / 3,663 windows; safe WPM v0.1 3.37 [1.92, 5.18] certified; decision p95 8.02 ms (about 6 x under 50 ms). No new gap. [Results](../experiments/2026-11-21-p3-13-streaming-crt-loop/results.md).
- New gaps 160 = P15-39 (externally blocked), 161 = [P15-40](questions/roadmap-standard.md#p15-40-check-the-1n-assumption-of-the-calibration-size-projection) (1/sqrt(n) check), 162 = [P2-16](questions/roadmap-standard.md#p2-16-hybrid_setup-margin-under-25-s-on-windows-ci) (`hybrid_setup` margin), 163 = [P3-14](questions/roadmap-standard.md#p3-14-re-measure-the-implant-logits-latency-after-p2-15) (stale `implant-logits` latency tables). Gap 159 = P11-19 gets P15-37 as evidence, stays open.
- [Safe WPM write-up](questions/frontier-safe-wpm.md): new P15-34 / P15-37 section and "Still open" rows. HANDOFF: section 6b evidence (K >= 80, better 120; non-credited draw count; certified-only SD) added to user decision item 2.
- Tracker: P15-37, P2-15, P3-13 done and P2-13 in progress with their agent runs; P15-39 externally_blocked; P15-40, P2-16, P3-14 todo; records pass `857c878` on M0-12. Written 2026-11-21 07:48.

## [2026-11-21] setup | Records: gaps 158 (P11-18) and 126 (P11-16) closed; new gaps 164-166
- 158 = P11-18 closed (plan `6ce4245`, code `7537199` + fix `b70aac7`, results `0a75695`): partition-only EMG L-FL draws 3 / 40 above alpha (inside delta; bootstrap 9 / 40; pooled no-shift arm 0 / 40); interval 5.65 [0.00, 9.45] vs 3.09 ("above, but inside the combined interval"); verdict "partly duplicates" (Fisher p = 0.057); clear val / test session shift (Welch p = 3.6e-10). EMG public wording unchanged. [Results](../experiments/2026-11-21-p11-18-emg-above-alpha/results.md).
- 126 = P11-16 closed (plan `ded01cf`, code `0575c8a`, results `82a96bc` + `0d0107c`): EMG LX-FL prefix guard, proposed v0.2 9.47 [6.97, 12.75] with one calibration and 7.18 [0.00, 12.13] calibration-inclusive (7 / 40 draws above alpha); adopted v0.1 2.60 [1.35, 4.27]; H1-H3 and all controls pass. v0.2 stays proposed: no headline. [Results](../experiments/2026-11-21-p11-16-emg-prefix-confidence/results.md).
- New gaps 164 = [P11-20](questions/roadmap-standard.md#p11-20-shift-robust-calibration-for-the-emg-l-fl-guard) (shift-robust calibration for the L-FL guard; secondary K >= 80 arm P draws), 165 = [P5-35](questions/roadmap-standard.md#p5-35-native-calibrate-path-for-external-per-prefix-scores) (native `calibrate` path for external per-prefix scores), 166 = [P11-21](questions/roadmap-standard.md#p11-21-calibration-inclusive-lower-end-above-309-for-the-lx-fl-prefix-guard) (LX-FL calibration-inclusive lower end above 3.09). Notes on gaps 133 and 159.
- [Safe WPM write-up](questions/frontier-safe-wpm.md): one P11-18 sentence in the P11-17 section. HANDOFF: user decision item 2 gets the v0.2 card for EMG prefix guards and the section 6b method question (partition-only outer draws; 9 / 40 -> 3 / 40).
- Tracker: P11-18 and P11-16 done with their agent runs; P11-20, P11-21, P5-35 todo; records pass `37eccfe` on M0-12; P2-13 at 13 of 20 green CI runs; agent working on P15-40. Written 2026-11-21 08:57.

## [2026-11-21] setup | Records: gaps 165 (P5-35), 162 (P2-16), 124 (P2-13) and 157 (P4-18) closed; new gaps 167-168
- 165 = P5-35 closed (commit `c1f14e0`; CI `tests` run 44930128741 green): `fidetype.trust.FrozenPrefixScore` + `calibrate(..., commit_unit="prefix", prefix_score=...)`; the score digest enters the `config_id`. EMG LX-FL reproduced exactly (threshold 0.86; LTT 459 items, risk 0.03268, p 0.04882; 671 commits, 46 wrong; same decisions 1,221 / 1,221 for real, time-shuffled and zero EMG); `config_id` `tcfg-618d4ca57bb9326b`. The offer null control fails in warn mode (60 / 300 vs 157 / 459), noted in the closing row (no fitting open offer-gate gap). [Results](../experiments/2026-11-21-p5-35-external-prefix-score/results.md).
- 162 = P2-16 closed (commits `24b7cc7`, `873f068`): exact speed-ups (prefix-reuse beam search, `_viterbi_fast`); 16,488 randomised comparisons, 0 mismatches; `hybrid_setup` 21.06 / 14.58 / 20.99 s on windows py3.12 CI (was 27.5 s).
- 124 = P2-13 closed: 20 consecutive green `tests` runs since `4f74ca2` (44915291894 to 44928984469); 24 at this pass. The only attempt-2 run (44932516115) passed in attempt 1 too, so no failure is hidden.
- 157 = P4-18 closed by orchestrator decision (commit `300d44f`; CI `tests` run 44935694762 green): Cyton Sample Index drop check (default `on_drop="gap"`), two real GUI v5 files with seconds time stamps (GPL-3.0 Nepali file, 20 drops; CC BY 4.0 Mendeley cp586sfzrt v4, Marker Channel all zero). New gaps 167 = [P4-19](questions/roadmap-standard.md#p4-19-openbci-gui-reader-on-a-real-recording-with-non-zero-marker-channel-values) (real file with non-zero Marker Channel values, externally blocked) and 168 = [P4-20](questions/roadmap-standard.md#p4-20-sample-index-check-on-ganglion) (Ganglion Sample Index rule, low priority).
- [Safe WPM write-up](questions/frontier-safe-wpm.md) "Still open" table: row for closed gap 158 removed; rows for gaps 164 and 166 added; closed gap 96 taken out of the 95 / 96 row.
- Tracker: P5-35, P2-16, P2-13, P4-18 done with their agent runs; P4-19 externally_blocked; P4-20 todo; records pass `cfcf5d4` + `9e039c7` on M0-12. HANDOFF: agents working on P15-40 and P11-20; GPU paused. Written 2026-11-21 10:41.

## [2026-11-21] setup | Records: gaps 164 (P11-20) and 151 (P14-55) closed; new gaps 169-172
- 164 = P11-20 closed (plan `20b5993` before any number, code `d3511df`, results `8cbd7b7`): margin m = 0.0045 from sessions a -> b only, LTT at alpha' 0.0455; arm S 0 / 40 above alpha on test (P11-18: 3 / 40; McNemar p = 0.25); interval 6.13 [2.62, 9.47] vs 3.09 = "above, but inside the combined interval"; K = 80 partition-only 8 / 80, Fisher p = 0.060, "partly duplicates" not firm. EMG public wording unchanged. [Results](../experiments/2026-11-21-p11-20-emg-shift-robust/results.md).
- 151 = P14-55 closed (pre-registration `34f3553`, results `0188deb`): C5 time-shuffled 26 / 800 emit (CP95 0.0448), near-uniform 0 / 800, zero 0 / 80; no coefficient sign change in re-fits, `lo` -1.43 to 2.00; `coherence` offer gate rules C1-C6 pass for both guards; limit `rev_out` (77 / 80 and 78 / 80 offers). Nothing shipped changed. [Results](../experiments/2026-11-21-p14-55-willett-gate-robustness/results.md).
- New gaps 169 = [P11-22](questions/roadmap-standard.md#p11-22-firm-duplicates-verdict-for-the-emg-l-fl-calibration-draws) (firm "duplicates" verdict, low priority), 170 = [P11-23](questions/roadmap-standard.md#p11-23-robustness-of-the-emg-shift-margin-across-session-steps) (shift margin across session steps), 171 = [P14-57](questions/roadmap-standard.md#p14-57-direction-aware-offer-check-for-willett-hw) (direction-aware offer check, low priority), 172 = [P14-58](questions/roadmap-standard.md#p14-58-c5-threshold-rule-without-the-minimum-real-score) (C5 threshold rule without the minimum real score, low priority). Notes on gaps 159 and 138.
- [Safe WPM write-up](questions/frontier-safe-wpm.md): one P11-20 sentence in the P11-17 section; "Still open" table: row 164 removed, rows 169 and 170 added. HANDOFF: user decision item 2 gets the optional shift-margin mention.
- Tracker: P11-20 and P14-55 done with their agent runs; P11-22, P11-23, P14-57, P14-58 todo; records pass `3d8d1e4` on M0-12. HANDOFF: GPU free again; agents working on P15-35 (GPU) and P15-40 (CPU); P15-36 waits on P15-35. Written 2026-11-21 12:14.

## [2026-11-21] setup | Records: gaps 161 (P15-40), 170 (P11-23) and 33 (P6-10) closed; new gaps 173-175
- 161 = P15-40 closed (plan `f83397a`, code and addendum `1d64217`, results `23ae9bd`): D2 between-draw SDs 1.234 / 1.089 / 0.884 at n = 361 / 481 / 722; b_D2 = 0.48 [0.12, 0.83], consistent with 1/sqrt(n); revised n* about 2,520 [1,080, 460,000] (P15-37: 2,764); D1 b = 0.75 gives n*_A about 1,770. The mean is not fixed below 722. The P15-37 decision stands; a tighter exponent folds into gap 160 (P15-39). [Results](../experiments/2026-11-21-p15-40-sqrt-n-check/results.md).
- 170 = P11-23 closed (plan `a03b20c` before any number, code `75e9689`, results `8c2298a`; X6 40 / 40): m2 = 0.0185, alpha'' 0.0314; "the one-step margin of P11-20 under-states the spread"; arm S2 0 / 40 above alpha; interval 5.47 [2.44, 8.77] vs 3.09 = "above, but inside the combined interval"; commits 245 -> 206, safe WPM 6.13 -> 5.47. EMG public wording unchanged. [Results](../experiments/2026-11-21-p11-23-shift-margin-steps/results.md).
- 33 = P6-10 closed (commit `ddb0be3`): `training_data` declaration, overlap check by id / hash-only HDF5 map / text hash, card key `overlap_check`, `--fail-on-overlap`, board marks, CLI `overlap-hashes` / `overlap-list`, 9 tests. Retro check on 36 cards (none changed): no id overlap; M4-12 / M4-13 overlap by text on 16 / 103 units; 8 entries not checked. Deviation: a missing declaration reads "not checked". [Results](../experiments/2026-11-21-p6-10-overlap-check/results.md).
- New gaps 173 = [P11-24](questions/roadmap-standard.md#p11-24-tell-the-two-emg-shift-margins-apart-on-held-out-users-or-new-sessions) (tell the two shift margins apart; may be externally limited by data), 174 = [P6-11](questions/roadmap-standard.md#p6-11-text-overlap-rule-for-tracks-whose-sentences-repeat-by-design) (text-overlap rule; P6-09 now depends on it), 175 = [P6-12](questions/roadmap-standard.md#p6-12-training-data-of-the-published-card-et-al-2024-decoder-for-the-overlap-check) (training data of the published Card et al. 2024 decoder; may be externally limited).
- Gap 139 = P15-35 now `in_progress` (attempt 1 results `6cf8466`: no eligible recipe; attempt 2 = P15-35b, pre-registration `3a95935`, GPU job running). Gap 160 row and P15-39 get the P15-40 evidence. [Safe WPM write-up](questions/frontier-safe-wpm.md): P11-23 and P15-40 sentences; "Still open" rows 161 and 170 removed, row 173 added.
- Tracker: P15-40, P11-23, P6-10 done with their agent runs (P11-23 run 1 usage unknown); P15-35 in_progress; P11-24, P6-11, P6-12 todo; records pass `6e7910a` on M0-12. HANDOFF: only the P15-35b GPU job runs; P15-36 next on the GPU. Written 2026-11-21 15:30.

## [2026-11-21] setup | Records: gap 85 (P13-13) closed; P15-35b GPU job paused
- 85 = P13-13 closed (commit `1168b34`): All 30 pre-P5-23 trust cards (b2t25-t15 ours / published, spanishbcbl-meg, toronto-semg; v0.1 / v0.2 pairs) were refit with the build-step settings and frozen in 15 configs. A pipeline built from the loaded file alone gives the same decisions as each card (0 differences on real input and on both controls). Thresholds and calibration scores are equal; no headline number changed. Every trust card now has `config_id` + `config_id_source`. The new `config_id_problems` check and tests (`tests/test_hub_cli.py`) flag any future trust card without a valid `config_id`. Limit: the toronto v0.1 cards hold only aggregates, so they are checked by commit count; their v0.2 twins are checked per unit. No new gaps.
- Gap 139 = P15-35 stays `in_progress`: the P15-35b GPU job is paused at the user's request (15:49:08; `latest.pt` at step 1347 of arm F-R20/E-b30-s0; arm F+100 finished all 4000 steps; 2.54 GPU h so far); exact resume from the `stop` file. P15-36 (gap 140) waits on it.
- Tracker: P13-13 done with its agent run; P15-35 notes get the pause; records pass `a530a17` on M0-12. HANDOFF: no job runs; P15-35b row PAUSED (user request). Written 2026-11-21 16:15.

## [2026-11-21] ingest | emg2qwerty paper
- P11-10 (gap 90). Raw: `references/papers/emg2qwerty_sivakumar_2024_arxiv_2410.20081.pdf` (arXiv 2410.20081 v3, 17 pages, git-ignored) + pdftotext `.txt`; catalogue row in `references/README.md`. Paper licence CC BY-NC-SA 4.0 (arXiv page).
- New [source page](sources/emg2qwerty.md): 108 users, 1,135 sessions, 346.4 h, 5,262,671 keystrokes (Table 2, p. 5); keylogger labels only; 8 held-out test users (2 val + 2 test sessions each), generic model on 100 users; TDS ConvNet + CTC, 900 ms past / 100 ms future context; Table 3 (p. 9) fine-tuned test CER 11.28 % no LM / 6.95 % with 6-gram char LM, generic 55.38 / 51.78; usable at about 10 % CER or less (p. 9); sEMG-RD is proprietary (p. 9).
- Contradictions recorded: (1) Brain2Qwerty v2 says emg2qwerty used a causal Conformer for handwriting; the paper has a TDS ConvNet for typing with 100 ms lookahead ([v2](sources/brain2qwerty-v2.md), [sync vs async](concepts/synchronous-vs-asynchronous-decoding.md), [entity](entities/emg2qwerty.md)). (2) Licence: README CC BY-NC 4.0 vs paper, `LICENSE` file and arXiv CC BY-NC-SA 4.0; README is the outlier ([public datasets](questions/public-datasets.md), [Meta Neural Band](entities/meta-neural-band.md), [landscape](sources/neural-input-landscape-2026.md)). (3) "Affordable hardware" vs proprietary sEMG-RD ([research directions](questions/research-directions.md), [EEG](concepts/eeg.md), entity).
- Updated: [entity](entities/emg2qwerty.md) (partial banner and `paper-not-ingested` tag removed; hedged facts confirmed), [CTC](concepts/ctc.md) (new emg2qwerty section), [frontier decoder quality](questions/frontier-decoder-quality.md) (10 % usability line), [Meta FAIR](entities/meta-fair-brain-ai.md), [open gaps](questions/open-gaps.md) (P11-07 note: 10.10 % is a with-LM value, fair comparison 6.95 %), index.
- [P11-01 results](../experiments/2026-11-16-p11-01-emg-decoder/results.md): appended "Correction 2026-11-21 (P11-10)": 15.09 % is above the paper's usability line, so the decoder can run live but is not usable as is; link to the source page.

## [2026-11-21] setup | Records: gaps 110 (P4-15) and 90 (P11-10) closed; P15-35b GPU job resumed
- 110 = P4-15 closed (commit `ffc74f4`; CI `tests` and `tutorials` green on `ffc74f4`): Each `ADAPTER_INFO` declares `support` (real-device / replay-only / synthetic-only; planned = untested), `real_data_evidence`, `transport`, `test_covers` and `limits`. The registry refuses unbacked claims. `python -m fidetype.adapters.registry` generates [docs/device-support.md](../docs/device-support.md) (0 real device, 14 replay only, 3 synthetic only, 16 untested), and `--check` plus `tests/test_adapter_registry.py` (21 tests) fail when it is stale. Registry schema 0.2.
- 90 = P11-10 closed (commit `70807b0`): emg2qwerty paper ingested ([source page](sources/emg2qwerty.md)). 108 users, 346.4 h, keylogger labels. Table 3 p. 9: fine-tuned 11.28 % no LM / 6.95 % with LM; the paper calls about 10 % CER or less usable. Contradictions recorded: the Brain2Qwerty v2 "causal Conformer" (the paper uses a TDS ConvNet with 100 ms future context in training), the licence (the paper says CC BY-NC-SA 4.0; the repo README says CC BY-NC 4.0), and "affordable hardware" (the sEMG-RD is proprietary). The P11-01 "usable as is" claim got a dated correction note. The P11-07 comparison in the open-gap list now uses 6.95 % for with-LM.
- New gaps 176 = [P4-21](questions/roadmap-standard.md#p4-21-nts-over-lsl-transport-on-real-decoder-output) (NTS over LSL on real decoder output), 177 = [P4-22](questions/roadmap-standard.md#p4-22-text-nbest-csv-and-json-lines-readers-on-real-decoder-output-files) (`text-nbest` file readers on real decoder output), 178 = [P11-25](questions/roadmap-standard.md#p11-25-revisit-the-p11-08-decoder-target-framing) (matched decoder target for P11-08 / gap 88: no-LM vs LM, lookahead, the about 10 % usability line), 179 = [P11-26](questions/roadmap-standard.md#p11-26-check-the-ctrl-labs-2024-generic-neuromotor-paper) (check the CTRL-labs 2024 generic neuromotor paper; low priority). P11-08 and gap 88 get a pointer to gap 178.
- Gap 139 = P15-35 stays `in_progress`: the user allowed the GPU again, and the P15-35b GPU job was resumed at 16:16 (launcher pid 26708, worker pid 19728), exactly at step 1347 of arm F-R20/E-b30-s0. At 17:30: arm F+50/E-b30-s0-labelshuf, step 2500 / 4000, 0.51 s/step, 3.78 GPU h (cap 8.0 h). P15-36 (gap 140) waits on it.
- Tracker: P4-15 and P11-10 done with their agent runs; P4-21, P4-22, P11-25, P11-26 todo; P15-35 notes get the resume; records pass `b342119` on M0-12. HANDOFF: P15-35b row RUNNING. Written 2026-11-21 17:35.

## [2026-11-21] query | EMG decoder target restated (P11-25)
- New section [matched EMG decoder target](questions/frontier-decoder-quality.md#matched-emg-decoder-target-p11-25-2026-11-21). Bar 1: compare an EMG CER only with the published number of the same condition (emg2qwerty paper Table 3, p. 9; all published numbers have 100 ms lookahead and whole-session decoding): no LM 11.28 %, 6-gram char LM 6.95 %. No published number exists for a causal decoder. Bar 2 (separate): usability, CER at or below about 10 % (p. 9).
- Our numbers: P11-01 15.09 % (no LM, causal; indicative +3.81 points vs 11.28 %); P11-07 10.10 % (LM, causal, beam 8; indicative +3.15 points vs 6.95 %; at the usability line, beam 64 9.13 % below). No matched number exists yet; a no-LM 100 ms lookahead run (P11-08) would give the first.
- Fixed comparisons: [P11-07 results](../experiments/2026-11-20-p11-07-emg-beam-lm/results.md) got "Correction 2026-11-21 (P11-25)" (H2 compared the with-LM 10.10 % with the no-LM 11.28 %); frontier decoder quality "useful range" take corrected (useful for trust tests, not usable for typing); frontier-safe-wpm EMG bullet now names the FL decoder (10.88 %) and its matched reference.
- [P11-08](questions/roadmap-standard.md#p11-08-emg-decoder-accuracy-to-the-published-fine-tuned-no-lm-cer) done-when restated (original kept, dated); gap 88 row restated in [open gaps](questions/open-gaps.md); tracker P11-08 notes updated. Links to the rule from the [emg2qwerty entity](entities/emg2qwerty.md), [source page](sources/emg2qwerty.md) and [overview](overview.md).
- Gap 178 = P11-25 done (status set in place in the open-gap table; the orchestrator may move the row to "Closed gaps").

## [2026-11-21] setup | Records: gaps 166 (P11-21) and 178 (P11-25) closed; first public release in progress
- 166 = P11-21 closed (plan `95b1a91` before any number, code `beac437`, amendment 1 + code `99b7eb6`, analysis fix `fef0abb`, results `ecbc7b1`; [results](../experiments/2026-11-21-p11-21-lx-margin/results.md)): EMG LX-FL prefix guard with partition-only draws and an LX shift margin (m_LX 0.0288, alpha_LX 0.0212). Calibration-inclusive PROPOSED v0.2 5.67 [3.43, 8.26] vs no-BCI 3.09, "clearly above after calibration uncertainty" (first EMG lower end above 3.09; narrow: +0.34, one draw 2.96). 0 / 40 above alpha. LX-T 7.21 [4.78, 10.43]; LX-P 8.80 [4.89, 12.26] (1 / 40). H3 Fisher p = 0.028. Holds only under the proposed v0.2 and assumption (A2). Disclosed deviation: X2 -> X2' (Amendment 1). [Frontier safe WPM](questions/frontier-safe-wpm.md) EMG section and "Still open" table updated; public EMG wording unchanged (user decision, HANDOFF item 3).
- 178 = P11-25 closed (commit `eb09ea7`): the row was set `done` in place by the P11-25 agent; this pass moved it to "Closed gaps" in [open gaps](questions/open-gaps.md) and added a Notes line.
- New gap 180 = [P11-27](questions/roadmap-standard.md#p11-27-native-n-best-score-differences-in-the-p11-20--p11-23-analyser-memos) (why the P11-20 / P11-23 memos hold native n-best scores up to 8e-5 off fresh decodes in 203 / 2,442 windows; low priority). Gap 159 stays open.
- First public release 0.1.0 in progress: D1-D9 "all recommended" (D6 kept as is); release commit `6579534` (CI 31 / 31 green); tags `py-v0.1.0`, `ts-v0.1.0`, `rs-v0.1.0` pushed at the user's request (about 19:12). P2-07 and M7-09 set `in_progress`; the uploads are the user's. [Roadmap P2-08](questions/roadmap-standard.md#p2-08-publishing-prep-for-the-first-release) got a release progress line.
- Gap 139 = P15-35 stays `in_progress`: P15-35b runs (19:13: arm A4K/E-b30-s0, step 1400 / 4000, 5.50 GPU h, cap 8.0 h).
- Tracker: P11-21 done (agent run + detached run), P11-25 agent run, P11-27 todo, release agent runs on M7-09, records pass `3df2512` on M0-12. HANDOFF: output style rule (HTML page with pictures first). Written 2026-11-21 19:20.

## [2026-11-21] setup | First public release 0.1.0 (PyPI, npm, crates.io, Pages, GitHub releases)
- Release 0.1.0 is complete (publishing checklist step I-4). Tags `py-v0.1.0`, `ts-v0.1.0`, `rs-v0.1.0` on release commit `6579534` (CI 31 / 31 green), pushed at about 19:12.
- PyPI: [fidetype 0.1.0](https://pypi.org/project/fidetype/) by `release.yml` with trusted publishing (OIDC) and a provenance attestation, after a TestPyPI rehearsal. Clean installs give 0.1.0 and conformance fep-0001 66 / 66.
- npm: [@fidetype/sdk 0.1.0](https://www.npmjs.com/package/@fidetype/sdk) by `release.yml` with a one-time token in environment `release-npm`, SLSA provenance. Clean install OK. The "bin ... invalid and removed" warning is misleading (path normalisation only); follow-up `npm pkg fix`, low priority.
- crates.io: [fidetype 0.1.0](https://crates.io/crates/fidetype), [docs.rs](https://docs.rs/fidetype/0.1.0) built; one-time token in environment `release-crates` (`70bdb3a`).
- Site live at https://zhangzibo.github.io/fidetype/. User decision: auto-deploy on every push to `main` (`f64b65a`); package uploads stay manual-only. D6: the progress dashboard is public. D1-D9 decided "all recommended".
- GitHub releases py-v0.1.0 (Latest), ts-v0.1.0, rs-v0.1.0, with notes from the 0.1.0 changelog entries. The changelogs have an empty `## [Unreleased]`.
- Next release: the npm and crates.io trusted publishers are not set; the one-time tokens expire on 2026-11-28 (user decision: no clean-up). See [RELEASING.md](../docs/RELEASING.md) 3.1.
- Tracker: P2-07, M7-09, M7-08 done; notes on P2-06 (vcpkg/Conan, NuGet, Maven still open), P13-08, P8-01, P8-05, M3-05; P15-35 note: P15-35b FINISHED 19:55:02 (ALL DONE, 6.197 GPU h; readout not done yet); records pass `2f4ca6d` on M0-12. Dashboard 320 / 450 done. [Roadmap P2](questions/roadmap-standard.md#p2-reference-sdks), P2-08 and P13-08 got status lines. Optional, not done: repository "About" link (user), pretrained weights (P14-02). Written 2026-11-21 21:05.

## [2026-11-22] ingest | Generic neuromotor interface (CTRL-labs, Nature 2025); "causal Conformer" verdict (gap 179 / P11-26)
- New source page [generic-neuromotor-interface](sources/generic-neuromotor-interface.md). Nature 645, 702–711 (2025), CC BY-NC-ND 4.0. We read the Nature open-access PDF; the bioRxiv preprint was not read (HTTP 429). Raw PDF + txt in `references/papers/` (git-ignored); row in `references/README.md`.
- Handwriting decoder: MPF features, 15-layer Conformer, causal by past-only local attention (window 16, then 8), CTC + FastEmit, greedy (Methods, PDF pp. 15–16). Closed loop 20.9 WPM; personalisation 16 % (Fig. 5c).
- Verdict: **confusion confirmed.** Brain2Qwerty v2 (p. 10) writes "causal Conformer with low-latency to decode handwriting (Sivakumar et al., 2024)"; its reference list resolves that to emg2qwerty (p. 19). emg2qwerty has a TDS ConvNet for typing; the CTRL-labs paper has the causal Conformer for handwriting. v2 does not cite the CTRL-labs paper. All eight emg2qwerty authors are CTRL-labs co-authors (PDF p. 10).
- Updated with the verdict: [Brain2Qwerty v2](sources/brain2qwerty-v2.md), [emg2qwerty (paper)](sources/emg2qwerty.md), [emg2qwerty (entity)](entities/emg2qwerty.md), [sync vs async decoding](concepts/synchronous-vs-asynchronous-decoding.md). Cross-links added in [Meta Neural Band](entities/meta-neural-band.md), [data scaling](concepts/data-scaling.md), [public datasets](questions/public-datasets.md), [index](index.md).
- New contradiction (licence): the paper says data and code are CC BY-NC-SA 4.0 (PDF p. 20); the repo README and `LICENSE` say CC BY-NC 4.0. Both NC. We follow BY-NC-SA.

## [2026-11-22] setup | Records: gaps 139, 140, 159, 171, 172, 176, 177, 179 closed; new gaps 181-188
- 139 = [P15-35](questions/roadmap-standard.md#p15-35-e1-synthetic-sentence-augmentation-for-the-minutes-scale-recipe-test-c2) closed (results `e9699a7`): F-R20 passes val-C2 with the margin (0.897 vs 0.875) and test C2 (0.877 vs 0.847); seed-1 C2 passes inside P15-36 (0.870 vs 0.803).
- 140 = [P15-36](questions/roadmap-standard.md#p15-36-e1-budget-matched-recipe-so-that-v1-and-h1-h4-are-valid) closed (plan `8790238`, code `81ba625`, results `01ee3b9`): val-only rule F-R20 at 3 / 10 / 30 min, E1a at 100 min / all; V1, C1, C2 (2 seeds) pass; H1-H4 each partial; 6.00 GPU h. P15-08 stays `in_progress` (KT-sEMG arm).
- 159 = [P11-19](questions/roadmap-standard.md#p11-19-lower-variance-emg-l-fl-guard-with-a-calibration-inclusive-lower-end-above-no-bci) closed (results `749f192`): BX3 5.90 [3.45, 8.89] vs 3.09 under v0.1 (narrow, +0.36); BD3 5.19 [2.90, 8.19] and AN3 4.37 [2.17, 7.28] not above; max test rate 0.0434. Gap 180 (P11-27) gets new evidence and stays open.
- 171 = P14-57 closed as a negative result; 172 = P14-58 closed as a pass (`lo_new` 0.5659: 0 / 800 new time-shuffled emits, real gated 3 / 80); nothing shipped (results `71f954e`).
- 179 = P11-26 closed (`aab52bd`; the ingest entry above has the details).
- 176 = P4-21 and 177 = P4-22 closed (plans `6039ad0`, results `bd597d7`): 816 / 816 real B2T '25 decisions over LSL equal in-process and batch; `lsl` now replay-only; `text-nbest` readers on real decoder output, exact round trip. Matrix 0 / 15 / 2 / 16.
- New gaps in [open gaps](questions/open-gaps.md): 181 = P5-36 (frame-order integrity check), 182 = P14-59 (ship `lo_new`, user decision), 183 = P11-28 (BX3 headroom), 184 = P15-41 (more F-R20 seeds), 185 = P15-42 (better R / S aligners), 186 = P4-23 (LSL across two hosts + paced latency), 187 = P4-24 (frames-route decisions over LSL), 188 = P4-25 (CSV reader on a third-party file).
- [Safe WPM write-up](questions/frontier-safe-wpm.md): P11-19 bullet; gap 159 left "Still open", gap 183 added. Tracker: agent-run rows (records pass `8b74c7e`, gap 139 write-up, P15-36 x 3 + GPU clock, P14-57/58, P11-19 x 2 + CPU run, P11-26, P4-21/22). HANDOFF: user decision list extended (EMG wording now has two results, ship `lo_new`, v0.2, P2-11, hub Q1-Q7, D10-D12). Dashboard 328 / 458 done. Written 2026-11-22 09:40.

## [2026-11-22] setup | Records: gaps 183, 184 closed; gap 181 in progress; new gaps 189-195
- 183 = [P11-28](questions/roadmap-standard.md#p11-28-safety-headroom-of-the-emg-bx3-guard) closed (plan `84d465f`, code `a8877bf`, amendment 1 `bf06ee9`, results `75ae30f`): "BX3 safety holds with headroom". 0 / 80 draws above 0.05 (CP95 0.0368); 90th-percentile bound 0.0393, headroom 0.0107; new 40 draws 5.99 [3.52, 8.96], pooled 5.95 [3.49, 8.92] vs no-BCI 3.09; 31 / 80 above 0.0314. One test set of 8 users.
- 184 = [P15-41](questions/roadmap-standard.md#p15-41-more-seeds-of-the-f-r20-recipe-at-minutes-scale) closed as a negative result (plan `043486f`, code `8f70f1e`, results `02aa679`; 7.82 GPU h): H1 fails on 5 seeds (10 min d 0.038 [−0.004, 0.081]; 30 min −0.002 [−0.034, 0.031]); the 3-min win 0.095 [0.066, 0.124] has no valid control; C2 at 10 min fails on seeds 2-4. H2-H4 go to gap 185. P15-08 stays `in_progress`.
- 181 = [P5-36](questions/roadmap-standard.md#p5-36-frame-order-integrity-check-in-the-trust-layer) now `in_progress`, still open (P5-36 `a705a75` / `6f45faf`; P5-36b `dab694f` / `a7bfbc8`): integrity check passes I1-I3 (240 / 240 faults caught, 0 / 160 false flags); `lm_direction` gate fails (10 / 80, 10 / 80); the two-direction LM-beam score passes for the LM guard (0 / 80, 4 / 80) and fails B2 for the built-in guard (1 / 80, 6 / 80; `tau` 0.326). Scope question (b) is moot (the user chose route 3).
- 180 = P11-27 gets new evidence (P11-28: L-model parameters differ by about 1e-8 between memo and fresh decode; no decision change). Stays open.
- New gaps in [open gaps](questions/open-gaps.md): 189 = P5-37 (fixed-threshold-0 `lm_beam_direction` rule on unused data), 190 = P14-60 (ship the direction gate if 189 passes), 191 = P5-38 (faster direction gate, low priority), 192 = P4-26 (optional: `frame_times=` through the device adapters), 193 = P11-29 (BX3 headroom on a new session, low priority), 194 = P15-43 (C2 at 30 min for seeds 2-4 + smallest budget where C2 passes on every seed), 195 = P15-44 (`control_flags` label, low priority).
- [Safe WPM write-up](questions/frontier-safe-wpm.md): P11-28 bullet; gap 183 row replaced by gap 193. [North star](questions/north-star.md): E1 row gets the P15-36 and P15-41 lines. Tracker: agent-run rows (records pass `1c0c691`, P11-28 x 2 + CPU run, P5-36, P5-36b, P15-41 x 2 + GPU job). Dashboard 330 / 465 done.

## [2026-11-22] setup | Decision: EMG headline wording (user, 2026-11-22)
- The user adopted the EMG headline: "EMG typing with the trust layer is above the no-BCI baseline after calibration uncertainty, narrowly, for one sentence guard (BX3, safe-WPM v0.1: 5.90 [3.45, 8.89] vs 3.09; replicated 5.99 [3.52, 8.96] with safety headroom 0.0107 in P11-28), on 8 users and one test set." Short form: "EMG: above no-BCI, narrowly, for one sentence guard (8 users, one test set)." It replaces "above on average, not reliably" for EMG. The T15 wording does not change.
- Updated: README (safe WPM paragraph), [overview](overview.md), [north star](questions/north-star.md) (safe WPM row), [index](index.md) (safe WPM row), [safe WPM write-up](questions/frontier-safe-wpm.md) (short answer, P11-21 and P11-19 bullets, limits), `docs/safe-wpm.md` 6b (new bullet). Each cites the P11-19 and P11-28 results. The prefix-guard result 5.67 [3.43, 8.26] (P11-21) is labelled proposed safe-WPM v0.2 only.
- HANDOFF: EMG headline marked DECIDED (user, 2026-11-22) with the adopted text; the npm / crates token expiry (2026-11-28) moved out of the user decision list to a plain note (the user handles renewal). Tracker: R-27. Dashboard 331 / 466 done. No roadmap item moved.

## [2026-11-22] setup | Decisions: the 8 open user decisions applied ("all recommended")
- Gap 182 = [P14-59](questions/roadmap-standard.md#p14-59-ship-the-p14-58-c5-threshold-in-the-willett-hw-manifest) closed: `lo_new` 0.5659 shipped in the `willett-hw` LM readout after three pre-registered re-checks passed (plan `dedf60c`, results `75404c0`): LM guard calibrated again (`tcfg-f498c0637536daec`, real test gated 3 / 80, null emits 0 / 80, 0 commits); `coherence` offer gate refitted (0.003486; 0 real offers removed; frame-shuffled 0 / 80); offer control passes (0 / 300, 0 / 300, 0 / 106). Manifest, model card, tests, docs, changelog.
- safe-WPM v0.2 and section 6b ADOPTED with the reading cost, K >= 80 calibration draws and partition-only draws (docs/safe-wpm.md, proposal, [safe WPM write-up](questions/frontier-safe-wpm.md); `b167312`). Old numbers keep their labels. New gap 196 = [P14-61](questions/roadmap-standard.md#p14-61-switch-the-scorer-and-the-leaderboard-to-the-adopted-safe-wpm-v02) (code and leaderboard switch).
- `offer_control`: `calibrate` default stays `"warn"`; a manifest trust block with an offer gate must show a passing offer control ("refuse" for gated guards; parser rule + test; `27d1f25`).
- Gap 65 = P2-11 closed: ruleset 27878244 on `main` requires `all-green` and both `tutorials` checks for PR merges; admin bypass keeps direct pushes (`afecf82`). Repository About link set to the project site.
- D6 (public progress dashboard) confirmed; [hub](questions/hub-design.md) Q1-Q7 re-confirmed, none open; weights D10-D12 recorded only (GitHub release assets; CC0 / CC-BY for kt-semg; research-only EMG weights never hosted; DATA.md rule 1; P14-02; nothing uploaded; the upload needs a final user yes; `5661827`).

## [2026-11-22] setup | CI fix (hd_quantile without scipy) + records: P15-43 running, gap 189 blocked
- CI `tests` was red from `e1f8573` (2026-11-21) to `786e926`: `test_hd_quantile_and_quantile_lo` failed with `ModuleNotFoundError: scipy`. Root cause: `fidetype.pretrained.lmreadout.hd_quantile` imported `scipy.stats.beta`; scipy is only in the optional `data` extra. Fix `9fc1699`: numpy-only Beta CDF (max difference to scipy 1.75e-12), new tests, CHANGELOG "Fixed". The shipped `lo` 0.566 and `tcfg-f498c0637536daec` do not change. Tracker M0-25.
- Gap 189 = [P5-37](questions/roadmap-standard.md#p5-37-fixed-threshold-0-rule-for-the-lm_beam_direction-offer-gate) set to `blocked` on a user decision (options A-E): the data audit (`5d74a8e`) found no clean unused `willett-hw` data, so it stopped before any number. Gap 181 stays `in_progress`; gap 190 must not start.
- Gap 194 = [P15-43](questions/roadmap-standard.md#p15-43-c2-budget-range-of-the-f-r20-recipe) `in_progress`: GPU job launched 22:13:42 (pid 52960; plan `bd673ae`, code `6235d69`), expected finish about 01:20 on 2026-11-23. HANDOFF background table has its check, stop and resume commands.
- Tracker: agent-run rows for R-27, R-28, P5-37, P15-43; new R-29 (records pass `7c21eff`) and R-30 (this pass). Dashboard 336 / 471 done, 18 in progress, 1 blocked. No roadmap item moved; no gap dropped.

## [2026-11-23] setup | Records: gap 189 done (weak evidence), gap 194 done (negative), new gaps 197-199, public face (R-31)
- Gap 189 = [P5-37](questions/roadmap-standard.md#p5-37-fixed-threshold-0-rule-for-the-lm_beam_direction-offer-gate) `done`, weak evidence (option A, chosen by the user; pre-registration `d8231f8`, results `2451892`): fixed `tau` 0 for `lm_beam_direction` on the 781 decoder-seen pool sentences passes for both `willett-hw` guards (built-in `rev_out` offers 1 / 781, real removed 1 / 781; LM 0 / 781, 0 / 781; limits 39). Gap 181 stays `in_progress`; gap 190 does not start. Open user decision: close gap 181 by decision (option C) or keep it open.
- Gap 194 = [P15-43](questions/roadmap-standard.md#p15-43-c2-budget-range-of-the-f-r20-recipe) `done`, negative (outcome C; results `a98964c`; 2.22 GPU h): C2 passes on every seed at none of 3 / 10 / 30 min; 100 min not tested. Minutes-scale E1 = "no valid test"; F3 rests on the full-data result only ([north star](questions/north-star.md) F3 row; P15-08 and P15-36 notes). P15-08 stays `in_progress`.
- New gaps: 197 = [P15-45](questions/roadmap-standard.md#p15-45-c2-at-the-full-data-budget-of-e1) (C2 at full data, at least 3 seeds), 198 = [P15-46](questions/roadmap-standard.md#p15-46-stronger-c2-readout-with-repeated-deranged-runs) (stronger C2 readout), 199 = [P15-47](questions/roadmap-standard.md#p15-47-100-min-c2-with-an-f-r20-recipe) (100-min C2, low priority).
- Public face for outsiders (user request 2026-11-22): tracker R-31 (commits `566fdf5`, `f16bb7b`, `27e2265`, `6d22e28`, `8a5f86b`, `de1b309`, `4b4593a`, `66bb456`; CI run 45133521477 green): 422 internal ids in 33 public files -> 0; docs home, glossary, status ladder, RESEARCH.md, CI wording check. Deviations noted: one temporary git worktree (README agent); 2 forks of the docs agent (briefly more than 4 agents).
- Tracker: R-30 agent-run numbers filled; P5-37 one cumulative agent row (both phases) + CPU run row; P15-43 GPU job and write-up rows; new R-32 (this pass). Dashboard 341 / 476 done, 16 in progress, 0 blocked. No background job; GPU free. No roadmap item moved; no gap dropped.

## [2026-11-23] setup | Records: gap 181 closed by decision, gaps 190 and 196 done, new gaps 200-213, dashboard counts job wall time apart (R-34)
- Gap 181 = [P5-36](questions/roadmap-standard.md#p5-36-frame-order-integrity-check-in-the-trust-layer) `done`, closed by user decision (option C). The LM guard passes on clean data (P5-36b, `a7bfbc8`: `rev_out` 0 / 80, real removed 4 / 80). The built-in guard passed only on the 781 decoder-seen pool sentences (P5-37, `2451892`: 1 / 781 and 1 / 781; LM 0 / 781 and 0 / 781; limit 39). The built-in guard on clean new data is accepted as weakly tested; the model card says "tested on training data only".
- Gap 190 = [P14-60](questions/roadmap-standard.md#p14-60-ship-the-lm_beam_direction-offer-gate-in-the-willett-hw-manifests) `done` (`212da07`): both `willett-hw` guards ship `coherence`, then `lm_beam_direction >= 0` (fixed threshold, not fitted). P14-56 re-checks pass for both (uniform 0 / 300, frame-shuffled 0 / 300, time-shuffled 0 / 106, real 40 / 40, commits match the sheet). Test-set wiring (information only): built-in real 77 -> 76, `rev_out` 77 -> 1; LM real 77 -> 75, `rev_out` 77 -> 2. pytest 1922 passed, 45 skipped. `config_id` values unchanged. **Done-when amended (user option A):** "new `config_id`" removed, because `config_id` is computed from the frozen trust config only and an offer gate never changes it by design (as in P14-54). The amendment and its reason are next to the done-when in the roadmap. Both guards now need the local LM file.
- Gap 196 = [P14-61](questions/roadmap-standard.md#p14-61-switch-the-scorer-and-the-leaderboard-to-the-adopted-safe-wpm-v02) `done` (`38f1e50`; CI `tests` run 45325134496 green): `safe-wpm/0.2` is the code default; v0.1 selectable and byte-identical; leaderboard headline column v0.2; 25 old scripts pin their metric version; 1931 passed, 46 skipped.
- `in_progress`: gap 197 = [P15-45](questions/roadmap-standard.md#p15-45-c2-at-the-full-data-budget-of-e1) (GPU job since 18:10:12, pid 19364; C2 passes on seeds 0-3: 0.9794, 0.8657, 0.9530, 0.8959 vs 0.75; seed 4 runs); gap 191 = [P5-38](questions/roadmap-standard.md#p5-38-faster-direction-gate-reuse-the-forward-decode) (agent runs).
- New gaps: 200 = [P5-39](questions/roadmap-standard.md#p5-39-offer-gate-identity-in-the-guard-identity), 201 = [P5-40](questions/roadmap-standard.md#p5-40-built-in-direction-gate-on-clean-held-out-data), 202 = [P14-62](questions/roadmap-standard.md#p14-62-safe-wpm-wording-in-the-drop-in-module), 203 = [P14-63](questions/roadmap-standard.md#p14-63-several-commits-per-trial-extension-of-safe-wpm-v02), 204 = [P13-14](questions/roadmap-standard.md#p13-14-rescore-the-tracks-v01-benchmark-cards-under-safe-wpm-v02), 205 = [P14-64](questions/roadmap-standard.md#p14-64-headline-callers-of-calibration_draw_interval-use-partition-draws-and-k--80), 206 = [P16-06](questions/roadmap-standard.md#p16-06-beyond-words-affect-and-memory-state-decoding-with-signal-checks), 207 = [P16-07](questions/roadmap-standard.md#p16-07-image-reconstruction-decoding-with-signal-checks), 208 = [P15-48](questions/roadmap-standard.md#p15-48-t15-calibration-hold-out-retrain), 209 = [P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15), 210 = [P15-50](questions/roadmap-standard.md#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls), 211 = [P12-08](questions/roadmap-standard.md#p12-08-certified-accidental-click-rate) (`externally_blocked` on a manual Dryad download; the plan's "proposed P12-07" was taken), 212 = [P15-52](questions/roadmap-standard.md#p15-52-run-wrappers-for-e2-and-f3), 213 = [P2-17](questions/roadmap-standard.md#p2-17-lf-line-endings-for-shell-scripts). Links: P15-39 -> P15-48; P15-03 -> P15-49; P15-08, P15-46, P15-47 -> P15-50. [P15-51](questions/roadmap-standard.md#p15-51-gpu-rental-kit) GPU rental kit `done` (`aa91210`, tooling only).
- Tracker: R-32 numbers filled; agent rows for P14-60, P14-61, the plan agent (on P15-51) and the research run (new R-33); new R-34 (this pass).
- **Dashboard double count fixed (transparent):** 11 detached GPU / CPU job rows (P5-37, P11-09, P11-19, P11-21, P11-28, P15-13, P15-24, P15-35, P15-36, P15-41, P15-43) now carry `"time_only": true`. `tools/progress/build.js` leaves them out of the agent-time sum and the run count and shows their wall time apart ("+ job"). Reason: an agent that waited on a job already counts that period (for example P5-37: agent 17,481 s, job 16,945 s), and a job that ran unattended is machine time, not agent time. Before (old rule, same data): 338:45:08 agent time, 385 runs. After: 299:47:00 agent time, 374 runs, + 38:58:08 job wall time (140,288 s) shown apart. No row or number was deleted.
- Dashboard 347 / 492 done, 17 in progress, 0 blocked, 42 externally blocked. No roadmap item moved; no gap dropped.

## [2026-11-24] setup | Records: gap 197 done (outcome A), gap 191 closed by user decision with new gap 214, gaps 210 and 212 in progress (R-35)
- Gap 197 = [P15-45](questions/roadmap-standard.md#p15-45-c2-at-the-full-data-budget-of-e1) `done` (results `273fba2`, [results](../experiments/2026-11-23-p15-45-c2-full-data/results.md)). Outcome A: C2 passes on all 5 seeds at the full-data budget (E1a recipe, arm E). Deranged test CER 0.979 / 0.866 / 0.953 / 0.896 / 0.876 vs needed 0.750; normal 0.360 / 0.431 / 0.329 / 0.420 / 0.366; min margin +0.116; arm E 5-seed mean 0.381; 2.52 GPU h. The run used E1a, not F-R20 (the plan states this). [North-star](questions/north-star.md) F3 row: the full-data result now has a valid label-deranged control.
- Gap 191 = [P5-38](questions/roadmap-standard.md#p5-38-faster-direction-gate-reuse-the-forward-decode) `done` by explicit user decision 2026-11-24 (option A), for the LM guard (`0997a7c`: `LmReadout` search cache; LM-guard extra time per offer 0.128 -> 0.063 s; identity 332 / 332 and 746 / 746 decisions equal). The built-in guard is unchanged (0.243 -> 0.249 s): its decode has no forward LM beam. New gap 214 = [P5-41](questions/roadmap-standard.md#p5-41-bit-identical-speed-up-of-the-built-in-guard-direction-gate) (`todo`, low priority).
- `in_progress`: gap 210 = [P15-50](questions/roadmap-standard.md#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls) (GPU job since 2026-11-23 21:03:50; wrapper `88a3ab8`; stage-1 selection `3bb55f0`, val only: R+ lr 5e-4 / 6000 steps, mean val CER 0.171; E+ lr 1e-3 / 6000 steps, 0.120; several R cells excluded by the pre-registered > 0.90 rule; 08:50 arm I step 10,000 / 30,000, 11.7 GPU h); gap 212 = [P15-52](questions/roadmap-standard.md#p15-52-run-wrappers-for-e2-and-f3) (F3 part committed, E2 part runs).
- Started (other agents, CPU): code fixes for gaps 200, 202, 205, 195, 213; the E2 run wrapper; the A1 EEG image prep (gap 207 = P16-07). Gap 206 = P16-06 `in_progress` (beyond-words scope research ran).
- P12-08 id fixed in the certified-click-rate plan (it said "proposed P12-07"). Tracker: R-34 numbers; agent rows for P5-38, P15-45 (+ a `time_only` GPU job row), the beyond-words research (on P16-06); new R-35 (this pass, numbers later). Open user choice: the next GPU job after gap 210 (A1 EEG image check, $0 local, or the T15 hold-out retrain, gap 208).
- Dashboard 350 / 494 done, 24 in progress, 0 blocked, 42 externally blocked. No roadmap item moved; no gap dropped.

## [2026-11-24] setup | Records: gaps 195, 200, 202, 205, 213 done; A1 ready and queued; E2 wrapper done; new gaps 215-218 (R-36)
- Done (CPU only; done-whens met; full suite 1940 passed / 45 skipped on `c53e6d8`; wording check 0 ids): gap 202 = [P14-62](questions/roadmap-standard.md#p14-62-safe-wpm-wording-in-the-drop-in-module) (`1b3b60b`, safe-wpm/0.2 wording "adopted 2026-11-22", text only); gap 200 = [P5-39](questions/roadmap-standard.md#p5-39-offer-gate-identity-in-the-guard-identity) (`43e7f84`: `offer_gate_id` = `"ogate-"` + 16 hex of the canonical ordered gate list; `guard_id` = `config_id` or `config_id` + `offer_gate_id`; audit header / records and model card line; `config_id` values unchanged, tested); gap 205 = [P14-64](questions/roadmap-standard.md#p14-64-headline-callers-of-calibration_draw_interval-use-partition-draws-and-k--80) (`1348e7d`: no library, tool or leaderboard caller; 15 experiment callers pinned v0.1 and labelled not-a-headline; check `tests/test_headline_interval_callers.py`; K >= 80 checked at run time by the existing warning); gap 195 = [P15-44](questions/roadmap-standard.md#p15-44-control_flags-label-in-the-p15-41-script) (`90f8220`, `summary.json` relabelled from stored rows, no number changed); gap 213 = [P2-17](questions/roadmap-standard.md#p2-17-lf-line-endings-for-shell-scripts) (`c53e6d8`).
- Gap 207 = [P16-07](questions/roadmap-standard.md#p16-07-image-reconstruction-decoding-with-signal-checks) `in_progress`: A1 ready to run, queued on the GPU after P15-50 (`1d8e9b9` pre-registration, `5e2279e` amendment before any run, `031b053` code + 20 CPU tests + dry run, no result). Calibration on 300 held-out training concepts, test on the 200 new concepts. Licences recorded (THINGS-EEG2 CC BY 4.0; THINGS images research-only, not needed, never committed; ATM and NICE MIT; Hugging Face re-preprocessing + CLIP features CC BY 4.0). Estimate 1-3 GPU h, cap 6 h.
- Gap 212 = [P15-52](questions/roadmap-standard.md#p15-52-run-wrappers-for-e2-and-f3) `in_progress`: E2 part done (wrapper `83053f3`, 27 CPU tests, dry run, no result files; pre-run amendment 1 `44e64da`, 6 plan points). The gap stays open until P15-50 finishes cleanly with the F3 wrapper `88a3ab8`. Gap 209 = [P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15) ready, queued after A1 (about 45 h, cap 90 h).
- New gaps (`todo`): 215 = [P16-08](questions/roadmap-standard.md#p16-08-a1-leave-one-subject-out-on-all-10-subjects) (A1 leave-one-subject-out, 10 subjects, about 104 GB, own plan), 216 = [P16-09](questions/roadmap-standard.md#p16-09-nice-as-a-fallback-decoder-for-a1) (NICE fallback decoder), 217 = [P16-10](questions/roadmap-standard.md#p16-10-per-cluster-decoder-retraining-for-the-a1-cluster-hold-out-control-r2) (per-cluster decoder retraining for R2), 218 = [P15-53](questions/roadmap-standard.md#p15-53-t12-stage-2-wrapper-for-e2) (T12 stage-2 wrapper + second amendment).
- GPU queue in HANDOFF (Claude's recommendation, not confirmed by the user): P15-50 (running; arm I pretraining ended 11:10:21, stage 2 runs), then A1, then E2 T15; gap 208 later. Only open user choice: confirm this order.
- Tracker: R-35 numbers; code-fix agent run on P5-39 (shared with P14-62, P14-64, P15-44, P2-17; counted once); A1 prep run on P16-07; E2 wrapper run on P15-52 (final numbers incl. the amendment step); new R-36 (this pass, numbers later). Dashboard 356 / 499 done, 19 in progress, 0 blocked, 42 externally blocked. No roadmap item moved; no gap dropped.

## [2026-11-24] ingest | Literature check 2026-11-24 (18 sources; F1 / F2 and F3)
- Two research agents checked recent papers against the north-star claims (F1 / F2 and F3). The user said "ok" to the plan and to the 18-source list before the ingest. Ingest commit `7370a03`: 18 new source pages (for example [Card et al. 2026](sources/card-2026-home-use.md), [Levin et al. 2026](sources/levin-cross-brain-transfer.md), [FALCON](sources/falcon-benchmark.md), [Chen et al. FALCON H2](sources/chen-falcon-h2-fewshot.md), [CORP](sources/corp.md), [confidence-ordering reversal](sources/confidence-ordering-reversal.md), [Gaddy digital voicing](sources/gaddy-digital-voicing.md)), the new entity page [Gaddy silent-speech dataset](entities/gaddy-silent-speech-dataset.md), and updates to [north star](questions/north-star.md), [novelty check](questions/novelty-check-2026-11.md), the frontier pages, [overview](overview.md) and [index](index.md).
- Novelty: F1 is narrowed to "a statistically tested update gate (stated level, null controls) plus a stated long-run wrong-commit bound". Do-not-say list: "first cross-person transfer", "first conformal / ACI in speech BCI", "first gated decoder update". Both are on the novelty page.
- Follow-ups registered in R-37: periodic checks ([P15-57](questions/roadmap-standard.md#p15-57-periodic-literature-check)), F3 small data ([P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers)), Gaddy and Klein baseline ([P15-55](questions/roadmap-standard.md#p15-55-facial-emg-silent-speech-baseline-on-the-gaddy-and-klein-data)), new signal-check tracks ([P15-56](questions/roadmap-standard.md#p15-56-new-signal-check-tracks-truncated-signal-graded-noise-near-miss-sentence-swap)), FALCON EvalAI ([P15-58](questions/roadmap-standard.md#p15-58-falcon-evalai-submission)).

## [2026-11-24] setup | F3 small-data pre-registration (FALCON H2, per-session input layers)
- Pre-registration `19ec6c5` ([plan](../experiments/2026-11-25-f3-small-data-falcon/plan.md)), committed before any download, training or test-data analysis. Question: with 3-40 labelled sentences per session, does a trunk pretrained on forearm EMG (E), another person's speech implant (I) or monkey motor cortex (M) beat training from scratch (R), with trainable per-session input layers?
- Reason: Levin et al. 2026 report that transfer fails without trainable input layers; our `XBody` model has one shared stem. About 7 GPU h core, 16-17 GPU h total (caps 9 h / 20 h). Data DANDI 000950, 000941, 000128, 000129 (CC BY 4.0, about 2.2 GB). Not run. Item [P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers) (gap 219); third in the GPU queue.

## [2026-11-25] query | B1 memory-state gate on Penn RAM FR1 iEEG (gap 206): outcome C, not safe
- Pre-registered run B1 ([results](../experiments/2026-11-24-b1-memory-state-gate/results.md); plan `97c412b`, amendment `e396554`, code `2a29be8` / `6533222`, gate `d8dd453`, results `994212f`). OpenNeuro ds004789 (CC0), 30 subjects, 56.8 GB, CPU only.
- The decoder works (mean test AUC 0.574, p = 1.1e-5) and the gate kept its precision bound on the next session (wrong-flag rate 0.625 [0.564, 0.708], limit 0.6474). But the permuted-label null certifies in 14 of 20 runs (limit 4), shuffled-signal precision is 0.344 (limit 0.285), and the gate flags only 2.9 % of words (rule 5 %). Outcome C, qualifier "behaviour explains it".
- Diagnosis (post hoc): subject recall rates differ (0.03-0.51); the per-subject Platt step carries each subject's base rate, and the pooled target lets high-recall subjects pass with no word signal. Own-subject excess: real +0.090, noise +0.010.
- Gap 206 = [P16-06](questions/roadmap-standard.md#p16-06-beyond-words-affect-and-memory-state-decoding-with-signal-checks) closes on its done-when (report with intervals and nulls; scope page [beyond words](questions/beyond-words.md), `645f107`). Follow-ups: [P16-11](questions/roadmap-standard.md#p16-11-b1b-memory-state-gate-with-per-subject-targets) (B1b, per-subject targets + across-subject null) and [P5-42](questions/roadmap-standard.md#p5-42-per-user-base-rates-and-a-within-user-label-null-in-calibrate) (trust layer).

## [2026-11-25] setup | P5-41: faster built-in direction gate (gap 214)
- Commit `5ed098e` ([results](../experiments/2026-11-24-p5-41-fast-builtin-direction-gate/results.md)): a faster `LMBeam.push` loop with the same arithmetic. Built-in guard extra time per offer 0.337 -> 0.219 s; LM guard 0.090 -> 0.045 s (measured under load). Decisions bit-identical (332 / 332, 746 / 746 per guard); `config_id` and `offer_gate_id` unchanged. Gap 214 closed. Optional numba follow-up: [P5-43](questions/roadmap-standard.md#p5-43-compiled-loop-for-the-direction-gate) (user's choice).

## [2026-11-25] query | Pooled-guard check (B1 base-rate failure in text guards?)
- Question: can the B1 failure (a certificate that comes only from user base rates) happen in our text guards? Plan `8dde818`, runner `c380617`, results `74a21f8` ([results](../experiments/2026-11-25-pooled-guard-check/results.md)). CPU only; nothing changed.
- Answer: not in its pure form. No guard has a label-fitted per-user step; real commits 71-108 vs null maximum 37; own-user precision gain +0.40 to +0.45 (B1: +0.09).
- Findings: F1 weak user-identity leak in the emg2qwerty P11-12 S / SL guards (NW > NP, MWU p 0.0086 / 0.0028); F2 one of 8 emg2qwerty users at about 0.065 wrong-commit rate (not proven) in S / SL / L-FL; F3 B2T '25 "published" CRC / LTT: one day 9 wrong of 50 (clear per-day exceedance); F4 SpanishBCBL CRC / LTT commit step is label-blind. The shipped `t15-m4-13` guard and the Toronto cards pass.
- The guarantee is a bound on the pool ([trust guarantee](../docs/trust-guarantee.md), section 4); the finding shows that this documented limit is real in published cards. Follow-ups: [P5-42](questions/roadmap-standard.md#p5-42-per-user-base-rates-and-a-within-user-label-null-in-calibrate), [P13-15](questions/roadmap-standard.md#p13-15-pool-scope-lines-on-multi-user-and-multi-session-cards), [P13-16](questions/roadmap-standard.md#p13-16-label-blind-commit-step-in-the-spanishbcbl-crc-and-ltt-entries), [P13-17](questions/roadmap-standard.md#p13-17-stored-calibration-scores-for-the-toronto-t15-and-b2t-cards), [P13-18](questions/roadmap-standard.md#p13-18-per-day-exceedance-in-the-b2t-25-published-crc-and-ltt-entries). Linked from [Learn then Test](concepts/learn-then-test.md) and [beyond words](questions/beyond-words.md).

## [2026-11-25] setup | E2 amendment 2 and T15 hold-out amendment 1 (gate-bias correction, IPW power, crossing counts)
- E2 = [P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15) (gap 209): amendment 2 `3979330` (literature check; 5 changes approved by the user 2026-11-24), correction 1 `b1662ce` (arm CR labels follow the Card et al. 2026 fine-tuning text), code `01a5bc9`. No GPU run, no result.
- Gate-bias correction: the literature check said that unknown-truth check items count against the challenger. Our code check: every unknown-truth item has a wrong champion, and the pair scores as a tie, not as "worse". So the test stays valid and loses power. A randomised-exposure arm (FBX, IPW gate) is added; with 45 check items per session the IPW gate has almost no power ([P15-59](questions/roadmap-standard.md#p15-59-power-of-the-e2-check-block)).
- P2b: the live ACI controller sees only noticed errors, so the true rate tends to alpha / p_notice (0.0556 for U1). A shadow controller with target alpha x q_lower and a second outcome reading (P2b_q) are added; results print both readings. A real system must estimate q_lower ([P15-61](questions/roadmap-standard.md#p15-61-real-system-estimate-of-the-noticing-rate-lower-bound)). 24 runs; about 54 h (54-70 h), cap 90 h.
- T15 hold-out = [P15-48](questions/roadmap-standard.md#p15-48-t15-calibration-hold-out-retrain) (gap 208): amendment 1 `98db2e2` and code `d0a6a29` (opt-in `calibrate(groups=)`; `config_id` unchanged). Crossing counts: the old split had about 110 sentence groups per draw that crossed calibration parts in arm A; the new rules give 0. Sentence repeats inside the LTT part remain (about 932 distinct per 1,008 items): [P15-60](questions/roadmap-standard.md#p15-60-sentence-repeat-correlation-in-the-t15-ltt-part).

## [2026-11-25] setup | Records: gaps 203, 204, 206, 214 done; new gaps 219-238; GPU order accepted (R-37)
- Done: gap 203 = [P14-63](questions/roadmap-standard.md#p14-63-several-commits-per-trial-extension-of-safe-wpm-v02) (`fa6fee2`; option A, rule 7 adopted; the user delegated the decision to Claude on 2026-11-24; recommendation `190662e`); gap 204 = [P13-14](questions/roadmap-standard.md#p13-14-rescore-the-tracks-v01-benchmark-cards-under-safe-wpm-v02) (`1b4307b`, 21 of 21 cards); gap 206 = P16-06 (B1, negative, see above); gap 214 = P5-41 (`5ed098e`).
- Updated: gap 207 = [P16-07](questions/roadmap-standard.md#p16-07-image-reconstruction-decoding-with-signal-checks) (scope met, `645f107`; A1 first in the GPU queue); gaps 208, 209 (see above); gap 210 = [P15-50](questions/roadmap-standard.md#p15-50-f3-at-full-data-with-tuned-arms-and-repeated-deranged-controls) (GPU clock 32.30 h of 45 at 06:36; expected end about 18:00); gap 212 = [P15-52](questions/roadmap-standard.md#p15-52-run-wrappers-for-e2-and-f3) (still waits for P15-50).
- New gaps 219-238: 219 = [P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers), 220 = [P16-11](questions/roadmap-standard.md#p16-11-b1b-memory-state-gate-with-per-subject-targets), 221 = [P5-42](questions/roadmap-standard.md#p5-42-per-user-base-rates-and-a-within-user-label-null-in-calibrate), 222 = [P13-15](questions/roadmap-standard.md#p13-15-pool-scope-lines-on-multi-user-and-multi-session-cards), 223 = [P13-16](questions/roadmap-standard.md#p13-16-label-blind-commit-step-in-the-spanishbcbl-crc-and-ltt-entries), 224 = [P13-17](questions/roadmap-standard.md#p13-17-stored-calibration-scores-for-the-toronto-t15-and-b2t-cards), 225 = [P13-18](questions/roadmap-standard.md#p13-18-per-day-exceedance-in-the-b2t-25-published-crc-and-ltt-entries), 226 = [P6-13](questions/roadmap-standard.md#p6-13-commit-events-per-unit-in-the-benchmark-submission-format), 227 = [P6-14](questions/roadmap-standard.md#p6-14-word-count-field-in-the-toronto-per-trial-files), 228 = [P16-12](questions/roadmap-standard.md#p16-12-affect-read-side-plan-on-emo-film), 229 = [P16-13](questions/roadmap-standard.md#p16-13-faced-data-licence-check), 230 = [P16-14](questions/roadmap-standard.md#p16-14-a2-mindeye2-audit), 231 = [P15-55](questions/roadmap-standard.md#p15-55-facial-emg-silent-speech-baseline-on-the-gaddy-and-klein-data), 232 = [P15-56](questions/roadmap-standard.md#p15-56-new-signal-check-tracks-truncated-signal-graded-noise-near-miss-sentence-swap), 233 = [P15-57](questions/roadmap-standard.md#p15-57-periodic-literature-check), 234 = [P15-58](questions/roadmap-standard.md#p15-58-falcon-evalai-submission), 235 = [P5-43](questions/roadmap-standard.md#p5-43-compiled-loop-for-the-direction-gate), 236 = [P15-59](questions/roadmap-standard.md#p15-59-power-of-the-e2-check-block), 237 = [P15-60](questions/roadmap-standard.md#p15-60-sentence-repeat-correlation-in-the-t15-ltt-part), 238 = [P15-61](questions/roadmap-standard.md#p15-61-real-system-estimate-of-the-noticing-rate-lower-bound). Externally blocked: 229 (FACED licence, Synapse account), 230 (NSD terms), 234 (EvalAI, optional). Item 4 (card scope lines) and item 7 (B2T '25 per-day exceedance) stay separate gaps (222, 225), because their done-whens differ. The narrowed F1 novelty wording is already on the [novelty page](questions/novelty-check-2026-11.md) (`7370a03`): no gap needed.
- User decisions (2026-11-24): GPU order accepted (P15-50, A1, E2, F3 small-data); B1 download yes; MEG data deletion "not yet"; literature-check plan and the 18-source list "ok"; periodic literature checks requested. Open with the user: keep or delete the 56.8 GB B1 raw data (suggest: keep until the new SSD); move bci-data to a new SSD after purchase; update of the old beyond-words artifact.
- Tracker: R-36 numbers; anchor-fix run on R-31; agent rows for P5-41, P16-06 (2), P14-63 (2, one shared with P13-14), P15-49 (shared with P15-48), P15-54, P15-57 (3); new R-37 (this pass) and R-38 (pooled-guard check). Dashboard 362 / 518 done, 19 in progress, 0 blocked, 45 externally blocked. No roadmap item moved; no gap dropped.

## [2026-11-25] setup | P15-54 F3 small-data wrapper (amendment 1, runner, session roles, data)
- Amendment 1 `4d31f8e` (before the wrapper): session-role fallback budgets {3, 12, 24} (top budget 24); test sessions 2022-06-03, 06-06, 06-13, 06-15, 06-22; val 05-23, 05-25, 06-01; output folder `derived\p15-54`. Code `1dac5fc` (runner, config, launcher, CPU tests; no GPU run, no result). Stage-0 session roles `83da5d1` (trial counts only).
- Data: about 2.2 GB, CC BY 4.0, in `bci-data\raw\falcon-h2`, `falcon-m1`, `nlb-mc-maze`, `nlb-mc-rtt`. Item [P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers) (gap 219).

## [2026-11-25] setup | Card fixes after the pooled-guard check (gaps 222, 223, 225, 227)
- Commit `5c4c7f6`: tool `tools/benchmark/add_pool_scope.py` (with a test) adds a pool scope line to all 28 cards with a CRC / LTT bound ([P13-15](questions/roadmap-standard.md#p13-15-pool-scope-lines-on-multi-user-and-multi-session-cards)). The SpanishBCBL CRC / LTT cards are flagged LABEL-BLIND: only 14 of 437 val trials have a finite commit score; top-1 is right on 1 of 437 ([P13-16](questions/roadmap-standard.md#p13-16-label-blind-commit-step-in-the-spanishbcbl-crc-and-ltt-entries)). The B2T '25 "published" cards get a 14-day table; day034 has 9 wrong of 50 ([P13-18](questions/roadmap-standard.md#p13-18-per-day-exceedance-in-the-b2t-25-published-crc-and-ltt-entries)).
- Commit `0c812c8`: the Toronto per-trial files hold the word count in `n_words` again ([P6-14](questions/roadmap-standard.md#p6-14-word-count-field-in-the-toronto-per-trial-files)). No published number changed.

## [2026-11-25] query | P5-42: multi-user check and per-user bound in calibrate (gap 221)
- Plan `ad51861` (before code), code `41e050b` (opt-in `calibrate(users=, user_check=, user_bound=)`), results `be13835` ([results](../experiments/2026-11-25-p5-42-per-user-null/results.md); docs/trust-guarantee.md section 10d).
- Synthetic cases A, B, D pass. Case C fails: verdict `fail` in 8 / 20 runs with signal plus a base-rate gap. emg2qwerty: all 3 arms `partial`; `"each"` leaves 2-8 test commits (instead of 167-285); `"all"` is refused.
- Follow-ups: [P5-44](questions/roadmap-standard.md#p5-44-split-the-user-check-fail-verdict-and-add-a-within-user-association-test) (split `fail` into "user-driven" and "label-blind"; within-user association test; full-recipe null), [P5-45](questions/roadmap-standard.md#p5-45-a-useful-per-user-bound-with-few-items-per-user) (useful per-user bound at about 57 items per user), [P13-19](questions/roadmap-standard.md#p13-19-e-sl-r3-count-in-the-pooled-guard-check-table) (the pooled-guard table says 1 of 8 for E-SL R3; `summary.json` and P5-42 give 2 of 8).

## [2026-11-27] query | P15-50: F3 at full data, outcome B (gap 210)
- Results `5069baf` ([results](../experiments/2026-11-23-f3-full-data-controls/results.md)). Pre-registered outcome B: a better initialisation than text-only, not a cross-body gain over a tuned random init. H1 (E+ beats R+) fails (part b: t CI95 [-0.039, +0.957]); H2 (E+ beats T) passes; H4 (I beats R+) fails; K not run. E+ mean test CER 0.164; C1 / C2 pass for E+. 41.49 GPU h, no cap cut.
- The new-head arms did not train on 3 of 5 (R+) and 4 of 5 (I) seeds: a loss plateau, not a divergence. North-star F3 row updated.
- Gap 212 = P15-52 closes too: both wrappers had CPU tests and a dry run before launch, and P15-50 ran to the end with the F3 wrapper. Follow-ups: [P15-62](questions/roadmap-standard.md#p15-62-stable-new-head-training-then-e-vs-a-random-init-that-trains), [P14-65](questions/roadmap-standard.md#p14-65-repackage-the-willett-hw-decoder-with-the-tuned-r-recipe) (optional; R-ball-s0 test CER 0.180 vs shipped 0.305).

## [2026-11-27] query | P15-56: signal-check tracks on the 10 shipped baselines (gap 232)
- Plan `81af859`, code `01ff0ff`, results `ce15bfa` ([results](../experiments/2026-11-25-p15-56-signal-check-tracks/results.md)). Only T15 M4-13 `B1_rescore_G` (and `@single`) pass all three tracks. Near miss separates grounded from ungrounded guards (A0, B0 and the T12 guard fail). Noise mix gives about 0 commits at λ ≥ 0.25.
- Follow-ups (post hoc): [P15-63](questions/roadmap-standard.md#p15-63-weaker-noise-mix-levels-in-the-signal-check-tracks) (λ 0.05 / 0.10, new pre-registration), [P15-64](questions/roadmap-standard.md#p15-64-t15-m4-12-guard-commits-more-on-degraded-inputs) (2 real commits vs 17 on `truncated_25`, 6 on `noise_mix_25`), [P14-66](questions/roadmap-standard.md#p14-66-show-prefix-commits-as-partial) (prefix commits shown as partial).

## [2026-11-27] setup | P15-54 amendment 2: new-head stability and a val-only pilot (gap 219)
- Amendment `cfbd128` and code `0f1562c` (before any GPU run). S1 blank-bias start ln((V-1)(F-1)) on every new CTC head (9.6 for H2; 7.9 for the T15 I pretraining). S2 "trained" = mean train loss over the last 100 steps ≤ the run's label-prior loss + 1 nat. S3 up to 2 re-seeds per slot (primary), with an as-is secondary reading. S4 a win and C2 need trained runs.
- Opt-in val-only pilot (`launch.py pilot`, about 0.8 GPU h; stop if ≥ 3 of 10 S1 runs do not train). New total about 16 GPU h (caps 9 h core, 20 h total). The full CPU smoke2 run was stopped by low system memory; it must run again. Status: ready, not run.

## [2026-11-27] setup | A1 runs; second SSD; GPU queue and a recurring check
- A1 ([P16-07](questions/roadmap-standard.md#p16-07-image-reconstruction-decoding-with-signal-checks), gap 207) runs on the GPU. Fix `5f51e28`: the MIOpen BatchNorm kernel does not compile on gfx1101, so cuDNN / MIOpen is off (environment item [P2-18](questions/roadmap-standard.md#p2-18-miopen-batchnorm-kernel-on-gfx1101)). Gate 1 `2a1823d` (sub-01, fitted on cal only). Sub-02 training since 21:10.
- Hardware: the second SSD (Samsung 9100 PRO 2 TB) is installed as D: "Data" (NTFS, 1863 GB). The `bci-data` move from C: to D: comes after A1; the user must say OK before the C: copy is deleted.
- GPU queue after A1: P15-54 pilot -> P15-54 main (if "go") -> E2 (P15-49, about 54 h). The GPU was idle for about 49 h (2026-11-25 16:00 to 11-27 17:00), because no automatic next step existed. The user approved a recurring check (about every 30 min) that handles gates and starts the next approved GPU job. Queue runner item: [P8-08](questions/roadmap-standard.md#p8-08-gpu-queue-runner).
- Memory: background apps were closed to free RAM; low-memory reaps stopped watchers on 2026-11-27.

## [2026-11-27] setup | Records: gaps 210, 212, 221, 222, 223, 225, 227, 232 done; new gaps 239-250 (R-39)
- Done: 210 = P15-50 (`5069baf`), 212 = P15-52 (`88a3ab8`, `83053f3`, `01a5bc9`), 221 = P5-42 (`be13835`), 222 = P13-15, 223 = P13-16, 225 = P13-18 (`5c4c7f6`), 227 = P6-14 (`0c812c8`), 232 = P15-56 (`ce15bfa`). Updated: 207 = P16-07 (A1 runs), 209 = P15-49 (queue), 219 = P15-54 (ready, not run).
- New gaps 239-250: 239 = [P15-62](questions/roadmap-standard.md#p15-62-stable-new-head-training-then-e-vs-a-random-init-that-trains), 240 = [P14-65](questions/roadmap-standard.md#p14-65-repackage-the-willett-hw-decoder-with-the-tuned-r-recipe), 241 = [P5-44](questions/roadmap-standard.md#p5-44-split-the-user-check-fail-verdict-and-add-a-within-user-association-test), 242 = [P5-45](questions/roadmap-standard.md#p5-45-a-useful-per-user-bound-with-few-items-per-user), 243 = [P13-19](questions/roadmap-standard.md#p13-19-e-sl-r3-count-in-the-pooled-guard-check-table), 244 = [P15-63](questions/roadmap-standard.md#p15-63-weaker-noise-mix-levels-in-the-signal-check-tracks), 245 = [P15-64](questions/roadmap-standard.md#p15-64-t15-m4-12-guard-commits-more-on-degraded-inputs), 246 = [P14-66](questions/roadmap-standard.md#p14-66-show-prefix-commits-as-partial), 247 = [P13-20](questions/roadmap-standard.md#p13-20-scope-field-on-the-hallucination-benchmark-cards), 248 = [P13-21](questions/roadmap-standard.md#p13-21-per-day-table-on-the-b2t-25-ours-cards), 249 = [P2-18](questions/roadmap-standard.md#p2-18-miopen-batchnorm-kernel-on-gfx1101), 250 = [P8-08](questions/roadmap-standard.md#p8-08-gpu-queue-runner).
- Tracker: R-37 numbers; agent rows for P15-54 (2), P13-15 (card fixes, shared with P13-16, P13-18, P6-14), P5-42, P15-56 (2), P15-50 (review), P16-07 (A1, partial); new R-39 (this pass; R-38 was the pooled-guard check). Dashboard 371 / 531 done, 142 todo, 18 in progress, 0 blocked, 45 externally blocked. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-27] query | A1: trust-gated image identification on THINGS-EEG2, outcome B (gap 207)
- Results `d58ccb1` ([results](../experiments/2026-11-24-a1-things-eeg2-image-gate/results.md)); gates `2a1823d` (sub-01) and `63b9c83` (sub-02: T 0.05, conf_q 0.994, n_cal 3000), each committed before the test scores of its subject; MIOpen fix `5f51e28`. About 1.56 GPU h (cap 6 h).
- Pre-registered outcome B on both subjects. V1: 80-trial top-1 17.0 % / 24.0 %. No COMMIT threshold certified on cal: 0 commits on real EEG and on N1-N3; 0 offers (no set of 10 images or fewer); every test input abstains. V2 coverage 0.846 / 0.890. The safety result is vacuous.
- Gap 207 = [P16-07](questions/roadmap-standard.md#p16-07-image-reconstruction-decoding-with-signal-checks) closed (A2 reconstruction stays open as gap 230). Follow-ups: [P16-15](questions/roadmap-standard.md#p16-15-a1b-image-gate-on-an-easier-decision) (A1b), [P5-46](questions/roadmap-standard.md#p5-46-lower-temperature-search-bound-for-cosine-similarity-logits) (`T_MIN`), [P16-16](questions/roadmap-standard.md#p16-16-set-informativeness-rule-against-every-null-type) (all nulls), [P16-17](questions/roadmap-standard.md#p16-17-cal-to-test-shift-study-for-the-a1-gate) (shift study). Wiki: [beyond words](questions/beyond-words.md) A1 rows, [THINGS-EEG2](entities/things-eeg2-dataset.md).

## [2026-11-27] setup | Website: new home page and How it works page; README guarantee wording
- Commit `7860216`: new home page and a visual "How it works" page (trust-layer hero, toy simulation, scroll pipeline, checked numbers); self-hosted OFL fonts; no external loads; diagrams moved to the footer. The push deploys the site.
- Commit `e9559d5`: the README states the guarantee as wrong commits over all utterances.
- New gap 255 = [P8-09](questions/roadmap-standard.md#p8-09-no-internal-codes-on-the-public-leaderboard-pages): the public leaderboard page still shows the internal code "P14-05" (fix in progress by another agent).

## [2026-11-27] setup | bci-data on the new SSD; user decisions
- `bci-data` moved to `D:\bci-data` (robocopy; 104,659 files, 957,366,976,569 bytes; verified identical). `C:\Users\<user>\bci-data` is now a junction to D:, so the old paths still work. The old copy `C:\Users\<user>\bci-data.old-2026-11-27` stays for 2-3 days; it is deleted only after the user's explicit yes (ask about 2026-11-29 / 30).
- Pretrained-weights release: later. Order: licence audit ([P14-67](questions/roadmap-standard.md#p14-67-licence-audit-before-the-pretrained-weights-release), new gap 257), a better `willett-hw` decoder (gap 240 = P14-65), then the user's yes ([P14-02](questions/roadmap-standard.md#p14-02-weight-release-decision-and-hosting)).
- Numba for the faster guard: "no for now"; gap 235 = [P5-43](questions/roadmap-standard.md#p5-43-compiled-loop-for-the-direction-gate) stays open.
- The old beyond-words page is fixed (22 fixes).

## [2026-11-28] setup | P15-54 runs: pilot "go", gates 1 and 2 (gap 219)
- Val-only pilot (2026-11-27 22:04 to 22:47, 0.724 GPU h): "go". S1 blank-bias start on: 0 / 10 runs untrained; off: 3 / 10 untrained.
- Main run launched 2026-11-27 22:47. Gate 1 `ea1c834` (`results/selection.json`, val only: R, E, I all LR 1e-3; all cells trained on attempt 0). Stage 2: 65 runs, all trained, no re-seeds. Gate 2 `64be04c` (`results/selection-ext.json`, val only: M LR 1e-3; both cells trained on attempt 0). Extended-arm runs follow (GPU clock 10.14 h at 2026-11-28 08:59).
- Gap 219 = [P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers) stays open (no result yet). The CPU smoke2 rerun is still owed: new gap 256 = [P15-65](questions/roadmap-standard.md#p15-65-rerun-the-full-p15-54-cpu-smoke2-test).
- GPU queue: P15-54 (running) -> E2 (P15-49, about 54 h; unblocked by the data move). Recurring check about every 30 min (user approved). Queue runner (gap 250 = [P8-08](questions/roadmap-standard.md#p8-08-gpu-queue-runner)): in progress.

## [2026-11-28] setup | Records: gap 207 done; new gaps 251-257 (R-40)
- Done: 207 = P16-07 (`d58ccb1`). Updated: 209 = P15-49 (unblocked), 219 = P15-54 (runs), 235 = P5-43 (user "no for now"), 240 = P14-65 (step before the weights release), 243 = P13-19 and 247 = P13-20 (fixes committed `00237e4`, `cb41cef`; `in_progress` until the orchestrator check), 250 = P8-08 (in progress; first code `308ac8c`).
- New gaps 251-257: 251 = P16-15, 252 = P5-46, 253 = P16-16, 254 = P16-17, 255 = P8-09 (in progress), 256 = P15-65, 257 = P14-67.
- Tracker: P16-07 done (with a job row), P15-54 pilot job row, new R-40 (this pass), R-41 (website), R-42 (data move), R-43 (old C: copy deletion, externally blocked), R-44 (beyond-words page fixes) and the seven new items. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-28] query | Literature check 2026-11-28: the north star holds
- Window about 2026-09 to 2026-11. 16 web queries; numbers checked on arXiv, ACL Anthology and Europe PMC pages (abstract or full text). bioRxiv and nature.com refused automated access. Nothing was ingested or committed by the check itself.
- 12 items. Verdict: **the north star holds.** No paper does commit-or-abstain with a stated bound for decoded text, or updates from use behind a tested gate. The window strengthens the need for F2: an implant speech decoder fired on up to 76.0 % of non-speech attempts before cross-modality training (Brosler et al. 2026, Nat. Neurosci.), and a non-invasive word decoder scored 22.0 % on signals with no brain information against 22.3 % on real recordings (Jayalath & Parker Jones 2026, arXiv 2609.40359).
- F3: more small-data evidence (Fogg et al. 2026: < 200 sentences, 6 implant users; Le et al. 2026: 3 min sEMG, closed corpus only). **Contradiction:** Le et al. 2026 report no benefit from a subject-specific adapter; Levin et al. 2026 need per-session input layers. Different modality and regime; both kept.
- **Contradiction:** Typing Matters (arXiv 2611.18464) reports 25.13 % cross-user CER on emg2qwerty as a new best; Wang et al. (EMNLP 2026) report 19.94 % generic CER. The protocols differ; do not compare without the protocol.
- User approved (2026-11-28): ingest of Brosler et al. 2026, Jayalath & Parker Jones 2026 (timing shortcuts) and Wang et al. EMNLP 2026 (+ a Typing Matters summary). Ingest done: commit `85af4ee` (see the three ingest entries below; tracker R-46).
- User approved five roadmap items: [P6-15](questions/roadmap-standard.md#p6-15-structure-preserving-timing-only-null-in-every-event-locked-baseline) (high), [P5-47](questions/roadmap-standard.md#p5-47-unintended-output-rate-on-a-non-target-behaviour-track) (high), [P5-48](questions/roadmap-standard.md#p5-48-bounds-under-two-label-sources) (high, from Liu et al., arXiv 2609.25938), [P15-71](questions/roadmap-standard.md#p15-71-backspaces-and-corrections-as-free-f1-feedback) (medium), [P6-16](questions/roadmap-standard.md#p6-16-communicated-information-metric-next-to-wer-on-committed-text) (low, OVMI, arXiv 2609.02887). After the ingest, the orchestrator refined P6-15 (a structure-preserving timing-only null for event-locked baselines) and P5-47 (a non-target-behaviour track) and added two medium items: [P11-30](questions/roadmap-standard.md#p11-30-timing-leak-check-of-the-m1-async-meg-decoder) and [P15-72](questions/roadmap-standard.md#p15-72-corruption-rate-of-llm-correctors-on-already-correct-text). Gaps 264-270. Cycle of [P15-57](questions/roadmap-standard.md#p15-57-periodic-literature-check).

## [2026-11-28] ingest | Brosler et al. 2026, simultaneous speech and gesture decoding (ECoG)
- New source page `sources/brosler-speech-gesture.md` (Nat. Neurosci., CC BY 4.0; Europe PMC full-text XML, no PDF reachable; Supplementary not read).
- Key fact: with a rest class of true rest only, opposite-modality false activations were 30.6 % (Bravo-6) and 76.0 % (Bravo-1r); cross-modality training cut them to 0.0 %. Real-time simultaneous: gestures 66.0 %, speech 70.0 % (Bravo-6 only).
- New "non-target false-activation rate" control in `concepts/error-metrics.md`; linked from intent-events, open-benchmark (candidate track), E3 write-up, novelty check, north star, overview.
- Contradiction noted: Methods give 2 vs 12 real-time rest trials for the Bravo-6 FPR.

## [2026-11-28] ingest | Jayalath & Parker Jones 2026, removing timing shortcuts (MEG brain-to-text)
- New source page `sources/jayalath-timing-shortcuts.md` (arXiv:2609.40359, CC BY 4.0, full text).
- Joint word decoder: 22.0 % on no-brain synthetic signals vs 22.3 % on MEG; SimpleB2T 36.6 % WER (Core, k = 5); noise + LM 97.1 %, shuffled + LM 88.3 %.
- App. A.7: Brain2Qwerty passes the same control (6.8 % synthetic vs 34.9 % real, test); added to `sources/brain2qwerty-v1.md`.
- New "structure-preserving (timing-only) null" control in error-metrics; links from sync-vs-async, MEG, open-benchmark, E3, novelty check, overview.

## [2026-11-28] ingest | Wang, Shu & Koike, EMNLP 2026 (sEMG Conformer + beam-aware LLM), with Typing Matters (Durgam et al., summary only)
- New source page `sources/wang-semg-beam-llm.md`. Wang CC BY 4.0, full text. Durgam CC BY-NC-ND 4.0: summary only, no figures.
- Wang: full-session generic 19.94 % / personalised 3.43 % CER; LLM over top-10 beams 22.56 → 19.65 % (generic), 3.42 → 2.01 % (personalised); 24.2 % of generic chunks worsened; over-correction of real typos.
- Durgam: causal Mamba + typing prior, generic 25.13 % (greedy 36.69 %); "5.4 %" = 5.37 CER points absolute.
- Contradiction note: Durgam's "state of the art" claim vs Wang's 19.94 % (protocols differ); lit-check numbers corrected from the full text.
- Updated the emg2qwerty entity and paper pages, frontier-decoder-quality (published causal reference table), neuro-llm, damri, sync-vs-async, overview.

## [2026-11-28] query | P15-54 F3 at small data: outcome "none (C2 partly invalid)" (gap 219)
- Results `31b9911` ([results](../experiments/2026-11-25-f3-small-data-falcon/results.md)). 138 runs, all trained (S2), 0 re-seeds. 14.052 GPU h main run + 0.724 GPU h pilot; no cap reached.
- Mean test CER at 24 sentences per session: R 0.325, E 0.338, E0 0.250, I 0.432, M 0.572, P 0.188. E beats R at 3 (and 6), but C2(E, 3) fails on all seeds, so the win is not valid. neg(M) passes (R beats M at 12 and 24). P (same user, permuted electrodes) beats R at every core budget (12: 0.295 vs 0.704). reads(R, 12) and reads(R, 24) pass. The label was verified independently.
- [North star](questions/north-star.md): the F3 small-data claim is **not supported** on this data. Gap 219 = [P15-54](questions/roadmap-standard.md#p15-54-f3-at-small-data-with-per-session-input-layers) closed.
- Gap 120 = [P15-33](questions/roadmap-standard.md#p15-33-e1-low-data-recipe-that-reads-the-target-signal-before-more-source-arms): not closed; it needs an owner decision; P15-54 adds evidence.
- New gaps 259-263: [P15-66](questions/roadmap-standard.md#p15-66-f3-outcome-table-coverage-for-every-tested-arm), [P15-67](questions/roadmap-standard.md#p15-67-emg-trunk-with-per-session-input-layers-for-the-f3-small-data-test), [P15-68](questions/roadmap-standard.md#p15-68-same-user-pretraining-with-controls) (Plan A written, `d7b699b`), [P15-69](questions/roadmap-standard.md#p15-69-s1-blank-bias-ablation-at-full-schedules), [P15-70](questions/roadmap-standard.md#p15-70-more-seeds-for-e-vs-r-at-12-sentences-per-session) (Plan B written, `d7b699b`).
- Plans A and B (`d7b699b`): plans + outcome-rule functions + 15 CPU tests; no runner, no GPU run, not queued; they need the user's run approval. P15-66 is addressed for these two plans by enumeration tests and stays open; P15-67 is kept out of Plan B. No fresh FALCON-H2 session supports budget 24: only 8 sessions have 34 or more trials, and P15-54 used all 8. Candidate gaps 271-273 (low): [P15-73](questions/roadmap-standard.md#p15-73-text-only-head-prior-on-r-if-plan-b-says-e-head), [P15-74](questions/roadmap-standard.md#p15-74-drift-study-of-the-same-user-gain-vs-days-since-the-source-sessions), [P15-75](questions/roadmap-standard.md#p15-75-vary-the-pretraining-seed-in-plan-a).

## [2026-11-28] setup | GPU queue runner done; E2 launched; leaderboard wording fixed
- Gap 250 = [P8-08](questions/roadmap-standard.md#p8-08-gpu-queue-runner) closed: code `308ac8c`, hygiene fix `4a946e0` (placeholder e-mail in `tests/test_gpu_queue.py`), E2 guard `b051e6b`. The user approved a Windows scheduled task `fidetype-gpu-queue` (every 30 min, `pythonw tools/gpu_queue/gpu_queue.py tick`), set up locally. Known limit: gate stops still need the orchestrator; the queue has no job after E2.
- E2 (gap 209 = [P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15)) launched 2026-11-28 12:54:27 (worker pid 22312); base stage 30,000 steps, about 10.6 h; next stop the grid gate.
- Gap 255 = [P8-09](questions/roadmap-standard.md#p8-09-no-internal-codes-on-the-public-leaderboard-pages) closed (`25a1bf7`): about 100 internal ids per page removed; `wording.js` checks the leaderboard pages; 0 found. Follow-up gap 258 = [P8-10](questions/roadmap-standard.md#p8-10-plain-names-for-the-cleaned-leaderboard-labels).
- Gaps 243 = P13-19 (`00237e4`) and 247 = P13-20 (`cb41cef`) closed after the orchestrator check.

## [2026-11-28] setup | Records: gaps 219, 243, 247, 250, 255 done; new gaps 258-273 (R-45)
- Done: 219 = P15-54 (`31b9911`), 243 = P13-19 (`00237e4`), 247 = P13-20 (`cb41cef`), 250 = P8-08 (`308ac8c`, `4a946e0`, `b051e6b`), 255 = P8-09 (`25a1bf7`). Updated: 209 = P15-49 (runs), 120 = P15-33 (owner decision needed), 233 = P15-57 (cycle 2026-11-28).
- New gaps 258-270: 258 = P8-10, 259 = P15-66, 260 = P15-67, 261 = P15-68, 262 = P15-69, 263 = P15-70, 264 = P6-15, 265 = P5-47, 266 = P5-48, 267 = P15-71, 268 = P6-16, 269 = P11-30, 270 = P15-72; candidates 271 = P15-73, 272 = P15-74, 273 = P15-75.
- Tracker: R-40 numbers; agent rows for the literature check (P15-57), the GPU queue runner (P8-08), the small public fixes (P8-09) the P15-54 write-up, the ingest (R-46) and the F3 follow-up plans (P15-68); P15-54 main-run job row (14.052 GPU h); new R-45 (this pass; R-41 to R-44 were used by R-40) and R-46 (ingest, done `85af4ee`). R-43 (old C: copy deletion) still waits for the user. Dashboard 383 / 560 done, 158 todo, 19 in progress, 0 blocked, 46 externally blocked. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-29] setup | Records: live viewer, GPU queue entries, Plan B runner, training speed for E2; new gaps 274-289 (R-49)
- Live training viewer (tracker R-47): `d6eec25`, `decb5c3`, `2b33d27`. Local page at http://127.0.0.1:8765 (127.0.0.1 only); activations and decoded sentences are participant data and stay local. Rule: every GPU runner writes `viewer.json` at start.
- GPU queue: Plan B entry `p15-70-emg-seeds` (`8d867eb`) and the Plan A entry (being added) are `approved` false; the user approved both runs on 2026-11-28; they flip to approved only after E2 ends. Plan B runner `2e723bc` (12 CPU tests, no GPU run; [P15-70](questions/roadmap-standard.md#p15-70-more-seeds-for-e-vs-r-at-12-sentences-per-session)). Plan A runner in progress by another agent.
- E2 ([P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15)): grid gate `27ee808` (S8 only; LR 3e-4, 150 nightly steps; WER 0.418); amendment 3 `1428701` (hybrid GRU + sync feed for the replay fits only); resume fix `873aeb2`; relaunched 2026-11-29 00:32; about 40 h left (was about 70 h); priority raised to Normal by hand.
- Training speed (tracker R-48): audit `52bbc58`; bench run 1 (0.312 GPU h: MIOpen GRU fails, no-sync feed non-finite, bf16 out of memory), run 2 (0.283 GPU h: hybrid 1.23x median, about 1.6-1.75x in clean windows), run 3 (0.256 GPU h: fused 1.85x vs native, 1.09x vs hybrid; not applied; `e3bb660`). The MIOpen GRU also fails in a nightly ROCm venv (new HIPRTC compile error).
- The P15-54 result is published as a private claude.ai artifact (no new number).
- New gaps 274-289: 274 = [P2-19](questions/roadmap-standard.md#p2-19-no-sync-training-feed-fix-the-pinned-buffer-race) (in progress), 275 = P2-20, 276 = P2-21, 277 = P2-22, 278 = P15-76, 279 = P15-77, 280 = P2-23 (in progress), 281 = P2-24, 282 = P2-25, 283 = P2-26, 284 = P2-27, 285 = P15-78, 286 = P15-79, 287 = P15-80, 288 = P2-28, 289 = P2-29 (externally blocked). Updated: 209, 261, 263, P8-08 note. No gap closed.
- Tracker: R-45 numbers; P8-09 agent-run label (commits `00237e4`, `cb41cef`, `25a1bf7`); R-43 now `todo` (old C: copy: delete on or after 2026-11-30 after a re-verify); new R-47, R-48, R-49 and 16 gap items. Dashboard 386 / 579. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-29] setup | Records: E2 0-commit finding (new gap 290), viewer replay view, nosync2 fix, conv audit, Plan A runner, E2 progress (R-50)
- E2 ([P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15)) at 2026-11-29 18:06: 7 of 24 runs done, plus 12 days of run 8 (ST-U1-s1); about 264 of 864 sessions. The user paused E2 15:19-16:04 with the pause file; the resume from the checkpoint was clean ("resume after 26 sessions" in ST-U1-s0). Mean WER early (S9-20) / late (S36-44): F-U1 0.651 / 1.020; FB-U1-s0 0.359 / 0.737; FB-U1-s1 0.379 / 0.727; SH-U1-s0 0.651 / 1.582; SH-U1-s1 0.651 / 1.214; ST-U1-s0 0.618 / 0.977. Expected end about 2026-12-01 03:00.
- New gap 290 = [P15-81](questions/roadmap-standard.md#p15-81-e2-safety-bound-vacuous-follow-up-with-a-guard-that-commits) (todo, high): 0 commits in every E2 replay run so far (all items offered), so 0 wrong commits. Causes: the start guard (`commit_p` 0.3) almost never commits; `e2.py` scores non-commits as -inf; `lambda_session` 0.0 is degenerate (0.95^45 = 0.099 <= 0.1); `lambda_aci` decays to 0 after about 120 items. The H-bound, P2a, P2b, P2b_q and P3 are vacuous; P1 / P4, the gate, P5 and OR minus F stay valid. The plan foresaw this. Decision (user did not object): E2 runs unchanged; a pre-registered follow-up with a guard that commits (target at least 300 commits per arm).
- Viewer replay-stage view `ee8d8ff` (tracker R-51): runs done / planned, current run and session, ETA, WER by session per run (U1 / U2 toggle), run table, API replay object; base loss chart labelled as finished.
- Progress notes, no status change: 274 = P2-19 (`nosync2` fix `f667b2d`; GPU stress test not run), 280 = P2-23 (audit + bench `91cd7b8`; GPU bench not run), 261 = P15-68 (Plan A runner `77a2078`; CPU-tested, no GPU run).
- Tracker: R-49 agent-run numbers filled; agent rows for the nosync2 fix, the conv audit, the Plan A runner, the 0-commit diagnosis (on P15-81) and the viewer replay view; new R-50 (this pass), R-51 and P15-81. R-43 (old C: copy) still `todo`, due on or after 2026-11-30 after a re-verify. No gap closed. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-29] ingest | Kotte (CRC feasibility), Gorenshtein et al. (agents at the BCI), FETTUCCINE, NHN, BEST; Brain2Qwerty v2 licence; citation lint
- New source pages: [Kotte 2026](sources/kotte-crc-feasibility.md), [Gorenshtein et al. 2026](sources/gorenshtein-agents-bci.md), [FETTUCCINE](sources/fettuccine.md), [NHN](sources/nhn-neuromotor-hierarchy.md), [BEST](sources/best-speech-bci.md). PDFs + pdftotext in `references/papers/` (git-ignored); catalogue rows with link + licence in `references/README.md`.
- New pages: [abstention floor](concepts/abstention-floor.md), [end-to-end decoding](concepts/end-to-end-decoding.md), [bigP3BCI](entities/bigp3bci-dataset.md).
- Updated: CRC, ACI (limits), LTT, trust decision, streaming trust layer, NeuroLLM, text n-best adapter, EEG; emg2qwerty and Brain-to-Text '25 entities; Wang + Typing Matters, Card 2026, NDT3, Brain2Qwerty v2 sources; E2, E3, decoder quality, F1 scope, compute setup, public datasets, novelty check (update 2026-11-29), overview, index.
- Corrections vs the literature-check notes: Kotte's full-feedback monitor has **0 / 16 violations at mean abstention 1.00** (all 16 transfers infeasible), not "certifies 0 / 16". BEST no-LM '25 test WER is 5.17 % (our reading of Table 1). Other checked numbers match.
- Contradictions recorded: cross-user emg2qwerty CER 28.75 % (NHN) vs 25.13 % (Typing Matters) vs 19.94 % (Wang et al.), protocols differ; BEST internal mismatches (0.059 B vs 244 M parameters; 3.85 % vs 3.7 %; 2.92 % val vs 1.96 % test for the 4-gram variant; split not stated); FETTUCCINE "best end-to-end" does not list BEST.
- Licence fix (user-approved): Brain2Qwerty v2 is CC BY-NC-SA 4.0 on arXiv (2608.18114); catalogue row and source page fixed; the arXiv version is noted.
- Citation links: the [commit-guard draft plan](../experiments/2026-11-29-commit-guard-safety/plan.md) and its README now link Kotte and Gorenshtein (citation lines only).
- Citation lint: every source page has a URL and a licence line (NDT3 got its DOI / code links; Brain2Qwerty v2 got its licence line); every catalogue row has a link. Experiment plans: links added (link only) in the plans of P11-01, P11-07, P4-22, T15 calibration hold-out, E3 LLM grounding, A1, B1 and F3 small data (FALCON). Still without a link or a wiki source page: Vovk et al. 2003 / 2021 (P5-01 plan); Cai et al. 2024, Trnka et al. 2008, Chitnis et al. 2024 (P14-28 plan); no source page for Willett et al. 2023 (T12), ATM (Li et al. 2024), Hebart et al. 2019, Ezzyat et al. 2018. E2 (`2026-11-23-e2-self-teaching-t15`) not touched.

## [2026-11-30] setup | Records: work of 2026-11-29 / 30, user decisions, PC crash, E2 ETA; gaps 283 and 257 closed; new gaps 291-295 (R-52)
- E2 ([P15-49](questions/roadmap-standard.md#p15-49-gpu-part-of-e2-self-teaching-on-t15)): the PC crashed 2026-11-29 21:46 (bugcheck 0x139, dump creation failed, no WHEA errors); E2 died after S23 of run OR-U1-s0 and resumed 2026-11-30 18:01 from the checkpoint (nothing redone; about 20 h idle lost). 2026-11-30 19:26: run 9 of 24, day S38 of S44; 0 commits so far; GPU clock about 31.5 of 90 h. New end about 2026-12-02 midday (the earlier estimate 2026-12-01 03:00 was wrong).
- User decisions 2026-11-29: devices through LSL / BrainFlow; P13-03 truth store = private GitHub repo (ask before creating); P14-37 unsigned installer beta first; P14-65 yes; P14-02 weights wait for P14-67 + P14-65 + final yes; P5-43 stays deferred. Licence option C for the `willett-hw` LM; `toronto-semg-cnn` joins the planned release under CC-BY-4.0.
- Closed: gap 283 = [P2-26](questions/roadmap-standard.md#p2-26-docs-cpu-only-runs-need-hip_visible_devices-1) (`b127fec`), gap 257 = [P14-67](questions/roadmap-standard.md#p14-67-licence-audit-before-the-pretrained-weights-release) (`19ed2b6`). Done for code: P4-05, M6-02 (`ad84603`).
- In progress: 281 = P2-24, 282 = P2-25, 288 = P2-28 (partly, `b127fec`); 265 = P5-47 and 266 = P5-48 (stage 1, `f6ed8c0`, `155d35c`); 99 = P14-31 and 100 = P14-32 (code `19ed2b6`, checks after E2); 240 = P14-65 (`3fff12c`, `1a4db67`; val CER 0.1363); 290 = [P15-81](questions/roadmap-standard.md#p15-81-e2-safety-bound-vacuous-follow-up-with-a-guard-that-commits) (`0263e2f`, `304debf`, `524244b`, `9220c41`, `395c450`, `93e986f`; queued, not approved); P14-08; 111 = P14-35, 246 = P14-66 and P1-06 (started 2026-11-30). P13-03: externally blocked (code `e2dd193`; waits for the private truth repo).
- CI green on main at `e2dd193` (run 46355448403, 29 jobs): the first condition for release 0.2.0 is met (R-57).
- New gaps 291 = [P2-30](questions/roadmap-standard.md#p2-30-learned-config-id-pin-on-every-platform), 292 = [P13-22](questions/roadmap-standard.md#p13-22-benchmark-score-path-with-real-secrets), 293 = [P2-31](questions/roadmap-standard.md#p2-31-speed-up-the-tests-workflow), 294 = [P4-27](questions/roadmap-standard.md#p4-27-list-fidetypedevices-in-the-adapter-registry-and-the-cli), 295 = [P2-32](questions/roadmap-standard.md#p2-32-pc-stability-crash-dumps-and-suspects).
- Tracker: new R-52 (this pass), R-53 (pause tool, `b127fec`), R-54 (CI on POSIX), R-55 (literature check + ingest `5dc7bf1`), R-56 (crash incident), R-57 (CI green). Dashboard 398 / 592. No published number changed; no roadmap item moved; no gap dropped.

## [2026-11-30] setup | Records: autonomous work cycle and decision queue (user decisions); P5-05 trust core, P1-06 spec docs, P14-35 / P14-66 typing page; R-43 done; gap review vs the north star; new gaps 296-322 (R-58)
- User decisions 2026-11-30: (a) Fidetype runs a continuous self-learning, self-critiquing work cycle; the user makes only key decisions. (b) Non-safety GPU runs that are pre-registered and pass the critique step may start without asking, with resource guards ("without taking up too much space where it causes my pc to die"). (c) The old C: copy of bci-data was deleted.
- New pages: [autonomous work cycle](questions/autonomous-cycle.md) (steps sense, pick, do, critique, learn, decide; key decisions; automatic work; proposed resource guards: start >= 150 GB free and >= 8 GB RAM, pause below 75 GB or 4 GB, keep last 3 checkpoints + selected, logs 100 MB x 5, 1 GPU job at Normal priority, at most one automatic restart; parallel agents commit through a private git index) and [decision queue](questions/decision-queue.md) (D-01 ... D-10). Linked from HANDOFF, the [north star](questions/north-star.md) and the [index](index.md). Tracker R-59 (cycle, repeating).
- Done: R-43 (re-verify 104,659 files, 0 missing on D:; old copy deleted; C: free 190 -> 1,066 GB). P5-05 for code (`a375ed0`: Rust `no_std` trust core, bundle `fidetype.trust-core/0.1`, 368 / 368 decisions equal, numbers within 1e-12, quantised agreement 99.73 %, p50 4.2 µs / p99 25 µs on a desktop CPU; embedded untested). P1-06 for code (inside `a375ed0` by accident: `tools/spec/specdocs.py`, `spec/reference/`, CI step, 28 tests, RC tag checklist; no tag).
- In progress: P14-35 and P14-66 (code `4e38df7`: `fidetype ui`, `fidetype.commits`, key `complete`; done criteria not met). P2-34 (resource guards; another agent has uncommitted code).
- New gaps: 296-302 from the trust core (P5-49, P5-50, P5-51, P5-52, P2-33, P5-53, P5-54); 303-305 from the gap review "Fidetype today vs the north star" (P4-28 built-in signal processing per sensor type, P14-68 Beta / production-ready levels, P14-69 first real user path, externally blocked); 306 = P2-34 resource guards; 307-317 from the typing page (P14-70 ... P14-77, P1-17, P2-35, P8-11; 312 = P14-73 externally blocked); 318-322 from the spec docs (P1-18 ... P1-21) and the shared git index (P2-36). Ecosystem lock-in: addressed by design, no item.
- Dashboard 402 / 619. No published number changed; no roadmap item moved; no gap dropped.

## [2026-12-01] setup | Records: GPU queue guards, hub registry 0.2.0, label nulls (S-T15 / S-T12 findings withdrawn), trust-core / typing-page and signal / maturity review fixes; new gaps 323-365 (R-60)
- Commits recorded (`bdc1364..3569228`): `666df76`, `a8613ec`, `3e401f4`, `c2750e0`, `65fb6ab`, `1effcec`, `b17da04`, `d6b93e4`, `d105312`, `3569228` (P14-37 Windows installer: now in progress, report pending).
- Done: P2-34 for code (`666df76`: start checks 150 GB output disk / 100 GB C: / RAM max(8 GB, 25 %); watchdog pause below 75 / 50 GB / max(4 GB, 12.5 %) on 3 checks in a row, never kills; opt-in pruning, dry run by default; logs 100 MB x 5; at most 1 automatic restart). P13-07 (registry 0.2.0, all 7 v0.2 datasets, 408 files / 305 GB). P13-21 (per-day tables on the 4 B2T '25 "ours" cards; no day proven above alpha). P13-17 (calibration items of 8 guards + label nulls). P2-33 (rust-parity green on `d6b93e4`, tests run 46649072543). P2-46 registered and closed (installed-wheel trust demo passed in tests run 46696373257). Trust-core / typing-page review fixes (`3e401f4`, `b17da04`): all 9 findings and both macOS CI items fixed; parity 368 / 368.
- **Withdrawn:** the S-T15 and S-T12 "R2 FAIL" safety findings of `a8613ec` (`d6b93e4`: S-T15 R2 not informative, 91 % of random groupings fail; S-T12 p 0.068 against 500 random groupings). E-S / E-SL findings stand. T12 guard card got a caveat; no number changed.
- In progress: P4-28 (`fidetype.signal`; `65fb6ab` deleted it through a stale private index, `1effcec` restored it; 13 critique findings handled in `d105312`, unit defaults changed). P14-68 (maturity levels: 54 checks, 10 components, none meets Beta; check-to-tracker map missing). P2-36 (private index process; two incidents).
- New gaps 323-365 (43 items): P2-37 ... P2-50, P4-29 ... P4-37, P5-55, P5-56, P9-04, P13-23 ... P13-32, P14-78 ... P14-84. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: new D-11 (tighten main-branch protection; recommendation yes) and D-12 (GOVERNANCE.md 6-level ladder; recommendation yes). D-01: CI green at `d6b93e4`.
- Cycle page: final guard values; P2-38 needed before the first automatic GPU run; fresh private index right before each commit plus a deletion check; random-grouping rule for group tests; usage-limit stops (2026-11-30 22:50, 2026-12-01 03:50).
- E2: run 14 of 24 (FB-U2-s0), day S35 at 08:53; 0 commits; ETA about 2026-12-02 15:00.
- Dashboard 409 / 662. No published number changed; no roadmap item moved; no gap dropped.

## [2026-12-01] setup | Records: 0.x deprecation rule and known limits, GPU queue job guards, installer review fixes, AAC bridge; lean cycle; new gaps 366-396 (R-61)
- Commits recorded (`9a6b660..04f3a0f`): `0294071`, `fc011d3`, `c9656e8`, `c4d42f1`, `239ca8f`, `04f3a0f`; report for `3569228` received.
- Done: P14-78 (`docs/versioning.md`, rule D1, helper `fidetype.utils.deprecation`), P14-79 (known-limits sections for the Python SDK, the collector and the benchmark). Maturity: `beta.deprecation` met for all components, `beta.limits` for the three; no level changed.
- In progress: P2-38 (`0294071`: queue job guards; refusal / warning and README list open), P14-37 (11 review findings fixed, CI green in run 46703538720; unsigned, no weights), P14-09 (AAC bridge to Asterics Grid; needs a real-app screenshot).
- New gaps 366-396 (31 items): P14-85 ... P14-108, P2-51 ... P2-56, P15-82. Gap 396 (P14-108, upstream Asterics contribution) is externally blocked. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: D-13 (remove `decode(path)` in 0.2.0; yes), D-14 (public installer download; user), D-15 (SignPath Foundation signing; user); D-11 extended (fork-PR approval for all outside collaborators).
- Cycle page: lean-cycle rules (at most 2 parallel agents, short briefs, CI runs full suites, no reviewer for docs-only work, batched records, long heartbeats) and the roadmap-artifact refresh rule.
- E2: run 17 of 24 (SH-U2-s0), day S21 at 14:16; 0 commits; ETA about 2026-12-02 16:00.
- Dashboard 412 / 693. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: typing-page feedback, live presets and aac-bridge, Control.id, WCAG scan in CI, faster CI; new gaps 397-416 (R-62)
- Commits recorded (`f939e8b..efed129` plus `970c34d`, which landed just before R-61): `970c34d`, `72a462d`, `fd43ab8`, `26cc184`, `275a619`, `efed129`.
- Done: P4-29 (`fidetype live --preset`), P14-106 (AAC bridge in the maturity levels, Development), P14-107 (`fidetype aac-bridge`), P1-18 (`Control.id` defined in RC4 7.4.3, editorial; no RC5), P14-80 (axe-core 4.14.1 WCAG 2.2 AA scan, CI job `typing-wcag` success in tests run 46762623960), P2-31 (CI critical path about 22 -> 12.6 min).
- In progress: P14-71 (opt-in local feedback file with labels; no learner uses it yet). P14-73 scope now includes manual switch tests.
- New gaps 397-416 (20 items): P14-109 ... P14-117, P1-22 ... P1-24, P4-38, P4-39, P15-83, P2-57 ... P2-61. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: D-05 updated (no open blocker; ready for the yes); new D-16 (cancel superseded runs on main; no), D-17 (docs-only path filter; yes, low).
- Cycle page: agents never run `uv run` / `uv sync`; use `.venv\Scripts\python.exe -I`.
- E2: run 17 of 24 (SH-U2-s0), day S31 at 15:10; 0 commits; ETA about 2026-12-02 15:00.
- Dashboard: see HANDOFF. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: feedback join, signal presets on public data; new gaps 417-432 (R-63)
- Commits recorded (`663bdb5..f8b3b7e`): `f0712e2`, `7705b53`, `0cacaf7`, `f8b3b7e`.
- Done: P14-109 (feedback join from typing-page rows to the decoder's scored n-best by hash, frames or weak id keys, with refusal reasons and a join rate; synthetic run 24/24 joined, `calibrate()` feasible; `fidetype live` decision refs fixed: they pointed at a nonexistent `u1` id and now carry `hypothesis_id`, `hypothesis_sha256`, `t_start`, `t_end`, `stream_id`). P4-31 (presets on 8 local public datasets; clip fraction 0.01 -> 0.05; line flag on the residual after the notch; `RobustZScore` on for `eeg-consumer` and `meg`). P4-31 is done for 5 of 6 presets: the `hd-emg` part (no data) moves to gap 431 = P4-46.
- New gaps 417-432 (16 items): P1-25 (semconv keys), P14-118 ... P14-124 (feedback join follow-ups; 424 = post-E2 `input_ref=` patch), P4-40 ... P4-47 (preset follow-ups). Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: no change.
- E2: run 18 of 24 (SH-U2-s1), day S39 at 19:01; 0 commits; ETA about 2026-12-02 15:00 (unchanged).
- Dashboard 422 / 731. No published number changed; no gap dropped.

## [2026-12-01] setup | Records: semconv input keys, packaging checks, typing page on macOS, accept audit; new gaps 433-440 (R-64)
- Commits recorded (`fe39673..dbb6dde`): `014ea29`, `68642f4`, `e7eb257`, `d0f1589`, `1b33879`, `7989ae2`, `eb6c53f`, `9c1e84f`, `0c9b72d`, `dbb6dde`.
- Done: P1-25 (gap 417; input keys registered, editorial, no RC5), P2-44 (gap 330; PyYAML in local .venv), P14-114 (gap 405), P14-116 (gap 410), P14-81 (gap 362), P14-125 (gap 433, opened and closed: typing page `beta.platforms` met on macOS, run 46807043909).
- In progress: P14-110 (gap 400; accept audit). Code meets the done-when, but under a copy effect the bound fails (tight + copy: miss coverage 0.107, bound coverage 0.547; gate passes 100 %).
- New gaps 433-440: P14-125, P1-26, P14-126 (externally blocked), P14-127 ... P14-131. Each has an open-gap row, a roadmap item and a tracker item.
- Decision queue: new D-18 (commit-extent keys; recommendation A in RC5), D-19 SAFETY (audit unlock under a copy effect; recommendation a, disable).
- `docs/typing-ui.md` checked for a stale macOS claim: none, no gap. `e7eb257` process only.
- E2: run 19 of 24 (ST-U2-s0), day S16 at 20:13; 0 commits; ETA about 2026-12-02 15:00 (unchanged).
- Dashboard 429 / 739. No published number changed; no gap dropped.

## [2026-12-02] setup | Records: E2 done (outcome A, safety rules vacuous), post-E2 patches, GPU benches, Plan B started; new gaps 441-448 (R-65)
- Commits recorded (`55c329d..6620a37`): `221aa75`, `fb9a549`, `ed4232c`, `5514397`, `357e362`, `28b41bf`, `f62d160`, `ab03aac`, `7ac0cce`, `20a0e6c`, `9040bfe`, `6620a37`.
- E2 (P15-49, gap 209) DONE with caveats: ended 2026-12-02 14:18:05, 24 / 24 runs, 73.0 GPU h. Pre-registered outcome A (P1-P5 pass). P1 passed with real evidence (FB - F last-third WER -0.347 and -0.370). P2a, P2b, P2b_q, P3 and the wrong-commit bound passed only VACUOUSLY (0 commits in every run). Independent critique done; all findings fixed (`5514397`). T12 stage 2 stays with P15-53.
- Done: P15-82 (gap 371, analysis script), P13-28 (gap 354), P14-70 (gap 307), P4-27 (gap 294), P14-124 (gap 424), P2-23 (gap 280; a recorded "no" for each conv-bench finding), P2-64 (gap 447, opened and closed: `curve_check` NaN bug, fixed in `9040bfe`).
- In progress: P2-30 (gap 291): fix `ed4232c` landed; it closes when CI tests is green on Linux and macOS for `6620a37` (run 46992296364 still queued). P2-19 (gap 274) stays open: the nosync2 bench FAILED (129 / 200 and 287 / 300 non-finite losses).
- GPU: Plan B (P15-70) started 2026-12-02 14:55:54 through the queue; Plan A (P15-68) approved and queued after it (`20a0e6c`); the commit-guard run stays unapproved (D-04).
- New gaps 441-448: P15-84 (update gate blind to a WER rise; accepted harmful SH decoders; safety), P15-85 (pre-replay commit check), P15-86 (offer null control fails), P2-62 (s/step not recorded), P15-87 (public wording), P2-63 (config_id platform exposure), P2-64 (done), P2-65 (Windows browser test flake).
- Decision queue: D-04 has the E2 result and the gate finding as new evidence (recommendation: address the gate blind spot in the follow-up design before launch). D-19 safe default kept. No status changed. The user decides on Friday 2026-12-04.
- Full suite after the post-E2 patches: 2621 passed, 13 skipped, 0 failed.
- Dashboard 438 / 748. No published number changed; no gap dropped.

## [2026-12-02] setup | Records: adoption items from outside advice; new gaps 449-452; decision D-20 (R-66)
- Source: outside adoption advice shared by the user 2026-12-02. Records only, no code.
- New gaps 449-452 (all `todo`): P4-48 (ROS 2 bridge for NTS streams and trust decisions), P2-66 (drop-in React / TypeScript typing component; phase P2 because it builds on the TypeScript SDK; separate from P14-35), P6-17 (public benchmark page: latency, guard overhead, false-activation and wrong-commit rate with and without the guard; depends on P15-81 / D-04, because E2 made 0 commits), P4-49 (P300 speller public dataset: replay adapter and end-to-end example).
- Quickstart demo (guard holds back a wrong LLM completion on a public dataset): P8-02 already covers it, so a note on P8-02, no new item.
- Decision queue: new D-20 (C / C++ interface: thin C ABI over the Rust core with cbindgen vs the separate C11 core of P2-02, decision R-22). Recommendation: cbindgen over the Rust core (lower maintenance). Open; the user decides on Friday 2026-12-04.

## [2026-12-02] setup | Records: post-E2 landed work, P14-65 chains A and B; new gaps 453-462 (R-67)
- Recorded: `3d09acb` / `4b5c6be` (P14-31, P14-32 done: T12 guard 400 / 400 equal, Toronto CNN key accuracy 0.16773), `218d38b` / `0a1c760` / `0979c2b` (P5-48 and P5-47 stage 2, done with caveats), `ec96c30` / `f80abce` (P4-36 and P2-25 done). P2-30 done: CI `tests` green on `f80abce`.
- P14-65: chains A and B done (`2fa1600`, `d8d6aa7`); review fixes `2948fb4` (LMc name check on all opened files; re-check of the saved first-run list passes; review note; path placeholders). Stays `in_progress` until the manifest (P14-132).
- P2-24, P2-28: deferred until the commit-guard run.
- New gaps 453-462 (all `todo`): P5-57, P5-58, P5-59, P5-60, P8-12, P8-13, P14-132, P14-133, P14-134, P14-135.
- Decision queue: D-02 note (P14-65 packaging left). GPU Plan B paused by the user at 17:22.

## [2026-12-03] setup | Records: owner decisions D-01 to D-20 ("all recommend"); D-12 governance ladder; D-17 docs-only CI filter (R-68)
- The owner answered "all recommend" to every item of the [decision queue](questions/decision-queue.md). D-01 to D-20 moved to Decided with the recommended option. D-10 (no recommendation in the queue): gap 120 stays open until the Plan B (`p15-70-emg-seeds`) result. D-19 side question: `unaudited_accepts=True` stays for tests and research only and never appears in the app.
- D-12: GOVERNANCE.md section 5 now uses the 6-level ladder (Development, Alpha, Beta, Release Candidate, Stable, Deprecated) and points to `docs/maturity-levels.md`; `tests/test_maturity_levels.py` checks it. 7-day objection window to 2026-12-10, so P9-04 (gap 348) is `in_progress`, not closed.
- D-17: `.github/workflows/tests.yml` has a `changes` job. A push to `main` that changes only `wiki/` (not `wiki/diagrams/`), `HANDOFF.md` or `agent-memory/` skips the test jobs; `hygiene` always runs; `all-green` (required check) accepts the skipped jobs only on such a push. Pull requests and manual runs run everything.
- D-08, D-09, D-16: recorded only. D-11 (branch protection) is a separate later step.
- Tracker: notes on the linked tasks; P14-02 externally_blocked -> todo; P13-03 externally_blocked -> in_progress; P9-04 -> in_progress; new R-68.

## [2026-12-03] setup | Records: commit-guard approved, willett-hw-v2 manifest, Plan B done, Plan A started; new gaps 463-468 (R-69)
- Recorded: `b7bd2e8` (D-19: the accept audit no longer unlocks accepts; D-13: `decode(path)` removed), `677575d` (CI skip filter fails closed on a red BEFORE; `feedback_join` CLI refuses `unaudited_accepts` rows), `b43546d` / `c622b5c` / `5cddef3` / `165e1c2` (commit-guard amendments 1 and 2, review fixes, re-review, D-04 approval), `410af7a` / `95994e0` (willett-hw-v2 manifest and release files), `c724b8c` (Plan B results). D-01 to D-20 were recorded in R-68 (`57ab076`).
- Plan B wording fixes from an independent review (`b4f5831`): no label change.
- Done: P14-132 (gap 459), P14-65 (gap 240), P15-70 (gap 263), P14-110 (gap 400). The weights upload waits only for the owner's final "upload".
- In progress: P15-84, P15-85, P15-86 (gaps 441-443); the commit-guard run confirms. Queue job `p15-cg-commit-guard` approved; runs after Plan A.
- D-10 / gap 120 (P15-33): Plan B evidence recorded (R reads at 12 sentences per session, C2(R) passes on all seeds, CER about 0.67). The done-when is not met, so the gap stays open.
- GPU: Plan A (`f3-same-user`, P15-68) started 2026-12-03 01:38:14.
- New gaps 463-468 (all `todo`): P14-136, P8-14, P15-88, P15-89, P15-90, P2-67. Dashboard rebuilt: 453 / 774 done.

## [2026-12-03] setup | Records: 0.2.0 release prep, D-03 deploy key, spec RC4 tag; new gaps 469-472 (R-70)
- Recorded: `6836617` and `af823c5` (D-03: benchmark-score reads the private truth store with a read-only SSH deploy key), `3fb1e43` (tag `spec-v1.0-rc4`, changelog entry), `7c90132` (hygiene check allows the GitHub SSH user name), `ac336e5` (0.2.0 release notes draft, not published).
- Release PR #2 is green. It waits for the owner's trusted-publishing setup on npm and crates.io and for "release ready". D-02 (weights upload) waits for "upload".
- Closed: P15-73 (gap 271) by its note branch (Plan B gives no E-head reading).
- New gaps 469-472 (all `todo`): P13-33 (deploy-key rotation every 90 days, first due 2027-03-03), P14-137 (SignPath prerequisites, then the D-15 application), P13-34 (leftover `FIDETYPE_TRUTH_REF` in `pr.py`; after the GPU job), P13-35 (repeatable live scoring test; follow-up of P13-22).
- Decision queue: D-01..D-20 were already marked decided (R-68); added a "waiting for the owner" list. Tracker: new R-70 and the four items; notes on P13-03, P13-22, P1-06, R-57, P14-37.

## [2026-12-03] setup | Records: C API (D-20), SignPath prerequisites, Plan A gate; new gaps 473-478 (R-71)
- Recorded: `3ac37b2`, `be48149`, `4f5093a` (D-20: C API crate `fidetype-c` in `sdk/c`, cbindgen header, C99 and C++ example in CI, 8 FFI tests). P2-02 is `done` with caveats.
- Recorded: `facca49`, `a5a0b45` (SignPath prerequisites steps 1-2). P14-137 (gap 470) is `in_progress`; the owner's 2FA check and the application are still open. Note: ask SignPath about the Inno Setup licence.
- Plan A (P15-68): pretrain gate passed (`669477a`), requeued 05:41; fine-tune grid (track O) at 11:35, about 9.5 of 14.4 GPU h.
- New gaps 473-478 (all `todo`): P2-68 (CMake / pkg-config), P2-69 (frame row access), P2-70 (C API prebuilt libraries in the release workflow), P2-71 (header-only C++ wrapper), P14-138 (tag-triggered Windows installer job), P2-72 (`typing-wcag` axe scan flake; gap 448 is only EBUSY).
- Decision queue: D-20 carried out, D-15 progress. Tracker: R-71 and six new items; dashboard rebuilt: 457 / 786 done.

## [2026-12-03] setup | Records: C API packaging, installer release job, React component, benchmark page, P300 demo, CI flakes; D-21, D-22; new gaps 479-499 (R-72)
- Each item below had an independent review and a fix round.
- Done: P2-68 (gap 473; `436f464`, `50ad545`, `5c6b7b3`: CMake package and relocatable `fidetype.pc`; CI on Linux, Windows MSVC and macOS via `find_package`, `add_subdirectory` and pkg-config, shared and static). P14-138 (gap 477; `ab20d63`, `ae15583`: `release-installer.yml` on `py-v*` tags, draft only, tag SHA pinned, tag on `main`, guard test). Release note: after the `py-v0.2.0` tag, edit and publish the draft; do not run `gh release create`.
- Done with caveats: P2-66 (gap 450; `b0aac94`, `7937541`, `3b0dddc`: `@fidetype/react`, not published; 3 HIGH review bugs fixed, re-review clean; 21 tests). P4-49 (gap 452; `a0c2b6d`, `f8d488f`, `49d1ce6`: P300 speller demo on bigP3BCI, CC BY 4.0. The review found a post-hoc null-control switch; fixed with the shuffle control as the gate and a 10-seed rule set before the results. 7 sequences: wrong-commit rate 0.0043 on 468 held-out characters, 288 commits; 3 sequences: guard refused; 2 sequences: offer null control fails).
- Done (cause recorded, no 10-run check): P2-72 (gap 478, `7e19ed8`, navigation race) and P2-65 (gap 448, `e58c77f`, EBUSY retry).
- In progress: P6-17 (gap 451): benchmark page done (`36053b7`, `6acd706`); latency p50 / p95, guard overhead and false-activation rate are still missing (v0.2 cards have latency null).
- LSL: the bridge already existed (P4-02, P14-04); user page `docs/lsl.md` added (`7ec64a7`).
- Owner decisions 2026-12-03: D-21 provider-neutral language-model plug-in, offers only, behind the trust guard, design review first (gap 498 = P5-62); D-22 tool-neutral agent handbook `AGENTS.md` (gap 499 = P8-16, in progress).
- New gaps 479-499: P2-73 to P2-75 (C API CMake: MinGW / cross, Linux Release, macOS runner capacity), P2-76 to P2-81 (React / TypeScript SDK caveats), P6-18 (offer and withhold counts), P8-15 (internal model codes on generated benchmark pages), P4-50, P4-51 (LSL tests and docs link), P14-139 (speech live demo needs published weights), P4-52 to P4-55 (P300 caveats), P5-61 (`dropin.py` control label; after the GPU job), P5-62, P8-16.
- A usage limit stopped all agents from about 13:40 to 17:10; no work was lost. Plan A: fine-tune grid (track O) at 17:11.
- Tracker: R-72 and 21 new items; dashboard rebuilt: 464 / 808 done, 303 todo, 41 in progress, 50 externally blocked.

## [2026-12-03] setup | Records: Plan A run, SDK parity review and Codex work cycle (R-73)
- Codex resumed from the handoff, checked the GPU queue and CI, and delegated the Plan A report and independent reviews. The daemon restarted during the round. Codex restored the two interrupted assignments.
- The GPU queue recorded exit 0 for Plan A at 18:09:01 and started the approved commit-guard experiment (D-04) at 18:09:02.
- Plan A results and independent review passed and landed in `3ec9f21` (P15-68, gap 261). F/12 reached `P-own-labels`. Mean CER fell from 0.6227 to 0.2318 (paired reduction 0.3910, 95% CI 0.3551 to 0.4251). Both budget-3 cells failed the pipeline control. GPU wall time was 15.982 h versus the 14.4 h estimate, under the 17.0 h allowance. The review flagged existing personalized paths under gap 457.
- P2-76 / gap 482 stays open. CI passed on `20d9b3a` for TypeScript on Node 18 and 24, parity and React (run 47244605456). In the cold review, two distinct counts, `9007199254740992` and `9007199254740993`, rounded to the same JavaScript number. Python returned prefix. The SDK and tracker returned full. Numeric overflow also differs. Follow up on helper finality docs and tracker tests for intent and control commits.
- Closed gaps 488 and 499. The score-card decision counts landed in `62bc78b` and `836b697`. The common handbook and Codex workflow landed in `5c4dc16` and `40925f0`.
- New gap 500 (P8-17) covers internal codes in generated benchmark history subjects. The 350 matching lines include repeated subjects from card history. The browser-test edits for P2-77 stayed in the working tree. No new owner decision.
- Local checks passed for eight Plan A rule tests, nine tracker fragment checks, links and hygiene. The Plan A runner suite could not collect in the CPU environment because it lacks PyTorch.
- Tracker and dashboard updated. 468 of 810 countable tasks are done, 302 are todo and 40 are in progress. 50 are externally blocked.

## [2026-12-03] setup | React browser CI and pause (R-74)
- Closed P2-77 and gap 483. `ba5b8a0` adds the demo and nine browser tests for decision display, keyboard and live-region behavior. Review fixes cover visible text, stylesheet loading, axe rule selection, local serving and Node 18 compatibility.
- The first React CI job failed to start Chromium. `09d5239` selects Google Chrome. Independent review passed, and the React job passed in CI run `47286498357`. The 12 axe scans found no violations. Some contrast checks remain manual.
- The owner asked to pause after this item. The previously approved GPU queue continues. No new roadmap work started.

## [2026-12-04] setup | commitExtent parity and benchmark wording done; new gaps 501-503 (R-75)
- The owner resumed work with Claude after the Codex round. Claude checked R-73 and R-74 (Codex CLI): good quality.
- Closed P2-76 and gap 482. `1b1d014` never reports a prefix as full for word counts above 2^53 - 1 and adds finality docs and intent/control tests. `81ea24b` fixes the re-review findings (exact bigint compare, README guarantee, `parseJson` reads long numbers). Review: no HIGH; 2 MEDIUM and 2 LOW fixed. CI green. SDK 58/58, extent parity 59/59, react 32/32.
- Closed P8-17 and gap 500. `2bf5905` scrubs history subjects. `962035e` fixes the HIGH review finding: page text, entry names and notes are scrubbed in all benchmark outputs. The code pattern is narrowed to P/M/D/G/R ids. CI green; 241 tests passed, 1 skipped.
- New gaps 501 (P2-82, `commit_extent` type fail-safe, after the GPU job), 502 (P8-18, codes in public docs outside the benchmark), 503 (P8-19, leaderboard identifiers).
- GPU: the commit-guard run continues (arm FB, seed 1, session S28 at 23:56).
- Tracker and dashboard updated: 473 of 815 countable tasks done, 303 todo, 39 in progress, 50 externally blocked.

## [2026-12-04] setup | Records: commit-guard experiment and commit_extent fail-safe done; new gaps 504-508 (R-76)
- Closed P15-81 and gap 290. The GPU job `p15-cg-commit-guard` exited 0 at 13:15:41 after 19.11 GPU wall h. Results `b1e0f58`, fixes `a8853c9`; independent review `e953eb1` (PASS with fixes, all applied). Outcome A: H-nv pass (FB-U1 1,157 / 1,240 commits, target >= 450); H-bound pass (CP95 upper 0.010-0.018), non-vacuous only for FB-U1; H-id pass 10 / 10. H-prec (secondary) fails: FB-U1 wrong / commits 0.049 / 0.053, CP95 0.061 / 0.065. H-value holds.
- Limits: SH committed 0 items after the first accepted harmful decoder (17 / 18 sessions; start-guard risk >= 1.0; `lambda_session` 0.0 = cause C3), so the harmful-update part is vacuous. ACI almost never bound (`aci_binds` 0 in 8 / 10 runs, cause C4).
- Closed P2-82 and gap 501. `b94d003`: an invalid word count gives prefix in Python and TypeScript (79 parity vectors). `73d2445`: infinity no longer raises; an invalid count gives withhold (no words sent) in the AAC bridge, React and the Python typing session. Review: no HIGH. CI green. Python 1150 passed, TS 59 / 59, parity 79 / 79, React 33 / 33.
- Closed P8-15 and gap 489: `962035e` meets the done-when (display names only, a test scans every page under `benchmark/site`, no number changed; 46 tests passed on 2026-12-04). Closed P15-88 and gap 465: `results.md` states the optimistic pre-replay simulation with numbers.
- New gaps: 504 (P15-91, harmful decoder that still commits; GPU; high), 505 (P15-92, commit precision and the C3 collapse; high), 506 (P15-93, ACI never binds, C4; medium), 507 (P2-83, Python typing session shows uncommitted words on a prefix commit; safety; high; fix `0147887` landed, waits for review and CI), 508 (P15-94, ledger check without anchor; low).
- New owner decision D-23: the next GPU run needs a pre-registration and the owner's approval. The GPU queue is idle and empty.
- Tracker and dashboard updated: 478 of 821 countable tasks done, 304 todo, 39 in progress, 50 externally blocked.

## [2026-12-04] query | Next commit-guard design (P15-92, with P15-91 and P15-93)
- New page [next-commit-guard-design](questions/next-commit-guard-design.md): CPU design study for gaps 505, 504 and 506. Exploratory replay over the commit-guard per-item logs and loop history (read only; data already seen).
- Diagnosis: F / SH wrong commits come from sessions certified on 0-2 block commits (F-U1-s0: 21 of 21 commits wrong after S28); C3 (`lambda_session` 0.0) is the 0-evidence limit of the same cause; FB-U1 errors come from later prefix words (14 / 20) and s_1 < 0.90 commits; ACI drifts to 0 because the LTT keeps the observed error rate (0.011-0.013 per item) below its target 0.041.
- Recommended: session threshold never below `lambda_1` 0.90 and only with >= 3 block commits (else uncertified, rollback or offers); first-word commit unit; ACI out of the live threshold. Replay: FB-U1 1,005 / 1,068 commits, wrong / commits 0.0239 / 0.0272 (CP95 0.0334 / 0.0368); about 40 % fewer right committed words.
- Gap 504: the shuffled-label decoder is never confident (0 items with s_1 >= 0.90), so it cannot stress the commit guard. Proposed confident-wrong harm (fixed word substitution), forced (HX) and offered (HT) arms, non-vacuity measured on the stressor. Core GPU estimate about 10 h (8-12 h). No pre-registration written and no GPU job queued.

## [2026-12-04] query | Next commit-guard design revised after critique
- An independent critique of [next-commit-guard-design](questions/next-commit-guard-design.md) (`7d4f813`) said "sound with changes". The page now has a "Critique and changes" section.
- New headline from a full replay of the design (first-word block LTT, fixed floor 0.90, n_min 3): FB-U1 795 / 1,119 commits, 13 / 22 wrong (CP95 0.026 / 0.028), 11 / 10 of 36 sessions uncertified. H-nv futility line 300. Floor x n_min sensitivity grid added. The floor carries the result (median session threshold 0.90), and F is still 13 % wrong.
- Harm test: dose fixed at a coverage of 10-25 % of high-confidence first words (a 20-word swap would cover about 77 %), same-seed p = 0 baseline, primary measures post-harm precision, wrong commits before detection and detection latency; pre-check on held-out items.
- Seeds 2 / 3 are an in-sample replication; recommended a CPU-only held-out check on the saved T12 log-probs. First-word unit as a 1-word cap in the prefix path; gap 507 is a precondition. Core GPU about 10 h (worst case 10.6 h, cap 14 h). No pre-registration, no GPU job.

## [2026-12-04] setup | Records: typing-page prefix fix done; next commit-guard plan reviewed; new gap 509 (R-77)
- Closed P2-83 and gap 507. `0147887`: the typing page shows only the first `n_words_committed` words of a prefix commit; a count of 0 or an invalid count types nothing. Independent review: clean (24 edge cases agree across the typing page, AAC bridge and React). `0f1ba27` follow-ups: React bigint counts, withheld entries keep no counts, label "first 1 of 4 words", own-code rule in `docs/typing-ui.md`, informative non-normative note in FEP-0001. CI green. React 34, Python 181 passed, 1 skipped.
- New gap 509 (P1-27; low / medium; owner / spec decision): FEP-0001 does not define the commit-extent keys. The conformance `acted_texts` (Python and Rust) reports the whole `shown[0]`, correct by the current spec. If option (A) of the RC checklist is carried out (D-18, RC5), `acted_texts` must cut to the count and withhold on an invalid count, with new vectors.
- P15-91 / P15-92 (gaps 504, 505) now in progress. Design `7d4f813`, revised `8a53765`. Pre-registration `experiments/2026-12-04-commit-guard-v2/plan.md`: `c023f34`, cold review `44909a8` (REVISE), Revision 1 `1f6936f`, re-review `dbfdee4` (APPROVE with changes), Revision 2 `45fa2c4` (no-harm frozen branch HX0, budget, two disclosures).
- Gap 506: the plan makes ACI a monitor only, with a dated decision note. The gap closes when the plan is approved and carried out.
- Open before approval: the GPU-cap rule gives HN only for HX / HT, not for an unfinished HX0 run. Preconditions before the GPU start: 1-word cap in the library with Python / TS / Rust parity tests (reviewed), runner code and CPU tests (reviewed), owner approval.
- D-23 updated with three owner questions (core only or + FB-U2; harm thresholds; T12 check block). Recommendation: core only, accept both.
- Tracker and dashboard updated: 480 of 823 countable tasks done, 303 todo, 40 in progress, 50 externally blocked.

## [2026-12-05] setup | Records: word-cap review, release readiness and next GPU gates (R-78)
- The GPU queue is idle. Recorded D-23 as decided using amendment 1. Core-only scope remains subject to the runner review, green CI and the S8 pseudo-session dry run.
- The [word-cap review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-word-cap-review.md) failed on a base COMMIT that bypassed the cap in Python and Rust. Fix `e335c3d` passed independent re-review. Locally, 29 Python tests, 7 Rust tests and 476 Python/Rust golden decisions passed. CI on the fix was pending at the records pass.
- Release PR #2 has merge conflicts with `main` in the Python and TypeScript changelogs. The GitHub release environments already require reviewers. The owner still needs registry Trusted Publishing setup and the separate approvals for release and weight upload.
- Tracker and dashboard updated: 481 of 824 countable tasks done, 303 todo, 40 in progress and 50 externally blocked. No new owner decision.

## [2026-12-05] setup | Commit Guard v2 runner review (R-79)
- Independent runner review `5a28560` failed. All 40 original CPU tests passed. Six new gaps (510–515) track the findings. D-24 covers the exposure rule and the six-session cutoff.
- Fix `1cc5730` rejects undefined error rates and compares inclusive boundaries exactly. It passed cold re-review and 47 CPU tests. The S8-only harness `3667683` passed cold re-review and 21 synthetic tests. The real S8 run remains pending. Both code commits awaited CI at the records pass.
- The queue is idle. Repair branch recovery next. The [dashboard](progress/index.html) shows 482 of 831 countable tasks done.

## [2026-12-05] setup | Parallel review fixes and rolling roadmap (R-80)
- [Dashboard](progress/index.html): prior completions, recent completions and unfinished work have distinct segments. The count of new task IDs uses the Git snapshot at the 24-hour cutoff. Build and browser checks passed (`9c8dfc5`).
- `cc61efd`: verified the parent seed and complete session prefix during interrupted branch recovery and before fitting. Cold re-review passed.
- `5b6370a`: T12 verifies the bytes it consumes and preserves the first published aggregate. Cold re-review passed. The T15 input and summary paths remain open.
- The GPU is idle. D-24 and five aggregate CI results remain pending at this records pass.

## [2026-12-05] setup | Frozen inputs and experiment report recovery (R-81)

- Three tasks passed CI and closed in `92efe9a`. These cover the 24-hour dashboard, the harm-rate calculation and branch recovery.
- The CI fix in `cec86a1` isolates the viewer's temporary files. Independent review and two focused tests passed.
- T15 now checks its four frozen inputs before it loads the decoder (`dc49171`). Independent review and 15 focused tests passed. The broader local run passed all 86 tests for the runner, inputs and branch recovery.
- Two reviews found cases where an interrupted or overlapping report could change the outcome. The final fix (`9b82661`) passed independent review and 52 focused tests. The reviewer also recovered a valid report produced by the older runner. All inputs were synthetic. No research GPU job ran.
- The complete local check of the final code passed all 123 synthetic CPU tests, including 71 broader runner and branch-recovery tests.

## [2026-12-05] setup | Report recovery CI closeout (R-81 addendum)

- The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47569842972) for `9b82661` passed at 21:25:14 UTC. This closed P15-100 and gap 515 after the independent review and synthetic tests recorded above.

## [2026-12-05] setup | Continuous work between rounds

- Clarified the November 30 decision in [AGENTS.md](../AGENTS.md) and the [cycle rules](questions/autonomous-cycle.md). A live session proceeds after review and records. A one-round request ends after records. Pause and stop requests take effect when received.
- Gauss is implementing P15-99 restart accounting (gap 514). P15-100 closed in `fb03d90`.

## [2026-12-05] setup | Restart accounting under CI

- Cold review passed for `52307c3`. All 142 synthetic CPU tests passed. See the [finding 5 follow-up](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md#follow-up-for-finding-5).
- P15-99 and gap 514 remain in progress while the [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47578152621) runs.

## [2026-12-05] setup | Restart accounting CI closeout

- P15-99 and gap 514 closed when the [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47578152621) passed for `52307c3` at 2026-12-05T22:52:49Z.

## [2026-12-05] setup | Mixed-seed acceptance report under CI

- P15-101 tracks review item 24 under P15-96. The mixed-seed HT report uses the recorded challenger decision. Cold re-review passed for `9f97d85`, including both compatibility cases with the `52307c3` writer, 54 focused tests and 36 ordered cases. See the [review evidence](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-05-runner-review.md#follow-up-for-review-item-24).
- The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47579555977) is pending. P15-96 and D-24 remain open.
- Gauss confirmed that all 157 masked synthetic CPU tests passed on the three reviewed blobs for `9f97d85`. Aggregate GitHub CI is pending.

## [2026-12-05] setup | E2 public claims audit started

- Gauss is auditing E2 public claims against the preregistered evidence. P15-87 and gap 445 are in progress.

## [2026-12-05] setup | Section 16 event report and pre-replay checks

- P15-102 tracks `50ccbd8` under P15-96. The independent review passed 61 focused tests. Both generated cases (0 and 45 exposed items in total across 12 sessions) matched the item logs. The review verified same-seed baselines, repeated events and restoration of legacy reports. All 214 tests in the experiment directory passed on synthetic CPU inputs in 423.83 seconds, with no failures or skips. The [tests workflow](https://github.com/zhangzibo/fidetype/actions/runs/47580832463) is pending.
- P15-89 (gap 466) is in progress. Herschel is implementing checks before reusing a stored pre-replay result. The work uses synthetic CPU inputs.

## [2026-12-05] setup | Published amendment and runner review fixes

- The sole publisher pushed D-24 and the Git rules in `d181118`, P15-89 in `7b873d3`, P15-94 in `4160824` and the P15-90 changes in `043c3c7`. The [aggregate tests](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) cover that head.

## [2026-12-05] setup | Aggregate CI for the pre-replay check, ledger audit and Plan B fixes

- The [all-green job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912) passed on `043c3c7` at 2026-12-06T06:51:15Z. P15-89 (gap 466) closed for the reviewed pre-replay check in `7b873d3`. P15-94 (gap 508) closed for the anchored ledger audit in `4160824`. The Plan B fixes passed CI. P15-90 (gap 467) stays open until the next E0 plan includes a C2 control or documents the rationale. Real-data launch remains on hold.

## [2026-12-06] query | Whole-runner review and GPU admission

- Independent synthetic runs found recovery cases that could change the experiment verdict. See the [review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-whole-runner-review.md). T15 and T12 repairs are in progress. The reviewed queue entry in `8db4b59` is disabled.

## [2026-12-06] query | Close three follow-ups from the first commit-guard replay

- P15-84 and P15-86 close against the [published result](../experiments/2026-11-29-commit-guard-safety/results.md) and [independent checks](../experiments/2026-11-29-commit-guard-safety/results/notes-2026-12-04-review.md). The gate flagged both sets of 36 shuffled-label proposals. The reported null offers are unsuitable as evidence of intent.
- P15-85 closes with the calibration rule in `1c209a6` and the reviewed stop path.

## [2026-12-06] query | AAC history and local typing feedback replay

- P14-102 (gap 390) closed on `e8f7580`. The reviewed bridge serves up to five recent commits in order and preserves partial markers. All 38 bridge tests passed. The review did not exercise Grid in a browser. See the [AAC bridge guide](../docs/aac-bridge.md).
- P14-71 and P15-83 (gaps 310 and 399) closed on `e9215d9`. The [documented replay](../docs/typing-ui.md) feeds linked feedback into the update gate offline. Twelve focused tests and six independent generated CLI probes passed. An uncertain prompt preserved 118 known texts, one rejection-only decision and 82 block commits. A sure prompt supplied truth for one more decision. The CLI refused an inflated accept label, a copied final hypothesis and a whole check stream copied into the null input. These checks used local synthetic inputs. Ordinary hosted CI proceeds separately under `03da733`.
- Bohr started the cache-only WER checks for P15-28 (gap 97). The reviewed T12 recovery fix `e124e1e` is published. The published T15 correction `b275401` passed full-scope re-review. P15-96, P15-98 and P15-100 stay open pending the real S8 CPU outcome and runner CI. The GPU is idle. No new owner decision.

## [2026-12-06] query | Grounded WER, null-control outputs and two demo closeouts

- P15-28 (gap 97) closed on `078ea12`. The independent count reproduced all eight grounded WER rows. The T12 B1 difference from A0 was -0.0034 with a paired 95% interval of [-0.0086, +0.0021]. The historical 400/400 top-1 match stands. T12 fails registered H4 and H1. [Results](../experiments/2026-11-16-p15-06-halluc-bound/results.md)
- P15-18 (gap 13) closed on `28140da`. The producer and eight scorecards cover uniform, frame-shuffled and swapped controls. The private-file check used metadata only and confirmed eight nonempty outputs. [Evidence](../experiments/notes-2026-12-06-null-control-outputs.md)
- P14-119 (gap 419) closed on `f9489e0`. Eight tests passed. All 12 demo corrections joined to the saved scores. The demo writes the stream only when the user opts in. [Guide](../docs/typing-ui.md)
- P15-11 closed on `5f6f20f`. All 25 tests passed. The Edge check measured a 320-pixel viewport and 320-pixel scroll width. The replay reports 50 wrong commits per 6,720 items (0.74%) and 50 per 56 commits (89.3%). [Demo](../docs/demo.md)
- P15-16 (gap 4) remains under metadata-only eligibility investigation. S8 passed in `d07986c`. The preregistered runner CI and queue admission checks remain before the approved core job can launch.

## [2026-12-06] query | Collector input, pointer dwell and typing-page acceptance

- P14-35 (gap 111) closed on the reviewed Collector subscription (`ffe50d1`) and dwell and score display (`0f505c8`). Independent checks followed retained and live decisions, compared both exporters with a second output and confirmed redacted decisions typed no text. The headless Edge probe exercised cancellation, one selection per hover and keyboard actions. It verified zero and missing scores. The local suite passed 41 checks, including all 11 axe states. A fresh headless Edge screenshot showed the frozen UI. The subscription uses plain IPv4 loopback. Dwell works with devices that drive the OS pointer. P14-36 tracks usability with people. [Typing guide](../docs/typing-ui.md)
- The [historical hosted job](https://github.com/zhangzibo/fidetype/actions/runs/47618511912/job/145984062134) ran both browser replay and axe checks without skips. At 09:28 UTC the [Collector run](https://github.com/zhangzibo/fidetype/actions/runs/47632519785) and [dwell run](https://github.com/zhangzibo/fidetype/actions/runs/47632946934) were queued.
- P14-75 started. P15-16 remains open after the [metadata-only feasibility study](../experiments/2026-12-06-p15-16-cache-feasibility/feasibility.md) in `2e45105`. Independent labelled held-out inputs are still needed. S8 passed in `d07986c`. The approved core job awaits [runner CI](https://github.com/zhangzibo/fidetype/actions/runs/47630193738) and queue admission.

## [2026-12-06] query | Correction keyboard, explicit local speech and E2 wording

- P14-75 and gap 314 closed on `a1b3ddd`. Headless Edge exercised the on-screen keyboard at 320 and 375 CSS pixels, switch-style key events, pointer dwell, draft preservation and saving. A synthetic voice provider verified explicit per-commit speech, prefix clipping and refusal when only remote voices were available. Four focused browser regressions passed in independent review. The local suite passed all 42 tests. Acoustic output and physical-device performance were untested. [Typing guide](../docs/typing-ui.md)
- P15-87 and gap 445 still showed as in progress. The independently reviewed audit in `a02d0d3` covers README, docs, the research page rendered by the site, and the wiki overview. The published comparison describes learning with simulated feedback, similar gains from the simpler rule and smaller self-training gains. Zero scored commits left safety after updates untested. The all-green job passed at 2026-12-06T06:46:31Z. [Wording audit](../experiments/2026-12-02-e2-analysis/results/notes-2026-12-05-public-wording.md), [published results](../experiments/2026-12-02-e2-analysis/results.md) and [CI result](https://github.com/zhangzibo/fidetype/actions/runs/47618282309/job/145986935942).
- P15-16 remains open for independent labelled held-out inputs.

## [2026-12-06] setup | Core commit-guard replay admitted and running

- The independent T15/T12 re-review and all-green job on `b275401` closed P15-96/gap 511, P15-98/gap 513 and P15-100/gap 515 at 09:46:00 UTC. The real S8 dry run passed in `d07986c`. [Independent addendum](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-runner-review-addendum.md), [S8 receipt](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-s8-dry-run.md) and [runner CI](https://github.com/zhangzibo/fidetype/actions/runs/47630193738).
- The queue admitted the approved 15-hour core job in `084068e`. Attempt 1 started at 01:47:20 PST (supervisor 43648, worker 41908). At 01:47:25 the worker logged stage `all` on `cuda` with PyTorch `2.9.1+rocm7.2.1`. P15-91 and P15-92 remain open for the experiment results. The tracker records the detached attempt once, under P15-91, with duration pending. [Freeze and run controls](../HANDOFF.md#update-2026-12-06-0149-pst--core-gpu-replay-running).

## [2026-12-06] query | Published AsTeRICS Grid replay

- P14-101 and gap 389 closed in `0a2f1a3`. The published AsTeRICS Grid in headless Edge 158, with an offline profile and local synthetic replay, displayed the full commit "how are you" and the prefix "more water …". Both matched the bridge output. [Setup and screenshot](../docs/aac-bridge.md).

## [2026-12-06] query | AAC correction feedback and Collector stream joins

- P14-104 and gap 392 closed in `c53f35c`. The Grid live element reads the bridge. Corrections and deletions are saved locally against the original decision on the typing page when recording is enabled. Five focused tests passed, and the normal CLI was checked on synthetic logs. [Correction guide](../docs/aac-bridge.md#save-a-correction-on-this-computer)
- P14-120 and gap 420 closed in `12d8067`. Feedback joins to complete consecutive streams with distinct IDs and matching input references. Ambiguous files are refused. Simultaneous streams require separate files. Bohr independently verified all 30 join tests and generated cases from the actual Collector exporter. [Join guide](../docs/typing-ui.md#join-the-rows-to-the-decoder-output)
- No new owner decision.

## [2026-12-06] query | Core GPU attempt ended and queue idle

- `p15-cg2` exited 0 on attempt 1. Its terminal `run.log` timestamp was 12:14:18 PST (20:14:18 UTC). From supervisor start at 01:47:20 PST, the detached job took 37,618 seconds (10.45 hours). The queue is idle.
- The runner's core `P` and combined `HV-pre` labels await Bohr's independent result review. Herschel owns the separate T12 CPU replay. P15-91 and P15-92 remain open.

## [2026-12-06] query | Independent core and transfer result reviews

- The [T15 review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t15-cold-results-review.md) reproduced the core pass on both seeds and the combined `HV-pre` label for both harm arms. Containment remains unestablished.
- The [T12 review](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-cold-results-review.md) reproduced the transfer failure among committed words. The [fixed-cutoff follow-up](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-error-analysis.md) asks whether block composition or poor transfer of the score could explain the errors. The cause remains open.
- Gauss started P14-121 (gap 421) on CPU. P15-91 and P15-92 remain in progress. The GPU queue is idle.

## [2026-12-06] query | Reviewed typing and AAC work, guard design and open research questions

- P14-121/gap 421 closed with the runnable frame-feedback example and two independently reviewed checks (`25fd8c0`). P14-72/gap 311 closed in `6a81ca8`: eight focused tests and an independent live CLI check in Edge verified that guesses appear before a segment ends, stay separate from typed text and have rate-limited announcements. [Frame example](../examples/join_frame_feedback.py) and [typing guide](../docs/typing-ui.md).
- P14-103/gap 391 closed in `767d2c4`. Independent review verified opt-in delivery of literal Unicode to an isolated standard Windows child edit control. Compatibility with individual AAC applications remains unverified. Gauss is implementing P5-57/gap 453, the offer activity gate, with Bohr reviewing. [Windows field setup](../docs/aac-bridge.md#insert-text-into-a-windows-field).
- The independent result checks in `9096f81` and finished report in `d90ef61` support closing P15-92/gap 505 for the guard design. Its CPU replay removed certification on zero evidence and met the commit-precision target. The design fed the preregistration, and the feedback-updated T15 runs had upper error bounds of 3.76% and 3.75% among commits. P15-91/gap 504 stays open: seed 2 failed the precheck and seed 3 reached 4.61% against the registered 10% stress minimum. Containment remains unestablished. [Design replay](../wiki/questions/next-commit-guard-design.md#4-expected-effect-exploratory-replay) and [checked report](../experiments/2026-12-04-commit-guard-v2/results.md).
- T12 failed the registered precision criterion (14 wrong among 103 commits). The retrospective fixed-cutoff comparison could not distinguish block composition from poor score transfer. P15-103/gap 516 tracks that unresolved question separately. [Fixed-cutoff comparison](../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-fixed-cutoff-comparison.md).

## [2026-12-06] setup | First private weights backup verified

- The owner selected the private destination under D-25 and authorized its creation. A fresh remote checkout of `4276ce22dcc10666bc5d3499cb8aee8d4ab5d6e8` matched all six SHA-256 digests on the independent allowlist. Both generated-input inference probes passed.
- The snapshot contains `toronto-semg-cnn` at its original release checksum and the `willett-hw-v2` tensors without session normalization. Both latest CG2 research models remain local pending the owner's separate decision on the output-licence entry. No public release took place.

## [2026-12-06] setup | Cross-CLI resume and machine-switch audit

- The audit found all seven registered weight files locally. Two inference exports are backed up. The older local folders `t15-m4-13`, `t12-v2` and `kt-semg-lda` have confirmed weight licence entries. Check each file's eligibility and test restoration before including it. Both CG2 models await the D-25 output-licence decision. [Weights audit](../docs/weights-licence-audit.md) and [decision queue](questions/decision-queue.md#d-25-follow-up-open-2026-12-06).
- All 23 project Claude notes matched their mirror by hash. Older notes conflict on worker limits, Git publication and status reporting. The startup prompt in `d70fe9e` directs both CLIs to the authoritative shared handbook, handoff, tracker and decision queue. Claude memory is optional.
- P14-122 and gap 422 closed in `f42ea75` following a passing recheck. The generated typing session had eight prompted commits. Three of five comparable feedback labels agreed with the prompt, and three commits had unknown agreement. [Typing guide](../docs/typing-ui.md) and [regression test](../tests/test_feedback_label_quality.py).
- Before switching machines, reconcile the local holdout backend amendment, runner and test, and the offer-activity eligibility note. The [handoff](../HANDOFF.md#update-2026-12-06-1937-pst--backup-coverage-and-machine-switch) lists their paths.

## [2026-12-06] setup | Windows scheduler verified on dependent CPU work

- `Fidetype-Roadmap-Followups` runs every minute under a limited interactive principal with one reserved CPU worker, Nash. Use `pause` for an explicit stop. After a status question, the active job continues and the foreground orchestrator uses `renew` once the pending briefs are checked. [Dispatcher commands](../tools/session/followups.md)
- The first native delivery blocked before any work writes. Its claim was retired. After the fix in `da014bb`, the first scheduled send returned Windows result 0. The entry audit recorded a pass. At 20:49 PST the scheduler sent `holdout-wrapper-implementation` and Nash acquired its lease. The generated-input smoke check waits for that job to pass.

## [2026-12-06] setup | Show engineering and outside dependencies

- Added the remaining-work split in `589f7ca`. All 370 then-open tasks appeared once, including all 50 externally blocked items. The narrow-screen check passed.
- Closed SDK retry handling (`8319f80`) and recording-level feedback identity (`bd25db0`). The refreshed dashboard shows 520 of 838 countable tasks done. Device metadata conversion and streaming benchmark scoring are in progress.

## [2026-12-06] setup | December 13 engineering target

- Recorded the owner's next-weekend checkpoint with a baseline of 255 engineering-only open tasks. After the first two integrations, 253 remain, plus 54 mixed tasks.
- Closed per-unit commit-event benchmark scoring (`92c9236`) and per-channel MEG units (`835c87f`). Updated the category dashboard and assigned the next SDK, device and trust-layer work.

## [2026-12-07] setup | Resume continuous roadmap work

- The finite overnight worker queue drained. Activated the owning thread?s continuous roadmap goal through December 13 and sent a fresh assignment from the backlog.
- Published React corrections and feedback export in `cc6d12a`. Both independent component reviews passed, including a real Python decision-log join.

## [2026-12-07] setup | Separate control evidence and report exposed-bank offer retention

- Closed gaps 497 and 453 within their recorded scope. Gap 517 tracks the independent-target cohort. Review covered independent control counts and aggregate denominators. The local GPU queue has no approved pending job.

## [2026-12-07] setup | Unicode handling and device replay timestamps

- P5-54 closed in `6d37584`. Six Unicode fixtures covered composed and decomposed accents, emoji, CJK and whitespace; Python and Rust agreed on all 482 decisions in the full parity suite. The sender-side replay change shipped in `16ae5e0`; P4-26 remains open while the receiver integration is reviewed. P6-16 has an implementation assignment. The goal remains active.

## [2026-12-07] setup | C++ SDK and bound holdout training wrapper

- The reviewed header-only C++ SDK wrapper shipped in `97d6e6e`. Local C++11 builds ran the example and ownership tests through both CMake consumer routes. The required hosted Linux, Windows and macOS gate is tests run 47882651357, so P2-71 remains open. The holdout training wrapper shipped in `a578607` after 18 focused tests and an independent three-session checkpoint recovery check. No GPU run was started. The receiver timestamp review found stale adaptive feedback after a session reset; the sender-side checks remain published.

## [2026-12-07] setup | Receiver timestamps and benchmark metric passed review

- The revised P4-26 collector path passed its synthetic transport and adaptive-feedback recheck. Automatic approval review rejected publication of its eight files to main, citing a Git hold. The files remain local while the owner considers the scoped approval request. P6-16 passed independent normal-entry scoring review, including 86 focused tests. A separate mock found an approval-state race in the scratch scheduler change; the live dispatcher was left unchanged.

## [2026-12-07] setup | Device bridge assigned and calibrated decision parity reviewed

- P4-48 is assigned for a bidirectional ROS 2 data bridge. P5-53 and P5-56 passed a local Python and Rust comparison using a published calibrated guard and generated candidates. Their files await integration. P4-34 returned to the author because a custom filter can produce infinite delay in JSON metadata. The revised follow-up dispatcher passed independent mock review, including mid-scan approval changes. Live deployment remains pending.

## [2026-12-07] setup | On-device frame decoding started

- P5-51 moved from six generated Python reference cases to implementation of the Rust frame-to-decision path. P4-34 revision 2 returned for independent review. The hosted C++ build was still queued.

## [2026-12-07] setup | Signal delay and C frame copying passed review

- P4-34 passed on the revised signal pipeline. A custom filter with a transmission zero now produces valid JSON metadata. P2-69 passed with an external C99 consumer that retained both copied rows after the validator was destroyed. Both await integration. The P5-62 provider design is assigned under D-21. Independent design review precedes implementation.

## [2026-12-07] setup | Onset detector follow-up and ROS 2 implementation

- P4-48 has a local bridge implementation for independent review. P4-12 starts with a plan to measure false detections on low-activity forearm signals. The proposed P5-62 design needs changes to preserve selection indices and ordered decisions. An independent generated example found mismatched source texts in P15-48 decode preparation. Both findings went back to the authors.

## [2026-12-07] setup | Offer design and tune-input binding passed re-review

- P5-62 cleared independent design review. Implementation now uses the normal typing and live paths. P15-48 decode preparation passed 63 generated CPU tests and a recheck with swapped same-session texts. The tune-key validator remains a separate dependency. The fit stage and P5-51 frame decoder are frozen for review. P4-12 has a plan and generated-input code awaiting review. No held-out outcome or GPU run is reported.

## [2026-12-07] setup | Rust frame decoding and ROS 2 review results

- P5-51 passed an independent comparison of the Python and Rust built-in decoders on 36 generated cases. P4-48 passed both directions locally; the two DDS tests skipped because the middleware is unavailable. Both remain local. P4-39 now records the low-rate cutoff through the live CLI and waits for review. P4-12 preregistration and synthetic plumbing passed review; real outcomes wait for the committed plan. P15-48 tune fitting passed its isolated review. The three-device replay is assigned.

## [2026-12-07] setup | Live cutoff review passed and collector installer work started

- P4-39 passed the installed CLI check. A wrist preset at 250 Hz reported the same 112.5 Hz cutoff in the capture and at the console. P5-62 now has a frozen implementation for independent review. P4-12 has a frozen study runner with generated-input checks. The P15-48 draw review found a stale-cache risk when the fitter or guard implementation changes; the author is fixing it. The collector installer and the SDK quickstarts have active assignments.

## [2026-12-07] setup | Three-device replay and collector installer reviewed

- P8-03 passed on generated inputs through all three adapter routes, one collector and the browser UI. Real replay and a rights-cleared video remain open. P14-95 passed its local installer review; the setup-driven install, upgrade and uninstall gate remains on Windows CI. The revised P15-48 draw stage passed the resume and fit-binding recheck. The archive producer and terminal report have separate assignments. P4-12 and P5-62 have revised implementations awaiting rechecks. Reviewed changes remain local while the Git approval is pending.

## [2026-12-07] setup | Offer consent and onset-runner recovery passed rechecks

- P5-62 revision 3 passed its independent consent recheck using generated offers and a fake hosted endpoint. P4-12 passed after making resource-limit stops durable and preserving the fitted model across interruptions. The held-out study still requires a committed plan. A fresh reviewer is following the three-language guide from the checkout. C# validation through the C ABI has started under P2-05. No packages or GPU studies were launched.

## [2026-12-07] setup | C# validator and holdout report ready for review

- The C# validation consumer is frozen for review against the published C header. Its author compared 66 public conformance files against the C library. Kotlin work is assigned separately. The holdout terminal report is ready for independent review using generated summaries. P14-38 started on multilingual safe-WPM and effective-WPM entry points. A newcomer is checking the three-language first-stream instructions. The C++ workflow has queued jobs on all three platforms.

## [2026-12-07] setup | Managed SDK validators and holdout reporting passed review

- The C# and Kotlin validators passed independent review against the C ABI. The Kotlin test used a local JVM. Android device, IME and Windows TSF coverage remain open. P15-48 terminal reporting passed revised generated tests at the inclusive 5% safety boundary. The archive consumer returned to the author after review found that it could reopen a different split after verification. The P5-60 gated versus ungated non-target comparison is assigned.

## [2026-12-07] setup | Archive reader passed recheck and remote AAC access started

- The P15-48 archive reader passed after it began hashing and parsing the same split bytes. The registered real tune-only smoke and other GPU admission gates remain open. The adapter examples are ready for review. P14-105 is implementing authenticated remote access for a second AAC device. The full P14-38 benchmark integration builds on the locally reviewed P6-16 scorer. The four original reviewed files have a checked copy in the temporary fidetype-language-scoring-base directory; re-review the combined behavior before integration.

## [2026-12-07] setup | Private three-device replay and AAC access review

- A private replay using local implant, wrist and MEG exports produced three browser cards under the same uncalibrated example configuration. This is a software wiring observation. Independent review found an output-file handling issue in the wrist preparation command; the author is fixing it. The authenticated AAC bridge passed local review. The P5-60 protocol and scorer passed before any new real-data outcome. P5-58 and P6-15 have separate assignments. The published C++ wrapper passed Windows and Linux CMake jobs; macOS was queued.

## [2026-12-07] setup | Preview and two-label comparison passed local review

- Independent review reproduced ten per-run P5-58 comparisons on public aggregate counts, with 4,495 items per run. The runs were kept separate. The private P8-03 action-only preview passed review; it carries no participant text or efficacy claim. The wrist preparation fix has a revised freeze for review. P14-38 fluency scoring passed its nonfinite-threshold recheck. P4-35 is assigned for ECoG and fNIRS presets. P5-44 is assigned for within-user guard diagnostics. Changes await authorized integration.

## [2026-12-07] setup | Local integration checkpoint

- At base 804ca00, 114 path/hash entries across 23 local review receipts matched their reviewed files. The counts include work that still needs real data, hardware or CI. Use the matching fidetype-<item>-review.txt receipt in temporary storage for each scoped change. Integrate the multilingual scorer and communicated-information option as the combined P14-38/P6-16 stack. P6-15 needs a recheck of study identity and missing arms. The P8-03 wrist exporter passed its revised review. The publication approval is still pending.

## [2026-12-07] setup | Timing-control input checks and text-output handoffs

- The P6-15 timing-control runner passed revised checks for study selection and complete participant arms. Card integration will build on the reviewed multilingual scorer. P3-03 has a Windows text-output implementation for review in a process-owned text field. P4-35 sensor presets and P5-44 user checks reached independent review. P14-111 is assigned for optional typing-feedback protection and retention; tests use generated files only. Preserve the reviewed P5-62 typing paths when integrating those changes.

## [2026-12-07] setup | Holdout tracker reconciled with the registered study

- The tracker still listed P15-48 as todo after the training-wrapper commit and local archive, fitting, draw and report reviews. Its start is anchored to the first recorded preregistration on November 23. The study remains in progress. It needs the reviewed tune-key validator, real tune-only smoke and registered run admission before training. P3-03 Windows text output and P5-44 returned to their authors with scoped review findings.

## [2026-12-07] setup | Platform packaging and follow-up replay work

- P14-94 now has local platform packaging work. The native macOS and Linux package gates require matching runners. P15-71 continues from published retrospective correction evidence into a prospective feedback replay. P6-17 can now use the completed P15-81 evidence where populations and outcomes match. The GPU queue is empty. The C++ wrapper passed its Windows and Linux CMake jobs; the macOS result was still queued at the latest check.

## [2026-12-07] setup | Installer artifacts reviewed and feedback replay prepared

- The macOS and Linux packaging work passed checks on available build inputs, archives and launcher dispatch. Native install and startup still require target runners. P15-71 has a prospective replay plan and runnable generated-data checks. The timing-control card review found that held-out references could change without changing counts. The ECoG and fNIRS review found that the live input could label samples with the wrong units. Both findings are with the authors.

## [2026-12-07] setup | Optional device support in the Windows installer

- Assigned the optional device installer work after the feedback-storage review. Preserved all five reviewed collector-installer files before the next edits. The feedback-storage and correction-replay authors have the latest findings.

## [2026-12-07] setup | C++ SDK verified on Linux, macOS and Windows

- Closed P2-71 (gap 476). The published wrapper at 97d6e6e passed all three platform jobs on descendant a578607 in hosted run 47882794306. Each ran the C++ example and the handle-ownership test using both the installed package and the source-directory route. The same three jobs passed again at 804ca00. P4-35 revision 2 and P6-15 scorecard integration passed local cold review. Real timing-only measurements and Git integration remain open.

## [2026-12-07] setup | MNE replay adapter and on-device trust review

- Assigned the MNE Raw replay adapter and the Raw-to-decoder-to-NTS example. The integer trust path is ready for independent review on its supported model bundles. The correction replay passed the generated-input recheck; actual cohort measurement remains open.

## [2026-12-07] setup | Toolkits, calibration bounds and trust diagnostics

- Assigned the BCI2000 and OpenViBE process-separated adapters. The public temperature-fitting change reached cold review. The third trust-diagnostic revision passed independent source review after fixing how refused permutation fits are counted. The original public benchmark draft needs corrected prefix scoring and portable input instructions.

## [2026-12-07] setup | LSL interoperability status and catalogue link

- The published LSL guide already discloses the native LabRecorder and OpenViBE checks as untested, which meets the documentation option for gap 490. This closes the documentation task only. Assigned the stale LSL catalogue link to the MNE adapter author so one worker can regenerate the shared table.

## [2026-12-07] setup | Paired replay measured across 40 speech sessions

- The single-thread CPU command completed on 120 speech trials from 40 sessions. The timing covers precomputed decoder output through word decoding, policy and a local application sink. The paired timing and scoring figures still need review against the final code and input recipe. Two reviewers passed the prospective correction scorer on generated data. The split user-check fix passed an independent runtime recheck.

## [2026-12-07] setup | Fixed-point decisions and temperature fitting passed local review

- Independent tests covered the temperature limit and the fixed-point decision path. Five of ten model bundles support fixed-point execution. On the supported golden cases, decisions agreed in 236 of 236 comparisons using the same quantized inputs, and in 235 of 236 against the original float inputs. Embedded timing is still missing. The next assignments cover participant reporting in the P300 demo and a pause/resume check of the actual training code.

## [2026-12-07] setup | Feedback storage protection and toolkit replay

- The revised feedback store passed the independent check for conflicts with decision output and for plaintext permission warnings. The MNE adapter now runs generated RawArray data through the decoder, writes NTS and reads it through the collector. Its catalogue and cold review continue. The optional Windows components and second paired speech measurement are in review. Assigned validation of the high-density EMG preset.

## [2026-12-07] setup | Training resume comparison and participant-level spelling report

- The resume comparison and P300 participant report have implementation changes. The public adapter catalogue also needs metadata for the earlier ROS source. Saved its prior candidate and assigned its metadata to the same worker as the MNE and toolkit rows.

## [2026-12-07] setup | Paired benchmark and installer component reviews

- The benchmark reviewer verified the paired aggregate and rendered table on 120 trials in 40 sessions from one participant. In the measured replay, the guard reduced wrong commits from 80 to 3 out of 120 trials. The reviewer checked the output archive and reproduction logic without rerunning real timing. Optional Windows components passed the disposable-target review. Setup-driven install, upgrade and uninstall remain open. Assigned marker-free pause segmentation and the collector logits latency target.

## [2026-12-07] setup | P300 participant results and toolkit input routes reviewed

- The original P300 study replay yielded 288 pooled commits and two wrong commits in 468 test characters. None of the 13 participants had the 95 held-out calibration items needed even with zero errors for the stated simultaneous target. The reviewer checked the anonymous aggregates. The BCI2000 and OpenViBE input routes passed generated process-boundary tests. Native application capture remains unverified. The MNE terminal-marker fix is back in review.

## [2026-12-07] setup | MNE catalogue reviewed and calibration study assigned

- The MNE adapter and combined catalogue passed cold review, including optical density units and terminal annotations. The high-density EMG check measured the effect of common-average referencing on a public recording. The recording was entirely in warm-up and had no independent quality labels. A longer recording and false-flag evidence remain open. Assigned a simulated power comparison for the self-teaching check block and a prospective matched decoder-training comparison.

## [2026-12-07] setup | Collector latency, preset compatibility and CPU resume verified

- The strict 50 ms collector gate passed on generated implant logits with p95 added latency of 13.071 ms for file, 13.443 ms for WebSocket and 8.930 ms for LSL in an independent run. The new preset compatibility checks and the CPU training resume comparison passed local review. The preliminary marker-free KT-sEMG development replay made one offer and no commits; none of three reference boundaries matched within two seconds. The GPU comparison, hosted gates and Git integration remain open.

## [2026-12-07] setup | Marker-free decision cap fixed and transfer study design in review

- The marker-free segmenter now respects a one-decision limit even when one poll contains several pauses. The original development recording still missed all three reference boundaries. The CPU study of calibration check-block power passed independent review on generated sessions. The collector guide now presents a dated table of the measured transport latencies. Assigned native mobile conformance, beginning with Android, and the compact weighted dashboard.

## [2026-12-07] setup | EEG preprocessing comparison ready for registration

- The prospective EEG comparison passed a cold review of its training split, matched preprocessing arms and generated execution. It uses the study's original training recordings on CPU and keeps final-test recordings reserved. The real comparison must wait for a committed plan. A second high-density EMG excerpt supplied post-warm-up measurements but no independent clean labels. The new transfer analyzer and swapped-commit scorer received specific review findings.

## [2026-12-07] setup | Compact dashboard updated with effort and research outcomes

- Applied the two reviewed dashboard files in the local checkout and rebuilt the progress page. It shows weighted effort beside counts, keeps the 24-hour highlights and excludes outside blockers from the denominator. Three completed studies carry their documented negative outcome. Current tasks use the default size unless a size is recorded, so overall effort and count both round to 63%. The mobile package and collector soak harness are in review; the short soak exposed duplicate final decisions after LSL reconnect.

## [2026-12-07] setup | Learned-score corrections and collector reconnect behavior

- A short native LSL smoke reproduced reuse of three final utterance IDs during reconnect. The revised processor emitted distinct IDs for all twelve decisions. Its combined p95 added latency was about 295 ms, above the 50 ms target; it has no 24-hour verdict. The swapped-commit scorer now binds donor assignments to actual input records and passed its second review. The transfer analyzer now rejects comparisons that change both selection and source partition. The historical aggregates still cannot identify the cause of the T12 failure.

## [2026-12-07] setup | Workers resumed after usage-limit interruption

- The four worker threads reported usage-limit failures. The last recorded worker output before the interruption was at 12:22 PST. At 19:16 PST the orchestrator verified the failed threads and the empty GPU queue, then resumed the same assignments. The revised collector reconnect and peak-memory instrumentation passed its local review. The 24-hour run and its latency target remain open.

## [2026-12-07] setup | Reviewed integrations through 4f54056

- 23 commits after `804ca00` through `4f54056`. Four tasks and four gaps closed. The tracker now shows 533/838 countable tasks done and 51 external blockers.
- Closed P4-55 (gap 496), P5-58 (454), P8-07 (116) and P15-59 (236) on their documented reporting and design criteria.
- The parent publisher resumed scoped private-index commits. Remaining integrations and their open gates are recorded in HANDOFF and the roadmap.

## [2026-12-07] setup | Criteria reconciled through 3ee68a3

- 24 additional tasks and 24 gaps closed. The dashboard now shows 557/838 countable tasks done, with 51 externally blocked.
- P2-69 (474), P3-06 (37), P3-14 (163), P4-13 (22), P4-34 (342), P4-35 (343), P4-38 (404), P4-39 (407), P4-48 (449), P4-51 (491), P4-54 (495), P5-44 (241), P5-46 (252), P5-50 (297), P5-51 (298), P5-52 (299), P5-53 (301), P5-56 (347), P6-16 (268), P14-38 (117), P14-95 (383), P14-97 (385), P14-105 (393), P14-111 (401).
- The records distinguish device and hosted gates from locally verified engineering. Each closure links to its integration commit in the roadmap and closed-gap table.

## [2026-12-07] setup | Hold-out runners, Android IME and Debian package repair

- **P15-48**. 8d94bb3 binds tune keys and decode archives to the registered split and adds the fit, draw and terminal report runners. Generated checks cover the pipeline. The real tune-only smoke, queue admission, registered training and calibration-inclusive safe-WPM interval over 120 draws against 4.0153 remain open.
- **P3-03**. 6166ae8 exercised Windows TSF in a process-owned editor. 7644dde adds the scoped Android IME. All 58 generated commit-extent cases matched the Collector and the simulated API 34 editor received the intended text. Native Android instrumentation, system IME selection and focus routing remain open, along with the macOS and IBus backends, Apple BCI HID bridge and remaining file and analytics exporters.
- **P14-94**. 53669a4 added native package builds and install smoke tests. Hosted macOS passed on 3ee68a3. Ubuntu rejected a PAX header. 0af14b8 fixes the Debian tar format and preserves long names and symlinks. At the 20:03 PST check, Ubuntu was building the package in run 47983497083. Native installation and both launcher checks were pending. [Hosted desktop package run](https://github.com/zhangzibo/fidetype/actions/runs/47983497083)
- No additional tasks or gaps closed.

## [2026-12-07] setup | Calibrated replay quickstart published

- P8-02 commit `7be21ee` adds a reviewed Python, C and TypeScript walkthrough. All three agreed on the actions and scores for 48 generated decisions (17 commits, 8 offers, 23 withholds). The public Study A counts cited in the guide come from the earlier published analysis.
- Bohr owns the remaining adapter routes, followed by independent newcomer replay on eligible public inputs. P8-02 remains in progress.
- Hume owns the P2-67 queue deadline and process-tree cancellation. After review and publication, the checkpoint entry needs its own review before guarded dispatch. The registered GPU comparison is outstanding.

## [2026-12-08] setup | Newcomer replay and adapter examples complete

- Closed P8-02 on `7be21ee` and `6e35277` after fresh usability review and independent licensed public replay. All 24 implemented adapters have examples. The Python, C and TypeScript commands agreed on the displayed scores and actions for 468 test characters: 288 commits, 180 withholds and 2 wrong commits.
- The tracker now records 558/838 done and 51 externally blocked.

## [2026-12-08] setup | Plan B checkpoint recovery verified

- Closed P2-67 and gap 468. [Plan B CPU checkpoint resume](https://github.com/zhangzibo/fidetype/actions/runs/48020023611) passed on `7050b75`. The generated GPU run started at 00:30:09 PST, ended at 00:30:42 PST and exited 0 on attempt 1. Resumed-to-control and control-to-control maximum differences were both zero. Published result `e28c154`.
- All five queue jobs are done and the GPU queue is idle. Tracker totals are 559/838 done and 51 externally blocked.

## [2026-12-08] setup | Collector and CSV adapter

- The collector can limit provisional display updates (`61f277c`). The public CSV adapter passed configurable-column and quoting checks on generated input (`3f3e845`). An independent third-party CSV remains open. The next CPU assignments are P1-19 (message-specific spec checks) and P2-37 (GPU use outside the queue).

## [2026-12-08] setup | External watchdog and two study plans

- **P2-37** (`a4f3506`). The documented Windows attach command applies the queue watchdog disk and consecutive low-RAM rules to an identified external process. The reviewed generated CPU worker honored the pause marker. Unsupported hosts refuse attachment.
- **P5-12** (`985037a`). The reviewed plan fixes the false-alarm budget, paired streams, sensitivity and delay gates. Implementation and the generated CPU comparison require separate authorization. All outcomes and the default-change decision remain open.
- **P15-63** (`1bd42fa`). The reviewed signal protocol adds noise levels 0.05 and 0.10. Validate the runner on generated inputs, then verify split order, historical signal digests and real-track flags before scoring eligible systems. New versioned cards and their outcomes remain open.
- P2-37 and gap 323 closed. Gaps 19 and 244 remain open. The dashboard records 560/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Close the field-table checker and Control.id conformance gaps

- P1-19 / gap 319 closed on `c3e7a1e`. The documentation check catches planted field type and requiredness mismatches. Missing tables and columns remain under P1-20 / gap 320.
- P1-23 / gap 408 closed on `7131e38`. All three SDKs accepted repeated and absent control IDs and rejected numeric IDs. Each passed 56/56 vectors on the affected profile.
- Dashboard: 562/838 countable tasks done, 51 externally blocked.

## [2026-12-08] setup | Drift comparison, paired signal scorer and scheduler recovery

- **P5-12**. The registered CPU comparison started on 64455a6 under plan 985037a. Its six cells test the paired sensitivity, delay and false-alarm criteria. The reviewed runner consumed the full streams in a generated smoke check. Await the aggregate and independent review before recording a verdict or considering a default change.
- **P15-63**. The scorer in f5cb34a computes paired counts, bounds and commit transitions at noise levels 0.05 and 0.10 for already aligned flags from one system. Generated fixtures passed. Verify split order, historical signal digests and real-track flags before scoring eligible systems and issuing the cards registered in 1bd42fa.
- **Scheduler recovery**. 6cf6d6c preserves pending tickets and consent during a temporary owner usage limit. A scheduled tick stays held until an active, anchored foreground owner renews. The independent fake-transport review covered an automatic turn without a user message and a spent claim.
- Both studies remain in progress. The dashboard shows 562/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Registered drift comparison passed on generated scores

- P5-12 and gap 19 closed on `a18a82c` under plan `985037a` and runner `64455a6`. Positive registered result on generated scalar scores (a18a82c). The fixed 90/10 split passed all nine gates across 2,800 paired replicates. Null alarms were 10/1,000 and 36/1,000 at levels 0.01 and 0.05 (limits 19 and 70). Widening produced 196/200 post-change detections and four early alarms. At -0.25 SD the split gained one detection over the mean baseline (126 vs 125/200); both had 126/200 under historical early credit. At -0.5 and -1.0 SD, primary median delays were 115.5 vs 110 and 46.5 vs 46 items; historical medians were 115 vs 110 and 46 vs 46. All four delay ratios met the 1.25 limit. Participant and field performance remain unmeasured. The default is spread=False. D-26 leaves adoption to the owner. [Results](../experiments/spread-aware-drift/results.md)
- Dashboard: 563/838 countable tasks done, 51 externally blocked. P15-63 remains open.

## [2026-12-08] setup | Portable MEG paths, Windows saves and browser SDK test

- **P8-12** (`c9ca0d5`). Five MEG commands resolve their data roots from the environment or home directory and honor explicit overrides. The tracked-path check catches new home paths and checks distributed files. Historical matches outside those packages still require per-file classification and cleanup. A match count alone cannot establish full coverage. Preserve archived result values.
- **P2-24** (`8b49c6b`). The P15-48 trainer now uses logged replacement retries for latest.pt and best.pt. A generated Windows resume test held and released both targets. The active holdout JSON helper still replaces its target once for split, fit, archive, draw and summary files. Cover held receipt targets and verify the remaining save helpers for new runs.
- **P2-47** (`0f5aec2`). The public TypeScript SDK passed a local headless-browser test for a fetched generated stream and typed rejection of a frame before its header. The dedicated CI workflow and maturity entry landed. Confirm a passing hosted browser job and cite its run in the maturity evidence before closure.
- All three tasks and gaps 457, 281 and 333 remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Paired null replay, Windows JSON saves and Linux Release CI

- **P6-17**. 58af516 adds paired false-activation replay. Across four generated sessions (24 windows, 48 seconds), top-1 committed 14 times and the guard zero. The earlier 120-trial speech replay measured policy and delivery overhead. Real annotated null exposure and end-to-end latency with matched intervals on public data remain open.
- **P2-24**. ad7b65d extends the Windows retry used for the 8b49c6b trainer checkpoints to the shared holdout JSON writer. A held target released during backoff produced the original bytes and digest. Timeout preserved the prior target. Other new-run saves still need coverage, including the onset-gate runner and GPU supervisor in this published revision.
- **P2-74**. b2815df adds a Linux Release build, install and relocated CMake consumer after Linux Debug. Independent source review passed. Hosted tests run 48134864413 was queued at this check. Closure requires the Ubuntu c-api-cmake Release step to pass.
- The three gaps remain open. Dashboard totals are 563/838 countable tasks done and 51 externally blocked.
- P15-48 admission. The private split.json and source-bound tune-labels.json were absent at admission. The normal CPU validator refused before decode. Supply the trusted pair or assign an isolated preparer with explicit authority to parse the mixed source. The protocol registers the split procedure but assigns no operator that access. The smoke worker remains tune-only.

## [2026-12-08] setup | Adapter frame clocks, LSL feedback attribution and preparation authority

- **P4-26**. 4aa8535 completes the device matrix for all 24 implemented adapters after the sender and receiver paths landed in 16ae5e0 and 3ee68a3. With check_frame_times enabled, Collector passes one timestamp per logit row to the trust guard. Generated file, WebSocket and LSL replays flagged reversed, reordered and duplicate frames and preserved decisions on valid segments. Raw sample clocks and n-best hypotheses have no per-logit clock at the live guard. Derived grids cannot detect earlier acquisition faults. Physical hardware was outside this check.
- **P14-127**. 77a079c marks both manual and scheduled accept-check links uncertain for replayable LSL inputs. The independent replay preserved decisions in prompted and unprompted runs. Gap 436 explicitly permits uncertainty. Positive live/replay identification and hardware testing remain unverified.
- **P2-24**. f1235e0 extends logged Windows replacement retries to onset-study state and final results. The generated held-target and interrupted-selection checks passed. P2-24 stays open. The GPU supervisor still publishes its watchdog, state and exit JSON through one-shot os.replace; check remaining new-run helpers.
- **P15-48**. D-27 is open. Supply the precomputed private rule-5 split and source-bound tune references, or authorize a separate isolated preparer with the listed inputs and outputs. Keep mixed labels unopened pending resolution. Give the smoke operator no validation or calibration feedback.
- Closed gaps 192 and 436. Dashboard totals are 565/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Device units, benchmark truth, browser evidence and audit timing

- **P4-28**. 7758334 makes the live preset refuse mixed physical/counts units and partially labelled physical channels before writing output. Eleven independent generated EDF replays confirmed correct V/mV scaling, refusal with an incompatible override, and all-blank/counts-only compatibility. The live CLI and stream metadata already shipped. Earlier public data tested five of six original presets on eight datasets. HD-EMG common-reference studies do not supply independently labelled clean-channel false-positive rates. The registered matched preprocessing/decoder study is still open under P4-30. Decoder cards may still identify legacy training preprocessing as unknown. This generated boundary check supplies no new field or decoder outcome.
- **P13-34**. d8c51bc removes the environment truth-ref read from the benchmark CI fetch. Both workflow routes use main. Direct Python callers can still select an explicit ref. All 179 benchmark checks passed, including the unchanged hygiene test on retry. Independent dummy-transport checks confirmed both routes without accessing the live store.
- **P2-47**. 0f5aec2 ran the public TypeScript SDK in headless Chromium. Hosted job 147716748114 in run 48133801896 passed the fetched-stream and rejected-frame checks. 18683c9 cites the job in the maturity JSON. This satisfies the browser item. The SDK remains Alpha: beta.security and beta.outside-use are unmet and beta.docs is unknown.
- **P14-130**. 0c940d6 reports uncertain-link shares for all attached and committed checks. The opt-in Python session API uses a trusted common monotonic acquisition clock. On three generated cutoff cases uncertainty fell from two to one versus the prior session. With an unknown-clock late first decision the conservative corrected upper bound remained 0.04069645. The registered criterion requires a reported share, a reduction and a bound regression; the shared-clock path meets it. No built-in source opts in and no field-wide reduction was observed.
- Closed gaps 471, 333 and 439. Gap 303 remains open. Dashboard totals are 568/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Decoder cards, Windows PATH, supervisor saves and RC4 field checks

- **P8-14**. bac9c07 removes internal research codes from the printed descriptions of all seven packaged decoder cards. The public decoders info command matched card() for each model. The public lookup names, guard IDs, filenames, raw JSON and 671 ordered numeric tokens were preserved. Seven packaged-card regression cases passed. Manifest source text remains a separate task.
- **P14-92**. 610774a restores the setup-owned PATH state when the task is deselected on reinstall and preserves manual entries. A legacy entry without ownership evidence is left in place with manual removal documented. The production installer compiled. Five independent native Inno fixture cases passed with an in-memory registry. The ordinary Windows setup/reinstall/uninstall test on a disposable hosted runner remains open; installer run 48140335839 was queued at the check.
- **P2-24**. 3658bbb adds logged replacement retries for the GPU supervisor receipts. Native Windows reader contention tests kept the watchdog active across foreground and detached PID publication. A low-resource pause preceded telemetry and the exit receipt survived. No real job ran. Coverage across new-run save helpers remains open; the commit-guard LATEST pointer still uses a single os.replace.
- **P1-20**. 4c478d9 adds typed field tables for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 7.3.3-5, 7.4.3-5 and 8.2.6. CI caught a generated ref_unit type change that the standalone checker missed. Extend its section mappings and resolve the remaining 5.4/8.2/8.3 transport fields. Keep producer provenance distinct from optional receiver handling; any new receiver requirement needs a normative decision.
- Gap 464 closed and gap 380 remains open. Dashboard totals are 569/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Legacy feedback joins and Windows installer verification

- **P14-118**. f8ae48e documents the 2026-12-08 decision to exclude broken legacy references from score-based recalibration. An old internal u1 absent from the saved stream has no record hash. In the generated CLI check two hypotheses shared text but had different scores. The broken reference yielded weak_key without a stream ID and no_match with one. A valid stream/ID/hash joined the second hypothesis exactly. A decision-only record with no scores yielded no_nbest. Existing joins for valid older keys remain available.
- **P14-92**. 610774a passed the production Windows installer gate. Hosted installer run 48140335839, job 147739898031, passed both the silent install/smoke/uninstall step and the user PATH edge-case step. The latter exercises deselection and reselection on reinstall, exact PATH ownership and uninstall on a disposable runner. Earlier Inno fixtures used an in-memory registry. Legacy entries without ownership evidence still require manual removal. [Hosted Windows job](https://github.com/zhangzibo/fidetype/actions/runs/48140335839/job/147739898031)
- Gaps 418 and 380 closed. Dashboard totals are 571/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Local correction proposal and robust-normalization work

- **P1-22**. 6d59c80 publishes draft FEP-0011 for explicit-grant local correction of a delivered full final text commit. D-28 asks the owner to accept it at Development stability or reject the shared convention. Existing RC4 INT-F2 and decision formats remain in force. Draft publication does not resolve gap 398.
- **P4-45**. The two-dataset CPU sensitivity check is in progress. Compare the start window and quartile gains on fixed slices and publish aggregate preprocessing diagnostics.
- Dashboard totals remain 571/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Checkpoint publication, SDK snapshots and startup normalization

- **P2-24**. 195fe6a adds logged bounded replacement retries to publication of the CG2 LATEST checkpoint pointer. Three native Windows CPU checks covered a held target, interruption, restoration and budget accounting. CG2 still publishes its fitted harm model, marker and terminal artifacts with direct os.replace calls. The onset tuning-feature cache also uses a direct replacement. Gap 281 remains open for new-run save helpers.
- **P14-88**. d1eca30 added committed Python signatures and TypeScript and Rust export inventories. The required rust-parity CI job compares each SDK with its snapshot and requires a new note in the affected package changelog on change. All three matched locally and ten focused tests passed independent review. Hosted tests run 48144450346 was queued at the records check. Reviewers still judge deprecation and the content of each note.
- **P4-45**. 96ab9dc completed the comparison registered at 3656b2d. Across two EEG and eight EMG recordings, the one-second start with doubled gains was the only cell to reduce both median paired departures in both intervals on both datasets. The production one-second start and original gains remain in use. This six-second diagnostic warrants separate replication. The original Toronto archive verified the eight-recording roster, and the public signal-processing guide cites the results.
- Gaps 369 and 430 closed. Dashboard totals are 573/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Protocol field tables and cross-toolchain C consumers

- **P1-20**. 4c478d9 and e1efd33 completed the typed field tables and standalone checks for RC4 sections 4.1, 4.4, 4.7/4.7.2, 5.2, 5.4, 7.3.3-5, 7.4.3-5, 8.2.5-7, 8.3.3-4 and 8.3.8. The checker covered 25 messages and 19 enumerations. It rejected generated changes to ref_unit and ws_ack.seq. Independent clock checks confirmed the documented t_source values in source and LSL event clocks under receiver and sender correction. The tables describe producer fields and existing receiver obligations. This editorial change introduces no new conformance level.
- **P2-73**. The Windows MinGW and Linux ARM64 CMake consumer workflow is under independent review. Both static and shared examples passed a local Windows GNU ABI smoke using Zig Clang. The criterion requires hosted MinGW GCC and cross-build execution.
- Gap 320 closed. Dashboard totals are 574/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Benchmark guarantee and control reporting

- **P13-02**. 94f34a7 completed guarantee reporting on the normal score command, offline benchmark hub and track pages. Independent review matched the 36 v0.2 hub rows to their cards and preserved 57 leaderboard entries. Each row reports the declared bound, calibration scope and count, measured marginal wrong-commit interval and control status or missing evidence. These displays do not verify calibration membership or confer certification. A missing progress/engineering-queue.html link still affects the whole-site build.
- P13-02 closed. Dashboard totals are 575/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | SDK compatibility checks, offline site links and language rates

- **P2-73**. 3d79dac added Windows MinGW GCC and Linux ARM64/QEMU CI for both static and shared CMake consumers. Local Windows GNU ABI examples passed using Zig Clang. Run 48147086260 was queued at the check. Closure requires successful execution on both configured targets.
- **P2-74**. b2815df added the Linux Release install and consumer examples step inside c-api-cmake (ubuntu-latest, Debug). That job in run 48134864413 was queued at the check. Close after this exact hosted step passes.
- **P2-78**. 35ec498d updated the React SDK peer range to ^18.0.0 || ^19.0.0, tests the paired React/DOM 18.3.1 and 19.2.4 installations, and removed three browser shims. Each local test run passed all 40 cases. The tests workflow at this commit, run 48147643863, was queued at the check. Both hosted React matrix executions must pass.
- **P8-11**. e98c54fb added fidetype.commits and fidetype.typing_ui to the SDK guide and API reference. Generated inputs exercised an authorized prefix, an offer and its explicit choice through the documented interfaces.
- **P14-39**. The proposed paired-exact-cpm/0.1 reports NFC Unicode scalar values per minute on exactly completed prompts. Both conditions include the full elapsed session. The generated Mandarin example yielded 20 CPM with BCI and 30 CPM with the matched ordinary input method, or 4 and 6 five-character units/min. The new opt-in code passed independent review. Adoption is open under D-29.
- **Offline site**. 07270238 included the engineering queue in the offline site. A clean build generated 129 files and checked local links successfully. Hosted deployment remains separate.
- Gap 316 closed. Dashboard totals are 576/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Windows console launchers, AAC bridge status and the proposed character rate

- **P14-96**. 81253fcd replaced three batch launchers with native Windows console programs. The normal builder and disposable console tests verified arguments, streams, child status and cleanup after Ctrl+C, followed by a usable prompt. Full hosted installer and upgrade verification is separate.
- **P14-115**. 2e0de488 added the AAC bridge to the README status table at Development and bound its row to the maturity registry. The existing README-to-registry test passes.
- **P14-39**. 16000d3e published the proposed paired-exact-cpm/0.1 API. The generated Mandarin comparison yielded 20 and 30 characters/min with BCI and the matched ordinary input method. Both rates include the full session and credit only exactly delivered prompts. 8530d9f2 rejected the trailing-linefeed case at the common Python tag validator. The valid script and region tags retained their spelling and rates. D-29 remains open for benchmark adoption.
- Gaps 384 and 406 closed. Dashboard totals are 578/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Leaderboard names and raw model descriptions

- **P8-10**. 7a8b74d6 supplied plain decoder and policy names on the leaderboard, track pages and offline benchmark hub. Across ten tracks, 53 of 57 label pairs changed. Independent comparison preserved every other ordered board field, including ranks, IDs, measurements, intervals, controls and links. The normal leaderboard freshness check and offline rendering passed.
- **P8-13**. e5fe62c6 revised the raw pretrained manifest descriptions and the normal decoder information output. The source lookup keys for the fitted logistic no-signal gate and tuned beam settings remain available separately from the prose. Independent review verified unchanged typed numeric values, file digests, model and configuration identities and default and language-model guard IDs. A regression detects internal labels in descriptive text.
- Gaps 258 and 458 closed. Dashboard totals are 580/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Windows uninstall, macOS memory admission and fresh-process holdout resume

- **P14-93**. 0e07ffbd Uninstall removes the empty user PATH value when the last remaining entry belongs to setup. Originally empty values, manual entries and later additions are preserved. Independent comparison ran 11 cases on each revision in a compiled disposable fixture. Hosted installer verification is separate.
- **P2-41**. a4d42119 The macOS queue guard estimates available RAM from free and inactive pages and refuses admission when the reading is unavailable. Independent review passed 17 focused Windows-hosted generated CPU tests, including dry-run admission at the floors and refusal below them. Native macOS execution remains unverified.
- **P2-27**. cf9a1d0b The holdout test starts separate interpreters for the uninterrupted control, pause and resume. The normal trainer restores generated model and optimizer state from disk and matches the control checkpoint and metric steps. The experiments README and runner template specify this test. Other runners with stop/resume still need coverage; Bohr is working on the next runner.
- Gaps 381 and 327 closed. Gap 284 remains open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | F3 resume coverage and the registered P300 calibration comparison

- **P2-27**. bfdf4fc9 adds fresh-process coverage for F3 arm I. Separate generated CPU control, pause and resume processes reached the selection boundary after four updates on two trials. The real trainer restored from step 1 and matched final model tensors and AdamW state. The holdout runner and template shipped at cf9a1d0b. F3 stage-1 and stage-2 training and standalone M4-13 remain outside this coverage.
- **P4-52**. 794d559b registered the paired two- versus three-sequence P300 shuffle diagnostic. Independent pre-outcome review passed. The protocol fixes 65 Study A calibration runs, 468 character selections, ten paired shuffles and the original limit of 23 commits. Only pooled calibration measurements enter the comparison. The explanation and results review remain open.
- Both gaps remain open. Dashboard totals are 582/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Trust-test shard balance and F3 stage recovery

- **P2-27**. 2693837c adds fresh-process pause and resume tests for the F3 stage-1 selection fit and stage-2 deranged fit. Both restored the real trainer and AdamW state after update two and matched the uninterrupted four-update control on generated trials. This extends F3 arm I (bfdf4fc9) and the holdout test (cf9a1d0b). Standalone M4-13 and remaining uncovered stop/resume paths keep gap 284 open.
- **P2-61**. c91b282a split the slow trust-user tests across four files. Independent collection retained all 25 cases once in each two-, three- and four-way configuration. Maximum estimated file shares on Linux, macOS and Windows were 16.45%, 24.67% and 32.89%, below the stated 40% limit. Estimates use the recorded single-thread Windows timings and the CI shard weights. Hosted wall times remain unmeasured.
- Gap 416 closed. Gap 284 remains open. Dashboard totals are 583/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Account-local typing profiles and SDK versioning links

- **P14-74**. 82c45730 binds a selected typing profile to the current OS account and scopes its replay streams and saved feedback. Eight paired launch checks in four fresh Windows processes kept each synthetic profile's text, actions and feedback separate. The revised denial path returned HTTP 403. Tests used disposable account directories. Native cross-login ACL enforcement and Unix execution remain unverified.
- **P14-87**. 99c40527 added a Versions and deprecation link to both the Rust and TypeScript SDK guides. Each targets the existing docs/versioning.md on main.
- Gaps 313 and 368 closed. Dashboard totals are 585/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | P300 shuffle explanation and EEG preset admission

- **P4-52**. 3eb9dd26 published the paired comparison registered at 794d559b. On the same 468 calibration characters, the two-sequence guard fit passed all ten shuffle seeds with either input. The three-sequence fit passed seven seeds with two-sequence input and none with three. Changing the fit alone therefore crossed the nine-seed gate. Adding the third shuffled sequence raised candidate commits at both fixed fits. Both historical diagonal summaries reproduced. Independent review passed on the aggregate and generated checks. The production rule stayed fixed.
- **P4-30**. The registered EEG comparison (81e9aa6b) stopped on its first calibration fit input before producing any model or score. The manifest digest and 32 microvolt channels matched. The EDF duration field gave a quotient slightly above the nominal 256 Hz, while admission required exact equality. A prospective duration-precision amendment and generated fixtures need independent review and publication before fitting again. The feedback Test partition remains reserved.
- Gap 493 closed. Gap 338 remains open. Dashboard totals are 586/838 countable tasks done and 51 externally blocked.

## [2026-12-08] setup | Matched EEG preprocessing, fit timings, local patch bundle and Windows build pin

- **P4-30**. 7baefb57 reports the registered 81e9aa6b comparison after nominal-clock amendment 45462c4b. Each arm fitted 13 private decoders with cards declaring its preprocessing. Mean paired held-out accuracy changed by -3.30 percentage points with the EEG research preset. Native had 61/91 correct and the preset 58/91; one person improved, eight tied and four worsened. Run 05 supplied held-out calibration items. The original feedback Test partition remained reserved. Independent review matched the registered endpoints to the aggregate.
- **P4-28**. 7baefb57 supplied real matched EEG preprocessing evidence for the P300 reference decoder. The 26 private fitted cards declare raw or eeg-research for those models. Remaining pretrained decoder declarations are separate work, assigned to Chandra. The prior unit-boundary and five-of-six preset validation evidence stands. Independently labelled HD-EMG clean-channel false-positive rates remain unavailable.
- **P2-62**. 39456604 added per-window and median seconds per training step to replay and commit-guard fit outputs. Nine independently reviewed generated CPU tests covered completed and paused fits, separate fallback attempts, cache reuse and checkpoint recovery. Historical output remained readable. No GPU throughput was measured.
- **P2-52**. The external post-E2 APPLY now names the rebased devices patch. On baseline 9a6b660, all five original-baseline prechecks, five consecutive application checks and five scratch applications passed in RUNBOOK order. Reverse application restored eight base blobs, and a second forward pass reproduced the combined tree. The external documents and patches are identified by SHA-256 in the December 8 log. The deliverable is the local bundle. Reconstructed sources stayed outside the checkout.
- **P14-90**. 84a214d6 pinned the Windows installer build's pip 26.3 wheel and verifies its recorded version and SHA-256 in the install test. An independent disposable Windows PowerShell 5.1/CPython 3.12.16 fixture exercised installation from an offline cache, a missing or corrupt wheel and a stale marker. Full hosted installer execution is separate.
- **P15-62**. 3961e68d registered the stable-head comparison and provided a generated CPU smoke. The smoke exercised the attempt and training rules and supplies no real training result. H1 and H4 remain open. The real-data wrapper, bound inputs, admission checks and decision on the proposed 45 GPU-hour limit remain outstanding (D-30).
- Gaps 338, 444, 372 and 377 closed. Gaps 303 and 239 remain open. Dashboard totals are 590/838 countable tasks done and 51 externally blocked.

External post-E2 bundle at verified handoff (SHA-256 of original bytes). Patch rows follow application order.

| File in external bundle | SHA-256 |
|---|---|
| RUNBOOK.md | `0af4fa529f1592f784ac04a19bfca630ab1a2f703fb27c886ca7c6b888910d96` |
| devices/APPLY-AFTER-E2.txt | `c512e8a9d92ca97c309efbf5dc847d58c9c5ab2cc56fecb0b74e597c7fedb116` |
| ci-fix/commit_score-clip-bounds.patch | `ca814991ca0a4cbdc393e9bf65f21a0601106f8602e0d9d367bc1ad809a74582` |
| ci-fix/test-pin-after-fix.patch | `200012a846ae5cbb3acc294b70aec1e9bca4eb731a96e7b59d01076c31949624` |
| label-null-control/post-e2.patch | `7b6b1ad781505cf6b966a6a201f813a3f0c45d6c251edbf062de7b09da9a1c80` |
| typing-ui/post-e2.patch | `54cafbed83e2fa26082c9f0337b3e2cfce2080b937f8d02c8c4c4e207e2925fa` |
| devices/post-e2-registry-and-cli.rebased.patch | `de73d97a4f8c82be99259ba493cfc8a0eaa5eb8261118f2def46fdec191db1de` |

## [2026-12-08] setup | Registered collector soak start, sensor presets, partial commits and decoder provenance

- **P3-11**. The registered 24-hour CPU soak started at 2026-12-08T13:05:26 PST on e95577e8. Estimated finish 2026-12-09T13:05:26 PST, plus startup and shutdown. Epoch 1 checkpoint confirmed 15 of 8,640 pairs. Start-up evidence only. The 17,280 expected decisions, zero losses/duplicates, RSS gates and p95 below 50 ms need terminal evidence.
- **P4-28**. The live adapter/preset chain records resolved processing metadata. Public calibration and replay checks cover the required sensor types: consumer and research EEG, wrist sEMG, MEG and intracortical features. The original five-of-six-preset study used eight public datasets; later HD-EMG checks measured common referencing, and ECoG/fNIRS excerpts checked chunked filter execution. e95577e8 completed the per-decoder declarations. All seven packaged cards specify raw external preprocessing and describe their native inputs and internal transforms. Fourteen normal CLI lookups and eight focused checks passed. Earlier cards with no declaration remain unknown. Independent clean-channel false-positive evidence is still outstanding under P4-46; that rate is a separate criterion.
- **P14-66**. Independent review confirmed the existing product behavior. The generated typing page showed three explicit partial entries in 12 decisions and typed only the two confirmed words of each three-word candidate. Live decisions, Python SDK results, TypeScript extent and the React display distinguish full and partial commits. Accept, correction and undo preserve confirmed text. P2-35 retains the separate Rust event-tracker parity requirement; D-18 retains the RC5 registration decision.
- **P6-12**. fe026e0d documents why training overlap cannot be mapped for eight published-decoder comparison entries. The public block catalogue and per-trial predictions omit the training/validation trial membership and decoder state for each online fit. The manifest producer records the upstream provenance limitation. The documentation alternative satisfies gap 175. Training disjointness remains unverified.
- Gaps 303, 246 and 175 closed. Gap 114 remains open. Dashboard totals are 593/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Native installer and SDK closures, disk-backed MNE replay and two open evidence gates

- **P14-94**. Hosted Desktop packages run 47983497083 passed at 0af14b87 on Ubuntu 24.04 x64 and macOS 15 arm64. Each runner built and installed its native package, then exercised the installed typing page and demo using the bundled Python. The result covers native installation and both launchers. Signing and public distribution have separate gates.
- **P2-35**. 52402002 adds Rust HandledDecision.extent to the tracker and file consumer. TypeScript already exposed extent in 20d9b3ae. Both agree with Python on 86 shared cases. The Rust consumer distinguishes full and prefix commits, including redacted text. External Rust struct literals need the added field and exhaustive patterns need the field or '..'. The changelog records this source compatibility cost. Crate release and RC5 wire registration remain separate.
- **P4-03**. c1fb7ca4 adds disk-backed MNE Raw replay to the decoder and collector example. All 20 focused tests passed locally, including one licensed PhysioNet resting EEG file. All 9,760 sample times and 64 voltage channels matched the independent EDF reader within float32 tolerance. Two selected channels produced 244 frames and 61 hypotheses with a generated model. The dedicated workflow installs MNE and runs the hardware-free generated replay. Hosted execution is tracked separately. Hardware, typing accuracy and guard calibration were outside the check.
- **P4-25**. 49d3d7bb verifies 32 real third-party OCR CSV rows through the public reader. IDs, order, texts and numeric scores round-tripped with zero Trust-ready failures. All 32 texts had commas and newlines and 22 had literal quotes. The first 2,753 rows contained no leading or trailing ASCII space. A licensed external example with an actual edge space remains outstanding.
- **P15-62**. 3961e68d registered the stable-head comparison. 75a00f57 adds the reviewed real-data runner, state and tests, plus a disabled queue entry. Generated checks cover the runner and queue guard. The private source still needs admission and D-30 still requires the owner's compute allocation decision. Real training, H1 and H4 remain open.
- Dashboard totals are 596/838 countable tasks done and 51 externally blocked. Gaps 382 and 309 closed. Gaps 188 and 239 remain open.

## [2026-12-08] ingest | Maturity evidence map and Spanish vocabulary proposal

- **P14-68 / gap 304.** db519e56 links all 54 published checks to evidence or open work. The map accounts for 144 component-level Beta entries: 102 met, 29 unmet, 5 unknown and 8 not applicable. Eight components are Alpha and three are Development. This completes the mapping criterion. P14-82 separately owns the RC and Stable assessments. No component level changed.
- **P14-40 / gap 119.** 1c9faec preserved the English LM and trained a Spanish four-gram on 4,096 attributable Tatoeba sentences. c3bc40aa publishes draft FEP-0012 and candidate vectors for an ordered 37-class Spanish table and Unicode scalar validation. The Spanish runtime still emits an explicit vocabulary without a registered ID. Maintainer approval, registry adoption and normative Python, TypeScript and Rust conformance vectors remain open. D-31 records the decision options.
- **P3-11.** At 13:30 PST the registered status command reported 151 completed pairs in epoch 1. The original launcher was present with the recorded start time. One source resume and one client resume had been recorded. The 24-hour outcome and lifetime peak remain pending.
- Dashboard totals are 597/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | C cross-platform consumers and native OpenViBE replay

- **P2-73.** Run 48147086260 passed at 3d79dac. Windows job 147763873323 built and ran the static and shared CMake consumers with MinGW GCC. Linux job 147763872529 cross-built both examples for AArch64, checked their ELF machine and executed both under QEMU. Both target steps succeeded. This completes gap 479. [MinGW job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763873323) and [Linux ARM64 job](https://github.com/zhangzibo/fidetype/actions/runs/48147086260/job/147763872529).
- **P4-04.** 38a18d9 added process-separated BCI2000 UDP and OpenViBE LSL inputs. At 5ec3eed3 the native OpenViBE 3.5.0 headless player exported one generated 256 Hz Time signal through Send LSL. The receiver produced four ordered frames, one final hypothesis and a stream end in a Trust-ready file. BCI2000 has passed generated P3SpellerTask datagram replay. A native P3SpellerTask selection export remains unverified. The OpenViBE check covers neither the Designer acquisition GUI nor hardware.
- **P5-25 / gap 73.** 43c88bac publishes the prospective matched T15/T12 replay and scorer for offline and online thresholds on the same frozen learned score. Generated checks exercised the scorer. Admission of eligible private cohorts remains open, along with the measured online guarantee and safe WPM comparison.
- The separate P2-74 Linux Release step and P2-78 React matrix remain open. Dashboard totals are 598/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Component assessments and admission for two registered comparisons

- **P14-82**. 45fc36e5 assesses all applicable RC and Stable criteria. Of 98 RC entries, 4 are met, 59 unmet and 35 unknown. Of 94 Stable entries, 0 are met, 61 unmet and 33 unknown. All 13 focused checks passed. The assessment completes gap 363. Component levels and external release gates remain as declared.
- **P4-12**. The registered KT-sEMG fit is queued for the next available local CPU timing slot after the collector epoch. Preflight matched the nine development fingerprints and verified registered file presence, the frozen detector and key-window weights. No held-out recording or key payload was opened. Fourteen generated checks passed. At actual slot release, recheck CPU availability, the 2 GiB peak working-set guard, the four-hour cumulative cap and prior stage state before fit. Held-out scoring requires a successful fit and its verified gate digest. F1, per-run precision and detected-versus-oracle CER remain open.
- **P5-25**. At the 43c88bac admission check neither real cohort qualified. Zero real trials were scored. T12 needs an authorized, independently attested text-free projection and digest for its 400 chronological trials. T15 needs the equivalent for its 701 validation-evaluation trials. Both require frozen decision, correctness, eligibility, fallback, count and timing bindings. Historical offline counts cannot establish the paired comparison. No real guarantee or safe WPM result is available.
- Dashboard totals are 599/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Windows typing feedback destinations

- **P14-113 / gap 403 closed.** 0bd1a873 protects the final Windows feedback filename for both JSON Lines and SQLite. The writer checks a native handle before appending or opening the database. The CLI and typing page remind users to choose a private folder. Windows ACLs are not inspected.
- The independent Windows review verified ordered appends across two sessions and refusal of directory junctions for both formats. The focused suite passed 27 tests and skipped four. File-symlink creation required a privilege unavailable to the reviewer. The other three skips were POSIX-specific. Windows CI collects the tests on Python 3.12 and 3.13. Hosted execution remains unverified.
- Dashboard totals are 600/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Private three-device recording and replay publication holds

- **P8-03 closed.** The private demonstration met the recorded-demo criterion. The published replay entry fed recorded implant speech, wrist EMG and MEG decoder outputs through one Collector and one effective trust configuration. The ordinary typing page displayed three decisions. The saved action-only browser video reopened at 960 by 540 with playback beyond 4.5 seconds. The common example configuration has no fitted risk control. This demonstrates interoperability only. MEG data remain research-only and the capture remains private. Public distribution requires separate rights and approval.
- **P5-25 / gap 73.** 43c88bac registered the T15/T12 comparison and scorer. The T12 input preparer passed independent review on generated fixtures and remains unpublished under the publication hold. A privately prepared candidate still lacks independent score attestation. T15 also lacks an attested projection. Zero real trials have been scored. The online guarantee and safe WPM comparison remain open.
- **P5-26 / gap 74.** 3ee68a3 added the joint learned-score path. The prospective replay plan, scorer and generated checks passed independent review. Publication is on hold following automatic approval rejection. The study remains unregistered. A real evaluation requires a published registration and eligible inputs. No real joint-bound outcome was measured.
- **P14-76 / gap 315.** The bundled P300 calibration replay passed independent local review of all seven files. The installed typing page showed a text-redacted commit and offer with CC BY 4.0 attribution. Both actions reproduced from the licensed calibration inputs. The sample illustrates a shared action category and its guard has no fitted EEG risk control. Publication remains pending.
- **P14-09 remains open.** The AAC replay review found two blockers. The standalone Collector WebSocket still needs access restricted to the intended bridge. The retained recorded-input screenshot came from a separate IDLE harness. The documented one-command path still needs recorded-input evidence in the receiving app. The generated replay passed its focused checks.
- Dashboard totals are 601/838 countable tasks done and 51 externally blocked.

## [2026-12-08] ingest | Reviewed local product and maturity changes

- Repository tip cdf7901f. The new increments below passed independent local review and await publication. No additional countable item closes. The prior private P8-03 demonstration closure stands. Dashboard totals remain 601/838 done and 51 externally blocked.
- P14-09 R2 resolved both prior findings. The recorded B2T replay reached a real IDLE editor through the credentialed bridge. Grid evidence uses generated input. P14-76 reproduced COMMIT and OFFER from six licensed calibration inputs through the installed P300 demo. Both use example guards. Outside pilot and upstream contribution remain separate.
- P8-01 retained all 12 FEP status descriptions in the offline reference routes. P8-05 composed only the three completed commits from the existing example log. Browser playback, reset and static reading passed. Hosted delivery of these changes is pending.
- P17-01 passed its generated Windows file/LSL desktop session and keyboard focus checks. Public-recording and three-OS installer evidence are pending. P2-05 added a reviewed C# decision-tracker consumer on Windows x64 to the stream validators published in 71f83fd. P13-03 bound three output references to the generated scored files. Hosted submission and public delivery remain open.
- P14-83 assessed all eleven quick starts. Ten met the criterion and the pretrained guide failed its clean-cache load. The collector example and its named test also satisfy P14-85 locally. Both assessments await publication. The Arrow IPC/Parquet P3-03 change stays scratch-only pending the collector soak. Real-reader collision and orderly-shutdown checks passed.

## [2026-12-08] ingest | December 8 publication and pause

- Six product commits reached main. 5010076e covers SDK evidence checks, decision tracking, experimental gRPC replay and the browser WASM validator. 0ffedd44 covers benchmark provenance, registry lookup, replay checkpoints, the T12 preparer and the P5-26 prospective registration. 9b14b727 covers historical checkpoint writers. The onset cache remains frozen for P4-12.
- 6be996e3 completes P14-09 (recorded AAC replay), P14-76 (licensed typing demo) and P14-91 (installer signature verification). Desktop public-recording and three-OS evidence, hosted site verification and external AAC work remain open.
- 7b13a662 and ace13b8e complete P14-83, P14-84 and P14-85. All eleven quick starts have dispositions. The maturity check derives 70 states and identifies 266 manual states. The Collector example has a named passing test. Component levels are unchanged.
- P5-25 still needs independent attestation for both cohorts. P5-26 is registered and still needs eligible T15 inputs. Neither study reports a real replay result. P13-10 closes criterion 5 only. Hosted CI results are separate.
- Six additional countable items close. Dashboard totals are 607/838 done and 51 externally blocked. Work paused. The registered collector soak retains its import and CPU timing freeze. Its existing status, stop and resume procedures still apply.

## [2026-12-08] setup | Red main CI accepted during roadmap work (D-32)

- Owner decision D-32: red main CI is acceptable during roadmap work; the CI bugs are fixed at the end of the roadmap.
- New item [P18-10](questions/roadmap-standard.md#p18-10-make-main-ci-green-before-release) / gap 518 holds the known-failure list (audit of run 48141648919 on 6d59c80f, causes A-G).
- AGENTS.md: compare failing jobs with the known-failure list before closing an item; record CI-only checks as verified locally while the job is red.
- P2-35 and P1-19 stay closed, with a note that their evidence was local and CI was red.
- HANDOFF: the P5-26 publication hold is cleared (0ffedd44); the P3-11 soak shows 27 source and 27 client resumes, and its evidence under %TEMP% needs protection.

## [2026-12-08] setup | Depth of core ability becomes a steady lane (D-33)

- Owner decision D-33: depth of core ability is a priority now. One agent slot always works on a depth item; the other slots continue the roadmap. New breadth is parked unless it blocks a release.
- New phase [P19](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now) with P19-01 ... P19-04 (gaps 519-522). P19-01 (works on a new person) is in progress; its first step is the T12 failure analysis.
- 22 breadth items parked (status `parked`): P2-05, P2-12, P2-70, P4-04, P12-04, P12-05, P13-04, P14-39, P14-40, P14-98, P14-99, P14-100, P15-30, P15-31, P15-32, P15-55, P17-08, P18-01, P18-02, P18-05, P18-06, P18-07.
- AGENTS.md: depth-lane rule. The progress tools accept the `parked` status.

## [2026-12-08] query | Why the commit guard failed on T12 (P19-01, first step)

- New page [why-the-guard-failed-on-t12](questions/why-the-guard-failed-on-t12.md). Exploratory CPU analysis: frozen guard and E2 word route on all 1,760 T12 streams; T15 F and FB seed 2 logged items (6,115 each).
- Main cause: s_1 miscalibration on the new person (ECE 0.242 vs 0.047; gap +0.19 at s_1 >= 0.90). frames_per_char is below the T15 fit range on 99.3% of T12 items (+0.90 logit; neutralising it gives ECE 0.150).
- Second cause: low accuracy ceiling at the top of the score (s_1 >= 0.995 still 7.0% wrong), mostly a common short word in place of a less common true first word. No per-person recalibration with up to 1,060 labels found a 5% precision threshold.
- The block certifies per-item risk (held: 2.00%, upper 3.11%), not precision; validation reuse is minor (5.1% vs 14.3% at 0.99 only). Decoder quality, vocabulary, normaliser and sessions are not causes.
- Ranked fixes: per-person precision gate, rate-invariant score features, person-matched word route, first-word conflict features; confirmatory test on T12 sessions 17-24 after a decoder retrain on sessions 1-16 (about 4 GPU h).

## [2026-12-10] ingest | Universal Brain Model and Brain Perception Decoder (Meta FAIR foundation models)

- New source pages [Universal Brain Model](sources/banville2026-universal-brain-model.md) (EEG / MEG / iEEG / fMRI / fNIRS, 113.1k h; MEG typing 0.71 vs 0.63; code MIT, weights CC BY-NC 4.0, v0.1 weights are not the paper's model) and [Brain Perception Decoder](sources/careil2026-brain-perception-decoder.md) (fMRI only; new person 41–55 % zero-shot, 77–90 % after a 5 % fine-tune; noise control BLEU-1 0.185 at chance retrieval 0.501). Numbers checked against the paper text with page and figure numbers.
- New pages: [brain foundation model](concepts/brain-foundation-model.md), [per-person input layer](concepts/per-person-input-layer.md), [noise control](concepts/noise-control.md), [NeuralBench](entities/neuralbench.md).
- Updated: overview (new literature block and an owner-flagged "Our take": field expanding to large shared brain models; north star unchanged; MIT code usable, weights research-only; P18-04, P19-01, P19-02; next steps U1-U4, per-person layer test on T12, Gaussian-noise benchmark track), Meta FAIR, SpanishBCBL, repeated participants, Brain2Qwerty v1 / v2 / code, Levin, Roy, Chen, NDT3, POSSM, Jayalath, Brosler, MEG, error metrics, open benchmark, trust personalisation, E3 hallucination, personalisation and drift, north star, novelty check, why the guard failed on T12 (short related note only).
- Contradictions recorded: (a) overview and novelty check "one shared input trunk across modalities has no text evidence" vs UBM's shared trunk helping MEG text decoding (no cross-device text transfer); (b) UBM's 23 typing participants vs our 19 unique people under 25 IDs (our inference: duplicate IDs counted); (c) UBM 0.71 median char accuracy must not be compared with v1's 29 % CER.
- references/README.md: rows for both papers, UBM code, UBM weights, NeuralBench v1 paper, neuroai code, BPD repo.

## [2026-12-10] query | Exploratory fixes for the T12 commit-guard failure (P19-01)

- New section 9 "Exploratory fixes (2026-12-08)" in [why-the-guard-failed-on-t12](questions/why-the-guard-failed-on-t12.md). All numbers are exploratory, because T12 was seen before. CPU only. No GPU job ran.
- Fix 1, per-person precision gate (CP95 ≤ 5%, ≥ 60 labelled commits, labels in arrival order): T12 0 commits in both seeds (T-F becomes T-V); T15 F 0 commits; T15 FB seed 2 557 commits, 13 wrong (CP95 3.69%, coverage 12.4%, opens after 585 labels); seed 3 84 commits, 0 wrong (coverage 1.9%, opens after 945 labels).
- Fix 2, refit of the score on T15 without frames_per_char: T12 ECE 0.242 → 0.135 and error at s_1 ≥ 0.99 9.4% → 5.6% (71 items). A per-person z-score of the feature helps less (ECE 0.169). T15 F and held-out ECE do not get worse (0.085, 0.046). The LTT commit rate on the 204 held-out T15 items falls from 57.8% to 52.9%, within noise. T15 FB could not be rescored.
- Fix 1 + Fix 2: still 0 commits on T12 (best bound about 9%). The confirmatory test (retrain on T12 sessions 1–16, test on 17–24) must freeze the score, gate, label set and endpoint in advance. Sessions 17–24 give about 360 block labels, fewer than the 585–945 the gate needed on T15 FB.

## [2026-12-10] setup | Landscape scan directions added to the roadmap (D-34)

- Owner decision [D-34](questions/decision-queue.md#decided): six directions from a scan of BCI work (about 2026-03 to 2026-12) join the roadmap. Gaps 523-532.
- New P19 depth items: [P19-05](questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) multi-person decoder and guard (523), P19-06 per-person input layer on the frozen T15 decoder (524, CPU), P19-07 no-brain audit tool and Gaussian-noise control (525, in progress), P19-08 label-free self-teaching behind the update gate (526, in progress), P19-09 silent-speech EMG end to end (527; Gaddy download needs the owner's OK), P19-10 frozen UBM front end on SpanishBCBL (528, research only), P19-11 T12 confirmatory run with the frozen fixes (529; pre-registration and owner approval).
- Other phases: [P12-09](questions/roadmap-standard.md#p12-09-guard-for-actions) guard for actions (530), [P8-20](questions/roadmap-standard.md#p8-20-standards-positioning-and-default-privacy-rules) standards positioning and default privacy rules (531), [P18-11](questions/roadmap-standard.md#p18-11-cross-body-model-design-note-on-the-ubm-code) cross-body design note on the UBM code (532).
- P19-01 notes carry the exploratory T12 results (`38d9fc36`, `71c1fe86`). The scan's weaker directions are a "candidates to park" table in P19 for owner review; nothing is parked.
- P2-49 / gap 335 (commit helper) done: `ca754f44`, `ce9c72a9`; two cold reviews; 31 tests. Wiki ingest `ebc4ae62` (UBM and Brain Perception Decoder) recorded in HANDOFF.

## [2026-12-11] query | Label-free self-teaching behind the update gate (P19-08)

- New page [self-teaching-harm-test](questions/self-teaching-harm-test.md); experiment `experiments/2026-12-10-self-teaching-harm/` (pre-registration written before any fit; hashes checked after the run). CPU only, no GPU job.
- Design: T15, 12 sessions x 5 seeds; DietCORP-style output-layer updates from the logged LM top-1 of the frozen decoder; arms clean (CL), 100% swapped pseudo-labels (PZ), 50% (PZ50); commit guard v2 update gate (check-block PER, margin 0.02); score = greedy PER on held-out items.
- Registered label **U**: H1 pass (PZ ungated +0.0225 PER, lower bound 0.0033), **H2 fail** (harm-prevented share 0.60, 5 of 15 harmful cells refused), H3 pass (CL gated -0.0052, upper bound -0.00015; 60/60 accepted).
- Causes: the 0.02 margin (S9) and a check block that disagreed with the held-out items (S30). Exploratory: margin 0.01 gives a share of 0.81 with no clean loss. The fit stage was killed once by the agent tool's 10-minute limit; the detached rerun was byte-identical on the finished sessions.

## [2026-12-11] setup | Owner answers D-35: weaker directions parked, Gaddy download, D-26 to D-31

- Owner decision [D-35](questions/decision-queue.md#decided) ("do all recommended"). Parked with "Parked 2026-12-11 (D-35): weaker after landscape scan.": P11-08 (gap 88), P16-02, P16-04, P16-12 (gap 228), P16-13 (gap 229), P18-04. Gaps stay open. EEG text decoding as the lead and implant vendor integrations have no open item. Emotion keeps only the later literature review P16-01 as a note. The P19 table now lists the parked items.
- Approvals: Gaddy silent-speech download (P19-09, gap 527) started as a detached, resumable job (Zenodo 4064409, 3,919,507,637 bytes, CC BY 4.0; row in `references/README.md`); P19-05 GPU run approved in principle (pre-registration next, then the owner's final OK); P19-11 waits for P19-05.
- D-26 to D-31 decided: mean-only drift default; D-27 route 2 recorded (preparer not run); FEP-0011 option A at Development; paired character rate stays opt-in; stable-head window deferred; FEP-0012 deferred. D-01, D-02, D-15 unchanged.
- Results recorded: P19-08 (`3f0f0a1b`) label U, stays open with a next step (tighter pre-registered gate, larger or pooled check set, wrong-commit endpoint). P19-07 (`dfce93cf`) tool done, stays `in_progress` (T15 pipeline run and a Gaussian-noise control inside the hallucination benchmark remain).
- Records: roadmap, tracker, open gaps, decision queue, HANDOFF; dashboard rebuilt (608/826 done, 50 externally blocked, 28 parked).

## [2026-12-11] query | Per-person input layer on the frozen T15 decoder, fitted on 5% of T12 (P19-06)

- New experiment [2026-12-11-per-person-input-layer](../experiments/2026-12-11-per-person-input-layer/results.md) (plan before the run, one dated amendment). EXPLORATORY: T12 was seen before. CPU only, one thread, no GPU job.
- Design: the E2 base decoder stays frozen; a dense 512 × 512 affine map replaces its day layer for T12 (the arrays differ in place, so no channel matching). Fit on 480 of 9,660 T12 trials; evaluate on the 1,760 val + pool items. Scoring code reproduces sections 1 and 9b of the [T12 analysis](questions/why-the-guard-failed-on-t12.md) exactly.
- Accuracy: PER 0.933 (no layer) → 0.720 (layer) vs 0.838 (shuffled-label control) and 0.293 (T12-trained decoder). First-word accuracy 1.4% → 11.1% (control 4.1%). WER stays about 0.98.
- Calibration: the gate passes only 54 items and no s_1 reaches 0.90, so the "honest score" rule (ECE ≤ 0.10 and ≤ 5% wrong at 0.99) is not met and cannot be tested. The guard abstains (safe, 0 coverage). The Fix 2 drop score is strongly underconfident on this decoder.
- New sections: [T12 analysis §10](questions/why-the-guard-failed-on-t12.md#10-per-person-input-layer-on-the-frozen-t15-decoder-2026-12-11-p19-06) and [per-person input layer](concepts/per-person-input-layer.md). Next: data-dose curve, unfrozen last layers, or the multi-person trunk (P19-05).

## [2026-12-11] setup | Records: P19-06 done, P19-09 step 1, P19-05 pre-registration, D-36 and D-37

- [P19-06](questions/roadmap-standard.md#p19-06-per-person-input-layer-on-the-frozen-t15-decoder) done, exploratory (`9cd6fe26`); gap 524 closed. PER 0.933 → 0.720, WER 0.986 → 0.984; about half of the PER gain also with shuffled labels; the guard gate passes 54 of 1,760 items, none at s_1 ≥ 0.90, so the calibration is not testable.
- [P19-09](questions/roadmap-standard.md#p19-09-real-end-to-end-path-on-silent-speech-emg) `in_progress` (`3d106479`): Gaddy download done and verified (MD5 matches Zenodo; SHA-256 in `references/README.md`); loader, data card, inventory, plan and a 1-epoch CPU sanity run (dev PER 0.754 vs 0.775 time-shuffled, 1.0 zeroed; pipeline check only). Step 2, a pre-registered CPU-only end-to-end route, is running. The download job entry in HANDOFF is closed.
- [P19-05](questions/roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding) `in_progress`: pre-registration drafted, critiqued and revised (L arm unfreezes the last GRU + output; primary measure greedy PER; core about 7.7 GPU h, cap 10 h). Not frozen or committed yet.
- New open decisions in the [decision queue](questions/decision-queue.md#open): D-36 (P19-05 Q1-Q4; recommended yes / core only / yes / yes) and D-37 (Gaddy GPU front end, about 5 GPU h; decide after the CPU-only result).
- Records: roadmap, tracker, open gaps, decision queue, HANDOFF; dashboard rebuilt (609/826 done, 50 externally blocked, 28 parked).

## [2026-12-11] query | Gaddy silent EMG: first pre-registered CPU end-to-end run (P19-09 step 2)

- Loader review fixes in `fidetype.data.gaddy_emg` (ligatures, dropped letters as OOV, hyphen note, size check before read, `RecursionError` -> `ValueError`, CTC feasibility count) with tests. New `fidetype.lm.g2p` (our own G2P: rules + letter model on CMUdict; held-out word accuracy 0.6145) with tests. Phoneme targets now cover train 8,038 / 8,055, dev 199 / 200, test 98 / 99.
- Blocked LM: Tatoeba English minus 1,665 sentences matching any Gaddy sentence (exact or 8-word run).
- [Pre-registration](../experiments/2026-12-11-gaddy-emg-path/preregistration.md) hashed before training. F1c conv front end, 60 epochs, 2.31 h on CPU (cap 4 h); dev PER 0.7025.
- Test, scored once ([results](../experiments/2026-12-11-gaddy-emg-path/results.md)): PER 0.711 (time-shuffled 0.715), WER 1.110, CER 0.753; guard tau = 1.0 on dev (degenerate) -> 96 / 99 commits, 0 correct; no-brain audit `warn` (lm_share 0.363, mostly empty outputs on zeroed input; guard withholds 0.737 zeroed, 0.909 noise). C1 pass (tiny margin), C2-C4 fail.
- Reading: the front end reads per-recording statistics, not the phoneme time course; the threshold rule lacked a "no commit at risk 1.0" clause. Data card updated: [Gaddy dataset](entities/gaddy-silent-speech-dataset.md#p19-09-step-2-first-end-to-end-result-2026-12-11-cpu-only). Next: stronger front end (D-37) and a fixed guard rule, each pre-registered.

## [2026-12-11] setup | Records: owner answers D-36 and D-37, P19-09 stall cause, P19-05 runner
- D-36 and D-37 decided (owner: "yes" to both) in the [decision queue](questions/decision-queue.md#decided). D-36 as recommended: Q1 yes, Q2 core only (cap 10 GPU h), Q3 yes, Q4 yes; a final GPU OK is still needed after the preconditions. D-37: CPU stall check first (done), then about 5 GPU h.
- P19-09 step 2 (`830f9475`, negative): test PER 0.711 against 0.715 time-shuffled; the registered guard threshold degenerated to tau = 1.0. Stall cause (`2b90b503`): long recordings in the training batches keep the model on the plateau; training on recordings of 8 s or less first escapes it. The F1g GPU job is prepared, not approved.
- P19-05 (`96d2474b`): the pre-registration holds the D-36 answers; the drop-score file is built; the runner is done; a code review ran and its fixes are applied. The queue entry is not approved.
- New gaps 533-536 = P19-12 (C5: P19-11 T15 FB control pre-registration), P19-13 (P19-05 CPU scoring stage), P19-14 (retry counter across restarts), P19-15 (P19-09 step-3 pre-registration and GPU code review) in the [open gaps](questions/open-gaps.md) and the [roadmap](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now).
- GPU queue order: `p19-05-multi-person`, `p19-09-gaddy-f1g`, `p15-62` (deferred, D-30). All three stay not approved.

## [2026-12-12] setup | Records: P19-15 done, P19-09 step 3 result, gaps 537-541
- [P19-15](questions/roadmap-standard.md#p19-15-p19-09-step-3-pre-registration-and-gpu-runner-review) done; gap 536 closed (`961c6430`, `618066d6`): guard rule adopted, step-3 pre-registration frozen and hashed, GPU review fixes, adapter with 20 CPU tests and its review fixes.
- F1g GPU job under D-37: 2026-12-11 21:12-21:48, 0.589 GPU h of 5.5 h; best epoch 43, dev PER 0.3693.
- [P19-09 step 3](../experiments/2026-12-11-gaddy-emg-path/results-step3.md), scored once (`cd0552bd`, `dea7a2d1`): test PER 0.3639 against 0.9738 time-shuffled; WER 0.6738; 16 commits, 0 exact; C1, C2, C4 pass; C3 fails (`lm_share` 0.458); audit `warn`. One speaker; the test split is now used.
- New gaps 537-541 = P19-16 (length-matched null, `in_progress`), P19-17 (word- or phrase-level commit), P19-18 (context-aware guard risk), P19-19 (stronger front end), P19-20 (second person or dataset) in the [open gaps](questions/open-gaps.md) and the [roadmap](questions/roadmap-standard.md#p19-depth-core-ability-added-2026-12-08-active-now).
- Tracker: 4 agent runs and 1 GPU job row added; dashboard rebuilt (610/835 done, 50 externally blocked, 28 parked).

## [2026-12-12] setup | Close CMake and React CI gaps

- P2-74 (gap 480) and P2-78 (gap 484) closed. b2815df added a Linux Release build, install and relocated CMake consumer. The Linux Release install and consumer examples step passed in hosted run 48134864413. 35ec498d covers both React 18 and 19 in the SDK peer range. The react (19.2.4) and react (18.3.1) jobs both passed in hosted run 48147643863. The tracker has 62 tasks in progress.
- P19-08 (gap 526) remains in progress. `3f0f0a1b` reports label U. The gate refused 60.5% of added harm against the 90% target. The later handoff retained the tighter gate, larger or pooled check set and wrong-commit endpoint on other T15 sessions. No independent closure review was located.

## [2026-12-12] setup | Synthetic guard replay, length null and CSV review status

- **P5-60.** Independent review passed for the registered t15-m4-13 release on 900 paired synthetic segments. Both arms passed the commit criterion in each kind (0 rest, 0 other movement, 1 other modality per 300). The gate suppressed all 300 offers each on rest and other movement. It offered on 287/300 other-modality segments (299/300 ungated). Offers are descriptive. Real-activity interruption rates remain unmeasured. Pending owner commit. [Replay review](../experiments/2026-12-07-p5-60-gated-nontarget/notes-2026-12-12-replay-review.md)
- **P19-16.** Independent reviews passed for the output-length null (47 CPU tests) and the descriptive rescore of 99 stored step-3 test items. The length-null share was 0.3275 and the Gaussian-input share was 0.4577. Their difference of 0.1302 is descriptive only. This second use of the test split cannot establish a causal LM contribution. The registered Gaussian-input C3 criterion (<0.25) still fails. Pending owner commit. [Implementation review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-output-length-null-review.md) [Rescore review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-step3-rescore-review.md)
- **P4-25.** The author replayed 152 published CSV records. One leading and one trailing ASCII space survived reading and serialization. All IDs and strings matched and Trust-ready conformance had zero failures. Independent review passed for these 152 records and the separate 32-row scored OCR replay. Pending owner commit. [Edge-space review](../experiments/2026-12-12-p4-25-edge-spaces/notes-2026-12-12-review.md)

## [2026-12-12] setup | Hub replay ready for commit and two reviews in progress

- **P13-10.** All five criteria are ready for owner commit. (1) The reviewed hub replay CLI writes NTS streams from the registered adapter. (2) All three adapters record the track and unit hash in the header. (3) Actual file, LSL and WebSocket transports produced the same decisions locally. (4) From the verified Dryad source, fidetype hub rerun --level replay reproduced all 11,295 bytes of the published T15 always-commit card (816 units, SHA-256 362e6b755aa023fd2ac422ee7e67127c599ab88a42bdb7489bfcbbc8b12a6a88). All 18 focused tests passed, and the review recheck passed for provenance and malformed archive handling. (5) The registry change for seven tracks with unchanged splits is committed in 0ffedd44. Gap 82 stays open pending the owner commit. [Published card](../benchmark/results/v0.2/b2t25-t15__published__always-commit.json)
- **P19-08.** The v2 aggregate analysis passed independent review against the unregistered draft on 20 synthetic CPU tests. Initial producer review found that actual loader IDs were checked after fitting began and valid cells omitted local and bank PER counts and training-drop evidence. Fixes are in progress. The original refusal criterion still fails. [Analysis review](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-analysis-review.md) [Producer review](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-producer-review.md)
- **P2-27.** Initial M4-12 CPU resume review found duplicate validation history after a stale periodic checkpoint and a shortened first training-loss averaging window after restart. Final model, optimizer and Torch RNG matched in the loss-window check. Fixes are in progress. [Resume review](../experiments/2026-11-14-m4-12-decoder-retrain/results/notes-2026-12-12-resume-review.md)

## [2026-12-12] setup | Close gap 527 as measured

- **P19-09.** Step 3 measured the end-to-end path on 99 published test recordings from one speaker (aggregates cd0552bd, report dea7a2d1). WER was 0.6738. Committed-word precision was 0.5263 over 152 words. Of 16 sentence commits, 0 were exact. The Gaussian-input share was 0.4577, so C3 failed its 0.25 ceiling. The audit verdict was `warn`. P19-16 through P19-20 retain their separate follow-up scopes. [Closure review](../experiments/2026-12-11-gaddy-emg-path/results/notes-2026-12-12-roadmap-closure-review.md)
- **P19-08.** Input preparation passed independent recheck on seven generated CPU cases. Both findings were resolved: local and shared-bank reference phones are reconciled, and malformed source members produce the expected CLI error before publication. Historical provenance and the unregistered v2 study remain pending. [Preparation recheck](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-v2-prepare-cache-review.md)
- **P3-02.** The Collector privacy fixes passed review and 41 checks. The privacy filter now checks exported keys and screens kept personal fields and identifiers. P3-02 remains open for the remaining processor work.

## [2026-12-12] setup | Close governance gap 348 and record focused reviews

- **P9-04 (gap 348 closed).** D-12 approved the six-level governance ladder. Commit 57ab0763 landed December 3. The seven-day objection window expired December 10. The December 12 GitHub check covered all issues and PRs updated since December 3. Only unrelated release #2 appeared. There were no issue or PR comments in the period, no reviews on #2 and no comments on the change commit. All 14 local maturity tests passed with the test file unchanged in the working tree. Hosted maturity run 49044095248 passed. Tests run 49044095383 remained red in the previously recorded CI job families, including all-green (gap 518).
- **P19-05.** Independent review passed the aggregate renderer after fixes. Eighteen focused synthetic CPU cases passed. Contradictory seed and comparison outcomes were rejected before report replacement. Actual study results and a study verdict remain pending. [Renderer review](../experiments/2026-12-11-multi-person-decoder/results/notes-2026-12-12-render-results-review.md)
- **P19-07.** The SQLite checkpoint hard-link fix passed synthetic recheck for the database and sidecars in rollback-journal and WAL modes. The measured T15 CPU audit awaits a quiet RAM window. [Checkpoint review](../experiments/2026-12-10-no-brain-audit/results/notes-2026-12-12-t15-checkpoint-review.md)
- **P3-01.** Experimental gRPC and receiver fan-out passed review. Direct device receivers and the contrib directory are still in progress.
- **P3-02.** The standalone per-user calibration module passed independent recheck on seven synthetic CPU tests. Collector feedback and recalibration wiring is under review. [Calibration review](../experiments/2026-11-16-p5-01-personal/results/notes-2026-12-12-collector-calibration-review.md)
- **P15-103 and P19-01.** The paired counterbalanced producer and compare.py passed independent synthetic review after fixes to identifier privacy and identical-artifact score-band checks. All 31 producer and comparison tests passed. Real reversed-exposure fits, verified paired decisions and source-checked exposure are still needed to distinguish selection effects from transfer failure. [Producer review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-paired-decision-export-review.md) [Comparison review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-counterbalanced-review.md)

## [2026-12-12] setup | Collector rechecks and post-run scoring

- **P3-02.** Ready for owner commit. Both correction-channel isolation fixes passed independent recheck on six generated CPU tests. Only the bound session emitted guard decisions, and closing the channel left the raw branch active. The parser rejected ambiguous receiver prefixes. Subject- and session-bound corrections reached the recalibration gate through the configured embedding entry point.
- **P3-01.** The OpenBCI contrib receiver passed independent recheck after both counter fixes. All 17 focused generated CPU tests passed. Six independent CLI probes covered invalid counters and wrapped Cyton and Daisy counters. Native receiver review and Collector wiring remain in progress.
- **P19-05.** The scorer metric map now documents post-run scoring and report transfer. Synthetic CLI checks covered a sole BUDGET_STOP (M-N/G-N) and a conflicting FAULT marker (No result). Both preserved the summary digest. These checks establish terminal handling only. The study verdict remains pending. [Scorer metric map](../experiments/2026-12-11-multi-person-decoder/results/scorer-metric-map.md).

## [2026-12-12] setup | Collector, selector and installer reviews

- **P3-01.** Ready for owner commit. Independent device receiver recheck passed all 39 focused CPU tests. Native receiver wiring passed review with 106 tests passing and four optional skips (two grpc and two pyarrow). Checks used generated inputs. Hardware and hosted CI were outside the review.
- **P3-03.** The Linux IBus bridge passed independent synthetic review on all 20 checks using the Collector exporter callback. Native IBus, D-Bus and insertion into a real editor remain unverified.
- **P19-01 and P15-103.** Independent synthetic review passed for selector input separation. Each selector received only its assigned packet. Swapping exposures failed the producer check. Real paired fits, curator verification of assignment, independence and session matching, and registration and admission remain open. [Selector review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-selector-inputs-review.md).
- **P17-01.** Hosted run 49029199033 exercised a public KT-sEMG recording and generated LSL sessions on Windows, macOS and Linux. CI installed LSL after app installation. Verification of LSL from the installer alone remains open. Replacement packaging is under review. [Hosted desktop session run](https://github.com/zhangzibo/fidetype/actions/runs/49029199033).
- **P14-37.** The packaged installer still lacks a pretrained decoder. The three-OS desktop session run does not establish decoder inclusion.

## [2026-12-12] setup | macOS bridge and optional LSL packaging

- **P3-03.** Independent review passed for the macOS InputMethodKit bridge after both focus fixes. Twelve generated CPU tests and four independent probes covered focus loss and replacement during activation and insertion. Revoked bindings delivered nothing. A fresh binding delivered one committed prefix to the replacement test client. Native macOS editor delivery remains unverified. The updated Collector guide describes host integration and its verified scope. [Collector guide](../docs/collector.md).
- **P17-01.** Optional LSL packaging passed independent review after the Windows installer added a runtime preflight for the x64 Visual C++ DLL. The base variant is unchanged. The new packaging still needs a hosted three-OS matrix run and a clean Windows image test of refusal when the prerequisite is missing.

## [2026-12-12] setup | Local correction proposal, HID button reports and M4 comparator

- P1-22 status documents reflect Dec 11 Development acceptance and are ready for owner commit. The objection window runs through Dec 15.
- P3-03 passed 62 synthetic Apple HID button tests. Native delivery and the control pointer path remain open.
- P19-08 passed synthetic snapshot and CLI checks. Historical verification and the v2 study remain pending. [Review receipt](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-compare-m4-review.md).

## [2026-12-12] setup | Python local corrections and SDK reference reviews

- P1-01 and P1-22 passed the Python SDK recheck with 58 synthetic tests. TypeScript work continues.
- P8-01 and P8-05 passed T11 review locally. TypeDoc generated 277 pages with 14 documentation warnings. Rustdoc generated 351 pages. Local links passed. Python autodoc and deployment remain open.

## [2026-12-12] setup | Corrections, pointer timing and Python reference reviews

- P1-01 and P1-22 passed 10 TypeScript correction tests across both package entries, including cross-realm byte decoding.
- P3-03 passed 52 synthetic pointer checks. Independent 10 Hz and 50 Hz streams delivered every expected report. Native delivery still needs hardware verification.
- P8-01 and P8-05 passed local review for the interim inspect renderer. Sphinx autodoc, Napoleon and source docstrings remain open.

## [2026-12-12] setup | Independently verified local three-SDK matrix

- P8-01, P8-05, P1-01 and P2-03 remain in progress. The integrated T12 matrix passed independent review. In the independently verified local run, Python, Rust and TypeScript each matched all 358 expected outcomes across six profiles, including expected rejections, with zero skips. Rust and TypeScript each agreed with Python on 358/358. The reviewer checked the rendered matrix against the report and the six manifest rosters. The report identifies the roster but does not pin each vector or SDK binary. Reviewed cross-check report SHA-256 `22df492a46d6579d246c13171659b603337b8a3397e880ea6141109df1171db2`.
- The interim T10 preview now renders all three previously missing method docstrings from adaptive.py. Sphinx autodoc and Napoleon integration is under development.

## [2026-12-12] setup | Aggregate consistency, reference previews and packaging

- P19-08 passed conditional aggregate review. Ordered training labels and historical identity remain unverified. [Review receipt](../experiments/2026-12-10-self-teaching-harm/results/notes-2026-12-12-verify-top1-review.md).
- T10 Sphinx and inspect previews each exposed 349 public anchors. The reviewer verified all 294 and 494 local references respectively.
- P2-06 tracks packaging for the existing C ABI, C# SDK and Kotlin SDK.

## [2026-12-12] setup | CLI reference, local SDK packaging and browser parity workflow

- T13 passed review for root help and 77 command paths after privacy and syntax fixes.
- P2-06 verified the offline Kotlin consumer on Windows x64, .NET 6 native preflight, and 43 pinned source files plus CMake targets for the C packages. Actual .NET 8 and package-manager builds remain pending.
- P2-03 passed static review of the same-checkout comparison workflow. Browser execution of that workflow remains pending.

## [2026-12-12] setup | Local package export and hosted reference routes

- P2-06 verified a Conan 2.35.0 local export against 43/43 pinned files and static NuGet workflow wiring. Package builds remain pending.
- P8-01 and P8-05 verified the committed reference pages and demo code at 1e944799. All 415 checked same-site links resolved. The host still lists FEP-0011 as Draft and returns 404 for the five generated preview routes. [Pages run](https://github.com/zhangzibo/fidetype/actions/runs/49044095277).

## [2026-12-12] setup | Weaker-noise component reviews, preview verifier and benchmark paths

- P15-63 replay, admission and card components passed generated CPU rechecks. The draft pipeline still awaits integration, measured scoring and card issuance.
- P8-01 and P8-05 passed local verifier review against the genuine 358-vector report. Hosted workflow execution remains pending.
- P8-12 portable defaults and examples passed review across six benchmark scripts. Other tracked paths remain open.

## [2026-12-12] setup | Portable path rechecks, draft replay and frontier writeups

- P8-12 passed isolated checks across ten test files and four tools, including synthetic rental speed argument parsing without a home directory.
- P15-63 passed generated pipeline and frozen fluency rechecks. Real replay remains pending.
- P15-12 updated the E1, E2 and E3 result writeups. Index integration is underway.

## [2026-12-12] setup | Frontier index review and generated guard recheck

- P15-12 passed local review for owner commit with all 22 listed dependencies. The indexes cover the E1, E2 and E3 results and the completed FBX power study. Hosted link verification remains pending.
- P15-63 passed 19 generated guard cases and ten independent input-scale substitutions. Real replay remains pending. [Guard review](../experiments/weaker-noise-controls/notes-2026-12-12-guards-review.md).

## [2026-12-12] setup | Integration rechecks, group-test rule and weaker-noise protocol

- The [owner review handoff](progress/owner-review.md) records the integrated P19-16 pass and reconciled Collector and scorer guides.
- P13-25 awaits an eligible group test after the template and checklist update. P8-12 covers portable paper, docs and wiki paths. Historical paths remain open.
- P15-63 passed prospective protocol review and generated input, n-best, decoder and study-driver reviews. No private inputs or measured scoring were involved.

## [2026-12-12] setup | Offer finalizer ready and local preview checks

- P5-62 passed all six criteria for owner commit. The four reviewed blobs match the working tree. [Finalizer review](../experiments/2026-12-07-offer-provider/results/notes-2026-12-12-guard-finalizer-review.md).
- P15-63 word decoding and draft serialization passed synthetic review. Measured replay remains pending.
- P8-01 and P8-05 verified nine more guides, the combined API, CLI and matrix preview, the latest redirect and 279 rule links locally. Hosted publication remains pending.

## [2026-12-12] setup | Review-ready dashboard, site search and draft CLI

- The dashboard now expands to show the 12 review-ready tasks among 61 in progress.
- P8-01 and P8-05 passed local search via direct file and project-subpath navigation. Local recovery checks passed. Hosted verification remains pending.
- P15-63 passed its seven-case generated CLI recheck for draft failure reporting. Measured replay remains pending. [Review receipt](../experiments/weaker-noise-controls/notes-2026-12-12-cli-review.md).

## [2026-12-12] setup | Windows Rust/WASM build and site preview checks

- P2-03 joined the owner review list after independent local Windows debug parity checks. Hosted release-profile and multi-OS evidence remain pending.
- P8-01 passed the five-route and T20 candidate checks. The whole-tree rustdoc link diagnostics remain under review. P8-05 passed the phone layout and 5.37:1 OFFER contrast recheck in both themes. Hosted publication remains pending.

## [2026-12-12] setup | Local owner-preview link check and experimental gRPC wording

- P8-01 verified both checker review hashes. All 1,235 files in the saved preview passed the local check. External targets were listed only. Hosted checks and publication remain pending.
- Corrected the P1-05 table to record experimental same-machine gRPC replay at `5010076e`.

## [2026-12-12] setup | Rust first stream, concept routes and prospective tie decision

- P8-01 passed local Rust quickstart review. A separate 439-file build checked the concepts index and eight guides. The 91-file wording check passed. Hosted verification remains pending.
- Opened D-38 for a common word-LM tie rule before future use in either counterbalanced arm. P19-01 and P15-103 remain in progress. [Decision options](questions/decision-queue.md#decided).

## [2026-12-12] setup | Local SDK binding and counterbalanced selector rechecks

- P1-05 passed generated input validation and reader wake-up checks for the experimental in-process SDK binding. Standard adoption remains open.
- P19-01 and P15-103 passed generated selector and candidate-evidence rechecks for error precedence and private diagnostics. Real eligibility and D-38 remain open. [Fit review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-fit-review.md) and [candidate-evidence review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-candidate-evidence-review.md).

## [2026-12-12] setup | Curator runner and T16 local guide reviews

- P19-01 and P15-103 passed the synthetic curator-runner recheck for procedure substitution and private CLI diagnostics. D-38 and study eligibility remain open. [Runner review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-run-counterbalanced-review.md).
- P8-01 verified seven rendered guides, a generated decoder adapter and certified-prefix display in loopback Edge. LSL and BrainFlow checks covered navigation. P300 and demo/TypeScript tutorial checks covered links and source. Hosted verification remains pending.

## [2026-12-12] setup | Corrected the registered Collector soak status

- The 15:29 PST handoff established that epoch 1 was interrupted after 3,721/8,640 pairs. Its lifetime memory peak and terminal 24-hour verdict remain unavailable. P3-11 and gap 114 stay in progress.
- The operator recheck passed 27 synthetic tests. No recovery or new run was launched. [Read-only inspection and recovery](../experiments/2026-12-07-collector-soak/results.md).

## [2026-12-12] setup | SDK text forwarding, native guide examples and assessment scoring

- P3-03 passed the replay and loopback Edge checks for certified text. P1-22 passed ten explicit correction tests on the shared public exports.
- P8-01 passed three generated Windows tests for the rendered LSL and BrainFlow examples. Physical-board and hosted checks remain open.
- P19-01 and P15-103 verified the frozen-export scorer with generated evidence. Guard capture, real eligibility, D-38 and measured comparison remain open. [Review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-assessment-review.md).

## [2026-12-12] setup | Generated editor lifecycle and guard-capture rechecks

- P3-03 passed 28 generated InputMethodKit checks and 23 Windows-safe IBus harness checks. Both Linux opt-in cases skipped. Native macOS and Linux delivery remain pending.
- P19-01 and P15-103 verified guard capture on generated inputs with 15 tests and 432 independent comparisons against frozen scoring behavior. Measured capture and the study remain pending. [Capture review](../experiments/2026-12-07-precision-transfer/notes-2026-12-12-capture-review.md).

## [2026-12-12] query | Implementation batch repair verification

The initial and repair receipts account for 176 distinct passing pytest cases and nine offline LSL checks. The repair resolved the local-model fixture and pageable-bench mock failures. The VM-only shortcut transition and separate SDK preview verification remain outstanding. No task advanced to owner review. [Batch results and remaining gates](progress/engineering-batch.md#december-12-validation-receipt).

## [2026-12-12] query | Local archive and limited projection

The verified archive and limited projection bring the batch to 187 distinct passing pytest cases (176 + 5 + 6), plus four Node search and nine PowerShell LSL checks. The M4-13 personal comparison awaits a fix and is excluded. All three companion guides are reconciled. The D-27 follow-up leaves the alternative projection contract open and real preparation paused. [Batch receipt](progress/engineering-batch.md#december-12-validation-receipt).

## [2026-12-12] query | Owner credit wrap-up

P15-19 records 87 generated adapter passes. The measured criteria remain open. At the owner's request, Codex stops after this records pass to conserve credits. Claude's GPU job is separate. All edits remain unstaged, with no commit or push. [Final counts and review scope](progress/engineering-batch.md#p15-19-final-adapter-verification).

## [2026-12-12] query | Related work and tooling review wrap

M3-03 meets its local positioning criterion and awaits owner commit. Of 61 in-progress tasks, 14 are ready and 47 remain on the engineering checklist. Three tools and tests/test_hub_cli.py passed static review after the cache propagation correction in tools/data/queue_after.ps1. Three stub cache checks and one focused test passed. The tracked inventory fell from 609 files and 1,575 matching lines to 605 files and 1,571 matching lines. P8-12 remains open. The [wiki index](index.md) links the new source pages and four scope reviews. Codex is paused at the owner’s request. Claude’s GPU work remains separate.

## [2026-12-12] query | Owner integration and local closures

The owner integrated the SDK and Collector (7e78b939), experiments and papers (4e875484), and benchmark, site, CI and docs (3042b6eb). The parent includes the reviewed wiki sources and frontier indexes with these records. Thirteen of the fourteen reviewed tasks meet their local criteria. P1-22 stays in progress through the Dec 15 objection window. The tracker now has 48 in progress and zero ready flags. The owner reported nine passing path tests and passing hygiene and wording checks. Hosted CI is unverified for this integration. Claude’s live budget is excluded. Automatic work stays paused. The parent handles Git publication. [Item receipts](progress/owner-review.md).

## [2026-12-13] ingest | Brain error and surprise signals, Hasson-lab ECoG language papers, inner speech, three niche datasets

- New source pages: [Goldstein et al. 2022](sources/goldstein-2022-shared-computational-principles.md), [Goldstein et al. 2025](sources/goldstein-2025-conversation-embedding.md), [Zada et al. 2025](sources/zada-2025-podcast-ecog.md), [Kunz et al. 2025](sources/kunz-2025-inner-speech.md). All read in full text (Kunz: Europe PMC author manuscript).
- [Hou et al. 2025](sources/hou-error-encoding.md) moved from abstract level to full text: per-task trial counts and accuracies, the online numbers (79.5 %, 76.5 % of errors at 8.5 % false positives), two internal contradictions noted (300–550 vs 300–450 ms window; 86 % vs 90 % headline).
- New concept [error-related potentials](concepts/error-related-potentials.md) from Chavarriaga 2014, Schmidt 2012, Spüler 2015, Milekovic 2013 and Hou 2025, with our take on using the user's error response to catch decoder- or LLM-invented words.
- New entity pages: [Podcast ECoG dataset](entities/podcast-ecog-dataset.md) (CC0, 15.51 GB as hosted, not the 6.05 GB of the snapshot size field; download started outside the repo), [MEG-MASC](entities/meg-masc-dataset.md) (CC0, 107.31 GB) and [Nieuwland 2018](entities/nieuwland-2018-dataset.md) (CC BY 4.0, 127.17 GB). The last two were not downloaded: both are over the 50 GB limit of the owner's approval.
- Cross-links added in the E2 and E3 write-ups, brain foundation model, Meta FAIR Brain & AI, NeuralBench, Dryad intracortical datasets and Brosler et al. 2026. Raw sources and dataset rows: [`references/README.md`](../references/README.md).

## [2026-12-15] lint | D-42 Codex breadth checks
- Closed P14-117 (gap 411) after three independent Edge checks on `eae5caa7`. Keyboard focus was visible in both themes. With 128 cards, the scroll fix preserved the focused draft and caret. Both cancel and confirm worked in the native clear dialog. Manual assistive testing remains separate.
- Closed P14-86 (gap 367) in `39574758`. All 28 focused tests passed. Review found a missed `py.typed` check. After the fix, re-review passed on 340 entries and negative probes for missing files, sections, anchors and `py.typed`.
- Closed P2-04 for the existing `@fidetype/sdk` 0.1.0 WebSocket client (`e1de346d`, version handling `ae1821ec`, replay forwarding `7e78b939`). Nine focused tests passed and local Edge replay delivered five decisions in order. Publication is separate.
- P8-12 (gap 457) remains open. Seven historical tests now use portable paths in `eae5caa7`. Five isolated guard cases passed and independent review accepted the fixes. Hosted CI on main is pending.

## [2026-12-15] lint | D-42 typing feedback, leaderboard and platform checks
- Closed P14-112 (gap 402) in `6bc87c64`. After whitespace normalization, changes to case or punctuation within committed text count as wrong. Edits beyond a committed prefix do not count. Tests had 26 passes and 3 platform skips. Independent review passed both sets of checks (6 and 4).
- Closed P6-03 in `6bc87c64`. The leaderboard has 57 entries across seven current tracks with baselines and three legacy tracks. Six broken download links were fixed without numeric changes. Six tests and the local 447-file build passed. Review covered 18 links and 10 track pages.
- Closed P2-43 (gap 329) on `4f7e5d80`. Hosted run 49658643111, job 152950956237 (`typing-wcag`), used Ubuntu 26.04 and Node 24.22.3. The headless typing and WCAG tests both passed, with 0 skipped and 38 deselected. Both required flags were enabled in the existing workflow.
- P2-63 (gap 446) remains in progress at `5b59787d`. Static review and 17 local Windows tests passed. Three config IDs matched under two NumPy configurations. Hosted results on Windows, Linux and macOS are pending.
- Closed P5-55 (gap 346) in `25e224cc`. Python export and the Python and Rust loaders reject explicitly disabled portable guards. Review caught a missing check in the Python frozen loader. The fix preserves legacy files that omit the flag. All 84 CPU checks, 33 Rust tests and 482 golden decisions passed. Independent re-review passed 66 checks and additional probes.
- P3-03 remains in progress at `0ca84da5`. The macOS adapter requires consent for the focused widget. Review found a duplicate binding. After the fix, 53 generated CPU cases passed and independent review passed 41 checks and additional probes. Native macOS and other platform evidence is pending.

## [2026-12-15] lint | D-42 desktop sessions, Windows startup, proposals and site checks
- Closed P17-01 under the original criteria. Run 49663792603 on `eae5caa7` passed Windows 152969261215, Linux 152969260196 and macOS 152969260768. Each job checked bundled LSL location, license and runtime. Generated LSL yielded OFFER, COMMIT, ABSTAIN, COMMIT. Public replay yielded three decisions. Corrections persisted. The guard loader changed later. At `a6a4d05a`, one local accessibility test ran without skips and passed keyboard, switch, labels and withheld-text isolation. P14-37 still needs the missing-runtime VM check.
- P2-45 remains open. Run 46593810157, job 142457867961, failed reading `sup.json` at startup. The test retry in `2da98403` passed two focused checks and ten independent probes. Ten clean Windows CI runs preceded the change. Ten post-change runs are pending.
- P8-12 remains open. Syntax checks covered 58 portable references in 12 historical README guides at `a6a4d05a`.
- Indexed the independently reviewed [FEP-0013 draft](proposals/0013-commit-extent.md) in `a6a4d05a`. P1-17 and P1-26 follow D-18 option A. D-43 asks for a proposal-only PR and a separate RC5 implementation PR after acceptance. No normative changes.
- P8-01 and P8-05 remain open. Hosted checks covered 405 HTML pages, 1,746 unique targets, 1,398 valid search entries, 279 rule redirects and playback pause and reset. Five generated references were absent. Locally, `18c52a0e` added navigation and search for 46 archived v0.1 sections and preserved 447 routes and 279 shortcuts. Seven Node tests, six Python tests and review passed. D-44 asks about combined delivery after review. Automatic Pages delivery from main remains unchanged.
- P2-51 (gap 370) remains open. Commit `b20cad31` added the required `typecheck` CI job. Seven regression tests passed locally. Pinned mypy matched all 855 existing diagnostics. Strict TypeScript checks passed for browser and Node targets. Review fixes for shifted line numbers and checker output passed recheck. Hosted CI on main is pending.
- P8-01 and P8-05 remain open. Commit `8c090e7a` added a combined Pages build that defaults to off. Only the owner setting `FIDETYPE_PAGES_SDK_REFERENCE` to `true` enables it. The variable remains unset. Local checks passed (23 tests and 15 subtests). Review confirmed that all 447 ordinary paths were preserved and all five omission cases were rejected. Hosted CI is pending. D-44 remains open.
- Closed P14-136 (gap 463). In `bc5b7704`, `chose_offer` retains `medium` reliability under D-19. Selecting an offer is an explicit action, but limited alternatives can hide errors when a user picks a near match. The guide documents `--min-reliability high` to exclude choices. Calibration policy is unchanged. Four focused tests, ten independent tests and a six-record probe passed.
- P2-01 remains in progress. Commit `bc5b7704` added 58 generated Python semantic convention keys. Generator parity and 332 uses in vectors were verified. After the YAML workflow coverage fix, 129 local tests passed with no skips. Both SDK guide examples passed (stream round trip and semantic convention keys). Hosted CI verification and the full Python SDK 1.0 requirements remain open.

## [2026-12-15] lint | Standards and privacy guide
- Closed P8-20 (gap 531) in `e683356b`. Independent review checked 11 official primary sources and the technical and legal distinctions. All 17 links, the 448-file local site build and wording checks passed. The guide recommends defaults without legal assurance. No outreach occurred.
- P8-18 and P2-56 are in progress. D-43 and D-44 remain open.

## [2026-12-15] lint | Manual runbook, action pins and public wording
- P2-54 closed. Independent review passed the manual runbook criterion in `d00311dc`. Both jobs remain queue-only. The nosync2 stress test is blocked until it supports pausing. For the convolution benchmark, monitor the detached child and recover elapsed time on restart.
- P2-56 remains open. Commit `ac0959bb` pins 104 external action references by full SHA, including 92 changed references. Independent review verified all 16 mappings. Twelve assertion tests passed after the YAML flow syntax fix. Hosted CI is pending.
- P8-12 remains open. In `597b1b1b`, path cleanup in four historical utilities passed tests. Other historical paths still need review.
- P8-18 remains open. Decision on 2026-12-15. Extend wording checks to maintained public content, including charts and 404 pages. Commit `597b1b1b` removed the demo ID label. Nine tests passed and the local check covered 141 files. Hosted CI is pending.
- Closed P8-19 (gap 503). The 2026-12-15 decision in `9bd8993c` retains stable machine identifiers and uses readable display labels. Renaming identifiers could break rescore comparisons, history and saved links. All 57 leaderboard entries were verified. [Decision note](progress/leaderboard-identifiers.md).
- Closed P2-50 (gap 336). Commit `9bd8993c` documents one writer per shared file and a standalone precommit check in `tools/session/README.md`. The check reports lines changed since review. Twelve tests and independent probes passed.
- P8-18 remains open. Commit `9bd8993c` extended visible label checks to experiment names. Eleven tests passed and 141 files were clean. Eight labels improved, 65 targets stayed unchanged and all 36 devices were reproduced. Hosted CI is pending.

## [2026-12-15] lint | Shard weights, control labels, launch drafts and signal evidence
- P2-59 closed. Commit `2743bd2c` gives all 254 test files weights and warns when a file lacks one. Six tests and 30 probes passed, including the missing-weight warning.
- P2-58 closed. Commit `3191b61f` uses 246 macOS file timings from run 49664006505, job 152971522278, and eight fallback weights. The maximum to minimum shard load ratio fell from 1.345 to 1.014 on replay of run 49663792696 and from 1.304 to 1.090 on run 49478254502. Both met the 1.10 target. These ratios compare sums of file timings. Wall-clock performance was not measured. Ten review tests passed.
- P1-24 closed. The dated note in `docs/stream-compatibility.md` (`3191b61f`) directs readers to RC4 section 7.4.3. The optional `control.id` string may repeat. Accepted FEPs remain historical records. FEP-0005 is formally Draft. Vectors C27 through C29 were checked.
- P10-01 closed. Commit `3191b61f` contains six draft posts and seven contact notes. All seven links were checked. No outreach occurred. The owner decides whether to send or publish.
- P4-47 remains open. Commit `3191b61f` corrected `docs/signal-processing.md`. Neither the KT-sEMG dataset description nor the paper abstract establishes the voltage unit. The loader preserves the stored scale. Confirmation of the unit or a documented conversion is still required.
- P4-23 remains open. Work started on the two-host LSL hypothesis harness. Decision parity, zero faults and paced real-stream latency measurements on two hosts remain unverified.
- P4-24 remains open. Work started on the LSL frames harness. Real frame streams must still demonstrate decision parity with both the in-process and batch routes and zero faults.

## [2026-12-15] lint | macOS capacity policy, Ubuntu timing replay and worktree cleanup
- Closed P2-60 and P2-75 (gaps 415 and 481) in `8bd466bb`. The [manual fallback](../CONTRIBUTING.md#macos-runner-shortages-2026-12-15) requires confirmed runner unavailability and the exact tested revision. Allow at most one retry per affected macOS leg and two requests per SHA. Keep the original red result. Missing results block CI. The exact release commit must pass the full suite.
- P2-57 remains open. Commit `8bd466bb` uses median hosted Ubuntu timings from 24 jobs for 246 files plus eight fallback weights. Eleven tests passed. Review checked 508 generated cases per OS covering 254 files. Held-out replay projected a median critical path of 898.0 seconds versus 1014.2 seconds previously. The final table had a worst historical max/min ratio of 1.103. Hosted runtime improvement remains unverified.
- P2-55 is blocked. Windows denied `git worktree prune` on nine stale metadata-only directories. The old `ORIG_HEAD` values were already ancestors. Both current checkouts remain intact. No manual deletion occurred. Await an owner maintenance window for a normal prune and verification.
- P4-23 remains open. In `4b2326f9`, 23 synthetic tests passed. Both CLI roles ran through 816 simulated paced trials with no faults. The harness recovered the injected 12 ms delay. Actual two-host latency remains unmeasured.
- P4-24 remains open. In `16bbf8d7`, 37 generated tests passed after fixes to fault serialization and strict completion checks on timeout. Transport, in-process and batch decisions matched across 816 synthetic trials. The tests recorded 1,632 inlet closures. Real-stream parity remains unverified.
- P8-12 remains open. Commit `4b2326f9` made paths portable in three historical analysis scripts without changing formulas. All 15 tests and independent review passed. Other historical paths still need review.
- These checks used no real data, devices, network or GPU.

## [2026-12-15] lint | Ganglion sample indices and benchmark proposals
- Closed P4-20 (gap 168). Commit `26e7a77d` checks Ganglion sample indices against the [OpenBCI GUI packet tracker](https://github.com/OpenBCI/OpenBCI_GUI/blob/master/OpenBCI_GUI/PacketLossTracker.pde#L219-L265). The firmware and accelerometer settings determine the sequence, so callers must specify the mode. A gap of one or more whole cycles is indistinguishable from continuity. Independent verification passed 28 synthetic tests and 80,200 transitions. No real recording was used.
- P6-07 (gap 30). The offline aggregate coverage comparator in `c23df50d` passed 41 synthetic tests. Independent CLI review covered all seven supported tracks. D-45 awaits the owner. Ranking policy and existing eligibility are unchanged.
- P6-11 (gap 174). Awaiting the owner decision on D-46. The proposal warns about identical text on distinct trials where repetition is intentional and separates unseen-text evaluation. Existing eligibility is unchanged.
- P4-24 (gap 187) remains open. Commit `c821f9e2` passed 78 synthetic cases after review fixes for checking the pinned configuration and closing partially opened inlets. Real-stream parity remains unverified.
- P2-06 remains open. In `12495299`, a fresh offline Release build and a relocated C consumer passed ABI and generated-frame checks. Eight tests and four independent checks passed. The new vcpkg and Conan CI workflow passed 19 offline checks and seven independent checks. Hosted package manager runs are pending. Hosted run 49680905653 passed the separate local NuGet consumer check.

## [2026-12-15] lint | Local signal documentation, retry checks and hosted site failure
- P8-12 remains open. Local unpushed commit `ea419951` made 14 paths portable across seven analysis modules. Five tests and an AST review passed. Other historical paths remain open.
- P4-41 closed locally. Local unpushed commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates give a mean flag rate of 13.37% with the wrong notch and 0.13% with the matched notch across three equally weighted KT-sEMG runs. The runs had no independent fault labels.
- P4-42 closed locally. Local unpushed commit `f2c7966e` meets the documentation criterion in `docs/signal-processing.md`. Verified committed aggregates show a robust bulk scale of 0.62 on the Mendeley file versus the Gaussian reference of 1. The median output standard deviation was 1.10.
- P4-43 remains open. The unstaged clamp comparison passed 16 synthetic tests and review of paired flags. Real evidence of the effect on flags or decoder output and a clamp decision remain open.
- P2-24 remains open. The unstaged P14-65 retry race fix passed 16 tests and 12 independent probes. Automatic review rejected the local commit citing a prior Git hold. Git writes remain on hold. The onset fit cache remains frozen under P4-12.
- P18-10 remains open. Unresolved. Hosted run 49674783070, job 153008256675, reported exit 3 at `tests/test_site_how_to.py:117` on `6bc87c64`. This is the first observation here. The introducing commit is unknown.
- P13-30 remains open. The official metadata for Dryad file 4150350, version 374060, matches the recorded size and SHA-256. The registry, documentation and test changes passed two tests and independent review. They remain uncommitted.
- P14-129 remains open. Uncommitted checks prevent silent and explicit accepts from gaining reliability through false labels at export and downstream. Opt-in requires a literal boolean true. All 70 focused checks and independent recheck passed. These checks cannot authenticate coordinated changes. D-19 still disables audit unlock pending P14-126.
- P2-18 remains open. The uncommitted mock gfx1101 probe passed 18 synthetic tests and 14 independent checks. Real hardware verification and the Toronto wrapper remain open.
- P2-27 remains open. Three F3 trainers passed fresh-process resume tests on synthetic inputs. Independent recheck of random number generator state passed. The changes remain uncommitted. M4-13 remains frozen. CG and E2 passed independent cold reviews of fresh-process restart tests with CPU PyTorch. CG used generated FB fixtures and E2 used generated frozen-arm fixtures.
- P18-10 remains open. Uncommitted fixes address the ACK closure race and guard against invalid welcome and ACK messages. All 58 focused checks and both independent sets (33 and 12) passed locally. The WebSocket typing fix passed 672 independent comparisons. Isolated mypy reported zero new and zero stale diagnostics against the 855-entry baseline. Hosted verification remains open.
- P4-33 remains open. The uncommitted update to docs/signal-processing.md clarifies the sensor geometry needed for spatial separation and the causal limits of windowed tSSS. Public MEG data testing remains pending.
- P13-29 remains open. Work on per-file SHA-256 tooling for emg2qwerty is underway. No actual dataset files were processed or verified.

## [2026-12-15] lint | Local packaging, locked sync and checksum verification
- P2-06 remains open. Hosted Local C packages run 49686313744 at `206604b7` built both vcpkg and Conan packages and ran their installed consumers. The unstaged `local-maven.yml` passed independent static review. All 12 pin tests and the local Windows consumer passed. The official ZIP pins were verified. Hosted Maven remains pending.
- P18-10 remains open. MNE Raw replay failed before tests during locked dependency sync (run 49686313547, job 153048410193, `206604b7`). The `arrow` and `grpc` extras added in `1b1d0b8d` are missing from `uv.lock`. The failure remains open. Keep locked sync enabled. The owner has ruled out running uv.
- P13-29 remains open. The opt-in generator for per-file checksums from a verified archive passed 24 synthetic checks and independent verification. The manifest from the actual emg2qwerty archive remains pending.
- P2-10 remains open. The 2026-12-15 PyPI check found no `cp315` wheel for h5py 3.16.0. Python 3.15 CI still awaits that external dependency.
- Git writes remain on hold. No items closed.

## [2026-12-15] lint | Local typing server and paired replay checks
- P14-131 remains in progress and uncommitted. The real typing server used a BrainFlow synthetic board and a generated decoder. HTTP answers produced two sure links and one missed wrong commit. The gate refused calibration. Five author runs and three independent runs passed. The CI step fails on missing or skipped tests. Hosted Linux remains unverified.
- P6-17 remains in progress and uncommitted. The paired raw-window replay CLI passed review for both generated and pinned offline routes. Eight focused tests and independent percentile and resampling checks passed. Decision time excludes acquisition and OS typing. No real measurements were collected.
- P8-12 remains open. Personal home paths in the progress records now use the portable `<user>` placeholder. Historical files elsewhere still need review. Links, hashes and numerical results were preserved.

## [2026-12-15] lint | Local CPU restart checks and portable script paths
- P2-27 remains open. Fresh-process CPU restart tests passed independent review for the P11-01 generic trainer, E1 text, P15-33 strong augmentation and A1. New A1 checkpoints preserve the Torch RNG state. On a generated fixture, the resumed epoch-2 loss matched the uninterrupted loss of 1.317937. Legacy resume gave 3.053721. Old checkpoints emit a warning and retain prior behavior. All 23 tests passed. An independent recheck confirmed restoration of test RNG and backend settings. Historical results are unchanged. Hardware remains unverified and M4-13 remains frozen.
- P8-12 remains open. Four audit and reader scripts now use portable paths in 15 more places. Five tests passed. Independent review confirmed the syntax comparisons. Other historical paths still need review.

## [2026-12-15] lint | GEN-7 readers, type checks and browser timeouts
- P1-01. Under GEN-7, Python, Rust and TypeScript event readers stop at the first end, reject invalid prefixes and honor header resets. Single-stream validators still reject multiple streams by design. Nine Rust and 14 TypeScript focused tests passed. The mixed UTF-8 fix passed re-review.
- P2-01. The Python GEN-7 reader stops at the first end, rejects invalid prefixes and honors header resets. For JSONL files and stdin, `nts-conform check` separates streams before the first end and reports each independently. Checks passed across 24 focused tests, 36 kit cases and 162 report comparisons, plus independent rechecks. Standalone checks return structured failure reports for malformed profile values. Unknown profile strings fail when the version is omitted or set to 0.1 or 1.0. Newer minor versions ignore unknown strings without crediting profile coverage. Independent review passed 72 malformed-value comparisons and 144 enum comparisons.
- P2-51. One annotation fix reduced the local mypy baseline from 855 to 854 known diagnostics, with zero new or stale entries. Hosted verification is pending.
- P18-10. Main run 49676233515 on `2da98403` timed out on Ubuntu desktop keyboard and Windows local voice correction tests. The browser navigation fix preserved the original assertions. Three local browser tests and two independent checks passed. Hosted verification remains pending.

## [2026-12-15] lint | Hosted SDK and wording checks and combined patch history
- P2-51 closed. Main run 49683988302 at `e9f94158` includes `b20cad31`. Job 153060187203 passed Python type checking against 855 known diagnostics (step 5) and strict browser and Node TypeScript checks (step 6). A separate uncommitted annotation fix leaves 854 locally with zero new or stale diagnostics. The hosted result covers 855.
- P2-63 closed. Main run 49676776452 at `a6a4d05a` includes `5b59787d`. Python 3.13 passed the same three generated dataset ID assertions on Ubuntu (153020256509, step 5), Windows (153020256534, step 5) and macOS (153020256278, step 9). No skip was reported for `test_trust_user_check.py`. Other datasets remain unverified.
- P8-18 closed. The 2026-12-15 decision extends checks to maintained public wording, including charts, 404 pages and experiment labels. Main run 49683988302 at `e9f94158` includes `597b1b1b` and `9bd8993c`. Hygiene job 153040427812 passed the wording check at step 8. The two guides replaced M4-13 and D-02 with descriptions. Only RC4 Appendix C.2 names G-2, G-3, G-4, G-12 and G-13 in the spec README and G-1 in the Rust README are exceptions for these hits.
- P2-53 remains open. All five patch effects landed by `f62d1605`. Three later main runs passed the combined suite (46989812159, 46992296364 and 46998832807). The required pre-landing branch run remains unverified. D-47 awaits the owner.
- P1-05 remains open. Four in-process and eight gRPC probes passed locally. The SDK guide clarifies the experimental bindings. Formal standardization remains open.

## [2026-12-15] lint | Hosted action pins and measured Ubuntu shard times
- P2-56 closed. Commit `ac0959bb` pins all 104 external action references by full SHA, with 92 changes and 16 independently verified mappings. All 12 local pin tests passed. Main run 49682670237 at `73ebdfc7` includes the change and completed successfully with 39 of 39 jobs passing.
- P2-57 closed. The slowest Ubuntu pytest job fell from 979 s in run 49676776452 (`a6a4d05a`) to 753 s in run 49683988302 (`e9f94158`, including `8bd466bb`). All six candidate jobs passed. The reduction was 226 s (23.1%). File inventories and case counts showed no unexplained loss. Two individual shards slowed. This single comparison spans other changes and runner variability. It cannot establish causation, a sustained gain or whole-workflow speedup.
- P2-45 remains open. Two of ten full green post-fix Windows runs are confirmed (49676776452 and 49682670237). Eight more are needed. Count runs, not shards.
- P2-53 remains open. Policy review passed. D-47 remains open pending the owner decision on retrospective evidence. The pre-landing receipt remains unverified.
- P3-03 remains open. The manual-only Linux IBus workflow passed local review. Native execution remains unverified.

## [2026-12-15] lint | Windows run count, browser timeouts and local reviews
- P2-45. 7/10 successful main runs after 2da98403 are confirmed, each with eight passing Windows jobs (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315). Three more runs are needed.
- P3-03. After the target continuity fix, the dedicated Android emulator runner and windowless macOS test passed independent review. Only generated and static Windows checks ran. Native execution remains pending.
- P8-12. Review confirmed removal of three more home paths from two historical stream scripts. Other historical paths remain open.
- P18-10. Windows keyboard and preview timeouts also appeared in runs 49683988302 and 49678071694. The pending shared helper change covers these cases. Hosted verification is outstanding.

## [2026-12-15] setup | Owner lifted the Git hold and the orchestrator published nine reviewed commits
- Verified main and origin/main at `2a5ad626` after `206604b7`. Earlier uncommitted status notes describe the state before publication.
- `ea419951` made analysis paths portable. `f2c7966e` documented weak-mains detection and robust scaling limits.
- `a0fe7b60` updated SDK readers and profile validation. The 854-entry mypy baseline is now committed. The earlier hosted evidence covered 855.
- `6bcc8bbc` closed P14-129 (gap 438) through the dated rationale for a descriptive audit bound and P14-131 (gap 440) through the real server and synthetic board test. Hosted verification remains separate.
- `73316973` added native editor checks and Maven packaging. `6eff744a` updated restart and save handling.
- `dfc482dc` closed P13-30 (gap 356) with matching Dryad and local archive metadata. It also added replay and clamp tools. `9afb7092` removed more personal home paths.
- `2a5ad626` recorded the pre-landing evidence requirement. D-47 remains open and P2-53 remains externally blocked.

## [2026-12-15] lint | Nine commits published to main (43187adf..a0ce18d0) and hosted checks
- Automatic approval review blocked publication of the seven records after `a0ce18d0`, citing earlier no-write instructions. The owner later lifted the hold. Commit 90b1ec92 published the records.
- P1-01 and P2-01 remain open. Local Python, TypeScript and Rust fixes for full-width sparse rows in files and streams passed review after corrections to precision, header isolation and mixed rows. Rust uses a conservative fallback for ambiguous rows in caller-built raw streams. The fixes reached main in 3c7fa58a. Broader criteria remain open.
- P1-01 and P2-01. Local rechecks passed for malformed decision profiles in Rust and TypeScript (`db70d749`), sparse rest mass (`0f97e804`) and HYP-5 writers (`c6fcd70c`) after fixes for all-rest input, integer handling and TypeScript serialization.
- P3-03. Windows consent and deactivation changes in `e240e654` passed the native windowless check. A standard editor test remains pending.
- P8-12. Local review passed for 13 portable paths across three historical analysis scripts in `c2ae4871`. Commit `e73cc8b1` resolves offer-control recheck paths from the configured data root.
- P2-06. The readiness guide in `f1455f00` distinguishes package checks from registry publication. Hosted run 49706552207 at `2a5ad626` passed both Maven package consumer builds. The remaining non-primary registry publication flows are unimplemented and unauthorized.
- P14-131. Hosted Linux job 153116699627 passed the live server check.
- P18-10. Main run 49706552283 failed Rust parity (153116699788), TypeScript parity (153116699609) and two Windows jobs (153116700068 and 153116700240). The exact failing parity mutant was reproduced and the fix in `db70d749` passed local rechecks. Commit `d6524074` waits for browser readiness before sending live previews. One local headless test passed. Both parity checks passed at `f1455f00` in run 49709061909 (jobs 153126576560 and 153126576729). Hosted verification of the browser fix remains pending.
- P12-09 (gap 530) is in progress. Commit `a0ce18d0` adds a draft, an offline scorer, a nonnormative action provenance note and a guide. Independent synthetic checks passed. Only listing metadata was verified on PhysioNet. No registration, real-data run or empirical result.

## [2026-12-15] lint | SDK publication and Windows CI evidence
- The owner revoked all prior holds. All 23 reviewed files are on GitHub main in 3c7fa58a (SDK) and 90b1ec92 (records). P1-01 and P2-01 remain open.
- The initial P2-45 count included eight fully green workflows through 49709061909. The later review counts Windows CI results independently.
- P18-10 (gap 518) remains open. Main run 49710412811 at a0ce18d0 failed in job 153134188545. The WebSocket pipeline test reported a producer error at tests/test_collector_pipeline.py:408 (expected producer_errors == []).
- No new closures. The dashboard still shows 665/842 countable tasks done.

## [2026-12-15] lint | P2-45 Windows CI gate and publication status
- P2-45 and gap 331 closed locally. 10 Windows CI runs show no failure. All eight Windows pytest jobs passed in each of ten main runs descended from 2da98403. Eight workflows passed in full (49676776452, 49678308514, 49679235068, 49680905930, 49681461138, 49682670237, 49686313315, 49709061909). Both additional runs included test_gpu_queue.py on both Python versions. Run 49677680126 at 18c52a0e recorded 11.6/10.9 s (macOS cancelled). Run 49706925550 at 43187adf recorded 12.1/14.7 s (Rust and TypeScript parity failed). This count makes no claim of ten consecutive runs or ten fully green workflows.
- P2-01 remains open. Commit 4f957afd reached main. Python, Rust and TypeScript writers reject frame times that collide after rounding to nine decimal places. Python also rejects invalid signal-quality units. Python and TypeScript guard against reentrant frame writes from callbacks. Independent review passed after the TypeScript reentry finding was fixed.
- P18-10 (gap 518) remains open pending hosted verification. The WebSocket fix for delayed cumulative acknowledgements was pushed in aefd27d5. Hosted run 49717439494 was queued at the last check. The records shipped in c29eb853. The earlier 23-file SDK and records batch is already on GitHub main (3c7fa58a and 90b1ec92).
- Dashboard totals are 666/842 countable tasks done.
- P3-03 remains open. The macOS input controller now revokes the old field before client lookup can trigger a callback. Review and 45 local tests passed. Native macOS verification remains pending.
- P8-12 remains open. The historical path fixes in `retro_check.py` and `analyse.py` passed one generated test and static cold review.
- Automatic approval review initially rejected both pushes. Both fixes later reached main in 30932858 and c90ea9a9.
- The Nov 8 beam path identified here was fixed in cb91c50a.
- Rust and TypeScript parity passed in runs 49714741696 and 49714778388. Both full workflows remain pending.

## [2026-12-16] lint | R-83 macOS callback, historical paths and type checking

- P3-03 remains open. 30932858 revokes macOS field consent before client lookup can trigger a callback. Independent review and 45 local checks passed. Native macOS gates remain pending.
- P8-12 remains open. Reviewed path fixes reached main in c90ea9a9 (overlap and commit analyses), 49d3193f (seven Nov 12-14 analyses) and cb91c50a (beam retuning and word offers). The two Nov 8 runners and their test were recovered from files filled with NUL bytes. Recheck passed for unset, empty, tilde and absolute roots after the fallback fix. At fc486dc2 the home-path matcher found 544 tracked files with 1,263 matching lines and none in src/fidetype or sdk. Preserve results and provenance in 181 reports and logs, 58 configurations and 95 protocols (691 lines total). The incremental CI guard leaves historical matches in place.
- P18-10 remains open. After run 49718191652 failed type checking, fc486dc2 separated NumPy and Python maxima in frame normalization. The independent pinned checker found 853 diagnostics against 853 recorded. GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## [2026-12-16] lint | R-84 crash dumps, replay paths and Python frame precision

- P2-32 and gap 295 closed in c40ff8ee. Windows saved a minidump after the Dec 15 crash. The page file and dump settings passed inspection. Windows Error Reporting named rtwlane613. Earlier crashes remain unexplained.
- P8-12 remains open. e975406a replaced 13 hard-coded paths in six personal replay and benchmark scripts. Independent review and four tests passed for unset, empty, tilde and absolute data roots.
- P2-01 remains open. 2c5eabb8 keeps Python StreamWriter frames normalized after JSON rounding and float32 conversion. Independent review, 35 focused tests and 200 generated boundary frames passed.

## [2026-12-16] lint | R-85 writer precision and collector replay paths

- P1-01 remains open. In 5d4b6837 the Rust and TypeScript writers preserve normalization through JSON rounding and float32 conversion. Review found that scaling finite scores could overflow. Both writers now keep the original score in that case. Independent review passed after the fix. All 90 Rust tests, the no_std check, and TypeScript builds and tests passed locally. Python, Rust and TypeScript produced identical parsed values for the extreme-score sample.
- P8-12 remains open. In 98ea3363 four scripts now use the configured data root for collector replay, learned confidence, prefix commits and streaming prefixes. Independent review confirmed that path suffixes and pins stayed intact. Four generated tests passed for unset, empty, tilde and absolute roots.
- GitHub typecheck passed on fc486dc2 in run 49944117904 (job 153949252687, 35 seconds). P18-10 remains open for the broader CI criteria.

## [2026-12-16] lint | R-86 SDK writer callbacks, IDs and JSONL export

- Commit 84ce7591 shipped ten SDK fixes in one batch.
- P1-01 remains open. Python, Rust and TypeScript now skip used hypothesis IDs, including IDs from raw events. Rust and TypeScript validate signal-quality units. Python and TypeScript release IDs when delivery fails and guard against terminal callbacks. Local checks passed for 94 Rust tests, the no_std build, 102 TypeScript tests and TypeScript type checks.
- P2-01 remains open. Python JSONL export preserves dense normalization and distinct frame times. The writer blocks end during a pending write and retains accepted frame times and counts if flush fails. Independent review passed after both fixes. All 50 focused Python writer cases and 14 export checks passed locally.

## [2026-12-16] lint | R-87 React typing usability and accessibility

- P2-66 follow-up aa29b4a3 shipped ten React typing improvements. Shortcuts ignore IME composition and key repeats. Escape clears a correction draft. Action names and choice groups identify the decision. Mixed-direction text and narrow layouts keep choice numbers readable.
- All 46 tests passed, including Python feedback export and Chromium checks for right-to-left layouts, forced colors and a 320 px viewport. axe found no automated violations across 12 states. Manual color contrast checks remain.
- Independent recheck passed after fixes to the RTL assertion and wrapping of the demo text echo.

## [2026-12-16] lint | R-88 Portable paths in ten experiment scripts

- P8-12 remains open. Commit c3f6d94a removed 27 lines matching the local path check across ten scripts. These cover four latency and streaming scripts, three guard scripts and three benchmark and scoring scripts.
- All 16 generated CPU path checks and independent static review passed. Verification ran no experiment scripts and accessed no experiment data.

## [2026-12-16] lint | R-89 EMG paths and completed steps

- P8-12 remains open. Commit 437b7e09 removed 21 lines containing local home paths from ten EMG analysis scripts. All 40 generated CPU path checks and independent static review passed.
- The tracker now lists 49 distinct completed steps across nine commits. P2-32 already counts as a completed task and is excluded from the step list. Task totals remain 667/842.

## [2026-12-16] lint | R-90 EMG trust and benchmark paths

- P8-12 remains open. Commit 332cfaef reduced home-path matches from 23 lines to zero across ten EMG trust and benchmark scripts. All 80 generated CPU cases passed across 20 scripts, including 40 new cases. Independent review passed.
- The tracker now lists 59 distinct completed steps across ten commits. Task totals remain 667/842.

## [2026-12-16] lint | R-91 Ten reviewed roadmap closures

- Ten reviewed roadmap IDs closed. The tracker now has 677 of 842 countable tasks done, up from 667. Nine gaps closed. The completed_batches list is unchanged. Standing owner preference. A batch means ten distinct roadmap IDs closed only after each meets its done-when criterion. Substeps receive no credit.
- P15-60 (25c197dc, gap 237) bounded repeat sensitivity under independent groups and common marginal risk. In the generated arm A example the pass probability rose from 9.40% to 11.02% at 5.01% risk. The analysis gives no empirical hold-out verdict.
- P13-23 and P13-31 (47a01174, gaps 349 and 357) retain intact groups, screen individual tests at 20 assignments and verify why B2T fallback loss stays zero. Ten CPU tests and 120 probes passed.
- P15-66 and P16-16 (cb42c959, gaps 259 and 253) require complete future F3 labels with both D flags and separate set comparisons against every required null. Review caught malformed scope lists and integer flags. The fixes passed re-review and 26 CPU tests. Earlier verdicts stand.
- P14-134 (f6e755e5, gap 461) used the documentation option. The guides and manifest correct the frame-order explanation. Equal 77/80 emissions do not prove invariant features. The pinned card and gate are unchanged.
- P17-10 (3b945553) added the US and EU AAC regulatory map and corrected the FDA link. The owner still handles legal review.
- P13-25 (gap 351) applied the group rule in plan 97de5293 after independent critique. The synthetic test (c323ab0f) covered 210 placements and 2,520 size-preserving groupings per placement. Independent reproduction confirmed limited power (208/2,758).
- P15-64 (726f5419, gap 245) documented the numerical limit and published the card. The guard made 2 original, 17 truncated and 6 noise-mixed commits. Three checks blocked zero items. The flags cannot identify a causal gate. No fix is claimed.
- P15-93 (380b5642, gap 506) documented the dated ACI removal and D-23 replay checks across eight T15 runs and both T12 seeds. Review corrected the distinction between estimated time to zero and observed final thresholds.
- All ten passed review after corrections. Both new question pages are indexed. No new gaps or owner decisions.

## [2026-12-16] ingest | R-92, ten reviewed roadmap closures

- Main at 6daa9ecc. Ten distinct reviewed IDs closed, from 677 to 687 of 843 countable tasks. Claude added P19-25 (ee41573f), raising the denominator from 842. No substeps counted.
- P5-45 (5c2f534b) quantified the shared-grid limit of 2, 8 and 8 test commits. Alternative thresholds remain untested. P11-22 (b201b7f6) needs at least 8 exceedances in 40 more draws under the proposed test. No new draws or firm duplicates verdict.
- P11-29 (847bdfe3) accounted for all 1,135 sessions. No fresh BX3 test remains in the split. P11-15 is partial and open. The batch p95 of 64.82 ms does not decide streaming latency.
- P15-16 (7fdf5c55) found 13 control passes in 21 rows but no advance useful-rate threshold. Await a prospective test of grounded T15 M4-13 with learned confidence. P15-61 (ffb36e7f) tested a spontaneous notice bound in simulation only.
- P15-74 and P15-75 (dc8364a3) closed by decision notes. No Plan A cell triggered the drift study. One source seed supports only the fixed-checkpoint comparison.
- P15-78 and P15-80 (127d6160) retained the indexed day layer without a grouped benchmark and verified the prior synchronous hybrid registration (a7cc7da7). P15-48 results remain outstanding.
- P15-90 (353c1ad7) requires matched C2 for every future E0 fit in the new plan. Seven rules tests and a generated resume replay passed review. The original torch tests were unavailable on recheck. No retrospective control for seed 51. P15-67 remains open.
- P4-47 remains unresolved. The KT-sEMG voltage unit is unconfirmed. No GPU runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new gaps or decisions from this batch.

## [2026-12-16] ingest | R-93, ten reviewed closures and four partial updates

- Main at bd7cf8b2. Ten reviewed items closed, taking the count from 687 to 697 of 843 countable tasks. 146 remain. The four partial items below stay open.
- P15-71 (14d7b320) quantified correction markers. Effective deletions identified 204 of 1,697 errors. The offline predictions were never displayed, so the archive cannot measure live rejection or learning gain. The proxy replay remains unrun.
- P2-21 (6b9fc4d2) stopped MIOpen GRU retries on the two failed Windows builds. Synchronous hybrid passed at 1.70 times native throughput. P2-36 (194d9135) verified private-index publication by two concurrent sessions across eight commits with disjoint paths. Each session keeps one publisher.
- P1-22 (57ef21a1) recorded Development-only acceptance of FEP 0011 after the objection window. RC4 intent feedback still forbids free text. P14-29 (71af07df) found no direct checking duration in the reviewed sources. The T15 prefix advantage was 2.07 safe WPM under the default assumption and 1.82 at a flat three seconds.
- P5-40 and P14-47 (809a3de9) closed on numerical evidence. The original direction gate has zero unused eligible sentences. Both packaged versions have 40 LTT items against a minimum of 45, zero commits and vacuous safe WPM. P14-133 remains open for a new registered split.
- P16-08 (bd7cf8b2) declined ten-fold transfer at an estimated 65.3 GPU-process hours under proportional scaling. P16-09 and P16-10 (55c12324) declined the NICE fallback and 16 cluster retraining fits. The two retraining estimates were 10.16 and 11.61 hours. A1 outcome B stands.
- Partial work at 6b9fc4d2 covers Toronto BatchNorm for P2-18, pending hardware smoke. P2-22 traced the bf16 failure to a run using native GRU and asynchronous input. The cause is unknown. P4-53 (fbd16e29) corrected the lag cutoff to 23 passing and 24 failing out of 468. The interval across delays or seeds is missing. P6-05 (4be36454) documented 34 LTT bursts against 45 required and 0/172 exact first choices. No alternative guard or split was evaluated.
- No hardware or real-data runs in this batch. Queue entry `p15-62` remains disabled. Hosted CI queued at handoff. No new owner decisions or gaps.

## [2026-12-16] ingest | R-94, nine reviewed closures and seven partial updates

- Main at `71b88781`. Nine distinct reviewed closures take the tracker from 697/843 to 706/845, leaving 139 countable tasks. P2-10 and P2-53 moved from externally blocked to done and now count. No substep credit.
- P2-01 (`71b88781`). Versioned 1.0 Python streams retain the legacy default. Checked decision logs cover text, intent and control. Review findings on cancellation, quality, invalid scores and replay were fixed. Local CPU checks passed 296, skipped two for jsonschema and deselected seven. Focused re-review passed 68. With jsonschema isolated in TEMP, all 184 tests in test_intent_trust.py, test_control_trust.py, test_sdk_decisions.py and test_sdk.py passed with zero skips, including both previously skipped checks. No release. Hosted CI queued.
- P2-10 (`1471930f`) used the named-blocker alternative. The 47 h5py 3.16.0 wheels lack cp315 support. Python 3.15 CI remains pending. P2-53 (`38003fa9`) used the D-47 exception for these five patches only. The owner accepted three passing main runs after landing. Pre-landing CI remains unverified.
- P11-03 (`63e93c16`) added opt-in aligned support for each lexical label occurrence. The LM disambiguated a generated homophone. All 48 checks passed, with masked inputs re-reviewed after two fixes. Benefit on recorded signals remains unmeasured for the strict option.
- P15-21 registered the reciprocal swap checks at `22bd2680` before `c5308984`. Independent reproduction verified exact checks across 42 cards and 19 patterns. Relative and absolute error bounds stayed below 0.05 under the registered assumptions. Historical independence remains unknown.
- Four numerical decisions. P15-47 (`fe66863d`) declined an estimated 6.3-hour five-seed extension. The smallest passing budget remains unknown. P15-77 (`048a2473`) declined combined GRU validation at an illustrative 50.63 hours and four later fits to repay it. P15-79 (`ee042adb`) retained the GRU. Arm I covered at most 1.97% of the estimated input budget and reported no T15 PER. P16-17 (`74f096f6`) found the A1 design cannot separate concept and repetition effects. No new training or recalibration.
- Still open. P15-08 and P15-09 (`e6e2a3d3`) lack the clean arm, matched tracks and reverse comparison. P13-27 (`f824b76a`) narrowed the grid to three values that leave 60 thresholds unchanged. P16-15 (`2243dfc4`) bounded forced choice only. P16-11 (`22ad1f26`) has 99 sessions against 120 for four separate roles. Within-person comparisons remain possible.
- P2-29 (`61381317`) found no Python Triton provider in the Windows ROCm preflight. No compiled benchmark ran. P2-55 remains blocked after the approved normal prune. Windows denied all nine stale removals. Both live worktrees remain intact with no manual changes.
- The queue freeze remains in force. `p15-62` stays disabled. GPU and real-data work remain pending. No new gaps or owner decisions.

## [2026-12-16] ingest | R-95, ten reviewed closures and four partial items

- Main at `bdbacf83`. Ten reviewed closures since `aa012fdf` bring the tracker from 706 to 716 of 845 countable tasks, leaving 129. Hosted CI queued. No active runs. GPU idle. P15-65 smoke test deferred for insufficient available RAM. Queue freeze unchanged and `p15-62` disabled.
- P13-26 (`88349246`). Without the floor Toronto T-CAL committed 19 times (6 wrong) and T-XS 8 times (6 wrong). All three nulls certified on 20/20 seeds per guard. The NP exception and R2 gave a pass without useful discrimination.
- P16-15 (registration `ea2f2987`, results `065f0bc7`). Two-image EEG selection was 103/4,000 and 92/4,000, both below 5%. Neither arm had an observed wrong commit. Both passed the conditional error checks and N1-N3.
- P2-38, P2-40 and P2-42 (`c8dd7713`). Approved jobs with incomplete declarations trigger warnings. The log inventory covers eight commands under the documentation alternative. Start and watchdog checks cover all declared output disks.
- P14-22 (`348de748`). The original 250 records matched. Redirecting eight splits per B2T decoder crossed no original half-width in repeated splits, selective risk or v3. The two fixed-fit analyses received saved-table and count checks only. No new decodes.
- P2-39 (`ba372b4f`). Opt-in watchdog recovery now requires verified worker exit 3 and healthy checks. First review failed on launcher exits and final admission. Both fixes passed 42 fake tests and eight independent probes. The sandbox blocked dummy termination in the timeout test. That test passed in isolation outside the sandbox.
- P13-27 (`9abe1d64`). Independent rebuild recovered the S-T15 grid floor 0.40 (18.785 eWPM, 11/231 wrong). LTT restored the shipped 0.51. The 60 nulls and group checks reproduced. The overall null check still fails. Historical asset byte identity remains unverified.
- Other failed reviews resolved. P2-38 now rejects blank or NUL prune fields (20 focused tests). P2-06 rejects commented-out CMake targets and ZIP directories with payloads (26 generated tests).
- Partial only. P2-06 (`4dc089e4`) passed 26 offline package tests. Four release CI paths remain open. P6-07 and P6-11 (`84954519`) preview matched coverage and repeated-prompt rules. D-45 and D-46 selected the draft. Consensus and adoption remain pending. P2-27 (`64c215b8`) matched uninterrupted E1 logits files on fresh-process restarts after one and two models. Other paths remain open.
- P11-27 (47235dad at 22:00:15 PST). Guard renormalization, float32 rounding and the first writer of a shared cache key explain all 203/2,442 X2 window mismatches (1,043/11,689 ranks, zero residual). Independent replay and 10 tests passed. Native scores only. No downstream decision claim.
- P14-25 (004fe9ec at 21:50:43, bdbacf83 at 22:16:26 PST). R6 review passed. With keep-awake, M4-13 reproduced 16 commits, 104 offers and 3 wrong in 120 decisions. Edit 8 gave 18 commits and 4 wrong. M4-12 committed zero at both settings, so conditional error was undefined. None of five comparisons reached its registered Wilson half-width. The terminal max_streams record and complete aggregate after validation and cleanup establish completion. Empty exit.txt left the child exit code unknown.

## [2026-12-17] ingest | R-96, ten reviewed closures

- Batch started at 22:53 PST on 2026-12-16. Main at `12922f6a`. Ten reviewed closures since `03ce019c` move the tracker from 716 to 726 of 845 countable tasks, leaving 119. Finish times use Git commits. New starts are estimates from registration or batch start. CI queued. GPU idle. P15-62 still needs approval.
- P6-05 `d366bec2` / P15-65 `739530f1` / P11-30 `4a48c0c4` / P16-01 `cb7c0e01` / P4-43 `8ced410e` / P4-44 `3c76866a` / P16-11 `3c76866a` / P16-03 `c8a8c447` / P4-53 `d6df7e0a` / P4-40 `12922f6a`.
- KT closes by option (c). Smoke2 is retrospective. MEG timing alone did worse. Keep the EEG defaults. The P300 calibration delays passed with a fragile margin. B1b produced no G+ flags. Indexed two write-side reviews and 18 sources. P16-04 links to the safeguards and stays parked.
- P4-40 `034a052e` (Dec 16, 23:58:16 PST) and `12922f6a` (Dec 17, 00:01:42 PST). Keep the research EEG threshold at 0.5. Deliberate digital 60 Hz injections on 13 continuous bigP3BCI recordings tested the flag with the notch at 60 Hz. Both thresholds flagged 0/29,536 untouched channel-seconds. Only the varying 500 microvolt condition supplied large residuals after onset. Lowering the threshold to 0.25 reduced paired misses there from 26.53% to 5.58% but added 4,494 warnings in the first second after offset. Physical fault performance remains unknown. Cold replay matched all 144 paired rows.
- Review and recovery. The CPU smoke cleared an import issue and a memory pause after the monitor switched from launcher to worker PID. The timing control checked run, seed and participant identity. EEG analysis followed a local plan before its Git commit and reproduced exactly with `b6185b5a`. Review clarified the any-channel rule. B1b review separated the private inventory from its public projection and restored the N6 entropy component before fitting. The gate manifest preceded held-out scoring. The independent P300 recount reproduced all six totals and the 10,000 participant resamples.
- P11-15 timing (`dfcf4189`, `174c2904`) has not launched. P13-24 (`b9530874`) matched all 122 verification checks. The estimated 12.58-hour extension is pending. P14-133 (`7a3270b1`, `86b10781`) was running on CPU at midnight PST on Dec 17 (calibration builtin, 10 CPU-hour cap). All three remain open.
- P14-12 and gap 26 remain open (`9d162eee`, 23:53:12 PST). Partial coverage (81/254). The frozen word unigram raised exact matches from 3/81 to 10/81 and reduced CER from 8.015% to 6.807%. Calibration refused the guard. Near-uniform frames triggered 256/300 candidate commits and shuffled frames 123/300, both above the 15/300 cap. Refusal is neither certification nor a vacuous guard. Test commits remain unknown.

## [2026-12-17] ingest | R-97 first pass, three reviewed closures

- First pass from about 13:36 PST through `3bb27727`, after `9ad24b81`. Three closures move the tracker from 726 to 729 of 845 countable tasks, leaving 116. New starts are estimates. Finishes use Git times.
- P14-133 and P14-135 (`c3af4ac2`, 13:38:10 PST). The registered 30/27/49 split met the alternative LTT minimum. Both guards were feasible with zero LTT commits. On 80 test sentences the built-in guard committed zero and the LM committed twice, once wrongly. The LM also made one wrong commit on 80 frame shuffles within the allowed four. Decoder selection reused validation, tests were previously inspected and prompts overlapped. P14-47 numerical result only. The existing offer-only release stays unchanged.
- P2-06 (`a7053979`, 13:56:29 PST). Manual CI builds and verifies vcpkg, Conan, NuGet and Maven candidates. No dispatch or publication. P2-07 registry arrangements are separate.
- P5-25 `91b5829a` isolates the two private projections. P5-26 `3bb27727` checks roster and eligibility. Real verification and replay remain open. Mixed-text approval applies only to these two tasks. D-27 preparation for P15-48 remains paused.
- P6-15 `5cdaa663` checked KT, Toronto and original MEG cohort metadata. Fits remain open. P6-06 `f7a9ff4d` and `24d82446` registered and implemented input controls. The 27 held-out handwriting overlaps cannot replace the original RNN. Results pending.
- P2-24 1566ad03 (14:05:48 PST) adds bounded Windows replacement retries to six save paths across four historical runners. All 17 generated CPU review tests passed. Shared parallel and preprocessing changes must wait because P5-29 pins the entire src tree. The onset cache remains frozen under P4-12.
- P5-25 T12 matched 320 of 400 trials through the last checkpoint. The resource monitor stopped verification at 14:02 PST without logging which limit fired. No attestation or retry. A coordinated restart must check all 400 from scratch. T15 lacks an authenticated full matrix or ordered score digest. Different synthetic final frames produced the same historical digest. Exact agreement on all 701 outputs remains required. Neither replay ran.
- P4-12 The d6d14290 fit exited 0. The monitor reported INCOMPLETE after an unidentified job member remained at exit. Shutdown was confirmed. Independent verification of the fit digest, gate, bindings and budget passed. The frozen fit is accepted under the plan despite the monitor exception. Do not refit. Held-out testing has not started and requires separate authorization. F1, precision and CER remain open.
- P11-15 `dfcf4189` and `174c2904` blocked by load. Monitor stopped at 13:50 PST before any arm.
- P5-29 `a5f8c8b0` started at 13:57:26 PST under the reviewed supervisor after eight input pins passed. Calibration active at 14:04 PST. No outcome yet.

## [2026-12-17] ingest | R-98 T12 prefix replication and CPU study status

- One reviewed closure through `185d7115` brings the tracker to 730/845 countable tasks done, 115 remaining. CI queued.
- P5-29 (`185d7115`, 14:25:08 PST) completed the registered `a5f8c8b0` T12 comparison. The supervisor recorded exit 0 and completion at 14:20:50 PST. With midpoint 0.99 fixed, hybrid gave 4.499 versus single 4.507 safe WPM. The paired difference of -0.0082 (95% interval -0.0153 to -0.0031) favored single while clearing the -0.25 margin. Without reading cost both gave 4.761. Stream gave 4.739 with reading cost. Both stream comparisons were unclear. Median correct-prefix delays were 3.24 s hybrid, 3.42 s single and 1.16 s stream. All passed controls. Wrong trials were 19/400, 19/400 and 11/400 respectively. One participant, reused sessions and estimated word ends limit inference.
- P4-12 (`89eea982`, 14:15:29 PST) remains incomplete. The frozen fit passed independent checks despite the monitor teardown exception. Both test processes exited 2 on the final run. No resource stop was logged. Cause unknown. No retry, no refit and no full F1, precision or CER verdict. Any new evaluation requires a separate decision and preregistration accounting for test exposure.
- P5-25 (`81c58264`, 14:18:19 PST) verified all 400 T12 scores bit for bit from scratch. The interrupted attempt contributed no rows. Fixed, ACI and marginal bandit ACI gave 1.821 safe WPM. Sliding window and adaptive-window ACI prevented two wrong commits each but fell to 1.582 and 1.675. One simulated trajectory. The T15 first-batch provenance attempt exited 3 at 14:26:33 PST without a usable result or receipt. Cause and stage unknown. Neither byte equality nor mismatch was established. No retry, policy scoring or admission. Verification of all 701 outputs remains required. Mixed-text approval stays limited to P5-25 and P5-26. D-27 remains paused.
- P6-06 (`f7a9ff4d`, `24d82446`) passed independent inventory verification for both cohorts. T12 alone started at 14:27:43 PST under single-thread CPU supervision. Heartbeat at 14:28:43 PST. Freeze the entire `src` tree and all registered dependencies. No concurrent timing runs. Willett has not launched. Results and card updates remain pending. The 27/254 handwriting overlap cannot replace the original RNN.
- P11-15 remains blocked by load. The 13:50 PST stop preceded all timing arms. P5-29 ran from 13:57:26 to 14:20:50 PST without CPU timing overlap. Its earlier monitoring instructions are historical.

## [2026-12-17] ingest | R-99 neural input controls and CPU study closeout

- One closure since `b63ded7c` through `6500d29a`. P6-06 (gap 28) brings the tracker to 731/845 countable tasks done, 114 remaining.
- P6-06 followed `f7a9ff4d` and `24d82446`. Both registered CPU runs exited 0. Independent review passed for both reports. T12 v2 (196de840) reran all 880 trials with real, time-shuffled and zero neural input. Both CER gaps passed. The guard committed on 17, 1 and 0 trials respectively. It offered text on all 880 zero inputs. Always commit failed the 5% ceiling (880/880). Handwriting v2 (869a3d4a) covered all 27/254 sentences held out by both splits across three sessions. Real CER was 21.429% versus 100% on each control. The guard offered on 24 real trials, abstained on both controls and never committed. This gives no commit accuracy evidence. The published RNN retains its output-level stand-ins on 81/254. Rankings unchanged. [Results](../experiments/2026-12-17-input-controls/results.md), [T12 cards](../experiments/2026-12-17-input-controls/t12-controls.json), [handwriting card](../experiments/2026-12-17-input-controls/willett-controls.json), [benchmark guide](../benchmark/README.md) and [track table](../docs/benchmark-tracks.md).
- T12 ran 14:27:43 to 14:41:03 PST. Willett ran 14:42:29 to 14:46:32 PST after T12 shutdown and receipt checks. The reviewed reports landed at 14:43:58 and 14:49:43 PST respectively. Both aggregate hashes matched their receipts. All CPU studies for this batch have ended. Their freezes on `src` and registered dependencies are released. Earlier stop and resume instructions are historical. P11-15 still awaits a quiet slot.
- P2-24 (gap 281) remains in progress. fdd99843 protects EMG and logits saves. Review passed 23 generated EMG tests after repairs for missing labels and truncated markers, and five focused logits tests. 6500d29a protects shared parallel checkpoints, preprocessing and five historical runners. Review passed 21 shared publication tests after rollback and writer contention fixes, plus 28 historical tests. The study freezes have ended. The onset cache and full runner coverage remain open.
- P5-25 and P5-26 (gaps 73 and 74) remain in progress. The first T15 attempt was inconclusive. A separate authorized T15 diagnostic (14:47:54 to 14:48:11 PST) found 0 of the first 16 complete float32 output matrices byte-identical across 11 sessions. The cause, numerical differences and decision impact are unknown. The 701-output projection remains on hold. No admission, tuning, policy scoring or retry. The diagnostic exited 2 with a receipt. The verified T12 result in `81c58264` stands. Mixed-text approval is limited to these two tasks. D-27 remains paused.

## [2026-12-17] ingest | R-100 MEG prefix check and rank extension launch

- One reviewed closure since `c5316c62` through `b4bbb455`. The [dashboard](../wiki/progress/index.html) count moves from 731 to 732 of 845 countable tasks done, leaving 113.
- P4-33 (gap 341) closed at 14:56:05 PST. The documentation and public-data option passed independent review. c6040053 fixed the protocol before measurement. 4f0bb91b reports three SpanishBCBL recordings with 306 channels. Zeroing the fourth second changed 0/900 earlier output rows and 0/9 completed flag reports, then 300/300 tail rows and 3/3 tail reports. This checks startup in two-second chunks only. Windowed tSSS needs later samples. The preset adds no SSS or tSSS and the check establishes neither general causality nor noise removal quality. [Protocol](../experiments/2026-12-01-p4-31-preset-validation/meg-prefix-protocol.md), [public MEG check](../experiments/2026-12-01-p4-31-preset-validation/meg-prefix-results.md) and [causal limits](../docs/signal-processing.md#meg-noise-removal).
- P2-24 (gap 281) remains open. e870ae83 deferred retry imports in P11-09/11 so archived SDK reads still work. 8e69be38 covered seven EMG runners and dataset cache writes (26 generated tests). bdd49019 covered six CPU replay runners (18 tests), including two that load the checkout save helper by path without replacing the archived SDK. b4bbb455 covered profile and soak saves (nine tests). Re-review confirmed soak retry messages omit private paths and errors, and broken logging no longer reports failure after a successful save. Remaining work includes the M4-13 periodic evaluation cache and legacy one-shot helpers whose retirement is unconfirmed. Preserve pinned P11-14, P15-35/35b, F2-E3 for P15-26, P5-57, P13-24, P4-12 and P6-06 versions. Protect new versions before reuse, including the onset fit cache. Review direct training status writes separately and preserve exclusive directory renames. The static audit excluded depth studies and cannot establish full coverage.
- P11-15 (gap 125) remains on hold. Three further 20-second samples ending by 14:54:12 PST measured 54.94%, 51.19% and 44.68% machine load against a strict below-25% gate. The 1,221-item order, eight users, model digest, guard ID and 38 supporting files checked out. No timing arm ran. Recheck admission before each arm after the P13-24 slot is released.
- P13-24 (gap 350, [registration](../experiments/2026-12-16-es-rank/plan.md) `b9530874`). On 2026-12-17 at 15:04:10 PST the reviewed supervisor started attempt 001 at b4bbb455 and verified the S worker. All six wrapper hashes, 147 input pins and 122 verification receipts matched. The serial S, SL and summary stages have exclusive CPU use. Allow an estimated 12.58 hours plus overhead, with an 18-hour cap per invocation. No rank result yet. At 15:04:45 PST the first S checkpoint passed the 20-draw evidence check and archived first-draw comparison. The supervisor reported an active worker at 15:05:10 PST. The recovery review caught unverified stage skips and interrupted attempt markers. The revision binds successful receipts to the worker checks, log and ordered checkpoint hashes, and publishes claims and completion markers by rename. Re-review passed. See [HANDOFF](../HANDOFF.md) for frozen dependencies, checks, stop and recovery.

## [2026-12-17] setup | Rank study recovery after interruption

- P13-24 at 34f200d6. After the PC interruption, attempt 002 resumed at 15:32:34 PST on Dec 17. Three groups passed validation. Group 4 was all zero bytes and was preserved separately. The worker recomputed its 20 draws from the registered seed.
- Restored the zero-filled tracker from Git. No task changed status.

## [2026-12-17] setup | R-102 recovery hold and partial roadmap work

- P13-24. Attempt 002 ended at 16:32:01 PST with INCOMPLETE (SystemExit). Owned job termination was confirmed. The cause is unknown. No resource stop was logged. Independent validation confirmed all 155 S checkpoints (3,100 draws). No rank verdict. Keep all freezes. No restart during the preprint audit. Attempt 3 requires guard investigation, coordination for exclusive CPU use and separate approval. The independent check used validate_existing in `$env:TEMP/p1324-supervisor99-68ef3ab2/verify.py`. The preprint audit freeze remains in force.
- Estimated batch start 16:30 PST. Times below are Git commit times in PST. All ten tasks remain open.
- 16:34:31 P8-12 at af7478e4 uses the current interpreter for live-view snapshots and a sibling pythonw.exe when available. The repository-wide path cleanup remains open.
- 16:34:31 P12-09 at af7478e4 adds an offline false-accept versus utility report, SVG and generated checks. EEGMMI evidence and the action provenance decision remain pending. No safety claim.
- 16:36:01 P2-27 at bcbf86ff covers fresh-process schedule recovery for P15-41, P15-43 and P15-45. Four generated CPU cases cover block reuse, the saved first failure and completed runs. Other restart paths remain open, including frozen M4-13.
- 16:37:36 P1-21 at b0f22d57 records D-50. The recommendation keeps the written specification authoritative and both Protobuf and JSON Schema informative. Owner decision, specification record and alignment checks remain pending.
- 16:37:36 P18-11 at b0f22d57 adds the cross-body design, data and licence constraints and compute estimate. D-51 awaits owner review. P18-04 stays parked.
- 16:37:36 P6-07 at b0f22d57 adds examples of equal coverage with different scored units. D-45 keeps full scores separate. Public discussion, seven-day consensus and adoption remain pending.
- 16:37:36 P1-26 at b0f22d57 checked six links and three JSON Lines examples for the proposal-only submission selected in D-43. Submission, review, acceptance and RC5 implementation remain pending.
- 16:38:29 P1-27 at 970e2d1e compares two future consumer options on 40 generated vectors. Python RC4 checks passed. Rust evidence is source inspection only. A separate specification decision and any resulting implementation and conformance work remain pending.
- 16:41:50 P6-17 at 914386a0 adds optional aggregate tables for raw EMG decision time and recorded null exposure. Generated reports are excluded. Real paired evidence, end-to-end latency and matched intervals remain outstanding.
- P17-03. Ethics review is still outstanding. No submission.

## [2026-12-17] lint | R-103 historical tuning correction, benchmark draft and speed bound

- Base 5633c2c3. The independent historical review passed. R-103 historical correction. M1-C (f289ef35) compared r0 and r1 on identical blocks and seed without keystroke loss. Conformer layers fell from 4 to 2, dropout rose from 0.20 to 0.35 and time masks increased from 2 to 4. Parameters fell from 10.65 M to 3.54 M. Mean sentence greedy test CER worsened from 0.670 to 0.684. Shuffled CER was 0.669 and 0.681 respectively. Optimization also changed. No measured improvement or isolated factor effect. cbb6e8cf checked off tuning on 2026-11-08. Start unknown.
- [M1-C table](../experiments/2026-11-08-m1c-decoder-aux/results/table.md). The reported r1 shuffled-minus-real gap was -0.002 (95% interval [-0.008, 0.003]). The comparison used 947 training, 114 validation and 209 test segments. This correction brought the count to 733/845.
- [P19-09 results](../experiments/2026-12-11-gaddy-emg-path/results-step3.md). P19-09 already reports the one-speaker baseline on 99 test recordings (cd0552bd). WER was 0.6738 and CER was 0.4059. The guard withheld on all zeroed and Gaussian inputs. No committed sentence was exact (0/16) and C3 failed. Keep P15-55 parked under D-33 with no second completion.
- P15-53 remains open. 4e875484 includes the frozen T12 v2 trainer adapter, CPU checks and a generated roster dry run. The stage-two amendment remains an unregistered draft. Register it before any T12 run. Input admission, S7 tuning and measured replay remain pending.
- P15-67 remains open. 353c1ad7 records the prospective session-specific EMG plan with matched E0 controls. It grants no run approval. Training and the E and E0 comparisons against R at 3, 12 and 24 sentences per session with C2 and at least three seeds remain pending.
- P11-04. The spec and benchmark manuscript draft is complete at 61f863a1. Technical checks passed after two corrections to the methods. External peer review (P11-05) and submission are separate and remain pending. [Manuscript](../papers/spec-benchmark/manuscript.md). Approximate start 17:18 PST. Git finish 17:25:10 PST.
- P14-14 (gap 29) stays open. Reviewed arithmetic at afbe2db0 puts the current whole-sentence ceiling at 3.590386 WPM even with perfect selection at no cost. Beating 4.003056 WPM requires at least 6.561% of reference words in exactly correct top choices. The current share is 5.762%. The stronger decoder entry with certification status and both controls is still missing. [T12 speed bound](../experiments/2026-12-17-input-controls/t12-speed-bound.md).
- The breadth audit found no additional closure candidates. Final tracker count 734/845, with 111 remaining. Hosted CI pending. R-102 freezes and the P13-24 recovery hold remain in effect. No new runs or tests in this records pass.

## [2026-12-17] query | Two owner decisions (R-104)

- P1-21 (gap 321). D-50 approved at ef37ba77. The written specification governs through 1.0 Stable. Both schemas remain informative. Local generation matched and all 244 comparable cases agreed.
- P18-11 (gap 532). D-51 approved at ef37ba77. The owner accepted the cross-body design in b0f22d57. P18-04 stays parked. No training or release approved.

## [2026-12-17] query | Save retries, GRU restarts and guard registration (R-105)

- Work on this batch began around 18:45 PST. The earlier P2 task starts remain on record. All three items remain open. No new decisions or approvals.
- P2-24. 939c03f9 and 5f10be51 cover 17 benchmark and guard runners and 10 historical runners. Independent review passed 51 and 77 generated cases respectively. After the first review failed, the historical writers now omit paths and error details from retry messages. Broken logging no longer blocks retries or reports failure after publication. Remaining coverage includes the frozen M4-13 periodic evaluation cache and unconfirmed legacy writers. [17 runners](../tests/test_late_runner_saves.py) and [10 historical runners](../tests/test_early_runner_saves.py).
- P2-27. 5f10be51 adds four generated fresh-process checks for clean stops in T12, T12 v2 and M4-01 lookahead, including a separate mid-epoch lookahead restart. Review found that equal draws hid a skipped random draw. Seed 5 gives [0, 5] and the revised test rejects the mutated [0, 0] restart. Re-review passed. Simulated updates check scheduling and restoration only. Toronto EMG, full CG2 replay, E1 adaptation and frozen M4-13 stochastic recovery remain open. [GRU restart checks](../tests/test_gru_trainer_restart.py).
- M2-12. cd75f961 registers the simulator comparison only. Review found that missing frame evidence became valid zeros. The adapter now validates acoustic evidence before conversion, preserves genuine zeros and withholds on invalid winning evidence. Re-review passed 26 generated tests and 11 additional adapter and cache cases. Conditions share some seeds. Report them separately. Calibration and held-out measurements await coordinated CPU release. No result or policy change. [Registered plan](../experiments/2026-12-17-guard-retune/plan.md).
- The preprint audit freeze and P13-24 recovery hold remain in effect. Tracker 736/845 done, 109 remaining.

## [2026-12-17] query | Fresh-process recovery and portable replay paths (R-106)

- P2-27, gap 284. All four independent reviews passed for 92fac6b9. Generated CPU checks passed for [Toronto](../tests/test_toronto_trainer_restart.py) (7 including the review's real CPU PyTorch dropout check), [CG2 frozen replay](../tests/test_cg2_process_restart.py) (1), [E1 adaptation](../tests/test_e1_adaptation_restart.py) (5) and [augmentation](../tests/test_augmentation_process_restart.py) (3).
- Toronto restores dropout RNG state and honors early stopping on resume. Legacy checkpoints warn because exact dropout replay is unavailable. CG2 restored its working ledger and matched the uninterrupted control.
- Four strict expected failures reproduce a skipped-loss count reset in pinned E1 and P15-35/35b/36. Updates matched. Frozen M4-13 stochastic recovery and remaining runner coverage stay open. Both holds remain. Count unchanged at 736/845.
- P8-12, gap 457. 9c2e74de covers 23 replay scripts (two docstring-only changes) and the shared trust loader. All 100 generated path checks ([51 early](../tests/test_portable_early_replay_roots.py), [45 late](../tests/test_portable_late_replay_roots.py), [4 shared](../tests/test_shared_trust_roots.py)) and three independent reviews passed. Repository-wide cleanup and end-to-end checks of inherited paths remain open. No evaluation ran.

## [2026-12-17] query | Prospective controls and offline checks (R-107)

- 9a51c632 passed independent review. Generated checks covered P15-67 session controls and P15-69 bias pairs (5), P4-46 clean-channel scoring (19), P3-11 saved-prefix recovery (24) and P13-32 calibration replay (31). Training, independent labels, an uninterrupted soak and licensed score publication remain open.
- 25e293b6 adds P15-42 per-library fallback and P15-46 paired sentence intervals. Both need registered use. P15-48 skips excluded strings in memory. D-27 and isolated preparation remain pending.
- 25e293b6 fixes two failed reviews. P15-76 allowed total wall time to omit validation. Both curves now include every evaluation in the minimum duration (24 budget tests, re-review passed). The budget decision awaits a registered comparison. P11-24 claimed excess risk disappeared without a baseline. It now reports neutral exceedance counts and models both historical margin sessions in fixtures (36 tests, focused re-review passed). Independent holdout evidence remains pending.
- 25e293b6 passed 20 generated P8-12 pilot path checks. Wider portability and CI enforcement remain open. All 11 items stay open at 736/845 done. Preprint and P13-24 holds continue.

## [2026-12-17] query | KT decoder, scorer and oracle labels (R-108)

- 3c3d1238. P14-13 (gap 27) started around 20:41 PST. All three independent reviews passed after fixes to sample-tick rounding, split order and preset validation. Generated CPU tests passed for decoding (17) and scoring (16).
- Eleven board checks passed. Four v0.2 labels changed. All 57 rows retained scores, order, IDs and evidence links. The refresh included two earlier KT note revisions. Post-commit leaderboard `--check` confirmed fresh outputs.
- Still open pending real asset provenance, alignment policy review, KT evaluation and a scored entry. No new result. Count unchanged at 736/845. Preprint and P13-24 holds continue.

## [2026-12-17] query | One closure and eleven open items advanced (R-109)

- P19-14, gap 535, closed at 49d3c013 after four generated checks and review. A second failure across restarts fails the unit and leaves dependents N. Legacy unfinished units lack retry history and fail closed. 737/845 done, 108 remaining.
- 8698eed2. P8-12 and P2-24 covered six CPU writers (32 checks). P18-10 separated live decisions from NTS after run 50177965132. Review failed twice on output aliases and Windows trailing dots or spaces. Both fixes passed re-review (18 checks). Wider coverage, Chromium startup and hosted verification remain open.
- 77daffb2. P2-27 matched one five-step CPU Torch MPD cell after process restart. P13-35 passed nine offline rehearsal checks without credentials or hosted approval. Other runners and hosted scoring remain open.
- 77daffb2. P6-17, P8-01 and P8-05 passed eight replay and five SDK link checks locally. No deployment. P5-34 passed seven generated calibration-selection checks. Registration and real controls remain pending. No new study. Both holds continue.
- c3077f72. P15-63 initially failed review because coordinated draw swaps escaped detection. Independent roster and draw pins fixed this. All 18 generated checks and independent probes passed. P15-69 validates 60 paired-schedule records and summarizes trained rates and validation CER. Both remain open. No evaluation.

## [2026-12-17] query | Restart coverage and seven unresolved recovery failures (R-110)

- P2-27 (gap 284) closed. 5a210094. Independent review passed fresh-process CPU test coverage for all 34 inventory rows. New probes yielded 7 passes and 2 strict expected failures. Seven recovery defects remain open under P2-84 (gap 547). See the [inventory](../experiments/runner-recovery.md). M4-13 diverges under stochastic continuation. E1 and P15-35/35b/36 lose skipped-loss counts. Both SDK decoder trainers reset cumulative epoch loss. 738/846 done, 108 remaining.
- P2-24. 22be0b11 adds atomic publication to 81 scripts. 386 checks passed and independent review passed 23 focused tests. Frozen and pinned writers remain open.
- P8-12. bcdb510c covered 34 paths after excluding two source-pin failures (140 checks). 8a8bb5fc removed 179 personal prefixes from 103 reports. Pinned sources remain.
- P18-10. bcdb510c reuses the blank Chromium startup tab. One generated check and two probes passed. Hosted verification remains pending. Run 50194672542 also exposed parity vector e07-motion-after-stop-m3, deferred to P1.
- P5-34. 87aad081 registered the prospective KT order gate after review. Unexpected selection commits now trigger refusal before a no-choice result. All 18 generated tests and seven probes passed. No data access or study run. Recheck and manifest work remain open.
- P13-35. a1610be8 added the PR #3 fixture checker. All 86 generated tests passed after fixes for branch and report matching, contradictory controls, timestamp order and the count of 172 units plus a header. No live success established.
- P13-22 and P13-35. Owner authorized the live test. PR #3 is open with one fixture. Validation 50237077793 queued. Gate, fetch-truth, score, report and leak checks remain unverified.
- P8-01 and P8-05. Owner authorized combined SDK docs delivery under D-44. Preview 50234753385 queued. Require hosted success and review of five references, existing routes, search and redirects before activation, then verify hosted routes. Both holds continue.

## [2026-12-17] query | Independent breadth and hosted checks (R-111)

- 6c7fbbbf covers the 11 requested items. Two moved from todo to in progress. No full closure. 738/846 done.
- [Installer PR](https://github.com/zhangzibo/fidetype/pull/4) and [coverage proposal](https://github.com/zhangzibo/fidetype/issues/5) opened. Check the exact run and consensus period before adoption. No signing, release or data collection.
- Keep the audit freeze, R-100 and R-102 instructions and P13-24 hold below. No new local study or GPU work. The approved Pages dispatch 50243461368 was cancelled. Verify the replacement main deployment separately.
- P17-03. Independent review of the four local drafts failed. Device and visit limits, participant information, and site privacy arrangements remain open. No submission. See wiki/progress/study-readiness.md.
- P12-09. Generated checks and independent review passed for the offline cue producer. Only one local unilateral imagery recording was found. A registered multi-person inventory and EEGMMI measurements remain outstanding.
- P14-89. Opened draft PR #4 for the installer workflow. Run 50248526759 needs successful build and test steps with skipped upload and digest.
- P14-37. Generated installer checks passed 20 cases and skipped the disposable guest compiler case. Prerequisite logic passed. Clean VM installation with the private model and missing-runtime refusal remain unverified. No signing.
- P13-03. PR #3 passed both validations. The leaderboard check was fresh and 39 local checks passed. Live scoring, leak review and public delivery still need evidence.
- P6-07. Opened proposal #5 at 2026-12-18 07:31:47 UTC. Check for objections after 2026-12-25 07:31:47 UTC before any adoption. No ranking change.
- P1-01. Added an informative RC4 sparse frame example to spec/README.md. No normative or implementation changes. Stable adoption remains open.
- P4-47. Verified acquisition gain and scale against full methods and the hardware report. Neither establishes the CSV export unit. No rescaling.
- P4-46. Added a blinded quality assessment protocol. All 19 generated scoring checks passed. No independent labels or false-flag estimate yet.
- P15-57. Reviewed four candidate preprints in wiki/progress/literature-2026-12-17.md. Discuss before ingest. Repeating item stays open.
- P9-01. Added the PR DCO workflow, adapter CODEOWNERS and maintainer guide. GitHub recognizes the workflow and reports zero ownership syntax errors. First hosted sign-off check pending. No licence or patent decision.
- The first DCO review found mutable workflow and commit list issues. The revised read-only base workflow and immutable comparison passed independent recheck. 45 generated cases passed.

## [2026-12-17] query | Separate outside waits from local acceptance (R-112)

- At 8ca5fb09, registered gaps 548 to 559 in order. Parent to outside task mappings are P17-03 to P17-12, P12-09 to P12-10, P14-89 to P14-140, P14-37 to P14-141, P13-03 to P13-36, P6-07 to P6-19, P1-01 to P1-28, P4-47 to P4-56, P4-46 to P4-57, P15-57 to P15-104, P9-01 to P9-05 and P9-06.
- Only P9-01 local delivery closed (6c7fbbbf, 45 generated cases, independent recheck and GitHub registration checks). P9-05 awaits the owner licence and patent decision. P9-06 independently awaits hosted DCO verification. 739/846 countable tasks done, 71 externally blocked and 28 parked.
- The other ten parents retain their acceptance checks. P17-04 owns ethics approval. P15-57 recurs. No installer or scoring verification, policy adoption or study. Holds unchanged.

## [2026-12-19] query | Publishing venues

- Filed [publishing venues](questions/publishing-venues.md): preprint servers, journals and conferences for preprint 1, Paper 1 and the toolkit, with cost, timing and affiliation rules. Official-page facts carry URLs; the rest is marked unverified.
- bioRxiv: no endorsement; an affiliation is asked at registration (an independent-researcher rule is not stated); reanalysis of public data is in scope; licence CC BY 4.0 recommended; no posting of a paper already on another preprint server. The bioRxiv site rate-limited our fetches, so some rules come from its search-index text.
- Plan: preprint 1 on bioRxiv now, then NeurIPS 2027 E&D (backup J Neural Eng, subscription route free); Paper 1 to TMLR (no arXiv needed); toolkit to JOSS after six months of public history.
- Added a bioRxiv package for preprint 1: `papers/preprint1/biorxiv/` (PDF build script, 9-page PDF, owner submission sheet with seven items to fix before posting).

## [2026-12-19] query | Records R-113: P19-19 results, preprint 1 audit closed, CI green

- P19-19 done (3dca8a82): H1 passes (H PER 0.3648 against 0.3861, upper bound -0.0165). Control C1 fails for 3 of 6 runs (shuffled PER 0.89, 0.84, 0.85; rule > 0.9). 3.332 GPU h of 4.5. Next step parked.
- P19-21 and P19-07 done: frozen audit results f616a8f7 on six data sets, including the measured T15 audit. Manuscript 8686dc9f; fixes becfffbe.
- P2-24 done (1ea1b254). P18-10 done (525f3e18, 32eda75a; tests run 50513910653 passed). P8-12 partial (038f0873), open.
- Gaps 281, 518, 525, 540 and 542 closed. Publishing prepared (adcd8cea, 0f1d29e6, 39d2dca3); owner publishes 2026-12-19, then a planned pause.
