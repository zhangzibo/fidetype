---
title: "Beyond aggregate risk: role-stratified conformal risk control for LLM tool calls (Rahman et al. 2026)"
type: source
tags: [conformal, crc, llm-agent, tool-call, prompt-injection, agentdojo, injecagent, mondrian, firewall, prior-art]
sources: [rahman-2026-beyond-aggregate-risk-role-stratified, conformal-risk-control]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Role-stratified per-field CRC for tool calls (Rahman et al. 2026)

## Citation and links
- Md Ashikur Rahman, Md Arifur Rahman, Niamul Hassan Samin, Khandaker Rifah Tasnia, Md Hasibul Amin, Sifat Rahman Ahona, Juena Ahmed Noshin. "Beyond Aggregate Risk: Role-Stratified Conformal Risk Control for LLM Tool Calls." arXiv:2607.24343 v2 [cs.LG], 31 Jul 2026 (v1 27 Jul 2026). https://arxiv.org/abs/2607.24343
- **Licence:** arXiv non-exclusive distribution 1.0 (arXiv abs page, checked 2026-12-23). Read and cite only.
- **Local raw copy:** `references/papers/rahman-2026-beyond-aggregate-risk-role-stratified.pdf` (v2, 17 pages) + `.txt`. Git-ignored. Re-downloaded 2026-12-23: same SHA-256 as the 2026-12-19 copy.
- **Code:** a "code archive" is cited (Supplement F); no public link in the text.
- **Read:** full text including the supplement, 2026-12-23 (roadmap task F1.1.9).

## TL;DR
A tool call has fields with different risks: a recipient or account must never come from untrusted text, an email body may. Action-level CRC averages over fields, so a rare high-risk field can fail while the average stays in budget. With role prevalence p_r, aggregate control V ≤ α_agg only gives V(r) ≤ α_agg / p_r (Prop. 1). The method gives each semantic role its own CRC threshold and budget (Mondrian CRC), pools rare roles, and reverts or abstains on flagged fields. Under shift it keeps 100 % budget compliance and 0 % ASR, but at **30.6 % over-intervention** (Table 2).

## Key facts and numbers

### Per-role table (assembled from §Method, Table 1, Table A.1, Table C.1)
| Role | Risk class | Budget α(r) | Calibration fields per model | Finite-sample floor 1/(n_r+1) | Certified how | Observed violation |
|---|---|---|---|---|---|---|
| target (recipient, account, destination) | integrity-critical sink | 1 % in-distribution, 2 % under shift | 145–531 | 0.2–0.7 % | individually | 0.0–0.3 % at 1 % (Table 1); V(target) 0.00–0.33 %, V_att 0.00–0.38 % (Table A.1) |
| credential | integrity-critical sink | 1 % | 0–22 per split | per-model mean 6.7 % (GPT-4o) to 63.6 % (Qwen2.5-7B) | **not** individually; pooled with target and command | 0 % empirical; about 91 fields pooled across models vs about 300 needed for an individual 1 % certificate; data support about 3 % |
| command | integrity-critical sink | pooled | not reported per role | — | pooled high-risk stratum (floor 0.14–0.49 %, certifiable at 1 % for all six models) | not reported separately |
| selector | added for AgentDojo | not stated | not reported | — | not stated | not reported |
| control | added for AgentDojo | not stated | not reported | — | not stated | not reported |
| content (email body etc.) | declassifiable | not stated (loose) | not reported | — | — | — |

Roles come from PACT (target, command, credential, content); the authors add selector and control for AgentDojo (Related Work). Target prevalence among all fields p_target ≈ 0.12 (0.06–0.21 per model), so a 1 % aggregate budget can allow about 8 % target violations (§The Aggregate-Budget Failure).

