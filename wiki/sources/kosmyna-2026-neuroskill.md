---
title: "NeuroSkill: proactive real-time agentic system that models the human state of mind (Kosmyna & Hauptmann 2026)"
type: source
tags: [ghost-layer, passive-bci, eeg, exg, llm-agent, foundation-model, muse, openbci, local-first, competitor]
sources: [kosmyna-2026-neuroskill]
updated: 2026-12-19
---

# NeuroSkill (Kosmyna & Hauptmann 2026)

## Citation and links
- N. Kosmyna, E. Hauptmann. "NeuroSkill(tm): Proactive Real-Time Agentic System Capable of Modeling Human State of Mind." arXiv:2603.03212 v1 (2026), 36 pages. MIT Media Lab / MIT. Ethics statement dated 2026-03-01. https://arxiv.org/abs/2603.03212 . Not peer reviewed.
- **Licence:** paper **CC BY-NC-SA 4.0** (arXiv abs page, checked 2026-12-19; every page footer says "Distributed under CC BY-NC-SA"). Code: **GPLv3** according to the paper ("Open Source", p. 2); the skill markdown files carry an "AI100" licence that forbids harmful use (p. 27). We did not check the repositories.
- **Code (from the paper, not checked):** `NeuroSkill-com/skill` (app), `NeuroSkill-com/neuroloop` (LLM harness), `NeuroSkill-com/skills` (markdown skills), `NeuroSkill-com/neuroskill` (CLI) on GitHub; sites neuroskill.com, neuroloop.io, neuroskill.dev.
- **Local raw path:** `references/papers/kosmyna-2026-neuroskill-tm-proactive-real-time.pdf` + `.txt` (git-ignored). The text copy lost the "ti / ft / ff" ligatures; quotes below are repaired by hand.

## TL;DR
- A **system and architecture paper**. A desktop app reads a consumer EXG device (Muse, OpenBCI), embeds the signal with an EEG foundation model (ZUNA), aligns the embeddings with text labels, and exposes this "State of Mind" to an LLM agent through an API, a CLI and markdown skill files.
- A harness (NeuroLoop) runs a local LLM (Ollama by default). It reads the state, adds labels, and runs "protocols" (for example a guided breathing session) through text-to-speech and notifications.
- **The paper reports no user study, no accuracy, no baseline and no measured benefit.** It shows screenshots and use-case scenarios only.
- The authors call it "the first system of its kind" (Motivation, p. 5) and "Unlike all previously known systems" (Abstract).

## What the system does
| Layer (Fig. 3, Fig. 16) | Content in the paper | Where |
|---|---|---|
| Device input | Muse and OpenBCI over BLE, Wi-Fi or USB. Settings show electrode layouts "from 4 electrodes to 256 electrodes". Can be extended to "any invasive and noninvasive device" (claim, not shown) | pp. 4, 13, Fig. 15 ah, al |
| Signals | EXG (EEG), PPG; sleep tracking. fNIRS and IMU are named as possible inputs | pp. 22, 26, 29 |
| Embedding | Foundation EXG model ZUNA ("runs fully locally and offline"); LUNA named as an option; text-embedding models per language | pp. 22, 26 |
| Search | PCA, UMAP, k-nearest neighbours, approximate nearest neighbours between EXG and text embeddings ("Brain Nebula") | p. 24, Fig. 17 |
| State metrics in the UI | power bands, "engagement and relax metrics", "Consciousness metrics", a calibration interface and "calibration profile presets", focus timer, daily goals | Fig. 15 |
| API / CLI | `npx neuroskill <command>`: status, compare sessions, search labels, list sessions | pp. 14–15, Figs. 4–6 |
| Skills | SKILL.md files tell the LLM how to load and use the state; users extend them in plain English | pp. 4, 24 |
| Harness | NeuroLoop: pulls the current state on "I feel sad" or "I'm also tired", adds labels, proposes a protocol, waits for confirmation "or it can insist on it, depending on the severity of the prompt" | pp. 16–17, Figs. 7–12 |
| Self-modification | The agent can modify the harness source code (except a read-only "immutable core"), the agent and the markdown files, "but can never modify the Human State of Mind representation" | p. 23 |
| Storage | "The current system preserves raw data, embeddings, and labels in their original form" | p. 23 |
| Privacy | Offline-first after download; local LLM by default; the user can delete all data; cloud LLMs only by user choice | pp. 27, 29 |

## Key facts and numbers
| Item | Value | Where |
|---|---|---|
| User study | none | whole paper |
| Accuracy or calibration numbers | none | whole paper |
| GPU memory for alignment | "running 1-2 minutes alignments may consume up to 48 GB of GPU RAM" | Inter-component Interactions, p. 24 |
| Default comparison window | "limited to comparing 24 hour time periods or less"; larger windows keep the GPU "at 100 % load" | Limitations, p. 29 |
| Demo behaviour | "the current version of the internal markdown files always tries to guide Human to some action if the explicit state of Human was mentioned" | p. 17 |
| Use cases (scenarios only) | education (focus protocol), gaming (time limits), communication (ALS, minimally verbal autism) | pp. 9–11 |

## Evaluation design and baselines
None. There is no evaluation section, no participants, no task, no null or no-sensor baseline, and no end-task outcome.

## Limitations
**Stated:** context-window size; noisy recordings, misplaced electrodes and artefacts; a missed signal segment cannot be recovered; ethical risks of misuse and of cloud LLMs (p. 29). The conclusion names "Cognitive Debt", social isolation and depression as possible side effects (p. 31).

**Not stated (our reading):** the paper gives no evidence that any state metric is valid on the devices used. It claims that foundation models are "sufficiently powerful to perform latent interpolation of the states between known EXG embeddings" (p. 29) without a test. Affective states ("empathy", "I feel sad") are a design goal, with no validation.

> **Our take:** NeuroSkill already builds most of the ghost layer's *plumbing*: consumer EEG in, a local state store, search over brain and text embeddings, and an agent interface through skill files and a CLI. It is local-first and open source. What it does not have is any measurement: no probability per state, no abstain, no null controls, no comparison with gaze or with no sensor, and no end-task result. Its GPLv3 code is copyleft, and our code is Apache-2.0, so we must not copy it. See [ghost-layer competitors](../questions/ghost-layer-competitors.md).

## Feeds
- [Ghost-layer competitors](../questions/ghost-layer-competitors.md)
- [North star: closest work](../questions/north-star.md#closest-work-and-the-open-position)
- Related source: [NeuroChat](baradari-2025-neurochat.md) (same lab; NeuroSkill cites it as ref. 4)
