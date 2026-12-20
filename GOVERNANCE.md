# Fidetype governance

Fidetype is open-source research and tooling for faithful decoding of language from brain and body signals. It measures how much of the decoded text comes from the signal and how much comes from the language model. Its guard has a bounded risk and never puts words in the user's mouth. Fidetype also gives an open toolkit for this work.

Many groups can use and shape this work. So it needs neutral governance in time. This file states the current model and the written path to neutral governance. The path follows other open projects, such as [OpenTelemetry](https://opentelemetry.io/) and [BIDS](https://bids.neuroimaging.io/).

## 1. Current state: founder-led
- Fidetype is **founder-led** (BDFL model). The founder is [@zhangzibo](https://github.com/zhangzibo).
- The founder is the only maintainer today. The founder makes the final decision when there is no consensus.
- How maintainers triage issues and review pull requests: [maintainer guide](MAINTAINERS.md).
- The founder commits to move to the neutral model below. This file is the record of that commitment.

## 2. Path to neutral governance
| Stage | Condition to start | Change |
|---|---|---|
| **1. Maintainers by merit** | Now | The maintainers invite regular contributors with good, sustained contributions to become maintainers. Adapter owners can become code owners of their adapters. |
| **2. Technical Steering Group (TSG)** | ≥ 3 maintainers from ≥ 2 employers | The TSG replaces the founder as the final decision maker. Decisions are by majority of the TSG. |
| **3. Elected steering group** | Outside adopters exist (decoders outside the project emit NeuralTextStream) | Contributors elect the steering group for fixed terms. **At most 2 seats per organisation.** |
| **4. Neutral foundation** | The steering group agrees | Fidetype applies to a neutral home: **LF AI & Data** or **NumFOCUS**. The **trademark moves to that foundation.** |

Each stage keeps the rules of the earlier stages, unless the new body changes them by a recorded vote.

## 3. Decision process
1. **Lazy consensus.** A proposal (an issue, a PR or a FEP) is accepted if no maintainer objects within **7 days**. Small changes need only one maintainer approval.
2. **Vote.** If a maintainer objects and the discussion does not resolve it, any maintainer can call a vote. The vote is open for 7 days. A simple majority of the maintainers who vote decides.
3. **Tie or founder stage.** In stage 1, the founder breaks a tie. From stage 2, the TSG decides.

Record each vote in the issue or the PR.

## 4. Spec changes: FEPs
- A change to a spec in [`spec/`](spec/) needs a FEP (Fidetype Enhancement Proposal). The template is [`spec/feps/0000-template.md`](spec/feps/0000-template.md).
- A FEP follows the decision process above. A FEP that changes a **Stable** part needs an explicit vote, not only lazy consensus.
- Accepted FEPs stay in `spec/feps/` as the record.
- Details: [CONTRIBUTING.md, section 8](CONTRIBUTING.md#8-spec-changes-feps).

## 5. Stability levels
Each spec part and each public API has one level. Fidetype uses one ladder of six levels for all parts. It is the same ladder as in the [README status table](README.md#status) and the [glossary](docs/glossary.md#status-levels):

| Level | Meaning |
|---|---|
| **Development** | Parts are missing or can change at any time |
| **Alpha** | It works and has tests, but the API can change in any release |
| **Beta** | Complete for its scope. The API changes only with notice in the changelog |
| **Release Candidate** | The proposed final version. Only changes from review can follow |
| **Stable** | No breaking change within one major version (semver). A deprecation period comes first |
| **Deprecated** | Still works. A later release removes it after its support window (at least 12 months for Stable parts) |

- The measurable checks for Beta, Release Candidate and Stable are in [maturity levels](docs/maturity-levels.md).
- The current level of each component is in the [README status table](README.md#status). Each documentation page states its level in its status line.
- A level goes up only when the component passes every check of that level and of all lower levels.

This section changed on 2026-12-03: it replaced an older 4-level ladder (Development, Stable, Deprecated, Removed). The change follows the decision process (section 3). Objections are open for 7 days, until 2026-12-10.

## 6. Code of conduct
All participants follow the [Code of Conduct](CODE_OF_CONDUCT.md). The maintainers enforce it.

## 7. Changes to this file
A change to this file follows the decision process. It needs an explicit vote from stage 2 onward.