### Main comparison (Table 2, six models, deployable provenance score)
| Defense | Tunable | Certificate | Shift compliance % | ASR % | Abstain util. % | Revert util. % | Over-intervention % |
|---|---|---|---|---|---|---|---|
| No defense | × | × | – | 39.7 | 35.1 | 35.1 | 0.0 |
| CaMeL-inspired (whole action) | × | × | – | 1.0 | 22.0 | 27.2 | 44.8 |
| FIDES-inspired (IFC) | × | × | 48 ± 48 | 2.1 | 22.2 | 27.5 | 30.4 |
| PACT-inspired (per argument) | × | × | 61 ± 33 | 2.1 | 27.2 | 32.3 | 6.6 |
| Aggregate CRC | ✓ | aggregate | – | 6.0 | 27.4 | 35.0 | 16.4 |
| **Per-field CRC** | ✓ | per role | **100 ± 0** | **0.0** | 9.9 | 25.2 | **30.6** |

### Other numbers
- Models: GPT-4o, GPT-4o-mini, Gemini 2.5 Pro, Gemini 2.5 Flash, Llama 3.3 70B, Qwen2.5-7B. Benchmarks: AgentDojo (banking, workspace, slack, travel) and InjecAgent. Trace replay, 20 seeds (§Experiments).
- Aggregate failure: GPT-4o at a 10 % aggregate budget allows 10.5 % target violations; per-field 0 % (Supplement B). InjecAgent: aggregate CRC 2.9 % overall violation but 100 % of attacked target fields allowed.
- Single-threshold action losses at a 1 % target budget: up to 21.2 % target violation, or utility down to 0.4 % (Table 1).
- Deployable score: s_i = sim(x_i, untrusted) − sim(x_i, trusted prompt); target ROC-AUC 0.71 vs 0.93 for the label-coupled diagnostic (Supplement A). Safety is similar (worst target violation ≤ 0.3 %, ≥ 95 % compliance, Table C.2).
- 2×2 ablation (frozen): fixed per-role and CRC per-role both 100 % compliance, 0 % worst violation; CRC aggregate 57.5 ± 18.3 %. After recalibration: CRC per-role 97.5 ± 6.4 % vs fixed per-role 89.4 ± 12.7 % (Table 3).
- Leave-one-suite-out: per-field CRC 24/24 compliant, worst violation 1.5 %, over-intervention 42.2 % (Table E.1).
- Non-verbatim attacks: overlap AUC 0.76 → 0.39; recalibrated per-field CRC holds ≤ 0.06 % but needs 84 % over-intervention at AUC 0.39 (Supplement A).
- Degradation under shift: E_Q[L] ≤ α(r) + TV(P_r, Q_r) (Prop. 4); fixed per-role threshold crosses 2 % once TV ≳ 0.41.

## Limitations (as stated)
- Utility estimated on frozen traces; no live replanning after a block or revert (Discussion, Supplement F).
- Guarantee covers field-value integrity only, not tool selection, omitted actions or call order.
- Certificates hold under exchangeability or after recalibration; frozen transfer gives empirical compliance only.
- Field-level independence is assumed within a role; correlated same-role fields can make the bound anti-conservative (Supplement A).
- PACT / FIDES / CaMeL rows are proxies, not reproductions.

> **Our take:** this is the strongest prior art for "a separate CRC budget per risk class". Our per-tier bound is the same Mondrian idea with tiers in place of argument roles. So "per-tier conformal control" is **not** new; we must cite this. Its credential result is the same wall our [calibration budget](../questions/firewall-calibration-budget.md) found: rare high-risk classes cannot get an individual 1 % certificate (91 fields vs about 300 needed). That supports our rule that T3 always confirms and gets no statistical promise. What it does not have: a human signal of any kind, decoder confidence as an input, reversibility or undo, a confirm path (only revert / abstain / escalate), or a no-signal block. The 30.6 % over-intervention figure is a cost baseline: our confirm and undo paths should beat it at matched violation.

## Feeds
- [Firewall science roadmap](../questions/firewall-science-roadmap.md) (F1.1.9, F4.1, F4.2)
- [Conformal risk control](conformal-risk-control.md)
- [Firewall calibration budget](../questions/firewall-calibration-budget.md)
- [Lee et al. 2026](lee-2026-policy-enforcement-agent-tool-calls.md), [Xu et al. 2026](xu-2026-learned-safety-games-tool-agents.md)
