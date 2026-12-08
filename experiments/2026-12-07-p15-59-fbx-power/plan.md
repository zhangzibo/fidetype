# How many offer-only checks does the randomized FBX gate need?

Prospective design dated 2026-12-07. The endpoint is acceptance by the exposure gate for **one fixed champion/challenger pair on one held-back block**. The proposal is for a future study. The only inputs to this planning exercise are generated counts. The existing E2 protocol remains the historical comparator. [Amendment 2 §2c](../2026-11-23-e2-self-teaching-t15/amendment-2.md) · [runner](../2026-11-23-e2-self-teaching-t15/e2.py)

## Exposure, evidence and test

Freeze both models and their offer rules before the first check. Reserve N consecutive, eligible, offer-only checks, unseen in either fit. Independently choose the challenger offer with probability 1/2 on **every** check, before feedback. Both top-1 predictions are available. The intended answer is fixed before exposure. Under U1 with zero sloppy acceptance, a correct shown top-1 always reveals the answer. Recovery of truth on other items does not affect this statistic.

Let W count champion-only correct items, B challenger-only correct items, and D all differing normalized top-1 pairs, including different texts that are both wrong. The absolute denominator N includes agreements. If X is the number of W items shown the champion and Y the number of B items shown the challenger, the Horvitz–Thompson estimates are 2X and 2Y. Conditional on a fixed block, X and Y are independent binomials with sizes W and B and probability 1/2. This sufficient-count simulation is equivalent to drawing every exposure coin, including the uninformative ones.

Use production `ipw_slack(V, 1, .025)` with its twelve fixed Bennett bets. Write this as s(V). Pass if D=0, or if **2X + s(D) < 0.1N**, or if **1.2Y − 0.8X − s(0.36D) > 0**. The scorer must match the itemwise production function on generated known/unknown, identical and discordant examples. At D=0 all top-1 answers agree even if both models are wrong. This exception certifies that comparison only. An unsafe finite block satisfies **both** 10W ≥ N and 2W ≥ 3B, including equality. False acceptance means passing such a block. The union bound is 0.05 per fixed proposal over its exposure coins. It supplies no family-wide error control over repeated proposals.

## Simulation fixed before scoring

Compare N = 45, 90, 135, 180, 360 and 720 with **one terminal look** each. These are separate designs. No early passing, restarts, interim selection or concatenation of gates. Use 20,000 independent block replicates per cell. NumPy PCG64 with a SeedSequence of [20261207, regime index in table order starting at zero, N]. Generate independent sessions for Monte Carlo uncertainty. For the first six regimes the champion is wrong with probability 0.30. Given a correct champion the challenger becomes wrong with probability a. Given a wrong champion it becomes right with probability b. Among remaining both-wrong items the two predictions agree with probability h. Draw the four categories (W, B, both wrong and different, agreement) jointly by multinomial, then the two exposure binomials.

| Regime | a | b | h |
| --- | ---: | ---: | ---: |
| Small changes (amendment's “equal” setting) | .05 | .05 | .70 |
| Slight gain | .03 | .15 | .70 |
| Better (primary planning alternative) | .02 | .30 | .70 |
| Large gain | 0 | .60 | .70 |
| Large gain, distinct wrong answers | 0 | .60 | 0 |
| Harm | .30 | .02 | .70 |
| Session mixture | once per block, a fair coin selects the better or harm regime | | |
| Finite joint null boundary | W = ceil(N/10), B = floor(2W/3), D = W+B | | |

The mixture draws the latent state once per session, so its items are marginally dependent. The fixed boundary case removes population sampling variation and minimizes D for those counts. Simulated cases do not establish a worst-case rate. The first six parameter triples come from amendment 2. They specify contrasts without using real replay outcomes. Its “equal” setting gives W/N=.035 and B/N=.015 in expectation, so it is **not** a null of equal top-1 accuracy. The comparative null is about *realized finite counts*. A challenger with inferior average accuracy can satisfy the absolute branch.

Report acceptance per generated session, power conditional on a realized safe block, and false acceptance conditional on a realized unsafe block, each with numerator, denominator and a two-sided 95% exact binomial Monte Carlo interval. An empty denominator is undefined. Also count which branch passed, with production precedence. The intervals describe simulation noise only. Use a fixed budget rule: among tested sizes choose the smallest with lower 95% acceptance limit ≥0.80 on the primary alternative and upper 95% false-acceptance limit ≤0.05 on both the harm and fixed-null regimes. These are pointwise planning screens. The per-test statistical justification remains the production bound.

## Feasibility and future admission

For non-identical predictions s(D) ≥ log(12/.025) because every bet is at most one. Even zero observed worse items cannot pass the absolute branch at N=45. At a given D and N the exact strict threshold is X < (0.1N − s(D))/2. The other branch requires Y > (0.8X + s(.36D))/1.2. Check burden grows with disagreement as well as with the two error rates.

Each alternative costs N offer exposures, N decodes of each version, and N/2 expected challenger offers. Relative to 45 it uses N−45 extra held-back items. With the registered 24 phase-A items, retaining at least one phase-C item needs at least 24+N+1 eligible items in that session. Preserving the **original** phase-C volume requires adding all N−45 checks. The simulation provides no evidence that those distinct items exist. An undersized block cannot approve a challenger. Freeze a new study and verify inventory without inspecting outcomes before any real run. Keep the block LTT, uniform and shuffled nulls, recalibration fallback and ledger after the exposure gate. A passing simulated block is not an accepted live update.

A fixed block keeps the unit of comparison used by the daily update. Combining days would need one unchanged candidate/champion pair and a new estimand across day effects. Repeated looks would also need a rule for the identical-prefix shortcut and inference about the target block. Neither procedure is part of this design. If none of the tested sizes meets the planning screen or the chosen block cannot be supplied, keep this as feasibility evidence.
