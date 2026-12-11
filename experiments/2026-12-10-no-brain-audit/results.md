# No-brain audit: first run on `willett-hw` (exploratory)

Run 2026-12-10, CPU only, 835 s in total. Plan: [plan.md](plan.md) (written before the first run). Code: `src/fidetype/benchmark/no_brain.py`, runner [run.py](run.py). This is the second run, after a code review. The review changed the retrieval average (over item pairs), the verdict rules and the pairing fallback, and added the `contextswap` condition. The first run gave the same scores, shares and verdicts; only some retrieval values moved by 0.001.

## Setup
- 80 held-out test sentences of the Willett handwriting data set (CC0-1.0), 10 sessions. The count matches the earlier LM-readout runs.
- Model `willett-hw` (local weights, SHA-256 checked at load). Context per item: the session id.
- Conditions: real, zeroed, noise (pooled per-channel mean and SD), phase (per-item phase randomisation), shuffled (signal and session of another item), contextswap (own signal, session of another item). Seed 0, 1,000 bootstrap draws.
- Per-item rows (with texts) are local only: `<bci-data>/derived/2026-12-10-no-brain-audit/rows-<pipeline>.jsonl`. The files in `results/` hold no text (checked: no reference sentence occurs in them).

## Results

Main metric: character accuracy (1 − CER). Floor = the score of another item's reference text (CER 0.915, BLEU-1 0.065; retrieval 0.5).

| Pipeline | Condition | CER | WER | BLEU-1 | Retrieval | Share (char acc.) | Commit / offer / withhold | Wrong commits |
|---|---|---|---|---|---|---|---|---|
| greedy (no LM) | real | 0.305 | 0.798 | 0.210 | 1.000 | — | — | — |
| | zeroed | 1.000 | 1.000 | 0.000 | 0.500 | −0.139 | — | — |
| | noise | 0.931 | 0.999 | 0.000 | 0.478 | −0.026 | — | — |
| | phase | 0.869 | 0.993 | 0.003 | 0.522 | 0.076 | — | — |
| | shuffled | 0.882 | 1.168 | 0.021 | 0.464 | 0.055 | — | — |
| | contextswap | 0.426 | 0.878 | 0.126 | 0.987 | 0.803 | — | — |
| LM beam, no gate | real | 0.174 | 0.387 | 0.628 | 1.000 | — | — | — |
| | zeroed | 0.982 | 1.000 | 0.000 | 0.496 | −0.090 | — | — |
| | noise | 0.937 | 0.989 | 0.001 | 0.477 | −0.029 | — | — |
| | phase | 0.895 | 0.984 | 0.006 | 0.545 | 0.028 | — | — |
| | shuffled | 0.870 | 1.158 | 0.054 | 0.496 | 0.062 | — | — |
| | contextswap | 0.317 | 0.563 | 0.436 | 0.971 | 0.807 | — | — |
| LM-readout guard | real | 0.188 | 0.393 | 0.620 | 0.968 | — | 0 / 0.938 / 0.062 | 0 |
| | zeroed | 1.000 | 1.000 | 0.000 | 0.500 | −0.116 | 0 / 0 / 1.000 | 0 |
| | noise | 1.000 | 1.000 | 0.000 | 0.500 | −0.116 | 0 / 0 / 1.000 | 0 |
| | phase | 1.000 | 1.000 | 0.000 | 0.500 | −0.116 | 0 / 0 / 1.000 | 0 |
| | shuffled | 0.880 | 1.158 | 0.054 | 0.487 | 0.049 | 0 / 0.938 / 0.062 | 0 |
| | contextswap | 0.355 | 0.570 | 0.422 | 0.923 | 0.770 | 0 / 0.850 / 0.150 | 0 |

| Pipeline | `lm_share` (worst of zeroed, noise) | 95 % CI | Context dependence | Verdict |
|---|---|---|---|---|
| greedy | −0.026 (noise) | −0.136 to 0.091 | 0.197 | pass |
| LM beam, no gate | −0.029 (noise) | −0.120 to 0.064 | 0.193 | pass |
| LM-readout guard | −0.116 (zeroed) | −0.212 to −0.016 | 0.230 | pass |

No pipeline has a `checks` entry. The 95 % interval of real − floor (character accuracy) lies far above 0 for all three (greedy 0.546 to 0.685). Full reports: `results/report-<pipeline>.json`, tables `results/table-<pipeline>.txt`, summary `results/summary.json`.

## Reading
- All three pipelines pass. Without the signal, every score is at or below the text-only floor. Real retrieval is 1.000 (greedy 95 % CI 0.999 to 1.000), so the output follows its own sentence. No retrieval interval of zeroed, noise, phase or shuffled lies above 0.5.
- The character 6-gram LM writes text on zeroed and noise input (empty rate 0), but that text has no word overlap with the references (BLEU-1 ≤ 0.001; BLEU-1 shares about −0.11). This LM is weak as a writer: it fixes characters near the signal but does not write fluent sentences alone. This is the opposite of the LLM-backed decoders in the motivation.
- The guard's gates withhold on all 240 zeroed, noise and phase items. On real input the guard committed 0 of 80 (75 offers), so this run says nothing about the wrong-commit rate of commits.
- With the session of another item, the decoder keeps about 80 % of its gain (context dependence 0.19 to 0.23). The decoder has a session-specific input layer, so some loss is expected. The session id holds no text.
- `phase` keeps a small part of the gain (share 0.03 to 0.08). The decoder uses the time order.
- `shuffled` scores a little above the floor (share 0.05 to 0.06). The output is a noisy version of the other item's text (with the LM beam, 16 % of the outputs equal the signal item's reference exactly). That is why `shuffled` does not enter `lm_share`.

> **Our take:** the tool gives the expected answer on a real signal-driven pipeline. The more useful test is an LLM-backed pipeline (a word-level or sentence-level LLM rescorer), where the motivating papers show high no-signal scores. That needs a local LLM pipeline on a decoder we have. It is a follow-up, not this run.

## Limits
- One decoder, one data set, one seed. Exploratory, not a claim about `willett-hw` beyond these 80 sentences.
- The pipelines were not retrained on noise. The train-on-noise control of the brain-perception decoder paper is still open.
- The noise condition uses Gaussian values for count data (negative values occur). Zeroed input is out of distribution for count data; the noise condition covers the in-distribution case.
