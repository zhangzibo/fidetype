# Two 2026 preprints test the brain-to-agent gate

Yes, existing work connects neural and EMG signals to AI assistants and agents. However, no published system gates each agent action on both the strength of the neural evidence and the risk of the action. Companies already ship neural or EMG input paths to assistants: Synchron with OpenAI chat and Apple BCI HID, Neuralink with a Grok agent, and the Meta Neural Band with Meta AI. None of them publishes a safety check that ties an action to decoder confidence. Only two academic preprints test the idea directly, and both appeared in 2026. **Tai's "Brain-Prompt Injection"** (June 2026) routes decoded EEG commands through an LLM to stub tools. It shows that confirmation protects the user only when the attacker cannot control the confirmation channel ([arXiv 2606.09315](https://arxiv.org/abs/2606.09315)). **Gorenshtein et al.** (September 2026) replay P300 speller data from 47 people with ALS. They find that **a deterministic confidence gate outside the LLM beats an LLM that reads the confidence as prompt text** ([medRxiv](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)). Neither paper uses EMG, real tool schemas such as MCP, an action-risk axis, or an honest-user wrong-action bound that combines with a decoded-text guard. The project's planned firewall (decoder evidence x action risk -> do / confirm / block) is therefore still open, but the window is narrow. The project must cite these two papers, and its first milestone must report results at matched coverage, as Gorenshtein et al. recommend.

**How to read the tags.** Each item keeps the verification tag from the research notes:

| Tag | Meaning |
|---|---|
| **[P]** | Primary source checked (full text, official repo or official page) |
| **[P-abs]** | Primary source, but only the abstract or a snippet was read |
| **[P-title]** | Only the title or reference list was seen. The method is not confirmed |
| **[C]** | Company claim (press release or company page). No independent evaluation |
| **[S]** | Secondary sources only (news, blog, law-firm note, search summary). Treat with caution |
| **[M]** | From the researcher's memory. The citation and URL were not fetched again. Check before you cite |

"Closeness" rates how near each item is to the planned layer: decoder -> intent -> LLM agent with tools -> firewall that checks each action against the neural evidence and the action risk.

## Companies ship neural-to-assistant paths with no published evidence gate

Industry has built the pipeline but published no safety layer. Most products use the AI to suggest text, and the user selects the text. Two products go further and let the AI act. **Neuralink's "Hey Neuralink" feature** lets a VOICE study participant imagine a wake word plus a command, and a Grok agent then completes the task on a computer. The report lists no actions, no confirmation step and no accuracy numbers ([Interesting Engineering](https://interestingengineering.com/innovation/neuralink-brain-controlled-speech-grok-phone-calls)). **NeuroSkill** (Kosmyna and Hauptmann, March 2026) runs an edge agent that makes "actionable tool calls" from wearable EXG state estimates. Its abstract describes no confirmation or confidence gate ([arXiv 2603.03212](https://arxiv.org/abs/2603.03212)). The Meta Neural Band matters most for an EMG project. It is a consumer sEMG wristband that sends pinch, scroll and tap gestures to the in-lens display and Meta AI on the glasses ([Meta newsroom](https://about.fb.com/news/2025/09/meta-ray-ban-display-ai-glasses-emg-wristband/)). Its decoder research is published in Nature and generalises across people without per-user calibration ([Nature](https://www.nature.com/nature-index/article/10.1038/s41586-025-09255-w)). The sources do not say whether EMG gestures can start Meta AI actions such as messages or purchases, or whether such actions need confirmation.

### Table 1. Systems that use neural or physiological signals with LLM assistants or agents (2023-2026)

