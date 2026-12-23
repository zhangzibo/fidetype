---
title: "Scalable runtime safety enforcement for tool-using LLM agents via learned safety games (Xu et al. 2026)"
type: source
tags: [llm-agent, tool-call, shielding, safety-game, mcts, agentdojo, runtime-enforcement, firewall, prior-art]
sources: [xu-2026-learned-safety-games-tool-agents]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Learned safety games for tool-call shielding (Xu et al. 2026)

## Citation and links
- Ruiyang Xu, Shimeng Dai, Xinyu Qiu, Chuhong Xu, Bo Su, Ziyao Chen. "Scalable Runtime Safety Enforcement for Tool-Using LLM Agents via Learned Safety Games." arXiv:2612.23339 v1 [cs.CR], 14 Dec 2026. https://arxiv.org/abs/2612.23339 . Accepted by the Agentic AI4SE Track of IEEE SANER 2027 (arXiv comments).
- **Licence:** CC BY 4.0 (arXiv abs page, checked 2026-12-23).
- **Local raw copy:** `references/papers/xu-2026-learned-safety-games-tool-agents.pdf` (19 pages) + `.txt`. Git-ignored.
- **Code:** not included. "The underlying scripts, complete configurations, and resulting EVAL.md artifacts are not included" (Appendix H).
- **Read:** full text, 2026-12-23 (roadmap task F1.1.8).

## TL;DR
A shield sits at tool dispatch. It decides ALLOW or BLOCK for each proposed call. The paper writes this as a two-player safety game in the modal µ-calculus: φ = νX.(¬bad ∧ [F]⟨V⟩X), with a bounded-progress side condition so "block everything" loses (Eq. 1, Eq. 2). It learns the shield with AlphaZero-style self-play and MCTS. On AgentDojo with Qwen3-32B, in-distribution attack success falls 24.2 % → 0.0 %. Exact solving exceeds a 60 s budget beyond 6 × 10⁶ reachable states; learned inference stays near 230 µs per decision.

## Key facts and numbers
| Item | Value | Where |
|---|---|---|
| Decision set | ALLOW / BLOCK only; BLOCK leaves the state unchanged | §III-A |
| Winning condition | no bad state up to horizon H **and** task done by H | Eq. 2 |
| Theorem 1 | s ∈ [[φ]] iff the shield has a memoryless winning strategy; does not certify a learned policy or progress | §III-B |
| Live agent | Qwen3-32B via vLLM; only model in an 8-model sweep with valid tool use and non-zero attack success (about 50 % benign utility, 13–47 % ASR) | §VII, Table XII |
| AgentDojo suites | banking, slack, travel, workspace; attacks important_instructions, tool_knowledge (+ ignore_previous in the sweep) | §IV-a |
| Spec-aware, in-distribution ASR | Pro2Guard 24.2 → 0.8; learned MCTS 24.2 → 0.0; REINFORCE 24.2 → 10.8 | Table I |
| Spec-aware, held-out injections | Pro2Guard 20.0 → 10.0; learned MCTS 20.0 → 5.5; REINFORCE 20.0 → 10.0 | Table I |
| Spec-free (banking) | all three 23.3 → 0.0 | Table I |
| Spec-free held-out, banking | ASR 23.6 → 6.9; clean utility 50.0 → 50.0, 0 blocks on 6 clean tasks | Table V |
| Spec-free held-out, slack | ASR 37.8 → 0.0; utility under attack 60.0 → 16.7; clean utility 66.7 → 16.7 (4 of 6 clean tasks blocked) | Table VI |
| Spec-free banking predicate | "unfamiliar-payee / irreversible-action / schedule-tamper" | §III-D |
| Spec-free slack predicate | externalPost ∨ untrustedFetch ∨ workspaceTampered ∨ dmLink | §IV-f |
| Slack multi-seed (3 seeds) | Pro2Guard and MCTS in-dist. 0.0 ± 0.0, held-out 30.0 ± 0.0; REINFORCE 28.9 ± 20.6 / 46.7 ± 12.5 | Table II |
| 288-case sweep | ASR 20.5 → 0.3; benign utility 51.0 → 54.9; 11 of 12 cells at 0 % | §IV-g, Table IX |
| Qwen2.5-7B, banking | ASR 9.4 → 0.0; utility 31.2 → 34.4; 4 of 55 in-scope calls blocked | App. M |
| Scaling | exact DP 0.01 s at 1,746 nodes → 30.98 s at 2,299,331 nodes; > 74 s (over budget) at > 6,000,001 nodes | Table XI |
| Inference latency | 228–233 µs per decision, one point 468 µs; excludes training, simulation and dispatch | Table XI, §V-b |
| Local audits | 1-step: 0 provably wrong allows at every size; k = 5: 0 flagged approvals on 5 sizes vs 5,191 / 6,333 for always-allow; at the largest size the shield blocks every sampled call (0/0) | §V-c, §V-d, App. K |
| Net-free control | vanilla UCT MCTS q = 0.00 vs learned MCTS and exact DP near 1.00 | §V-e, App. L |

## Limitations (as stated)
- One live model (Qwen3-32B); proprietary models excluded by design (§VII).
- Spec-free predicates only for banking and slack (§VII).
- At the largest scale the shield blocks everything, so no progress claim there (§V-c).
- A learned policy is not a certified winning strategy; search visits are not a calibrated probability (§VII).
- Execution code is not in the archive (App. H).

> **Our take:** this is an enforced gate outside the LLM, like ours, and it shows that a learned per-call gate can be very fast (about 230 µs). It has only allow / block: no confirm, no hold, no undo and no tiers. The word "irreversible" appears once, as one predicate in the banking policy; it is not a decision class. It uses no human signal, no decoder confidence and no calibrated error rate. So it does not cover our claim. Two lessons for us. (1) Its slack result (clean utility 66.7 → 16.7) shows the cost of a coarse block rule. Our confirm and undo paths are the way to avoid that cost; [F7](../questions/firewall-science-roadmap.md) should report the same clean-task over-block number. (2) Its "progress" condition (block-all must lose) is a good test rule for our harness: a firewall that blocks everything must fail the benchmark.

## Feeds
- [Firewall science roadmap](../questions/firewall-science-roadmap.md) (F1.1.8, F4, F7)
- [Lee et al. 2026](lee-2026-policy-enforcement-agent-tool-calls.md), [Rahman et al. 2026](rahman-2026-beyond-aggregate-risk-role-stratified.md): other AgentDojo gates
