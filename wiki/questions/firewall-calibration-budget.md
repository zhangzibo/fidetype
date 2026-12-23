---
title: "Firewall calibration budget: how many labelled trials each tier needs"
type: question
tags: [firewall, conformal, risk-control, learn-then-test, calibration, tiers, agent-safety, internal]
sources: [conformal-risk-control, learn-then-test, adaptive-conformal-inference, conformal-beyond-exchangeability]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Firewall calibration budget

This page does roadmap tasks F4.1.1, F4.1.2, F4.1.3 and F4.2.5 of the [firewall roadmap](firewall-science-roadmap.md#f4-decision-rules-and-guarantees). It asks one question: how many labelled trials does each tier need before a statistical promise is possible, and how long does a user take to collect them?

**Short answer.** T0 and T1 reach a useful CRC threshold within hours to days. T2 needs weeks to months. T3 needs years. So T3 always confirms, and the page claims no statistical promise for T3.

All numbers come from [budget.py](../../experiments/2026-12-23-firewall-calibration-budget/budget.py) (numpy only, no data). Output: [budget.json](../../experiments/2026-12-23-firewall-calibration-budget/results/budget.json).

## 1. The CRC theorem and its assumptions (F4.1.1)

Source: A. N. Angelopoulos, S. Bates, A. Fisch, L. Lei, T. Schuster, "Conformal Risk Control", [arXiv 2208.02814](https://arxiv.org/abs/2208.02814) ([source page](../sources/conformal-risk-control.md), [concept](../concepts/conformal-risk-control.md)).

| Part | Statement |
|---|---|
| Data | n calibration items and one new item. Each item gives a loss function L_i(λ). |
| Rule | λ̂ = inf { λ : (n / (n + 1)) · R̂_n(λ) + B / (n + 1) ≤ α }, with R̂_n the mean calibration loss |
| Promise | E[L_{n+1}(λ̂)] ≤ α |
| Assumption 1: exchangeable | The n + 1 items are exchangeable (for example i.i.d.). Same person, same session, same decoder. |
| Assumption 2: monotone | L_i(λ) is non-increasing in λ. A larger λ is safer (more confirms, fewer direct "do" decisions). |
| Assumption 3: bounded | 0 ≤ L_i(λ) ≤ B for all λ. The safest λ gives loss 0 (confirm everything). |
| Kind of promise | Marginal and in expectation. One session can be above α ([M2-13](m2-13-conformal-result.md): 41–45 % of splits above 0.05, 95th percentile 0.071–0.076). |

**Feasibility.** At the safest λ the empirical risk is 0. The rule still adds B / (n + 1). So a threshold exists only if B / (n + 1) ≤ α, which gives **n ≥ B/α − 1**. Below this n, CRC must confirm every action.

**Usefulness.** A feasible n is not enough. At n = B/α − 1 the correction uses all of α, and the rule permits no observed wrong action. We call n useful when the correction uses at most half of α: B / (n + 1) ≤ α/2, which gives **n ≥ 2B/α − 1**. The empirical risk then has about α/2 of room.

B is the loss bound. B = 1 is a 0/1 wrong-action loss. B = 5 or 10 is a cost-weighted loss where a wrong action costs 5 or 10 times a lost action (as in task F4.2.2).

### Table 1. Smallest n for CRC (one tier, one user)

| α | B | n feasible (B/α − 1) | n useful (2B/α − 1) | Empirical-risk room at n useful |
|---|---|---:|---:|---:|
| 1 % | 1 | 99 | 199 | 0.50 % |
| 1 % | 5 | 499 | 999 | 0.50 % |
| 1 % | 10 | 999 | 1,999 | 0.50 % |
| 2 % | 1 | 49 | 99 | 1.01 % |
| 2 % | 5 | 249 | 499 | 1.00 % |
| 2 % | 10 | 499 | 999 | 1.00 % |
| 5 % | 1 | 19 | 39 | 2.56 % |
| 5 % | 5 | 99 | 199 | 2.51 % |
| 5 % | 10 | 199 | 399 | 2.51 % |
| 10 % | 1 | 9 | 19 | 5.26 % |
| 10 % | 5 | 49 | 99 | 5.05 % |
| 10 % | 10 | 99 | 199 | 5.03 % |

The n scales as B/α. A tenfold cost weight costs ten times the trials.

## 2. Days to reach n per tier (F4.1.2)

### Inputs

| Input | Value | Status |
|---|---|---|
| T3 share (irreversible) | 0.8 % | Published: "only 0.8% of actions appear to be irreversible" (Anthropic, "Measuring AI agent autonomy in practice", 18 Feb 2026, [link](https://www.anthropic.com/research/measuring-agent-autonomy)). Public API tool calls, not BCI users. |
| T0 / T1 / T2 shares | 70 % / 20 % / 9.2 % | **Our assumption.** Not measured. |
| Actions per day | 20, 100, 500 | **Our assumption.** A light, medium and heavy agent user. |
| Target per tier (α, B) | T0 (10 %, 1), T1 (5 %, 1), T2 (2 %, 5), T3 (1 %, 10) | **Our assumption.** Stricter targets and larger cost weights for higher tiers. |

### Table 2. Days to reach n per tier, at the tier targets

| Tier | Share | α, B | n feasible / useful | Labelled per day (20 / 100 / 500 actions) | Days to feasible n (20 / 100 / 500) | Days to useful n (20 / 100 / 500) |
|---|---:|---|---:|---|---|---|
| T0 | 70 % | 10 %, 1 | 9 / 19 | 14 / 70 / 350 | 0.6 / 0.1 / 0.0 | 1.4 / 0.3 / 0.1 |
| T1 | 20 % | 5 %, 1 | 19 / 39 | 4 / 20 / 100 | 4.8 / 0.9 / 0.2 | 9.8 / 1.9 / 0.4 |
| T2 | 9.2 % | 2 %, 5 | 249 / 499 | 1.84 / 9.2 / 46 | 135 / 27 / 5.4 | 271 / 54 / 10.8 |
| T3 | 0.8 % | 1 %, 10 | 999 / 1,999 | 0.16 / 0.8 / 4 | 6,244 / 1,249 / 250 | 12,494 / 2,499 / 500 |

### Table 3. Same, at one common target (α = 1 %, B = 1, feasible n = 99)

| Tier | 20 actions/day | 100 actions/day | 500 actions/day |
|---|---:|---:|---:|
| T0 | 7.1 days | 1.4 days | 0.3 days |
| T1 | 24.8 days | 5.0 days | 1.0 days |
| T2 | 53.8 days | 10.8 days | 2.2 days |
| T3 | 619 days | 124 days | 24.8 days |

Even at the mildest target, a medium user needs about four months of T3 actions for a feasible n. That n is not yet useful.

### What counts as one calibration item

The days above are **lower bounds**. They count every action as one labelled item. CRC needs a known loss for each calibration item: was the action right or wrong? The information that moves the threshold comes from the labelled wrong-action events. This has five effects.

| Effect | What it means |
|---|---|
| Labels are not free | A label comes from an outcome: an explicit confirm, an undo, a veto or a later correction. An action with no outcome is not a calibration item. |
| Silent errors | A wrong action that the user does not notice gets the label "correct". This biases R̂ low and makes CRC less strict than it should be. |
| Few wrong events | At a decoder wrong rate p, n items hold about n·p wrong events. For example, 199 items at p = 5 % hold about 10. The threshold then rests on few events. |
| Only wrong events labelled | If only undos and vetoes are logged, the set holds only wrong events. It is not an exchangeable sample of actions. CRC does not apply to it. |
| The label channel is decoded | In a BCI the confirm or undo is itself a decoded signal ([KnowNo](https://arxiv.org/abs/2307.01928) assumes a faithful human). Label noise enters the calibration set. |

> **Our take:** pooled calibration across people (task F4.1.4) is the only way to reach a T2 promise on a realistic time scale. It changes the promise: exchangeability then holds across people, not within one person. A per-person check must follow.

## 3. Rule: T3 always confirms (F4.1.3)

> **Rule F4-T3.** Every T3 action (irreversible or external: send, pay, delete) waits for an explicit, out-of-band confirm gesture before it runs. The firewall claims **no statistical promise** for T3. The rule is a policy, not a bound.

| Reason | Detail |
|---|---|
| Budget | At α = 1 %, B = 10 a user needs 999 labelled T3 trials for a feasible threshold. At 100 actions a day and 0.8 % T3 share, this takes about 1,249 days (Table 2). |
| Drift | CRC needs exchangeable data. Under shift, the paper's weighted version adds a term of order B times a total-variation distance between the calibration and test distributions ([CRC](../sources/conformal-risk-control.md); see also [conformal beyond exchangeability](../sources/conformal-beyond-exchangeability.md)). For T3, B is large, so a small shift gives a large slack. M2-13 already saw drift raise the wrong-commit rate from 0.0483 to 0.0625 within one day ([M2-13](m2-13-conformal-result.md)). |
| ACI is only long-run | [Adaptive conformal inference](../sources/adaptive-conformal-inference.md) holds for any sequence, but only as a long-run average: slack (max(α₁, 1 − α₁) + γ) / (γT), about 0.2 at γ = 0.005 and T = 1,000. One irreversible action is not a long run. |
| Expectation, not each action | CRC bounds the mean loss. T3 harm cannot be averaged out after the fact. |

Rules that go with F4-T3:

1. **The confirm channel is explicit and out of band.** It is a separate gesture (for example a physical key, a deliberate EMG gesture or a dwell on a confirm target). It is not the decoded intent that proposed the action.
2. **An explicit cancel always exists.** At every tier and in every hold, the user can cancel with an explicit gesture.
3. **The ErrP is never the only veto.** An [error-related potential](../concepts/error-related-potentials.md) after a confirm can still block a T3 action. Its absence never admits one. A missing or bad signal blocks the action (the no-signal row of the [tier table](firewall-science-roadmap.md#the-idea-in-one-table)).
4. **No statistical wording for T3.** Docs and papers must not state a wrong-action bound for T3.

## 4. Choosing the do and block cut-offs together: Learn-then-Test (F4.2.5)

Source: A. N. Angelopoulos, S. Bates, E. J. Candès, M. I. Jordan, L. Lei, "Learn then Test", [arXiv 2110.01052](https://arxiv.org/abs/2110.01052) ([source page](../sources/learn-then-test.md), [concept](../concepts/learn-then-test.md)).

A T2 gate has two cut-offs: λ = (λ_do, λ_block). Above λ_do it acts. Below λ_block it blocks. Between them it confirms. CRC needs one monotone parameter. LTT does not.

| Step | LTT method |
|---|---|
| 1 | Fix a grid of K candidate pairs (λ_do, λ_block) **before** the calibration data is seen. |
| 2 | For each pair, test H0: R(λ) > α with a valid p-value. For a 0/1 loss: an exact binomial tail. For a loss in [0, 1]: Hoeffding–Bentkus. |
| 3 | Reject with a family-wise error rate (FWER) procedure at level δ. Bonferroni: each test at δ/K. Fixed-sequence: test along a path fixed in advance, from the safest pair, and stop when a test does not reject (no K cost). |
| 4 | Pick any rejected pair, for example the one with the fewest confirms. |
| Promise | P(R(λ̂) ≤ α) ≥ 1 − δ over the calibration draw. This is a high-probability promise, not only an expectation. |

### Table 4. Smallest n for LTT, best case (zero wrong actions in calibration)

Loss = B · 1[wrong], so the wrong-rate target is α/B. With zero wrong items the binomial p-value is (1 − α/B)^n. Bonferroni needs (1 − α/B)^n ≤ δ/K. K = 1 is also the fixed-sequence case.

| α | B | δ | K = 1 | K = 10 | K = 100 | K = 400 | CRC feasible / useful |
|---|---|---|---:|---:|---:|---:|---:|
| 1 % | 1 | 0.10 | 230 | 459 | 688 | 826 | 99 / 199 |
| 1 % | 1 | 0.05 | 299 | 528 | 757 | 895 | 99 / 199 |
| 2 % | 1 | 0.10 | 114 | 228 | 342 | 411 | 49 / 99 |
| 5 % | 1 | 0.10 | 45 | 90 | 135 | 162 | 19 / 39 |
| 10 % | 1 | 0.10 | 22 | 44 | 66 | 79 | 9 / 19 |
| 2 % | 5 | 0.10 | 575 | 1,149 | 1,724 | 2,070 | 249 / 499 |
| 1 % | 10 | 0.10 | 2,302 | 4,603 | 6,905 | 8,290 | 999 / 1,999 |

What it costs:
- **Tail control costs about 2.3× CRC's feasible n** at K = 1 and δ = 0.1 (n ≈ ln(1/δ) · B/α against B/α).
- **The grid adds about ln K · B/α trials** under Bonferroni. A 10 × 10 grid (K = 100) roughly triples the n at K = 1. These are best-case numbers: each observed wrong action raises n.
- **Fixed-sequence avoids the K cost** if the pairs can be put on one path where risk falls monotonically, for example widening the confirm band from both sides. Then the gate is in effect one-dimensional again.

> **Our take:** for T2 use LTT with a short fixed-sequence path (widen the confirm band), not a full 2-D Bonferroni grid. M2-13 already showed LTT gives a tighter tail (95th percentile 0.056–0.061 against 0.071–0.076 for CRC) at a small speed cost ([M2-13](m2-13-conformal-result.md)). For T2 at α = 2 %, B = 5 a per-person LTT needs at least 575 labelled trials: about 63 days at 100 actions a day. This again points to pooled calibration (F4.1.4). A second risk, the lost-action rate, can be added as a second null for each pair. The pair passes only if both nulls are rejected; check this construction against the LTT text before use.

## Limitations

- All rates per day are assumptions. The 0.8 % share comes from public API agent traffic, not from BCI users.
- The tier targets (α, B) are drafts. Task F3.1.2 will fix the tier definitions.
- We read the CRC and LTT abstracts and use the method from our knowledge of the papers. The exact form of the CRC shift term needs a check against the paper text (task F4.3.5).
- No data was used. This page gives sizes, not results.

## Related

- [Firewall roadmap](firewall-science-roadmap.md), section F4
- [M2-13 conformal result](m2-13-conformal-result.md), [ghost conformal application](ghost-conformal-application.md)
- [Conformal risk control](../concepts/conformal-risk-control.md), [Learn then Test](../concepts/learn-then-test.md), [adaptive conformal inference](../concepts/adaptive-conformal-inference.md)
