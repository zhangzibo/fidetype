<div align="center">

<img src="assets/readme/hero.svg" alt="Fidetype: read language from brain and body signals, and never put words in the user's mouth" width="100%">

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-2563EB?style=flat-square)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![PyPI](https://img.shields.io/pypi/v/fidetype?style=flat-square&color=7C3AED&label=PyPI)](https://pypi.org/project/fidetype/)
[![npm](https://img.shields.io/npm/v/%40fidetype%2Fsdk?style=flat-square&color=CB3837&label=npm)](https://www.npmjs.com/package/@fidetype/sdk)
[![crates.io](https://img.shields.io/crates/v/fidetype?style=flat-square&color=E6772E&label=crates.io)](https://crates.io/crates/fidetype)
[![Docs](https://img.shields.io/badge/Docs-website-0D9488?style=flat-square)](https://zhangzibo.github.io/fidetype/)
[![Benchmark](https://img.shields.io/badge/Benchmark-leaderboard-4F46E5?style=flat-square)](https://zhangzibo.github.io/fidetype/benchmark/leaderboard.html)
[![tests](https://github.com/zhangzibo/fidetype/actions/workflows/tests.yml/badge.svg)](https://github.com/zhangzibo/fidetype/actions/workflows/tests.yml)

**[Website](https://zhangzibo.github.io/fidetype/)** · **[Docs](docs/README.md)** · **[Leaderboard](https://zhangzibo.github.io/fidetype/benchmark/leaderboard.html)** · **[Demo](https://zhangzibo.github.io/fidetype/demo/)**

[What it is](#what-and-why) · [What's inside](#whats-inside) · [Results](#results-so-far) · [Install](#install) · [Quick start](#quick-start) · [Roadmap](#where-this-is-going) · [Citation](#citation)

</div>

## What and why

Fidetype is open-source research and tooling for **faithful decoding**: it turns brain and body signals (implant, MEG / EEG, EMG) into text, and it checks that the text really comes from the signal.

Modern decoders use a language model to fill gaps. A language model writes fluent text even when the signal is empty. So a decoder can score well and still put words in the user's mouth. Fidetype measures **how much of the text comes from the signal and how much from the language model**. Its **guard** types a sentence only when the signal supports it, with a stated limit on wrong commits. Otherwise it waits or offers choices.

> **North star:** a BCI that reads language from any body signal, teaches itself from daily use, and never puts words in the user's mouth.

Fidetype is research software. It is **not a medical device**. All results so far come from offline tests on public datasets, not from studies with users.

<div align="center">
<img src="assets/readme/guard-demo.svg" alt="Animation, made-up example. Case 1: a real signal goes through the decoder and the language model; the signal supports the text, so the guard commits it. Case 2: a flat signal; the language model still writes a fluent sentence; the guard finds no support and waits, so nothing is typed." width="100%">
<br><sub>Illustration with made-up text. If the animation does not play, see the <a href="assets/readme/guard-demo.gif">GIF version</a>.</sub>
</div>

## What's inside

| | Part | What it does | Start here |
|---|---|---|---|
| 🧪 | **No-brain audit** | Runs your pipeline on zeroed, noise, phase-randomised, shuffled, context-swapped and length-swapped input. Reports how much of the score stays without the signal, a length-shortcut split, a random-text baseline of the same length, and a pass / warn verdict | [No-brain audit](docs/no-brain-audit.md) |
| 🛡️ | **Guard (trust layer)** | Decides commit, offer or withhold for each sentence, with a stated wrong-commit bound and an audit log. Refuses to commit on no-signal input | [Trust quickstart](docs/trust-quickstart.md), [guarantee](docs/trust-guarantee.md) |
| 👻 | **Hallucination benchmark** | Tests whether a decoder invents text: null, shuffled and noise-mixture controls, and an opt-in Gaussian sensor-noise control | [Hallucination benchmark](docs/hallucination-benchmark.md) |
| 🏁 | **Open benchmark** | Fixed splits on public implant, MEG and EMG datasets. Scores *safe WPM* next to a no-BCI baseline. Replay and rerun recipes for each entry | [Benchmark](benchmark/README.md), [leaderboard](https://zhangzibo.github.io/fidetype/benchmark/leaderboard.html) |
| 🧠 | **Decoders and data** | Pretrained-decoder loader with model cards, dataset loaders (including the Gaddy silent-speech EMG data), signal presets, live decode from LSL, BrainFlow / OpenBCI or files | [Pretrained decoders](docs/pretrained-decoders.md), [live decode](docs/live-decode.md), [devices](docs/device-support.md) |
| 🔌 | **Collector** | One service from one config file: receivers (file, WebSocket, LSL, device, gRPC replay) → processors (validate, trust, guard, offer ranking, redact, provenance) → exporters (JSON Lines, WebSocket, LSL, editor text, Arrow / Parquet, OTLP metrics) | [Collector](docs/collector.md) |
| ⌨️ | **Typing page and apps** | A local typing page with user profiles and a P300 demo, an AAC bridge, editor integrations (Windows TSF, Android IME, Linux IBus, macOS), switch and pointer reports | [Typing page](docs/typing-ui.md), [AAC bridge](docs/aac-bridge.md) |
| 📦 | **SDKs** | Python (reference), TypeScript, Rust, C, C#, Kotlin, a browser validator (WebAssembly) and a React component. All read, write and check the same open stream format (NTS) | [SDK guides](docs/sdks.md) |

<details>
<summary><b>All components and integrations added recently</b> (click to open)</summary>

<br>

| Area | What is new | Docs |
|---|---|---|
| Audit | `fidetype audit no-brain`: conditions `zeroed`, `noise`, `phase`, `shuffled`, `contextswap`, `lengthswap`; a random-text null matched to the output length; a length-shortcut split | [No-brain audit](docs/no-brain-audit.md) |
| Audit | Gaussian sensor-noise control in the hallucination benchmark | [Section 1.4](docs/hallucination-benchmark.md#14-gaussian-sensor-noise-opt-in) |
| Collector | Native device receiver, local gRPC replay receiver, fan-out to several pipelines, local offer ranking (`lm_rescore`), provenance processor | [Collector components](docs/collector.md#components) |
| Collector | Text-free decision analytics as Arrow / Parquet files, aggregate decision counts as local OTLP metrics | [OTLP](docs/collector.md#local-otlp-metrics), [Arrow / Parquet](docs/collector.md#local-arrow-and-parquet-decision-files) |
| Apps | Send committed text to an editor: Windows TSF, Android IME, Linux IBus, macOS InputMethodKit | [Connect an editor](docs/collector.md#connect-an-editor), [Windows](docs/windows-text-output.md), [Linux IBus](sdk/linux-ibus/README.md), [macOS](sdk/macos-input/README.md) |
| Apps | Navigation switch reports and relative pointer reports for apps that opt in | [Switch reports](docs/bci-hid.md), [pointer reports](docs/bci-pointer.md) |
| Apps | Private local text corrections and opt-in offer ranking, with consent and a retention limit | [Local corrections](docs/local-corrections.md), [offer ranking](docs/offer-ranking.md) |
| Apps | Typing page: user profiles and a P300 speller demo | [Typing page](docs/typing-ui.md), [P300 speller](docs/p300-speller.md) |
| Install | macOS and Linux typing-page packages; optional LSL and local language-model parts in the Windows installer | [macOS / Linux](docs/install-macos-linux.md), [Windows](docs/install-windows.md) |
| SDKs | C packaging (Conan, vcpkg), C# and Kotlin decision trackers, a browser stream validator (WebAssembly), a local gRPC replay service | [C](sdk/c/README.md), [C#](sdk/csharp/README.md), [Kotlin](sdk/kotlin/README.md), [WebAssembly](sdk/wasm/README.md), [gRPC](sdk/grpc/README.md) |
| SDKs | First-stream examples in Python, C, Rust and TypeScript; a decoder-adapter tutorial; an in-process Python transport; MNE `Raw` replay | [Getting started](docs/getting-started.md), [adapter tutorial](docs/tutorial-decoder-adapter.md), [in-process](docs/inprocess.md), [MNE replay](docs/mne-raw.md) |
| Format | Stream compatibility guide; a Spanish character vocabulary proposal | [Compatibility](docs/stream-compatibility.md), [Spanish vocabulary](spec/feps/0012-spanish-character-vocabulary.md) |
| Docs | Task-based how-to pages and short concept pages | [How-to](docs/how-to.md), [concepts](docs/concepts.md) |

</details>

## Results so far

Every number below is from a committed result file. Click a caption link to see the full table, the method and the limits.

### 1. How much of the score comes from the signal?

<img src="assets/readme/fig-no-brain.svg" alt="No-brain audit. Share of the score that stays with no signal: handwriting implant decoders -0.026, -0.029 and -0.116 (pass); silent-speech EMG with a word language model 0.458 (warn, limit 0.25)." width="100%">

- On an implant handwriting decoder, nothing survives without the signal: all three pipelines **pass** ([audit results](experiments/2026-12-10-no-brain-audit/results.md)). A length-swap control finds no length shortcut there (0.007 and 0.004) ([length-swap results](experiments/2026-12-12-no-brain-lengthswap/results.md)).
- On our first silent-speech EMG path (one speaker), **0.458** of the character-accuracy gain stays with noise input. The audit says **warn**. Our reading: much of this is probably a length shortcut, not the language model. That is not tested yet.
- The same EMG path does read the signal: phoneme error rate **0.3639** on real input against **0.9738** with time-shuffled input; word error rate **0.6738** ([EMG results](experiments/2026-12-11-gaddy-emg-path/results-step3.md)).

### 2. The guard cuts wrong commits

<img src="assets/readme/fig-guard-t15.svg" alt="Published Brain-to-Text '25 decoder output, T15, 816 test sentences. Wrong commits: always commit 0.194; guard with conformal risk control 0.049; guard with learn-then-test 0.040. Commit rate 1.000, 0.496 and 0.446." width="100%">

- On the published output of a strong implant speech decoder, "always commit" types a wrong sentence for **0.194** of test sentences. The guard keeps this at **0.049** (conformal risk control) or **0.040** (learn-then-test), near the 0.05 target. It commits about half of the sentences ([leaderboard](benchmark/site/leaderboard.md)).
- With the guard, the published decoder gives **12.27** safe words per minute against **4.08** for gaze typing alone.
- **Limits:** the bound holds over all 14 days together, not per day: on one day, 9 of 50 sentences were wrong commits. About 1 in 10 commits is wrong. The decoder is not ours.

### 3. Safe, but mostly silent

<img src="assets/readme/fig-safe-silent.svg" alt="Commit rate on real input: silent-speech EMG 16 of 99 (0 exactly right); handwriting guard 0 of 80; new person 0 of 3,080; own person with a frozen decoder 6 of 2,191 with 1 wrong. On no-signal input: 0 of 396 and 0 of 240." width="100%">

- On input with no signal, the guard typed **nothing** in every audited setting.
- On hard real data it is too strict, or not yet useful. On the EMG path it committed 16 of 99 test sentences, and **none** was exactly right ([EMG results](experiments/2026-12-11-gaddy-emg-path/results-step3.md)).
- **New person.** A decoder trained jointly with another person's data beats training from scratch with 25, 50 and 100 sentences (phoneme error lower by 0.051, 0.032 and 0.070). Against a compute-matched simpler fit, the gain is only 0.009. The guard made **0 commits** for the new person ([multi-person results](experiments/2026-12-11-multi-person-decoder/results.md)).
- A control on the person the guard was fitted on (frozen decoder, drift over days) gave 6 commits with 1 wrong on one seed and 0 on the other. So the silence is not specific to the new person. **Coverage, not safety, is the open problem** ([control, section 10](experiments/2026-12-11-multi-person-decoder/results.md#10-t15-branch-control-result-added-2026-12-14)).

More: [research status](RESEARCH.md), [benchmark leaderboard](benchmark/site/leaderboard.md), [pretrained-decoder results](docs/pretrained-results.md).

## Install

```sh
pip install fidetype          # Python 3.12+: SDK, trust layer, Collector, benchmark
npm install @fidetype/sdk     # TypeScript SDK (Node 18+ and browsers)
cargo add fidetype            # Rust SDK (no_std + alloc core)
```

No Python? Use the [Windows installer](docs/install-windows.md) or the [macOS / Linux packages](docs/install-macos-linux.md) (beta, unsigned). Optional extras (`lsl`, `brainflow`, `ws`, `data`, `hdf5`, `llm`, `sign`) are listed in [getting started](docs/getting-started.md#1-install).

## Quick start

Try the guard and the audit with no data and no network:

```sh
fidetype demo --fast                 # the guard on synthetic decoder streams: COMMIT, OFFER, ABSTAIN
fidetype audit no-brain --demo all   # the audit on three synthetic pipelines with known answers
```

Wrap any decoder that gives a ranked list of texts with scores. This example uses a fake decoder, so it runs in a few seconds:

```python
import random
import fidetype.trust as ft

PHRASES = ["yes", "no thanks", "i need help", "thank you", "good morning", "open the window"]
rng = random.Random(0)

def my_decoder(meant, signal=True):
    """Stand-in for your decoder: a ranked list of (text, log score)."""
    noise = rng.random() if signal else 1.0
    texts = [meant] + rng.sample([p for p in PHRASES if p != meant], 3) if signal else rng.sample(PHRASES, 4)
    scores = [0.0] + [-6 * (1 - noise) * rng.uniform(0.5, 1.5) for _ in range(3)]
    if rng.random() < 0.3 * noise:
        scores[1] = 0.5                       # a decoder error: a wrong text wins
    return sorted(zip(texts, scores), key=lambda c: -c[1])

meant = [rng.choice(PHRASES) for _ in range(400)]       # labelled calibration data
guard = ft.calibrate([my_decoder(t) for t in meant], meant, alpha=0.05,
                     null_inputs=[my_decoder("", signal=False) for _ in range(100)])
r = guard(my_decoder("i need help"))
print(r.action, r.text)                                 # commit i need help
print(guard(my_decoder("", signal=False)).action)       # withhold
```

`calibrate` sets the guard so that, with probability at least 1 − `delta` (default 90 %) over the calibration draw, at most `alpha` (here 5 %) of all sentences become wrong commits. The rate is over all sentences, not over commits only. `calibrate` also refuses guards that commit on no-signal input.

**Next steps:** [getting started](docs/getting-started.md) (15 minutes) · [add the guard to your decoder](docs/trust-quickstart.md) · [audit your pipeline](docs/no-brain-audit.md#3-how-to-run-it) · [score it on the benchmark](docs/benchmark-submission.md) · [tutorials](docs/tutorials.md)

### Check pretrained decoders on a clean machine

Create a fresh Python 3.12+ environment with `python -m venv decoder-env`. Activate it with `. decoder-env/bin/activate` on macOS or Linux, or `.\decoder-env\Scripts\Activate.ps1` in Windows PowerShell. Run `python -m pip install "fidetype[data]==0.2.0"` to include SciPy for both CPU decoders.

Obtain the recordings separately. Keep the original folders and adjust the two paths below. For [Toronto sEMG](https://doi.org/10.5683/SP3/KV65VI), use a day-two folder with `Data/*.rhd`, `Keylogs.txt` and `LAG_TIMINGS.csv`. For [Willett handwriting](https://doi.org/10.5061/dryad.wh70rxwmv), keep `sentences.mat` inside its dated session folder. The model supports only the ten original sessions.

Save this as `check_decoders.py` and run `python -I check_decoders.py`. Each download starts with an empty temporary cache. The loader checks file sizes and SHA-256 hashes against the packaged manifest.

```python
from tempfile import TemporaryDirectory
from fidetype.conformance import check
from fidetype.pretrained import load

for name, path in [
    ("toronto-semg-cnn", "CleanData/P1/T2"),
    ("willett-hw-v2", "Datasets/t5.2020.01.15/sentences.mat"),
]:
    try:
        with TemporaryDirectory() as cache:
            model = load(name, download=True, verify=True, cache_dir=cache)
            streams = model.decode_file(path)
            if not streams:
                raise SystemExit(f"{name}: no streams")
            for stream in streams:
                check(stream, level="provenance")
                if stream.meta["decoder.weights_sha256"] != model.weights_sha256:
                    raise SystemExit(f"{name}: weight hash mismatch")
    except Exception as error:
        raise SystemExit(f"{name}: {type(error).__name__}") from None
    print(name, len(streams), "streams passed NTS provenance")
```

This checks stream provenance only. It prints no predictions or labels. The following [decoders](docs/pretrained-decoders.md) lack hosted weights in this release. Once a release provides download URLs, use the same loop with these inputs.

| Model | Local input for `decode_file` |
|---|---|
| `t12-v2` | `competitionData/test/t12.YYYY.MM.DD.mat` with the matching file in `competitionData/train/` |
| `t15-m4-13` | `t15.YYYY.MM.DD/data_test.hdf5` (install `fidetype[data,hdf5]` for HDF5 support) |
| `kt-semg-lda` | `runN.csv` beside `runN_keys.txt` and `runN_ts.txt` |

## Where this is going

<img src="assets/readme/roadmap.svg" alt="Roadmap: 1 faithful decoding (now), 2 teaches itself (next), 3 any body signal (later), 4 real use (goal)." width="100%">

1. **Faithful decoding (now).** Measure the share of the language model. Guard every commit. Publish the audit and the benchmark.
2. **Teaches itself (next).** Decode a new person with little data. Learn from the user's accept, reject and correct actions, while the error bound stays valid.
3. **Any body signal (later).** One model across implant, MEG / EEG and EMG, so a new sensor needs little data.
4. **Real use (goal).** Conversation speed in daily life, with the user in control.

## Status

<details>
<summary>Maturity of each component (click to open)</summary>

<br>

| Component | Status | What it does |
|---|---|---|
| **Trust layer** | Alpha | Decides commit, offer or withhold for each utterance, with a stated wrong-commit bound and an audit log |
| **Python SDK** | Alpha | Writes, reads and checks NTS streams; reference for the other SDKs |
| **TypeScript SDK** | Alpha | The same for Node and browsers; passes the full conformance suite |
| **Rust SDK** | Alpha | The same for embedded and native code; passes the full conformance suite |
| **Collector** | Alpha | One service that connects inputs, processing and outputs from one config file |
| **AAC bridge** | Development | `fidetype aac-bridge` sends committed text to a local AAC app and marks partial sentences. See the [replay demo and AsTeRICS Grid setup](docs/aac-bridge.md). |
| **Benchmark** | Alpha | Scores neural text entry from NTS files on public datasets, with a leaderboard |
| **NTS format and conformance suite** | Release Candidate | The NTS 1.0 RC5 draft, open for comment, with test vectors |
| **Pretrained decoders** | Development | The loader and model cards work. Two decoders, `willett-hw-v2` and `toronto-semg-cnn`, can be downloaded from [Hugging Face](https://huggingface.co/fidetype); the weights of the other models are not hosted yet |

**NTS** (NeuralTextStream) is the open file and stream format that Fidetype uses for decoder output. The levels are defined in the [glossary](docs/glossary.md#status-levels). The checks for each level are in [maturity levels](docs/maturity-levels.md).

</details>

**What Fidetype is not:** a medical device; a set of ready decoders for every device (only two pretrained decoders can be downloaded today, see [pretrained decoders](docs/pretrained-decoders.md)); a dataset host; or a full BCI platform such as BCI2000.

## Documentation and links

| Link | What you find there |
|---|---|
| 📖 [Documentation](docs/README.md) | Getting started, concepts, how-to guides, tutorials, SDK guides |
| 🌐 [Website](https://zhangzibo.github.io/fidetype/) | Docs, a live demo, the benchmark leaderboard |
| 🏁 [Benchmark](benchmark/README.md) | Tracks, scoring and how to submit |
| 📐 [Specification](spec/README.md) | The NTS format, proposals and conformance vectors |
| 🔬 [Research status](RESEARCH.md) | What works, what failed, and why |
| 📝 [Glossary](docs/glossary.md) | Every term in plain words |

## Repository map

| Folder | What it holds | Group |
|---|---|---|
| [`src/fidetype/`](src/fidetype/) | The Python package: trust layer, Collector, benchmark, decoders, command line | Use Fidetype |
| [`sdk/`](sdk/) | The TypeScript, Rust, C, C#, Kotlin, WebAssembly and React SDKs | Use Fidetype |
| [`docs/`](docs/README.md) | User documentation: install, guides, reference | Use Fidetype |
| [`spec/`](spec/README.md) | The NTS format, proposals (FEPs) and conformance vectors | Use Fidetype |
| [`examples/`](examples/), [`tutorials/`](tutorials/) | Runnable examples and the tutorial scripts | Use Fidetype |
| [`benchmark/`](benchmark/README.md) | Benchmark tracks, submissions and the leaderboard | Use Fidetype |
| [`demo/`](demo/) | The live demo of the website | Use Fidetype |
| [`wiki/`](wiki/index.md) | Research notes: sources, concepts, plans, the roadmap | Research records |
| [`experiments/`](experiments/README.md) | One folder per experiment: plan, code and results | Research records |
| [`papers/`](papers/README.md), [`references/`](references/README.md) | Paper drafts, and the catalogue of the sources we read | Research records |

You need only the first group to use Fidetype.

## Contributing

- Read [CONTRIBUTING.md](CONTRIBUTING.md): setup, tests, writing style, DCO sign-off.
- Format changes go through a proposal: copy [`spec/feps/0000-template.md`](spec/feps/0000-template.md) and open a pull request ([process](GOVERNANCE.md#4-spec-changes-feps)).
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities as [SECURITY.md](SECURITY.md) says.

Folders such as `wiki/`, `experiments/` and `papers/` hold research records. You do not need them to use Fidetype.

## Citation

Use [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button), or:

```bibtex
@software{fidetype,
  author  = {Zhang, Zibo},
  title   = {Fidetype: open-source toolkit for brain and body-signal typing},
  version = {0.2.0},
  year    = {2026},
  url     = {https://github.com/zhangzibo/fidetype},
  license = {Apache-2.0}
}
```

## Licence and data rules

- The code is licensed **Apache-2.0** ([LICENSE](LICENSE)). Committed results that quote CC BY-NC data keep the terms of that data ([LICENSES/DATA.md](LICENSES/DATA.md)).
- The repository contains **no raw recordings, no participant data and no trained weights**. You download datasets from their original sources. Some are CC BY-NC: use them for research only. The leaderboard marks them `RESEARCH ONLY`.
- Fidetype contains no code from Meta's Brain2Qwerty (CC BY-NC 4.0). The project started from that research, but it is independent and **not affiliated with or endorsed by Meta**.

## Code signing policy

- The Windows installer is an **unsigned beta preview** today. Windows warns before it runs.
- **Planned, not active yet:** free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).
- The project owner approves each release. Signed release files will come only from the GitHub Actions release workflow of this repository. Today the installer workflow builds unsigned previews from main. Signing will run in a tag-triggered release job that does not exist yet.
- The installer sends no data. Fidetype transfers no information to other networked systems unless you ask for it.

The full policy (roles, rules, privacy): [code signing policy](docs/code-signing-policy.md).

<sub>*Name:* *fides* (Latin: trust) + type.</sub>
