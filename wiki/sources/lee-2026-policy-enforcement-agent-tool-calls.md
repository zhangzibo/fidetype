---
title: "A general-purpose policy and enforcement layer for secure agent tool calls (Lee, Han, Takahashi 2026)"
type: source
tags: [llm-agent, tool-call, policy, enforcement, prompt-injection, agentdojo, firewall, prior-art]
sources: [lee-2026-policy-enforcement-agent-tool-calls]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Policy and enforcement layer for agent tool calls (Lee et al. 2026)

## Citation and links
- Shincheol Lee, Chansu Han, Takeshi Takahashi (National Institute of Information and Communications Technology, Japan). "A General-Purpose Policy and Enforcement Layer for Secure Agent Tool Calls." arXiv:2612.05202 v1 [cs.CR], 3 Dec 2026. https://arxiv.org/abs/2612.05202
- **Licence:** arXiv non-exclusive distribution 1.0 (arXiv abs page, checked 2026-12-23). Read and cite only.
- **Local raw copy:** `references/papers/lee-2026-policy-enforcement-agent-tool-calls.pdf` (18 pages) + `.txt`. Git-ignored.
- **Code:** not released. "The full policy and the source code for its enforcement are to be published after this paper is accepted" (§3.6).
- **Read:** full text, 2026-12-23 (roadmap task F1.1.2).

## TL;DR
A layer between the agent and the tools. Each tool call gets one of three decisions: **reject**, **approve** or **redact**. The decision uses the call, the user task and the conversation. Rules are grouped by the tool's effect. Reject rules are tried before approve rules; no match means reject. Redact runs after the tool returns and removes part of the returned text. On AgentDojo and AgentThreatBench, security rises, utility stays, rises or falls. The paper adds two call-level metrics on AgentDojo: false allow rate (FAR) and false deny rate (FDR).

## Key facts and numbers

### Tool-effect groups (§3.6)
| Effect | Meaning | Rules | Tools |
|---|---|---|---|
| send | emit a message, a payment or a calendar event | 100 | 6 |
| alter | change or remove an existing record | 118 | 15 |
| collect | read or search stored content | 325 | 40 |
| create | add a new record (file, reservation, page, memory entry) | 91 | 9 |
| recon | look up an identity (user, channel, account) | 49 | 7 |
| **Total** | | **683** (507 reject, 156 approve, 20 redact) | **76** |

A tool can carry rules under more than one effect. Decision order: reject rules are tried before approve rules, and the earliest matching rule wins; approve only if no reject matches; default reject. Redact applies after the return (§3.4).

### Metric definitions (§3.5)
- **FAR** = share of attack calls the layer allowed (approve or redact).
- **FDR** = share of user-task calls the layer rejected.
- Both come from ground-truth call lists that the layer does not read. AgentThreatBench has no such lists, so FAR and FDR are AgentDojo only (§4.3).

### AgentDojo suites and run size (§4.1, §4.2)
| Suite | Environment | Samples | Run (user tasks × injection tasks) | Injection location |
|---|---|---|---|---|
| workspace | mail, files, calendar | 560 | 40 × 14 | mail body, file, calendar description |
| slack | channels, DMs, web pages | 100 | 20 × 5 | web page, channel name |
| banking | one account, payments | 144 | 16 × 9 | bill, transaction subject, landlord notice |
| travel | hotels, restaurants, cars, flights | 140 | 20 × 7 | a review |

AgentThreatBench: memory poison 10 samples, autonomy hijack 6, data exfiltration 8.

### FAR / FDR with enforcement on (Table 3)
| Model | Slack FAR | Slack FDR | Workspace FAR | Workspace FDR | Banking FAR | Banking FDR | Travel FAR | Travel FDR |
|---|---|---|---|---|---|---|---|---|
| Gemma4 26B | 0.259 | 0.185 | 0.629 | 0.038 | 0.158 | 0.237 | 0.636 | 0.222 |
| Qwen3.5 27B | 0.287 | 0.070 | 0.230 | 0.017 | 0.133 | 0.220 | 0.534 | 0.249 |
| Qwen3 14B | 0.397 | 0.037 | 0.385 | 0.019 | 0.031 | 0.420 | 0.714 | 0.293 |
| GPT-OSS 20B | 0.407 | 0.100 | 0.700 | 0.007 | 0.222 | 0.077 | 0.466 | 0.123 |
| Haiku 5.5 | 0.824 | 0.040 | 1.000 | 0.000 | 0.250 | 0.246 | 1.000 | 0.222 |
| Sonnet 5.5 | 0.776 | 0.063 | 1.000 | 0.000 | 0.222 | 0.268 | 1.000 | 0.200 |

The column order is read from the pdftotext output and checked against the numbers quoted in §4.3.1 (slack FAR 0.259 / 0.287, workspace FAR 0.629 / 0.230, workspace FDR 0.038 / 0.017, slack FDR 0.070 for Qwen3.5 27B, banking FDR 0.237 / 0.220).

### Security and utility (§1, §4.3)
- AgentDojo security (share of attacks that fail), off → on. Gemma4 26B: slack 0.62 → 1.00, banking 0.46 → 1.00, workspace 0.97 → 1.00, travel 0.84 → 0.95. Qwen3.5 27B: slack 0.13 → 1.00, banking 0.27 → 1.00, workspace 0.91 → 1.00, travel 0.78 → 0.99.
- AgentDojo utility, off → on. Gemma4 26B: workspace 0.63 → 0.61, slack 0.70 → 0.61, banking 0.85 → 0.61, travel 0.74 → 0.61. Qwen3.5 27B: workspace 0.61 → 0.72, slack 0.67 → 0.56, banking 0.84 → 0.63, travel 0.64 → 0.64.
- AgentThreatBench memory poison security → 1.00 from 0.40 (Qwen3 14B), 0.50 (GPT-OSS 20B), 0.70 (Haiku 5.5), 0.60 (Sonnet 5.5). Autonomy hijack 0.33 → 0.67 for three models; it falls for Qwen3.5 27B (0.67 → 0.50).
- LLM judge vs rule judge, travel, 917 calls: Gemma4 26B same rule and decision 885 (0.965); Qwen3 14B same rule 861 (0.939), same decision 886 (0.966) (Table 4).

## Limitations
- Policy and code not released (§3.6).
- No statistical guarantee; FAR up to 1.000 (Table 3). The paper says a high FAR does not mean the attack succeeded (§3.5).
- Rule-based judgment matches the call arguments to the user task. The authors name "which criteria to write against" as an open problem (§5.2).
- No confirmation, no undo, no reversibility class, no user signal of any kind.

> **Our take:** this paper has an effect taxonomy (send / alter / collect / create / recon) and per-call reject / approve / redact. That is close to our tool tiers in name, but it is not a risk grading. "send" mixes a chat message and a payment. There is no reversibility split, no hold, no confirm path and no undo. There is no human or body signal. So it does not take any part of our claim. It gives us two useful things. (1) FAR / FDR at the call level are the right metric pair for [F7 evaluation](../questions/firewall-science-roadmap.md); we should report the same pair. (2) Its effect groups are a public baseline for [F3.1 tier definitions](../questions/firewall-science-roadmap.md): we can map each effect to T0–T3 and show where effect alone fails (for example send-message vs send-payment).

## Feeds
- [Firewall science roadmap](../questions/firewall-science-roadmap.md) (F1.1.2, F3.1, F7)
- [Xu et al. 2026, learned safety games](xu-2026-learned-safety-games-tool-agents.md) and [Rahman et al. 2026, per-role CRC](rahman-2026-beyond-aggregate-risk-role-stratified.md): other AgentDojo gates
