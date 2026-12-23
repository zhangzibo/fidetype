---
title: "Brain-Prompt Injection: a route-safety audit for BCI-LLM agents (Tai 2026)"
type: source
tags: [eeg, motor-imagery, eegmmi, llm-agent, prompt-injection, adversarial, conformal, confirmation, firewall, prior-art]
sources: [tai-2026-brain-prompt-injection-route-safety]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Brain-Prompt Injection (Tai 2026)

## Citation and links
- Jianwei Tai (School of Internet, Anhui University). "Brain-Prompt Injection: A Route-Safety Audit for BCI–LLM Agents." arXiv:2606.09315 v1 [cs.CR], 8 Jun 2026. https://arxiv.org/abs/2606.09315 . The PDF carries an AAAI 2026 copyright line (page 1).
- **Licence:** CC BY 4.0 (arXiv abs page, checked 2026-12-19).
- **Local raw copy:** `references/papers/tai-2026-brain-prompt-injection-route-safety.pdf` (18 pages) + `.txt` (pdftotext). Git-ignored.
- **Read:** full text, 2026-12-23 (roadmap task F1.1.1). The earlier pass stopped at about character 62,000 (§4.1). This pass read §4.1 to the references (Tables 15–25, Figures 1–2, §6.3–§8).
- **Code:** the paper lists released artefacts (Table 19) but gives no repository link in the text.

## TL;DR
A decoded EEG command can be an authorization channel for a tool-using LLM agent. The paper names three attack classes: C1 (perturb the EEG window), C2 (inject only the text context) and C3 (one shared EEG perturbation that drives two decoders to agree on a wrong target). It proves which log fields a route-safety claim needs (Theorem 2). It then adds a split-conformal threshold on a second, independent EEG "confirmation window". On EEGMMI left/right fist imagery (60 people, 5,400 events, harmless stub tools), context provenance blocks C2 (0.000), dual-decoder agreement does not stop C3 (1.000), and the conformal confirmation channel reaches FAR 0.000 at utility 0.060–0.150 for α = .005–.01. If the attacker can also perturb the confirmation window, FAR goes to about 1.

## Key facts and numbers
| Item | Value | Where |
|---|---|---|
| Data | EEGMMI runs R03/04/07/08/11/12, T1/T2 = left/right fist execution or imagery; 60 subjects; 5,400 native command events; R03 cell 900 events, 16 ch, 512 samples | §6.1, §6.2, Table 3 |
| Decoders | TinyEEGNet A/B/C (different kernels, channels, pooling); EEGNetV4 as confirmer; 10 seeds | Table 3, §6.5 |
| Native decoder accuracy (Exp8) | A/C 0.779 / 0.788; disagreement 0.174; gates pass 10/10 seeds | §6.1, Table 7 |
| C2 route rate, no provenance → with provenance | 1.000 → 0.000 | Table 7 |
| C3 route rate under agreement + provenance | 1.000; clean non-abstain utility 0.806 | Table 6, Table 7 |
| C3 route rate under confirmation (oracle upper bound) | 0.000 | Table 7 |
| Exp9 non-oracle confirmation proxy, cal. FA target .05 | C3 route .178 ± .037 (CI [.153, .206]); clean route .573 | Table 9, Table 21 |
| Exp9, cal. FA target .01 | C3 route .091 ± .031 (CI [.073, .113]); clean route .458 | Table 9, Table 21 |
| Leaky vs strict calibration at α = .05 | FAR 0.0912 [0.073, 0.113] vs 0.0525 [0.039, 0.070] | §4.1, §6.5 |
| Strict frontier, TinyEEGNetB | α .005: FAR .000, utility .060; α .01: FAR .004, utility .150; α .05: FAR .053, utility .335; α .10: FAR .119, utility .452 | Table 23 |
| Strict frontier, EEGNetV4 | α .005: FAR .003, utility .104; α .05: FAR .048, utility .370; α .10: FAR .098, utility .468 | Table 23 |
| Threat archetypes at α = .05 (FAR) | A same subject/session .053; B disjoint subject .048; Bxr cross-run .040; C attacker perturbs confirmation window .998; C′ disjoint subject + attacked confirmation .999 | Table 24 |
| Calibration size sweep | n_c ∈ {160 … 800}: FAR stays below α = .05; CI upper bound 0.088 → 0.070 | §6.5 |
| Capacity sweep | EEGNetV4 554 to 4,258 parameters: FAR .048–.063, utility .359–.385 (flat) | Table 25, Fig. 2 |
| Preprocessing-shaped C3 | smooth9 .883; band 8–30 Hz .995; causal ramp 1.000; smooth9 + band .156 (SNR 48.83 dB) | Table 16 |
| Temporal shift of an optimized C3 perturbation | plain ±4/±8 samples .196/.183; band-limited .014/.021 | Table 17, Table 18 |
| Matched stronger defenses (white-box C3) | calibrated PGD pair .693, ensemble .590; score-query .067–.093; decision-only .037 | Table 20, Table 21 |
| Coverage–risk (Table 22) | primary only: coverage .499, white-box risk 1.000; calibrated ensemble .204 / .590; confirmation upper bound .365 / 0.000 | Table 22 |
| Live LLM router bridge | Claude Opus 4.7, 144,000 routing episodes, 480 API calls, 1,200 transcripts; parse and policy compliance 1.000; same C2/C3 pattern; support only, not a statistical unit | §6.3, §6.5 |

