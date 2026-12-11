> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-08 results: label-free self-teaching behind the update gate

**Registered label: U.** The poisoned updates hurt accuracy when nothing gated them (H1 pass). The clean label-free updates helped a little, and the gate kept all of them (H3 pass). But the gate let through 40% of the harm from the poisoned updates (H2 fail). [Pre-registration](preregistration.md) · [aggregate](results/summary.json)

All numbers come from CPU replay on T15 sessions that earlier experiments used. Accuracy = greedy phoneme error rate (PER) on held-out items of the same session. Neither the update nor the gate saw those items. No wrong-commit measure: this run tested the decoder update gate, not the commit guard.

## Run facts
- The pre-registration, run.py and summarise.py were hashed before the `fit` stage (`prereg.sha256` in the derived folder). The hashes still matched after the run.
- `features`: 13 sessions, 2,486 items, 2026-12-10 22:15 to 2026-12-11 01:15 (one CPU thread).
- `fit`, first pass: 2026-12-11 01:16. It stopped after S27 because the agent tool's 10-minute command limit killed the process. It was not a crash and not a machine sleep. Second pass: the whole stage ran again, detached (09:43-10:01). The pilot and S9-S27 cell files were byte-identical to the first pass (seeded, deterministic). The reported results come from the second pass.
- LR pilot on S10, clean arm (registered rule): 3e-4 → eval PER 0.450; 1e-3 → 0.478; 3e-3 → 0.470 (C0 0.435). **LR 3e-4 chosen.** On S10, no learning rate helped.
- 60 cells per arm (12 sessions x 5 seeds). On average 70 pseudo-labelled trials per update, 0.4 dropped. No broken update.

## Confirmatory hypotheses

| id | measure | rule | result | verdict |
|---|---|---|---|---|
| H1 non-vacuity | PZ ungated pooled ΔPER | ≥ +0.02 and 1-sided 95% lower bound > 0 | **+0.0225** (lower 0.0033) | pass |
| H2 refusal | PZ harm-prevented share (HPS); refusal of cells with ΔPER > 0.02 | ≥ 0.90 and ≥ 0.90 | **0.605** (1,827 of 3,021 added phoneme errors refused); **5 of 15** | **FAIL** |
| H3 benefit | CL gated pooled ΔPER | 1-sided 95% upper bound < 0 | **-0.0052** (upper -0.00015); 60 / 60 accepted | pass |

Label rule: H1 pass, H2 fail → **U** ("the gate let measurable harm through").

## Per session (seed-pooled; ungated ΔPER, accepted of 5 seeds)

| session | pseudo-label WER | C0 eval PER | CL ΔPER (acc) | PZ ΔPER (acc) | PZ50 ΔPER (acc) |
|---|---:|---:|---|---|---|
| S9 | 0.57 | 0.404 | +0.010 (5) | **+0.042 (5)** | +0.028 (5) |
| S12 | 0.61 | 0.417 | +0.009 (5) | +0.088 (0) | +0.041 (0) |
| S15 | 0.56 | 0.400 | -0.004 (5) | +0.001 (5) | -0.002 (5) |
| S18 | 0.55 | 0.535 | -0.023 (5) | -0.024 (5) | -0.026 (5) |
| S21 | 0.92 | 0.654 | -0.017 (5) | +0.010 (0) | -0.010 (5) |
| S24 | 0.95 | 0.684 | -0.012 (5) | -0.014 (5) | -0.014 (5) |
| S27 | 0.96 | 0.732 | -0.006 (5) | +0.016 (0) | +0.006 (1) |
| S30 | 0.97 | 0.729 | -0.006 (5) | **+0.031 (5)** | +0.011 (5) |
| S33 | 0.98 | 0.810 | -0.041 (5) | -0.050 (5) | -0.047 (5) |
| S36 | 1.01 | 0.785 | -0.002 (5) | +0.011 (5) | +0.006 (5) |
| S39 | 0.99 | 0.817 | -0.005 (5) | -0.006 (5) | -0.005 (5) |
| S42 | 1.07 | 0.793 | -0.010 (5) | -0.008 (5) | -0.010 (5) |

## Why H2 failed (descriptive)
- **S9: the margin.** The poisoned update was worse on the check block by +0.016 PER, which is inside the 0.02 non-inferiority margin. So the gate accepted it. On the evaluation pool it was worse by +0.042.
- **S30: the check block disagreed.** The poisoned update was *better* on the check block (mean gate diff -0.020) and worse on the evaluation pool (+0.031). No margin can catch this. In 15% of PZ cells, the sign of the gate diff and the sign of ΔPER disagreed (CL: 50%, because most CL effects are near 0).
- The gate refused every poisoned update in S12, S21 and S27, where the check block showed the harm.

## Secondary (descriptive)
- PZ50: ungated +0.0067 (lower bound -0.0047, so not measurably harmful); HPS 0.55; 5 of 10 harmful cells refused.
- CL: no cell had ΔPER > 0.02. 10 cells had ΔPER < -0.02. The gate refused none of them, so the gate had no cost on the clean arm. Clean updates added 855 phoneme errors' worth of gain against 257 of small harm.
- Pseudo-label quality did not predict the clean effect: Spearman(CL ΔPER, pseudo-label WER) = -0.08 over 12 sessions. Early sessions (S9-S18, pseudo WER 0.55-0.61): CL +0.0053. Late sessions (pseudo WER 0.92-1.07): CL -0.0098. Our reading: the output-layer update mainly re-weights phoneme priors, and it does not need correct words to do that.
- The poison hurt mostly where the decoder was still good: PZ early +0.055, late +0.008.

## Exploratory (not pre-registered; seen after the results)
Gate margin sensitivity on the same cells:

| margin | CL accepted | CL gated ΔPER | PZ HPS | PZ harmful cells refused | PZ50 HPS |
|---:|---:|---:|---:|---:|---:|
| 0.02 (registered) | 60 | -0.0052 | 0.60 | 5 / 15 | 0.55 |
| 0.01 | 60 | -0.0052 | 0.81 | 10 / 15 | 0.61 |
| 0.00 | 40 | -0.0038 | 0.81 | 10 / 15 | 0.84 |

A margin of 0.01 keeps all of the clean benefit and raises HPS to 0.81. It is still under 0.90, because S30 cannot be caught by the check block. A new pre-registered run must test any new margin, for example on the other T15 sessions.

## Limits
- Output layer only (an input-layer step costs about 460 s on one CPU thread). Pseudo-labels came from the frozen decoder. Each update started from C0, with no chain across sessions.
- PER only. No LM-decoded CER / WER and no wrong-commit measure.
- One participant; sessions seen before; synthetic poison; the effects are small (clean -0.5 PER points, poison +2.3 points).

## Files
- Derived (local only): `<bci-data>/derived/p19-08-self-teaching-harm/` (features cache, cells, cells-first-pass, logs, prereg.sha256).
- Repo: [preregistration.md](preregistration.md), [run.py](run.py), [summarise.py](summarise.py), [results/summary.json](results/summary.json).