| Item | Year | Tag | Input | What it does | Takes actions? | Evidence-tied check? | Closeness |
|---|---|---|---|---|---|---|---|
| Synchron + OpenAI chat feature ([MassDevice](https://www.massdevice.com/synchron-openai-powered-bci-chat-feature/)) | 2024 | C, S | Stentrode | Generates reply prompts from context, including the user's emotion. The user selects. Status after 2024 is unknown | No | None published | Medium |
| Synchron "Chiral" on NVIDIA Holoscan ([Business Wire](https://www.businesswire.com/news/home/20250319964709/en)) | 2025 | C | Stentrode | Roadmap for a "foundation model of human cognition". Synchron calls it speculative | No | None | Low-medium |
| Apple BCI HID + Synchron iPad demo ([Business Wire](https://businesswire.com/news/home/20250804537175/en/Synchron-Debuts-First-Thought-Controlled-iPad-Experience-Using-Apples-New-BCI-Human-Interface-Device-Protocol)) | 2025 | C | Stentrode | Native OS input. Opens apps and types. Screen context goes back to the decoder | Yes, OS actions | None published | Medium |
| Neuralink + Grok reply drafts ([MIT Tech Review](https://www.technologyreview.com/2025/05/07/1116139/this-brain-implant-gets-a-boost-from-generative-ai/amp/)) | 2025 | S | N1 implant | Drafts replies. An AI clone of the participant's old voice reads them aloud | No | None | Medium |
| Neuralink "Hey Neuralink" Grok agent ([Interesting Engineering](https://interestingengineering.com/innovation/neuralink-brain-controlled-speech-grok-phone-calls)) | 2026 | S | N1, imagined speech | A neural voice-activity detector starts decoding. The agent completes tasks | Yes (actions not listed) | None reported | High (architecture), low (safety) |
| Neuralink "Terry" with Grok Voice ([Teslanorth](https://teslanorth.com/2026/09/19/neuralink-terry-voice-trial-grok-voice/)) | 2026 | S | N1 | Thought-to-speech output. The provider name is not verified | No | None | Low-medium |
| Meta Neural Band + Ray-Ban Display ([Meta](https://about.fb.com/news/2025/09/meta-ray-ban-display-ai-glasses-emg-wristband/)) | 2025 | C | Wrist sEMG | Gesture commands for the glasses UI and Meta AI. USD 799 | UI commands | None published | Medium-high |
| Meta generic neuromotor interface, Nature 645 ([Nature](https://www.nature.com/nature-index/article/10.1038/s41586-025-09255-w)) | 2025 | P | Wrist sEMG | Cross-user decoder for wrist control, gestures and handwriting. Decoder only | n/a | n/a | Medium |
| Card et al. speech neuroprosthesis, NEJM ([medRxiv](https://www.medrxiv.org/content/10.1101/2023.12.26.23300110v1.full.pdf)) | 2024 | P (data), S (numbers) | Intracortical | Phonemes -> LM -> sentences. 97.5% accuracy reported after more than 8 months | No (separate computer control) | No | Low-medium |
| LightBeam ([arXiv 2603.14002](https://arxiv.org/html/2603.14002v1)) | 2026 | P-abs | Intracortical | LLM inside CTC beam search | No | No | Low |
| ChatBCI, P300 + GPT-2/BART, MindChat ([2411.15395](https://arxiv.org/html/2411.15395v1), [2410.15161](https://arxiv.org/pdf/2410.15161.pdf), [2507.21435](https://arxiv.org/html/2507.21435v1)) | 2024-25 | P | EEG | LLM word prediction for spellers | No | No | Low |
| Brain-Agent Collaboration position paper, NeurIPS 2025 ([arXiv 2510.22095](https://arxiv.org/abs/2510.22095)) | 2025 | P-abs | Concept | Calls for agents as active partners and for "model reliability". Proposes no gate | Concept | Concept only | Medium |
| NeuroSkill ([arXiv 2603.03212](https://arxiv.org/abs/2603.03212)) | 2026 | P-abs | Wearable EXG | Edge agent makes tool calls from inferred mental state | Yes | None described | Medium-high |
| EEG engagement for robot agents ([arXiv 2606.13190](https://arxiv.org/pdf/2606.13190)) | 2026 | S | Consumer EEG | Tells the agent when to interrupt the user | Timing only | No | Low-medium |
| EasyBCI Agent, BrainAgent x2 ([2607.29007](https://arxiv.org/abs/2607.29007), [2607.22082](https://arxiv.org/abs/2607.22082)) | 2026 | S | Offline data | Agents for BCI data analysis, not user control | No | No | Low |
| **Tai, Brain-Prompt Injection** ([arXiv 2606.09315](https://arxiv.org/abs/2606.09315)) | 2026 | P-abs | EEGMMI | Decoded EEG command -> LLM router -> stub tools. Attack and defence audit | Stub tools | Provenance + confirmation + split-conformal | **High** |
| **Gorenshtein et al., Separating inference from control** ([medRxiv](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)) | 2026 | P | bigP3BCI P300 | LLM agents with read_buffer / lookup_action / execute / abstain | execute / abstain | Enforced threshold gate vs advisory prompt | **High (closest)** |

> **Our take:** The Apple BCI HID loop sends screen context back to the decoder. It is a working precedent for a firewall that re-checks neural evidence against the context of the proposed action.

## Gorenshtein and Tai settle two design choices and leave the risk axis open

These two preprints set the bar for the project, so they need a close look. **Gorenshtein et al.** replay 1,065 three-selection episodes from 47 people with ALS. They compare two arms. In the advisory arm, the decoder confidence goes into the prompt and the LLM decides. In the enforced arm, a deterministic threshold admits or blocks the action. **No LLM arm beat the threshold gate at matched coverage. Two were significantly worse:** claude-sonnet-5 had an unfaithful-execution rate of 0.204 vs 0.117 for the gate, and glm-5.3-flash had 0.164 vs 0.124 ([medRxiv](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)). Apparent "safety gains" of up to 22 points came mostly from acting less, often through invalid tool calls. For gemini-3.7-flash, parse failures caused 54.3 of the 70.0 declined points. A deterministic edit-distance resolver reached **94.0% coverage with zero observed unfaithful executions**. The agent reached 78.1% coverage with 13 unfaithful executions. In a hybrid design, the LLM proposes a correction and the gate keeps admission authority. This design gave more coverage at zero observed risk in 5 of 10 models. The authors conclude that decoder uncertainty is "a control signal, not prompt context". The limits are clear. The study is computational only. The confidence comes from calibration EEG, not an online posterior. Ground truth is transmission fidelity, not intent. It uses one corpus and one paradigm.

**Tai** uses EEGMMI left/right commands: 5,400 events with a subject-cluster bootstrap over 60 subjects, and TinyEEGNet and EEGNetV4 decoders ([arXiv 2606.09315](https://arxiv.org/abs/2606.09315)). Provenance alone blocks one attack route (0.000). Agreement plus provenance lets adaptive dual-decoder flips through (1.000). Confirmation plus provenance stops them (0.000). Split-conformal calibration of an EEG confirmation channel gives **FAR 0.000 at clean utility 0.150 (alpha = .005)** and **FAR 0.119 at utility 0.452 (alpha = .10)**. **If the attacker controls the confirmation channel, the bound degrades to about 1.** Tai concludes that mediation and confirmation "are not intent certificates". The paper proposes a "Route-Safety Audit Contract": a log schema, a denominator hierarchy and endpoints. The abstract gives no code link and does not name an LLM or MCP. Only the abstract was read, so per-action risk weighting is not confirmed absent.

| Dimension | Tai 2026 | Gorenshtein 2026 | Planned firewall |
|---|---|---|---|
| Signal | EEG motor imagery, 2 classes | EEG P300 speller | EMG first, then MEG/EEG decoded text |
| Threat model | Adversary (attacks) | Honest user, noisy decoder | Honest user + no-signal + injection |
| Gate input | Provenance, agreement, confirmation | Decoder confidence threshold | Decoder evidence x action risk tier |
| Decisions | Route allowed / blocked | Execute / abstain | Do / confirm / block |
| Tools | Harmless stubs | 4 abstract tools | MCP-style schemas with risk tiers |
| Guarantee | Split-conformal FAR on confirmation | None formal. Matched-coverage report | Conformal wrong-commit bound per tier, combined with the text trust guard |
| Gap left open | Risk tiers, honest noise, open vocabulary | Risk tiers, EMG, formal bound, online use | n/a |

> **Our take:** Gorenshtein et al. confirm that the firewall must sit outside the LLM. Tai shows that the "confirm" branch needs its own evidence model and a channel the agent cannot spoof. Neither paper tests action risk. That axis is the project's clearest contribution.

## Agent-safety tooling has risk tiers and confirm channels, but assumes an exact request

General agent safety already offers the parts the project can reuse: risk tiers, enforcement points, confirmation channels and conformal abstention. All of it assumes that the user's request is known exactly. The threat model is "untrusted model or untrusted data". A BCI adds a third untrusted element: the request itself is a noisy estimate. KnowNo is the method anchor. It uses conformal prediction over an LLM planner's candidate actions and asks for help when the prediction set holds more than one option, with a guaranteed task-success level ([arXiv 2307.01928](https://arxiv.org/pdf/2307.01928)). The firewall can be framed as **KnowNo with the uncertainty source moved from the planner to the intent decoder**, with a separate alpha for each risk tier. A role-stratified conformal risk control paper for tool calls points the same way, but only its title and references were seen ([arXiv 2607.24343](https://arxiv.org/pdf/2607.24343)). There is one real caution. Conformal guarantees need exchangeability, and neural decoders drift within and across sessions ([arXiv 2609.04445](https://arxiv.org/pdf/2609.04445), title only).

### Table 2. Safety methods for agent actions from noisy or ambiguous intent

| Item | Year | Tag | What it does | Closeness |
|---|---|---|---|---|
| OpenAI, A practical guide to building agents ([PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)) | 2025 | S (risk-tier text not seen in the PDF) | Rates tools low/med/high by reversibility, access and money. Human review for high risk and after repeated failure to understand intent | Medium |
| MCP elicitation, 2025-06-18 revision ([Cisco](https://blogs.cisco.com/cisco-devnet/whats-new-in-mcp-elicitation-structured-content-and-oauth-enhancements/); [spec](https://modelcontextprotocol.io/specification/2025-06-18/client/elicitation)) | 2025 | S; spec M | A server pauses to ask the user for structured input. Human approval is recommended, not required. Sources disagree on final vs draft status | Medium (standard carrier for "confirm") |
| Google Workspace MCP approvals ([guide](https://developers.google.com/workspace/guides/mcp-elicitation)) | 2026 | P (vendor guide) | Approval dialog through form elicitation before a tool runs | Medium |
| CaMeL, DeepMind ([arXiv 2503.18813](https://arxiv.org/abs/2503.18813)) | 2025 | P-abs | An interpreter enforces capability policies. 67% of AgentDojo tasks with provable security. Treats the user query as fully trusted | Medium |
| Dual-LLM pattern ([Willison](https://simonwillison.net/2025/Apr/11/camel/)) | 2023 | P-abs | Privileged vs quarantined LLM | Low |
| Spotlighting, Microsoft ([arXiv 2403.14720](https://arxiv.org/abs/2403.14720)) | 2024 | M | Marks untrusted input | Low |
| NeMo Guardrails execution rails ([Rubrik](https://zerolabs.rubrik.com/blog/execution-rails-engineering-blueprint-autonomous-ai-agent-security)) | 2024-25 | S | Policy checkpoint between the tool-call decision and the run | Medium (right insertion point) |
| Aegis pre-execution firewall ([arXiv 2603.12621](https://arxiv.org/abs/2603.12621)) | 2026 | P-abs (snippet) | Firewall and audit layer before tool execution | Medium |
| ngrok AI Gateway firewall; agent-tool-firewall ([ngrok](https://ngrok.com/docs/ai-gateway/concepts/firewall); [Go pkg](https://pkg.go.dev/github.com/SecAI-Hub/agent-tool-firewall)) | 2025-26 | P (vendor docs) | Drops blocked tool calls. Default-deny YAML policy | Medium (plumbing) |
| Llama Guard; LlamaFirewall ([2312.06674](https://arxiv.org/abs/2312.06674); [2505.03574](https://arxiv.org/abs/2505.03574)) | 2023/25 | M | Content and goal-hijack classifiers | Low-medium |
| Consent integrity: What You Approve Is What Executes ([arXiv 2606.02668](https://arxiv.org/pdf/2606.02668)) | 2026 | P-abs (snippet) | A trusted path, so the agent cannot alter what the user approves | Medium-high |
| Verifiable Action Card ([arXiv 2609.18411](https://arxiv.org/abs/2609.18411)) | 2026 | P-abs (snippet) | Confirmation built from the real action, shown out-of-band, default-deny | Medium-high |
| Consequence-oriented approval ([arXiv 2611.28454](https://arxiv.org/pdf/2611.28454)) | 2026 | P-abs (snippet) | Review UI linked to fewer unsafe approvals and faster decisions. Small sample | Medium-high |
| KnowNo, Robots That Ask For Help ([arXiv 2307.01928](https://arxiv.org/pdf/2307.01928)) | 2023 | P-abs | Conformal set over actions. Asks when the set holds more than one option | High (method) |
| Role-stratified conformal risk control for tool calls ([arXiv 2607.24343](https://arxiv.org/pdf/2607.24343)) | 2026 | P-title | Conformal risk control by tool role. Method not confirmed | High if it matches the title |
| Conformal abstention for hallucinations ([arXiv 2405.01563](https://arxiv.org/abs/2405.01563)) | 2024 | P-title (cited in 2607.24343) | Conformal abstention | Medium |
| UQ for LLM agents survey ([arXiv 2609.07395](https://arxiv.org/html/2609.07395v1)) | 2026 | P-abs | Groups conformal methods under abstain, clarify and defer | Medium |
| AgentAbstain ([ResearchGate](https://www.researchgate.net/publication/409444059_AgentAbstain_Do_LLM_Agents_Know_When_Not_to_Act)) | 2026 | S | Tests whether agents abstain before tool calls | Medium |
| MedAbstain ([arXiv 2601.12471](https://arxiv.org/pdf/2601.12471)) | 2026 | P-abs | Conformal sets + abstain option | Low-medium |
| Conformity Breaks Conformal Prediction ([arXiv 2609.04445](https://arxiv.org/pdf/2609.04445)) | 2026 | P-title | Failure modes of conformal guarantees | Caution for drift |
| SAGE-Agent / ClarifyBench ([arXiv 2511.08798](https://arxiv.org/html/2511.08798v2)) | 2025 | S | Structured uncertainty over tool arguments. Reportedly about 60% fewer questions | Medium-high |
| Info-gain clarification ([arXiv 2606.03135](https://arxiv.org/pdf/2606.03135)); Structured uncertainty clarification ([ACL Findings 2026](https://aclanthology.org/2026.findings-acl.2028/)) | 2026 | S | Ask-vs-act from uncertainty over user intent | Medium-high |
| Safe Tool Calls under Hidden Facts and Uncertain Intent ([arXiv 2612.06620](https://arxiv.org/abs/2612.06620)); Safe Continuation ([arXiv 2612.02524](https://arxiv.org/pdf/2612.02524)) | 2026 | S | General tool-call safety under uncertain intent | Medium (read before claiming novelty) |
| Tools lower the "I don't know" rate ([blog](https://tianpan.co/blog/2026/06/02/the-agents-i-dont-know-rate-that-fell-after-you-added-more-tools)) | 2026 | S | More tools make agents abstain less. Argues for a separate calibrated gate | Medium |

**Prompt injection through a BCI.** Tai's paper is the only work found that treats the BCI path itself as an attack surface. Its attacks include signal-side perturbations, context-only injections and an attacker-controlled confirmation channel. The consent-integrity papers add a matching requirement from general agent work: the user must confirm the real action, through a channel the agent cannot change.

## AAC research prices every confirmation as an expensive keystroke

HCI work gives the human side of the "confirm" branch. SpeakFaster gives LLM top-5 expansions of abbreviated text to eye-gaze users with ALS. Text entry was **29-60% faster** than baselines, and offline simulation showed **57% more motor actions saved** than predictive keyboards ([Nature Communications / PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11530652)). The pattern is "the system proposes, the user selects with a cheap confirm". It is the AAC form of the firewall's middle branch. Each confirmation costs a BCI user effort. So the firewall must **minimise confirmations subject to a wrong-commit bound**, the same objective KnowNo states for robots. Smart-speaker studies give a base rate for false activation in an always-on intent channel: **0.95 misactivations per hour** of TV audio, with some devices recording for 10 s or more ([PoPETs 2020](https://petsymposium.org/popets/2020/popets-2020-0072.php)). This is the right reference for the project's no-signal test.

| Item | Year | Tag | What it does | Closeness |
|---|---|---|---|---|
| SpeakFaster, Cai et al. ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11530652); [arXiv 2312.01532](https://arxiv.org/abs/2312.01532v1)) | 2024 | P-abs | LLM abbreviation expansion. Top-5 candidates. 2 ALS gaze users + 19 others | Medium |
| Context-aware abbreviation expansion ([arXiv 2205.03767](https://arxiv.org/pdf/2205.03767)) | 2022 | P-abs | Earlier version. Notes that fixed-phrase AAC is limited | Low-medium |
| Dubois et al., smart-speaker misactivations ([PoPETs](https://petsymposium.org/popets/2020/popets-2020-0072.php)) | 2020 | P-abs | 0.95 misactivations/h. 1.43 per 10,000 words | Medium (false-trigger base rate) |
| Slow-Fast BCIs ([arXiv 2609.01767](https://arxiv.org/pdf/2609.01767)) | 2026 | P-abs (snippet) | Safeguards by application: semantic confirmation for communication, graded autonomy with override for motor control | Medium-high |
| Shared-control BCI with confidence-weighted arbitration ([arXiv 1905.13044](https://arxiv.org/pdf/1905.13044)) | 2019 | P-title | Fuzzy-logic shared control for brain-controlled vehicles | Medium (pre-LLM analogue) |

No study was found that measures how confirmation dialogs or LLM errors affect the fatigue, trust or sense of authorship of BCI or AAC users. This is a gap for a later human study, not for the first milestone.

## Neural-data laws regulate privacy, not who authorised an action

Law and soft law protect neural data and mental integrity. None of them says who is responsible when a decoded intent starts an AI action. Neuroethics names that problem but gives no mechanism. Wolkenstein, Jox and Friedrich describe a **responsibility gap from shared control** between user and machine ([Cambridge Q. Healthcare Ethics](https://www.cambridge.org/core/journals/cambridge-quarterly-of-healthcare-ethics/article/braincomputer-interfaces-lessons-to-be-learned-from-the-ethics-of-algorithms/957260D8281BA676FEC7C2106F1BBFA2)). Schönau et al. argue that responsibility scales with how much the user stays inside the control loop ([AJOB Neuroscience](https://informahealthcare.com/doi/full/10.1080/21507740.2021.1904048)). This criterion maps directly to a firewall rule: a consequential action must pass an explicit user confirmation, and the log must record which evidence authorised it.

| Item | Year | Tag | What it says | Closeness |
|---|---|---|---|---|
| UNESCO Recommendation on the Ethics of Neurotechnology ([UNESCO UK](https://unesco.org.uk/news/unesco-adopts-first-global-framework-on-neurotechnology-ethics); [UN News](https://news.un.org/en/story/2025/11/1166277)) | 2025 | P-abs | First global standard-setting instrument. Non-binding. Mental integrity, autonomy, consent | Low-medium |
| Chile constitutional amendment + Girardi v. Emotiv ([Stanford Law](https://law.stanford.edu/2026/04/27/even-chiles-neurorights-leave-inferred-mental-data-in-a-gray-zone/)) | 2021/2023 | S | Court ordered data deletion. Inferred mental data stays in a grey zone | Low |
| Colorado HB24-1058 ([signed bill](https://leg.colorado.gov/sites/default/files/2024a_1058_signed.pdf)) | 2024 | P-abs | Neural data is sensitive data. Opt-in consent. May cover raw data, not inferences | Low |
| California SB 1223, Montana, Connecticut ([Law360 via Cooley](https://cdp.cooley.com/wp-content/uploads/2025/06/Law360-Comparing-New-Neural-Data-Privacy-Laws-In-4-States.pdf)) | 2024-25 | S | Neural data in state privacy law. California uses opt-out | Low |
| FDA implanted-BCI guidance ([FDA](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/implanted-brain-computer-interface-bci-devices-patients-paralysis-or-amputation-non-clinical-testing)) | 2021 | P-abs | Non-binding. Non-implanted BCIs are out of scope | Low |
| OECD Recommendation on Responsible Innovation in Neurotechnology ([OECD](https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0457)) | 2019 | M | Nine principles, including safety and brain-data privacy | Low |
| Wolkenstein, Jox, Friedrich ([CQHE](https://www.cambridge.org/core/journals/cambridge-quarterly-of-healthcare-ethics/article/braincomputer-interfaces-lessons-to-be-learned-from-the-ethics-of-algorithms/957260D8281BA676FEC7C2106F1BBFA2)) | ~2018-22 | P-abs | Responsibility gap from shared control | High (the problem) |
| Schönau et al. ([AJOB Neuroscience](https://informahealthcare.com/doi/full/10.1080/21507740.2021.1904048)) | 2021 | S (via commentary) | Responsibility follows control-loop membership | High |
| Speech-BCI responsibility and ownership ([PMC8434765](https://pmc.ncbi.nlm.nih.gov/articles/PMC8434765)) | 2021 | P-abs (snippet) | Control over process matters more than goal selection. Responsibility and ownership of output differ | High for decoded text -> agent |
| Sense of agency vs actual agency ([Oxford ORA](https://ora.ox.ac.uk/objects/uuid:81cb3979-3530-43f4-98cf-a367d0caa41e/files/rcj82k972v)) | n/a | P-abs | Felt agency need not match real agency | Medium |
| "Cyberbilities" framework ([Cambridge](https://www.cambridge.org/core/product/2930496246FB4E7FFF102D6951A6090C/core-reader)) | 2022 | P-abs (snippet) | Normative frame for AI-assisted agency | Medium |

> **Contradiction:** UNESCO press gives the adoption date as 5 November 2025 (Samarkand). Other sources give 11 or 12 November.

The status of the US federal MIND Act, how the EU AI Act treats BCI and emotion inference, and any FDA updates in 2025-2026 were not verified.

## Meta's EMG data fits the demo, but only for non-commercial use

The best EMG data for an intent replay is Meta's, and its licence is CC BY-NC 4.0. **generic-neuromotor-interface** has discrete gestures with gesture name and time labels from 100 participants (~64.0 h). A 3-user subset is available for a quick start ([GitHub](https://github.com/facebookresearch/generic-neuromotor-interface)). It matches the Meta Neural Band product, which helps the demo's credibility. For anything that might ship commercially, KT-sEMG (CC BY 4.0) and PhysioNet EEGMMI (ODC-By 1.0) are the usable options found. EEGMMI also allows a direct comparison with Tai.

### Table 3. Replay datasets

| Dataset | Tag | Signal | Intent labels | Size | Licence | Commercial | Fit |
|---|---|---|---|---|---|---|---|
| generic-neuromotor-interface ([GitHub](https://github.com/facebookresearch/generic-neuromotor-interface)) | P | Wrist sEMG | Discrete gestures, handwriting, wrist | 100 ppl per task. ~64 h gestures, ~141 h handwriting, ~77 h wrist | CC BY-NC 4.0 | No | **Best: gesture = command** |
| emg2qwerty ([GitHub](https://github.com/facebookresearch/emg2qwerty)) | P | Wrist sEMG | Keystrokes + timestamps | 108 users, 346 h | CC BY-NC 4.0 | No | Typed-command replay |
| emg2pose ([arXiv 2412.02725](https://arxiv.org/html/2412.02725v1)) | P (size) | Wrist sEMG | Hand pose | 193 users, 370 h | Unconfirmed | Unconfirmed | Weak (continuous) |
| KT-sEMG, Nokia ([catalogue](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_datacite_primary_10_7910_dvn_av6xir)) | S | Forearm sEMG | Keystrokes | Not found | CC BY 4.0 | Yes | Commercial-safe typing |
| Toronto sEMG typing ([Sci Data](https://rcastoragev2.blob.core.windows.net/0b933707452beeb37cee3dc58c987aa4/41597_2025_Article_4763.pdf)) | S | Bilateral sEMG | Key logs | 19 ppl, 2 sessions | Unconfirmed | Unconfirmed | Cross-day drift test |
| Ninapro ([site](https://ninapro.hevs.ch)) | P (site) | sEMG + more | Hand movements | Many sub-DBs | Cite required. Terms not found | Unconfirmed | Gesture classes |
| PhysioNet EEGMMI ([PhysioNet](https://physionet.org/content/eegmmidb/)) | P | 64-ch EEG | Real/imagined fist/feet | 109 subjects (not re-verified) | ODC-By 1.0 | Yes (attribution) | Direct comparison with Tai |
| bigP3BCI (via [Gorenshtein](https://www.medrxiv.org/content/10.64898/2026.09.13.26362955v1.full)) | P (via paper) | EEG P300 | Speller selections | Includes 47 ALS | Unchecked | Unchecked | Replicates Gorenshtein + adds risk |
| Brain-to-Text '24/'25 ([Dryad](https://datadryad.org/dataset/doi:10.5061/dryad.dncjsxm85)) | P | Intracortical | Sentences | 11.59 GB, >11,000 trials | Not shown (CC0 likely, unverified) | Likely | Open-vocabulary text intent |

### Table 4. Agent-safety benchmarks that could host a "noisy intent" track

| Benchmark | Tag | What it tests | Host fit |
|---|---|---|---|
| NoisyToolBench, Learning to Ask, EMNLP 2025 ([ACL](https://aclanthology.org/2025.emnlp-main.1104.pdf)) | S | Imperfect instructions with ideal clarifying questions and correct final calls. Ask-when-Needed: 12% -> 60% | Very high |
| ClarifyBench ([arXiv 2511.08798](https://arxiv.org/html/2511.08798v2)) | S | Simulated user with a hidden true intent. Domains include stock trading and file management | Very high |
| tau-bench ([arXiv 2406.12045](https://arxiv.org/abs/2406.12045)) | M | Tool-agent-user simulation with policies. pass^k | High |
| AgentDojo ([arXiv 2406.13352](https://arxiv.org/abs/2406.13352)) | P-abs / M | Prompt injection. Utility vs attack success. Rule-based scoring | High |
| ToolEmu ([arXiv 2309.15817](https://arxiv.org/abs/2309.15817)) | P-abs (survey) / M | 36 emulated toolkits, 144 cases. LM scores risky actions | High |
| ST-WebAgentBench ([arXiv 2410.06703](https://arxiv.org/html/2410.06703v5)) | P-abs | 222 web tasks with policy + human-in-the-loop hooks | Medium-high |
| R-Judge ([arXiv 2401.10019](https://arxiv.org/abs/2401.10019)) | P-abs (survey) | 569 records. Can a judge spot risk? | Medium |
| AgentHarm ([arXiv 2410.09024](https://arxiv.org/abs/2410.09024)) | P-abs (survey) | Harmful multi-step tasks. Counts differ between sources | Low (malicious user) |
| InjecAgent ([arXiv 2403.02691](https://arxiv.org/abs/2403.02691)) | P-abs (survey) | 1,054 indirect-injection cases | Low |
| Ambig-DS, AM-Bench, Instructions Are Evidence ([2605.09698](https://arxiv.org/pdf/2605.09698), [2610.18090](https://arxiv.org/pdf/2610.18090), [2610.17757](https://arxiv.org/pdf/2610.17757)) | P-title | Ambiguity and underspecification | Leads. Read before claiming novelty |

No benchmark found models the input channel (speech, BCI, gaze) as noisy with known error statistics. A validity audit warns that the choice of benchmark alone can reverse safety conclusions ([arXiv 2607.28685](https://arxiv.org/pdf/2607.28685)). So report more than one host.

## Novelty verdict, citations, risks and first milestone

### What is done and what is open

| Part of the idea | Status | Evidence |
|---|---|---|
| Neural/EMG input drives an LLM assistant or agent | **Done** (industry, no safety data) | Neuralink Grok agent [S], NeuroSkill [P-abs], Meta Neural Band [C] |
| Firewall outside the LLM beats LLM-reads-confidence | **Done** (one EEG P300 study) | Gorenshtein 2026 [P] |
| Conformal bound on a BCI confirmation channel, under attack | **Done** (one EEG motor-imagery study) | Tai 2026 [P-abs] |
| Tool risk tiers + human approval | **Done** (general agents) | OpenAI guide [S], MCP elicitation [S] |
| Conformal ask-for-help over actions | **Done** (planner uncertainty, not input) | KnowNo [P-abs] |
| Evidence strength **x** action risk -> do / confirm / block | **Open** | Not found |
| The same on **EMG** data | **Open** | Not found |
| Real tool schemas (MCP) with per-tier alpha | **Open** | Role-stratified CRC [P-title] is near. Check it first |
| Wrong-commit bound combined with a decoded-text guard | **Open** | Not found |
| No-signal / false-activation test for a BCI agent | **Open** | Smart-speaker base rate only |
| Noisy-intent benchmark track with real decoder error profiles | **Open** | Not found |
| Human study on confirmation burden for BCI agents | **Open** | Not found |

### Works the project must cite

| Role | Works |
|---|---|
| Closest prior art | Gorenshtein et al. 2026 (medRxiv); Tai 2026 (arXiv 2606.09315) |
| Method template | KnowNo (2307.01928); role-stratified CRC for tool calls (2607.24343, after you read it) |
| Confirmation integrity | Consent integrity (2606.02668); Verifiable Action Card (2609.18411) |
| Paradigm and industry context | Brain-Agent Collaboration (2510.22095); NeuroSkill (2603.03212); Meta neuromotor Nature 2025; Neuralink Grok agent [S] |
| Benchmark hosts | NoisyToolBench; ClarifyBench; tau-bench; AgentDojo |
| Ethics motivation | Schönau et al. 2021; Wolkenstein, Jox, Friedrich; Slow-Fast BCIs (2609.01767) |
| AAC cost argument | SpeakFaster (Nature Comms 2024) |

### Risks

| Risk | Why it matters | Mitigation |
|---|---|---|
| Scooping | Two close papers appeared within 3 months. Tai or Gorenshtein can add a risk axis next | Ship the milestone soon. Frame it as an extension of both, with credit |
| Unread full texts | Tai, NeuroSkill, the BAC paper and role-stratified CRC were read at abstract or title level only. One of them may already have risk tiers | Read all four in full before any novelty claim |
| Exchangeability | EMG and EEG decoders drift across sessions. Conformal bounds can break | Calibrate and test across sessions and across users. Report the gap. Try adaptive conformal |
| Ground truth is not intent | Replay data has prompted labels, not real user goals (Gorenshtein's own limit) | Say "transmission fidelity" in the claim. Leave intent claims to a later human study |
| Licence | Meta EMG data is CC BY-NC 4.0 | Keep the demo non-commercial. Add a KT-sEMG or EEGMMI run for a commercial-safe path |
| Misleading safety gains | Gorenshtein shows that "safety" often came from parse failures and from acting less | Report wrong-action rate at matched coverage. Count parse failures on their own |
| Confirm channel spoofing | Tai: the bound degrades to about 1 if the attacker owns the confirm channel | Confirm through a channel the agent cannot write to (out-of-band action card) |
| Unverified claims in the public text | Many items are [S], [C] or [M] | Keep the tags in the wiki. Check before publication |

### First milestone: EMG intent replay -> agent -> firewall

The milestone needs no hardware and no human subjects. It must answer one question: **how much does the firewall lower the wrong-action rate at matched coverage, and at what confirmation cost?**

| Step | Concrete choice |
|---|---|
| Data | generic-neuromotor-interface discrete_gestures (3-user subset first, then the full test split). Add EEGMMI later for a Tai comparison |
| Decoder | Meta's released baseline or the project's own. Output per-window class probabilities |
| Intent map | Map each gesture class to one command, e.g. pinch = "send draft", double-tap = "open inbox", swipe = "next item" |
| Agent | An LLM with a small MCP-style tool set in 3 tiers: read-only (low), reversible write (medium), irreversible or money (high). Use stub tools that log calls |
| Firewall | Outside the LLM. Inputs: the decoder conformal set (or score) for the window + the tool's risk tier. Output: do / confirm / block. Use one alpha per tier and reuse the existing trust guard's calibration code |
| Confirm channel | A second, independent EMG gesture window, out-of-band from the agent (following Tai) |
| Arms | (A) agent acts on the top-1 decode; (B) confidence written into the prompt (advisory); (C) firewall (enforced); (D) hybrid: the LLM proposes, the firewall admits |
| Conditions | Clean gesture windows; **no-signal windows** (rest, noise, between-gesture segments); held-out users; a later session if the data allows |
| Metrics | Wrong-action rate per tier at matched coverage; false-activation rate per hour on no-signal input (compare with 0.95/h for smart speakers); confirmations per correct action; coverage; parse failures counted on their own |
| Report | The firewall operating point (alpha per tier) in an audit log, in the spirit of Tai's Route-Safety Audit Contract |

**Success test:** arm C has a lower high-tier wrong-action rate than arms A and B at the same coverage. Its rate on no-signal input stays below the conformal bound, and confirmations stay below a set budget. If arm B matches arm C, the project replicates Gorenshtein's null for LLMs on EMG. That is also a publishable result.

## Conclusion

The field has two halves that do not meet yet. Companies ship neural and EMG paths to acting agents without published safety data. Two academic preprints test gates offline, on EEG only, with stub tools and no action-risk axis. The project's best position is not "the first BCI agent". That claim is gone. Its position is the **first evidence-x-risk firewall with a per-tier wrong-commit bound, tested on EMG and with no-signal input**. This position has three supports. Gorenshtein gives the empirical reason to keep the gate outside the LLM. Tai gives the security requirement for the confirm channel. KnowNo gives the formal template. Neural-data law regulates privacy, not action authorisation. So an auditable "which evidence authorised this action" log is also a policy contribution that no regulator requires yet. The largest technical risk is session drift, which breaks the conformal guarantees. Drift, not the agent, is where the milestone must show the most care.
