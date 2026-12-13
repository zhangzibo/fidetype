---
title: "Reliability-Aware Score for ASR (Huang et al. 2026)"
type: source
tags: [asr, abstention, evaluation]
sources: [huang-ras-asr]
updated: 2026-12-12
---

# Reliability-Aware Score for ASR (Huang et al. 2026)

W. Huang, Y. Qiu, B. Li, Y. Guo, J. Peng, H. Wang, X. Chen and K. Yu. *RAS: a Reliability Oriented Metric for Automatic Speech Recognition*. arXiv:2604.24278v1 (2026). [Primary paper](https://arxiv.org/html/2604.24278v1)

**Licence.** arXiv perpetual, non-exclusive licence (v1). **Local raw path.** None used. Reviewed online.

## TL;DR

RAS scores a transcript that can mark uncertain spans with a placeholder. A higher score is better.

For a reference of $N>0$ words, RAS is $(C-g^{\alpha}_{N,M})/N$. Here $M$ is the hypothesis length, $g^{\alpha}$ is the minimum weighted edit cost, and $C$ counts correct matches in that alignment. A placeholder covering $k>0$ consecutive reference words costs $\alpha k$. Inserting a placeholder covering zero words costs $\alpha$. The listening study fitted $\alpha=0.5064$. Without placeholders equation (8) gives $1-[2(S+D)+I]/N$, where $S,D,I$ count substitutions, deletions and insertions. [Equations (1)–(8) and §4.2](https://arxiv.org/html/2604.24278v1#S2)

> **Our take:** One substitution and one insertion give the same WER for equal reference lengths, but the substitution costs twice as much in equation (8). RAS measures transcript utility per reference word. Paper 1 separately counts incorrect commitments and models time spent on fallback entry. [Error metrics](../concepts/error-metrics.md)
