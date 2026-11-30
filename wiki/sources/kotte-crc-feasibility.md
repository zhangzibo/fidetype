---
title: "When Can Conformal Risk Control Certify LLM Outputs? (Kotte 2026)"
type: source
tags: [conformal, crc, abstention, feasibility, selective-prediction, shift, aci, anytime-valid, f1, commit-guard]
sources: [kotte-crc-feasibility]
updated: 2026-11-29
---

# When can conformal risk control certify LLM outputs? (Kotte 2026)

## Citation and links
- V. Kotte. "When Can Conformal Risk Control Certify LLM Outputs? Bounds, Impossibility, and Adaptation for Structured Generation." arXiv:2606.29054 (v1 2026-06-27, v2 2026-09-07), preprint. https://arxiv.org/abs/2606.29054 . Independent researcher.
- **Licence:** CC BY 4.0 (arXiv abstract page, checked 2026-11-29).
- **Code:** "code on publication" (§ Limitations); not released at v2.
- **Local raw path:** `references/papers/kotte_2026_crc_certify_llm_arxiv_2606.29054.pdf` (v2) + `.txt`. Downloaded 2026-11-29. Git-ignored.

## TL;DR
- The paper asks when [conformal risk control](../concepts/conformal-risk-control.md) (CRC) can certify an abstention threshold for structured LLM outputs (NER, QA, classification, JSON).
- **Feasibility floor:** if the base risk µ is above the target α, any distribution-free method must abstain on at least **(µ − α) / (M − α)** of the inputs. M is the largest possible loss. The floor is attained, so it is a tight limit, not only a lower bound. See [abstention floor](../concepts/abstention-floor.md).
- **Shift:** under cross-dataset shift (µ > α), static CRC and every tested [ACI](../concepts/adaptive-conformal-inference.md) step size miss the target on **14 of 16** transfers.
- **Emit-only feedback obstruction:** if the loss is seen only on emitted items, no procedure can guarantee anytime emitted-risk control under arbitrary shift (Prop. 8). A full-feedback anytime-valid monitor has **0 / 16** violations on the same transfers, but it abstains on all of them, because all 16 are infeasible.

## Key facts
| Item | Value | Where |
|---|---|---|
| Setup | score s(x, ŷ) in [0, 1]; emit when s ≥ λ; target E[R \| s ≥ λ] ≤ α with probability ≥ 1 − δ (δ = 0.1); risks in [0, 1] | §2 |
| Feasibility floor | abstain ≥ (µ − α) / (M − α); M = ess sup R; attained by the two-point law R ∈ {0, M} with a perfect score | Prop. 3, §2 |
| M on their losses | M = 1.00 for NER / QA / CLS, so the floor is the standard (µ − α) / (1 − α); JSON M ≤ 0.33 | §2 |
| Floor at α = 0.10 | NER 40.0 % (µ = 0.46), QA 57.8 % (µ = 0.62), CLS 35.6 % (µ = 0.42) minimum abstention | §3 |
| Benchmark size | 716 configurations: 6 open-weight models (3B–72B), 8 datasets, 6 scores; all reported | §1, §3 |
| Heuristic abstention | violates the target on 7.5–12.5 % of settings | Abstract |
| Certified at strict targets (α ≤ 0.20) | 51 / 72 / 80 configurations (Hoeffding / Bernstein / e-CRC); nested; Bernstein +41 % over Hoeffding | Abstract, Prop. 2 |
| Certified at relaxed targets | α = 0.30: NER 16 %, QA 8 %, CLS 11 %; α = 0.40: NER 28 %, QA 13 %, CLS 19 %; JSON near 100 % | §3 |
| Bound ordering | reverses (Hoeffding vs Bernstein) above a closed-form α*(n, δ); minimal sufficient set {Hoeffding, e-CRC} | Prop. 7 |
| Shift (cross-dataset) | every target has µ = 0.40–0.84 > α = 0.10; violated on 14 / 16 runs by static CRC and every tested γ ∈ [0.001, 0.1] (7 values); ACI violations 11 / 16 at γ = 0.01 on effective risk; compliant ACI runs abstain 75–100 % | §3, (iii) |
| Gradual shift | ACI still helps: 60 % → 4 % (temporal), < 12 % (severity sweep) | §1 |
| Full-feedback monitor (SAVeR-FF) | 0 / 16 violations at mean abstention 1.00 on the shift transfers (all infeasible, floors 0.33–0.83); on feasible streams it emits 65–97 % | §3.6, App. Q |
| Emit-only obstruction | with risk seen only on emitted inputs, any anytime-valid procedure that emits can be forced to violate; ACI uses emit-only feedback | Prop. 8 |
| Recipe | (1) compute µ and check µ < α; (2) pick the bound; (3) under shift re-check feasibility and use a full-feedback monitor | §6 |

> **Contradiction:** the literature check of 2026-11-29 said the monitor "certifies 0 of 16". The paper says it has **0 / 16 violations** and abstains on all 16 (mean abstention 1.00), because every transfer is infeasible (App. Q). It is safe, not useful, on those runs. This page uses the paper's wording.

## Limitations (stated)
- Guarantees are probabilistic (δ = 0.1) and assume i.i.d. calibration data; shift voids them.
- ACI conclusions cover only γ ∈ [0.001, 0.1].
- MMLU sets are small (n = 400); QA has only two datasets; the 72B model has only two scores.
- Text tasks with LLMs, not BCI. No neural data.

## Why it matters for us
- **E2 zero commits.** E2 commits 0 of 4,495 phase-C items ([commit-guard plan](../../experiments/2026-11-29-commit-guard-safety/README.md)). When the error rate of the candidate items is above α, a valid guard must abstain on most of them. The floor gives a closed-form pre-check before a run.
- **Shift and ACI.** Day-to-day neural drift is a shift. Our bounds must state their exchangeability window (per session) and must not rest on ACI alone ([ACI limits](../concepts/adaptive-conformal-inference.md#limits)).
- **Feedback model.** Prop. 8 matters for the [F1 guarantee scope](../questions/f1-guarantee-scope.md): if the user labels only committed text, the loss is "emit-only". A guarantee then needs labels on offered items too (we have them when the user picks or corrects an offer) or forced exploration (the IPW audit).

> **Our take:** the floor is for selective risk (errors among commits). The E2 headline risk is wrong commits over **all** items; there an offer has loss 0 and abstention is free, so the floor does not force abstention in the same way. Both readings are in the [commit-guard plan](../../experiments/2026-11-29-commit-guard-safety/plan.md) (section 1b). The useful lesson is the order of work: measure µ on the candidate unit first (sentence vs word prefix), then choose α. A prefix commit unit lowers µ.

## Feeds
- [Abstention floor (concept)](../concepts/abstention-floor.md)
- [Conformal risk control](../concepts/conformal-risk-control.md), [Learn then Test](../concepts/learn-then-test.md), [ACI](../concepts/adaptive-conformal-inference.md)
- [Frontier write-up E2 (self-teaching)](../questions/frontier-e2-self-teaching.md), [F1 guarantee scope](../questions/f1-guarantee-scope.md)
- [Novelty check, update 2026-11-29](../questions/novelty-check-2026-11.md#update-2026-11-29-literature-check)
- Related source: [Gorenshtein et al. 2026](gorenshtein-agents-bci.md) (gate vs agents at matched coverage)
- Used in: [commit-guard follow-up of E2 (draft)](../../experiments/2026-11-29-commit-guard-safety/plan.md)
