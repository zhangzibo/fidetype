> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-10 plan (draft, not frozen): frozen UBM front end on SpanishBCBL

Written 2026-12-18. **Research use only:** the UBM v0.1 weights and SpanishBCBL are CC BY-NC 4.0; nothing from this item ships. GPU approval: [D-53](../../wiki/questions/decision-queue.md#decided). Roadmap: [P19-10](../../wiki/questions/roadmap-standard.md#p19-10-frozen-ubm-front-end-on-spanishbcbl).

## 1. Setup check (done 2026-12-18)

| Check | Result |
|---|---|
| Environment | separate CPU venv `C:\venvs\ubm` (Python 3.12, torch 2.16 CPU, `universal-brain` from PyPI, neuroai 0.5.0). The torch-ROCm environment is not changed |
| Processor on one SpanishBCBL block (`.fif`, person 01) | works: two 8-s windows give `x` (2, 306, 1600) at 200 Hz and `channel_positions` (2, 306, 8) |
| Encoder `xtiny` (CPU, 1 thread) | tokens (2, 4,896, 128): 306 sensors × 16 patches of 0.5 s. 51 s for load, filter and two windows |
| Weights | download from the Hugging Face Hub on first use (no login); v0.1 is **not** the paper's model |

## 2. Design questions to fix before the freeze

| # | Question | Proposal |
|---|---|---|
| Q1 | Model size | `base` (85 M encoder). `xtiny` for the pipeline check only |
| Q2 | Token resolution | a token is 0.5 s of one sensor. Keys come about every 0.2-0.3 s, so one patch can hold two keys. Per key: the patch that holds the key onset and the next patch (2 × 0.5 s) |
| Q3 | Storage | 4,896 × 768 floats per window is too large to cache for every key. Pool per key: mean over the magnetometers and mean over the gradiometers for each of the 2 patches -> 4 × 768 values (float16) |
| Q4 | Decoder on top | our M1-15 full-r1 sentence-context keystroke decoder, with its input layer changed to read the pooled UBM vectors. Same split, same `RETUNED` beam and Spanish char LM as the raw-MEG baseline |
| Q5 | Timing-only null | the same decoder refit on UBM vectors of the timing-only synthetic input (`fidetype.benchmark.timing_only`), as in the preprint 1 audit |
| Q6 | U2 (new person) | leave one person out over the 19 unique people (duplicate IDs merged); fine-tune on k = 0, 5, 10, 20, 50 sentences of the new person; UBM against raw input |
| Q7 | Compute | embedding pass on CPU (cost to measure on one person with `base`); decoder training on the GPU, one job, inside the D-53 budget (about 5 GPU h). U2 is likely larger than 5 GPU h: run U1 first and size U2 from it |

## 3. Next steps

1. Measure the `base` embedding cost on one person (CPU, 1 thread), after the preprint 1 audit (it holds the CPU now).
2. Read the M1-15 input layer and split; write the pre-registration (U1 primary, U2 secondary), freeze it, then run.
