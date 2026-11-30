---
title: "AI agents at the brain-computer interface: separating inference from control (Gorenshtein et al. 2026)"
type: source
tags: [p300, eeg, als, llm-agent, selective-prediction, gate, matched-coverage, f2, trust-layer, commit-guard]
sources: [gorenshtein-agents-bci]
updated: 2026-11-29
---

# AI agents at the BCI: separating inference from control (Gorenshtein et al. 2026)

## Citation and links
- A. Gorenshtein, M. Omar, E. Jia, Y. Adiniaev, O. Daniel, J. Kruskal, M. Ahmed, O. Brook, E. Klang, Y. Barash. "AI agents at the brain-computer interface: separating inference from control." medRxiv, posted 2026-09-17 (not peer reviewed). https://doi.org/10.64898/2026.09.13.26362955 . BRIDGE GenAI Lab, Beth Israel Deaconess Medical Center / Harvard Medical School, and others.
- **Licence:** paper **CC BY-NC 4.0** (medRxiv PDF header). Code and run manifest: https://github.com/BRIDGE-GenAI-Lab/AI-Agents-in-BCIs , **MIT** (GitHub API, checked 2026-11-29). We did not read or run the code.
- **Local raw path:** `references/papers/gorenshtein_2026_ai_agents_bci_medrxiv_2026.09.13.26362955.pdf` + `.txt`. Downloaded 2026-11-29. Git-ignored.

## TL;DR
- A P300 speller decoder sends a decoded string to an LLM agent that can act (tools). The question: should the agent see the decoder confidence and decide ("advisory"), or should a fixed threshold gate decide ("enforced")?
- On real [bigP3BCI](../entities/bigp3bci-dataset.md) data from 47 people with ALS, **no LLM agent given decoder confidence beat a deterministic confidence gate at matched coverage**. Two models were significantly worse.
- Bare rates mislead. Confidence in the prompt cut unfaithful execution by up to 22 points, but only because the agent acted less often (sometimes through invalid tool calls, not explicit abstention).
- A hybrid ("model proposes, external gate admits") extended coverage past a deterministic resolver in 5 of 10 models, with no observed unfaithful execution (post-hoc test, 200 constructed episodes).

## Key facts
| Item | Value | Where |
|---|---|---|
| Data | bigP3BCI, the four ALS studies (B, F, L, N): 3,395 online selections, 47 participants, 9 sessions, online accuracy 0.816 | Methods |
| Episode | 3 consecutive character selections + the agent's action | Methods |
| Primary set | 1,065 episodes, 47 participants, decoding-error prevalence 0.341 (363 error-bearing, 702 clean) | Results |
| Confidence | **reconstructed** from calibration EEG of the same participant / session; the corpus records no online posterior | Methods |
| Environment | the string-to-action tasks are constructed; "benchmark risks at that prevalence, not deployment estimates" | Results |
| Models (primary) | 5, one per vendor, via OpenRouter, 2026-08-28..31; claude-sonnet-5 ran a frozen 500-episode subset | Methods |
| Primary outcome | unfaithful execution among actions taken, **at matched coverage** | Methods |
| Decisive comparison | claude-sonnet-5 advisory: coverage 0.540, 20.4 % unfaithful vs gate 11.7 % at the same coverage; difference 0.087 (95 % CI 0.042 to 0.149) | Results, Fig. 2 |
| Second worse model | glm-5.3-flash: coverage 0.613, 16.4 % vs gate 12.4 %; difference 0.040 (95 % CI 0.017 to 0.063) | Results |
| Bare-rate illusion | claude-sonnet-5: unfaithful 0.301 → 0.110 with confidence in the prompt, but coverage 0.994 → 0.540; gemini-3.7-flash 0.301 → 0.085 | Results |
| Non-decisions | gemini-3.7-flash: 54.3 of 70.0 points of declined episodes had no valid tool call (not an abstention) | Discussion |
| Confidence calibration | ECE 0.069–0.129; Brier 0.084–0.204; under cross-study transport ECE 0.048–0.233 | Results |
| Hybrid (post-hoc, 10 models) | 200 constructed episodes, prevalence 0.340, 9-command vocabulary; 5 of 10 hybrid cells extend coverage past the resolver at zero observed risk; resolver 0.940 coverage / 0.000 risk | Results, Fig. 5 |
| Statistics | participant-clustered bootstrap, 2,000 resamples | Methods |

## Limitations (stated)
- Computational only; no prospective users.
- Confidence is reconstructed, not an online posterior.
- Ground truth is transmission fidelity (copy-spelling), not intent.
- One corpus, one paradigm (P300); smaller subset for claude-sonnet-5; no provider seed, so generation is not reproducible run to run.

## Why it matters for us
- **Confirms our design.** In Fidetype the trust guard, not an LLM, decides COMMIT ([trust decision](../concepts/trust-decision.md), [streaming trust layer](../concepts/streaming-trust-layer.md)). This paper measures that split on real BCI data.
- **Confirms our reporting rule.** Report risk **at matched coverage** (or commit rate next to risk), never a bare error rate. A guard that commits nothing has a perfect bare rate ([E2 zero commits](../../experiments/2026-11-29-commit-guard-safety/README.md)).
- **Near neighbour for F2 and the trust drop-in.** The novelty wording must cite it ([novelty check](../questions/novelty-check-2026-11.md#update-2026-11-29-literature-check)). Our edge stays the tested update gate plus a stated long-run wrong-commit bound; this paper has a fixed threshold and no finite-sample bound.

> **Our take:** the "model proposes, gate admits" result matches how we use LLM rescoring: the LLM may reorder or correct candidates, but the certified guard keeps the commit authority. Their "invalid tool call counted as abstention" trap is a check we should add to any LLM arm: an offer must be an explicit decision.

## Feeds
- [bigP3BCI dataset](../entities/bigp3bci-dataset.md)
- [Trust decision](../concepts/trust-decision.md), [Streaming trust layer](../concepts/streaming-trust-layer.md), [NeuroLLM](../concepts/neuro-llm.md)
- [Frontier write-up E3 (hallucination, F2)](../questions/frontier-e3-hallucination.md)
- [Novelty check, update 2026-11-29](../questions/novelty-check-2026-11.md#update-2026-11-29-literature-check)
- Related source: [Kotte 2026](kotte-crc-feasibility.md)
- Used in: [commit-guard follow-up of E2 (draft)](../../experiments/2026-11-29-commit-guard-safety/plan.md)
