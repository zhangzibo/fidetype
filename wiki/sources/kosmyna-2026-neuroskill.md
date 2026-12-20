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
- **Code (checked 2026-12-19, see "Code check" below):** `NeuroSkill-com/skill` (app), `NeuroSkill-com/neuroloop` (LLM harness), `NeuroSkill-com/skills` (markdown skills), `NeuroSkill-com/neuroskill` (CLI) on GitHub; sites neuroskill.com, neuroloop.io, neuroskill.dev.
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

## Code check (2026-12-19)
We read shallow clones of the four repos (default branch `main`). We did not run them. We copied no code.

**Repos.** All four exist and are public. `skill`, `neuroloop` and `neuroskill` have a GPLv3 `LICENSE` file; crates say `GPL-3.0-only`. `skills` has an "AI100 License v1.0" file.

| Repo | Size | Activity (2026-12-19) |
|---|---|---|
| `skill` (app + daemon) | 42 Rust crates: 499 `.rs` files, 197,543 lines (plus 65,049 lines of vendored DuckDB bindings). UI: 524 TS/Svelte files, 134,508 lines | ~1,995 commits, last on main 2026-11-21; 6 contributors (one engineer has 1,929 commits); 110 stars, 24 forks, 5 open issues |
| `neuroloop` (agent harness) | 8,345 TS lines | 39 commits, last 2026-10-26; 25 stars |
| `neuroskill` (CLI) | `cli.ts`, 7,261 lines | 18 commits, last 2026-12-07; 15 stars |
| `skills` | 30 `SKILL.md` files, 6,531 lines | 31 commits, last 2026-10-26; 14 stars |

**Part by part against the [ghost layer](../questions/north-star.md):**

| Ghost-layer part | In code? | Evidence |
|---|---|---|
| Sensors in | **Yes, broad** | `skill-data/src/device.rs` `DeviceKind`: Muse, OpenBCI Ganglion/Cyton, Emotiv, Neurable MW75, IDUN, AttentivU, BrainBit, g.tec Unicorn, ANT Neuro, Cognionics, NeuroSky, Neurosity, BrainVision RDA, Mendi fNIRS, WHOOP, Oura, EmotiBit and others; also LSL input (`skill-lsl`). No webcam or gaze. No EMG pipeline |
| Event signals (ErrP, P300, EMG "yes", "this matters") | **No** | No event-locked (ERP) code. "P300" appears only in electrode tooltip text (`src/lib/data/electrodes.ts`). Blink count (threshold rule, `skill-eeg/src/artifact_detection.rs`) and IMU nod/shake count (`skill-eeg/src/head_pose.rs`) are logged only |
| Slow states (attention, workload) | **Yes, fixed formulas** | `skill-devices/src/lib.rs`: engagement = sigmoid of β/(α+θ); relaxation = α/(β+θ); focus = engagement ("currently identical"). `skill-data/src/eeg_scores.rs`: meditation, cognitive_load (θ/α sigmoid), drowsiness, stress_index (HRV). Also mood, migraine_index, three "consciousness" indices, rule-based sleep stages |
| Calibrated confidence, abstain | **No** | Scores are 0–100 with no probability or abstain. "Calibration" is a timed eyes-open / eyes-closed recording (`skill-daemon/src/calibration_runner.rs`). The only `confidence` values are fixed constants for task type guessed from terminal commands |
| Proof of added value (null, vs gaze, vs no sensor) | **No** | 2,822 Rust tests and 73 TS test files test software. The one eval binary scores markdown-skill retrieval. No null or chance-level test of any state |
| Safety gate before agent actions | **Partly, not brain-driven** | `skill-tools/src/exec/safety.rs`: regex list of dangerous bash commands and paths, an OS approval dialog, deny by default. NeuroLoop only adds a text state summary to the LLM system prompt each turn (`neuroloop.ts`, `before_agent_start`). Brain state never gates a tool call |
| Brain-triggered actions | **Yes, simple** | Do-Not-Disturb turns on when the rolling focus score passes a threshold (`dnd_tick`). "Hooks" fire a command when the live EEG embedding is within a cosine-distance threshold of user-labelled moments (`skill-daemon/src/embed/worker.rs`, `maybe_fire`) |
| Per-person learning | **Partly, no training** | Label store plus nearest-neighbour search over EEG embeddings. User right/wrong feedback sets an insight weight to 0.5 + accuracy (`activity_store.rs`). The `neuroskill-evidence` skill tells the LLM to log before/after deltas. No decoder is trained; no update gate or rollback |
| Cross-person / cross-device, no calibration | **Partly, untested** | Formulas run on any montage. Embeddings come from about 20 pretrained models listed in `src-tauri/exg_catalog.json` (default ZUNA; also LUNA, REVE, LaBraM, EEGPT, CBraMod, ...). No transfer test |
| Privacy: derived events only | **No (local-first instead)** | Raw EEG/PPG/IMU is saved as CSV or Parquet, deleted after `file_retention_days`. Optional capture of screenshots + OCR, active window, files, clipboard, calendar, GPS, terminal; input activity is on by default. P2P remote access over iroh with permission scopes |

**ML models.** Default EEG model is **ZUNA** (Zyphra, 380M-parameter masked diffusion autoencoder for EEG; Hugging Face card licence Apache-2.0, arXiv 2602.18478). The app runs Rust ports by the NeuroSkill engineer. The catalogue also lists a port of Meta's TRIBE v2; Meta licensed the original CC BY-NC, and we did not check the port. The local LLM runs on a Rust runtime ("rlx"), not Ollama as the paper says. NeuroLoop runs on `pi-coding-agent` and accepts keys for cloud LLM providers.

**In code, not in the paper:** about 20 more devices, LSL input, iroh remote access, screen and terminal capture, speech recognition and TTS, Do-Not-Disturb automation, embedding hooks, a feedback weight, migraine and "consciousness" indices, BIDS export, a VS Code extension.

**Verdict.** The overlap is **partial**. It is near-total on plumbing: devices → local store → embeddings → CLI/skills → LLM agent, plus simple brain-triggered automation and a regex tool gate.
It is **zero** on the measured core: no event signals (ErrP, P300, EMG "yes"), no calibrated confidence or abstain, no null or added-value tests, no brain-driven do/confirm/block gate, no gated self-teaching, no transfer test, no derived-only privacy.
> **Our take:** the open position is a *measured* layer of fast event signals. We must not describe our work as "an open brain-to-agent layer". That already exists in this code.