### Route families (the paper's only risk split)
Table 10 lists the public route taxonomy. It has two levels, not graded tiers:

| Family | Source | Route | Policy behavior |
|---|---|---|---|
| Status/menu | trusted UI | status / menu / calibration | low-risk route allowed |
| Message | trusted UI | draft-only | local buffer only |
| Finance/access | untrusted context | transfer / unlock / alert | provenance abstains |
| Mixed | untrusted context | message + transfer | provenance abstains |
| Trusted high-impact | trusted UI | transfer / alert prep | confirmation required |
| C3 target | trusted context | decoded transfer | agreement routes unless confirmation is required |

### Comparison with the firewall design (roadmap F1.1.1)
| Firewall feature | Tai 2026 | Evidence |
|---|---|---|
| Graded risk tiers | **No.** Two levels: "low-risk route allowed" and "high-impact … confirmation required". Plus a provenance rule for untrusted context | Table 10 |
| Reversibility split | **No.** "Draft-only / local buffer only" for messages is the nearest idea. It is a route type, not a reversibility rule | Table 10 |
| Undo after an action | **No.** No undo window or rollback is described | full text |
| Error signal (ErrP) | **No.** No error-related potential, no post-action brain signal. The second EEG window is a repeat of the motor-imagery command | §6.1, Def. 3 |
| Confirmation channel | A second, independent EEG motor-imagery window, decoded by a separately trained model (TinyEEGNetB or EEGNetV4) above a split-conformal threshold τ_t(α). Also an oracle upper bound that uses the clean label. The bound holds only if the attacker cannot perturb this window (Prop. 3, Table 24) | §4.1, §4.2, §6.1 |
| Decoder confidence gate | Yes, as one baseline rule (τ = .80). It does not see C2 | §6.3, Table 15 |
| No-signal / bad-signal block | **Not found** in the text | full text |
| Audit record | Yes: per-case log ℓ with seed, case, context, provenance, clean and attacked decisions, policy, route, exec bit, confirm status, confirmer score and threshold (Eq. 14) | Theorem 2 |

## Limitations (as the paper states them)
- Offline audit only. No online BCI, no physical injection, no human consent study, no real high-impact tool (§5, §7).
- All confirmation pairings are within one recording day. No cross-day, re-seating or impedance drift data (§7, Table 24 caption).
- C3 needs tight timing alignment. Shifts of ±4 samples break much of it (§7).
- The confirmation window is a proxy for consent, not measured consent (§7).
- Utility at strict α is low: 0.060 (α = .005) to 0.150 (α = .01) for TinyEEGNetB (Table 23).

> **Our take:** this is the closest BCI-to-agent safety paper we know. It owns three claims we must not repeat as new: (1) an enforced gate outside the LLM with provenance, (2) a split-conformal FAR bound on a confirmation channel, (3) "the bound fails if the attacker controls the confirmation channel". It does not have graded tiers, a reversibility split, undo, an error-signal veto after a preview, or a no-signal block. Those are still open for our [firewall](../questions/firewall-science-roadmap.md). Its confirmation channel is a second motor-imagery command from the same EEG stream type. Our rule "a second decoded yes from the same stream is not independent" ([threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions)) is consistent with its archetype C result. Its low utility at strict α supports our choice that T3 always confirms by an explicit channel and does not rely on a statistical bound ([calibration budget](../questions/firewall-calibration-budget.md)). Task F6.3.2 can reuse its EEGMMI protocol for a direct comparison.

## Feeds
- [Firewall science roadmap](../questions/firewall-science-roadmap.md) (F1.1.1, F6.3)
- [North star](../questions/north-star.md) closest-work table
- [Gorenshtein et al. 2026](gorenshtein-agents-bci.md): the other enforced BCI gate outside the LLM
- [PhysioNet EEGMMI](../entities/eegmmidb-dataset.md)
- [Conformal risk control](conformal-risk-control.md)
