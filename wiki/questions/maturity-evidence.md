---
title: Maturity requirements and tracker evidence
type: question
tags: [maturity, evidence, roadmap, adoption]
sources: []
updated: 2026-12-08
---

# Maturity requirements and tracker evidence

The public checklist defines 30 Beta, 12 Release Candidate and 12 Stable requirements. This internal map connects each requirement to work in the tracker and to evidence a reviewer can inspect. The public assessment covers 11 components. Eight carry Alpha and three carry Development (pretrained decoders, on-device trust core and AAC bridge). None qualifies for Beta in that assessment. The NTS format and conformance suite have a separate release-candidate checklist. [Public criteria and definitions](../../docs/maturity-levels.md) · [Component assessments](../../docs/maturity-levels.json) · [Spec checklist](../../spec/release-1.0-rc-checklist.md)

The state column transcribes the applicable Beta entries from the published JSON at `52402002`. The JSON has a 2026-12-01 assessment date and incorporates later individual updates. “Unknown” means the assessment lacks evidence. “n/a” applies only where the assessment explicitly records it. The RC and Stable rows below use the 2026-12-08 component assessments. They identify open requirements independently of the declared levels. Where it is the only tracker ID, the row identifies the evidence still needed rather than implying an implementation task or a pass. External gates require evidence from outside the maintainers. [Tracker](../progress/tracker.json) · [Roadmap](roadmap-standard.md)

Later records qualify three published blockers. A maintainer demonstrated the AAC bridge with an actual AsTeRICS Grid browser using generated input (P14-101). The public assessment still records no outside AAC use. D-03 established the private truth-store access route, while the ordinary scored PR remains open under P13-22. D-11 approved stronger branch settings, with their application and verification still tracked under P2-48. A review of the maturity evidence should carry these distinctions forward. [AAC demonstration](../../docs/aac-bridge.md) · [Truth-store guide](../../docs/benchmark-truth-store.md) · [Decisions](decision-queue.md)

## Published Beta assessments

| Published check | Tracker items | Published state and scope | Evidence and outstanding work |
|---|---|---|---|
| `beta.ci` | `P2-11` | met (all 11) | Push and PR tests plus required combined job. Admin bypass is tracked separately under security. [tests.yml](../../.github/workflows/tests.yml) |
| `beta.platforms` | `P2-09`, `P2-47`, `P4-06` | met (all except devices). unknown (devices) | Compare each component's claimed platforms with the CI matrix. Device hardware needs a separate record. [tests.yml](../../.github/workflows/tests.yml) |
| `beta.install` | `P2-46`, `P14-81`, `P2-06` | met (all except devices). unmet (devices) | Packaging job exercises installed artifacts outside the checkout. Device extras still lack the clean package test in the assessment. [tests.yml](../../.github/workflows/tests.yml) |
| `beta.api` | `P14-88`, `P14-87` | met (all 11) | Declared exports and migration notes for breaking changes. The newer snapshot check covers Python, TypeScript and Rust SDKs. [check.py](../../tools/api_snapshot/check.py) |
| `beta.deprecation` | `P14-78`, `P14-87` | met (all 11) | Published 0.x warning period of at least one minor release. The original roadmap blocker was resolved. [versioning.md](../../docs/versioning.md) |
| `beta.docs` | `P8-02`, `P14-83`, `P14-85`, `P14-01` | met (trust, Python, benchmark, typing, devices, AAC). unmet (pretrained). unknown (TypeScript, Rust, collector, embedded core) | Guide, status line and CI-exercised quickstart per component. An SDK newcomer replay alone does not resolve all four unknowns. [getting-started.md](../../docs/getting-started.md) |
| `beta.limits` | `P14-79`, `P14-106` | met (all 11) | Component guides include limits. The assessment gives the individual page references. [maturity-levels.json](../../docs/maturity-levels.json) |
| `beta.changelog` | `P2-06`, `P14-88` | met (all 11) | Release entries and SDK-specific changelogs. Check the package's own release when reassessing. [CHANGELOG.md](../../CHANGELOG.md) |
| `beta.security` | `P2-48`, `P2-11`, `R-23` | unmet (all 11) | Private reporting, CI permissions and hygiene are documented. D-11 approved branch hardening. The settings change and its verification remain open. [decision-queue.md](../../wiki/questions/decision-queue.md) |
| `beta.perf` | `P3-04`, `P3-06`, `P3-14`, `P5-49` | met (trust, collector). unmet (embedded core). n/a (all except trust, collector, embedded core) | The current collector table distinguishes the generated receiver-to-decision gate from sensor acquisition. The embedded timing criterion still needs a real target. [collector.md](../../docs/collector.md) |
| `beta.outside-use` | `P14-69`, `P6-04`, `P10-05` | unmet (all 11). Outside evidence required | Requires a public record of non-critical use of the component by an independent person or group. Maintainer replays and integrations do not supply it. [roadmap-standard.md](../../wiki/questions/roadmap-standard.md) |
| `beta.trust.bound-tests` | `P5-02`, `P5-08` | met (trust) | Simulation regression tests exercise the claimed bound and its assumptions. These are distinct from the Stable live-user study. [test_trust_conformal.py](../../tests/test_trust_conformal.py) |
| `beta.trust.datasets` | `P5-02`, `P13-02` | met (trust) | Guarantee page lists the datasets and measured conditions. Benchmark reports now expose controls and absent evidence. [trust-guarantee.md](../../docs/trust-guarantee.md) |
| `beta.sdk.conformance` | `P7-01`, `P7-02`, `P2-09` | met (Python, TypeScript, Rust) | Conformance kit and cross-language parity jobs cover the three SDKs in this assessment. [conformance.md](../../docs/conformance.md) |
| `beta.sdk.registry` | `P2-06`, `P2-07` | met (Python, TypeScript, Rust) | Recorded releases are Python, npm and crates.io 0.1.0. The broader multi-registry roadmap still has work. [RELEASING.md](../../docs/RELEASING.md) |
| `beta.ts.browser` | `P2-47` | met (TypeScript) | Hosted Chromium job 147716748114 validated a fetched stream and rejected a frame before its header. The maturity file cites that exact run. [maturity-levels.json](../../docs/maturity-levels.json) |
| `beta.rust.no-std` | `P2-03`, `P2-09` | met (Rust) | CI builds the Rust library without default features for thumbv7em-none-eabihf. Cross-compilation does not measure hardware timing. [tests.yml](../../.github/workflows/tests.yml) |
| `beta.collector.ops` | `P3-01`, `P3-05` | met (collector) | Collector tests cover the health endpoint, access boundary and metrics surface. See the component-specific evidence entry. [test_collector.py](../../tests/test_collector.py) |
| `beta.bench.frozen` | `P6-01`, `P13-11`, `P13-12` | met (benchmark) | Versioned tracks, split hashes and rerun recipes, with a CI leaderboard freshness check. [README.md](../../benchmark/README.md) |
| `beta.bench.truth-store` | `P13-03`, `P13-22`, `P13-35` | unmet (benchmark) | D-03 established the private store and read-only deploy-key access. A real PR score and repeatable live check remain open. Setup alone cannot pass this row. [benchmark-truth-store.md](../../docs/benchmark-truth-store.md) |
| `beta.pretrained.weights` | `P14-01`, `P14-02` | unmet (pretrained) | Audited manifests and local checksums exist. D-02 leaves hosted weight publication pending the owner's release step. [decision-queue.md](../../wiki/questions/decision-queue.md) |
| `beta.pretrained.cards` | `P14-01`, `P8-13`, `P8-14` | met (pretrained) | Packaged manifests and model card output. Metadata validation does not require downloading a model. [manifests](../../src/fidetype/pretrained/manifests) |
| `beta.pretrained.licence` | `P14-67` | met (pretrained) | Audit covers data, code and language-model terms. Preserve the model-specific distribution restrictions. [weights-licence-audit.md](../../docs/weights-licence-audit.md) |
| `beta.ui.keyboard` | `P14-35`, `P14-80` | met (typing) | The CI browser test exercises keyboard choice, delete, correction and undo. This is generated interaction evidence. [typing_page_cdp.mjs](../../tests/js/typing_page_cdp.mjs) |
| `beta.ui.wcag-auto` | `P14-80`, `P2-72` | met (typing) | CI runs the automated axe scan on the specified page states and fails on a required browser skip. [typing_page_axe.mjs](../../tests/js/typing_page_axe.mjs) |
| `beta.ui.local-security` | `P14-35` | met (typing) | Typing server checks the Host and Origin headers. The published component evidence cites the tests for its local access boundary. [test_typing_ui.py](../../tests/test_typing_ui.py) |
| `beta.devices.real-device` | `P4-06`, `P14-07` | unmet (devices). Outside evidence required | Real-device operation requires hardware evidence. A supported input format or synthetic board does not provide this measurement. [consumer-devices.md](../../docs/consumer-devices.md) |
| `beta.devices.matrix` | `P4-15`, `P4-26` | met (devices) | Registry-generated support matrix, checked against implementation. Timestamp propagation lists the actual producer-clock boundaries. [test_adapter_registry.py](../../tests/test_adapter_registry.py) |
| `beta.core.parity` | `P5-05`, `P2-33`, `P5-54` | met (embedded core) | Rust decision-vector parity against the Python guard. Match the vector and feature coverage rather than inferring embedded performance. [on-device-trust.md](../../docs/on-device-trust.md) |
| `beta.core.embedded-time` | `P5-49`, `P5-05` | unmet (embedded core) | Real embedded decision timing still required. Host benchmarks and no_std builds are preparatory evidence. [on-device-trust.md](../../docs/on-device-trust.md) |

## Release Candidate

| Published check | Tracker items | Scope and assessment | Evidence and outstanding work |
|---|---|---|---|
| `rc.scope` | `P14-82`, `P14-79` | unknown (all 11) | Component guides list scope and limits. Check open API-affecting items at the candidate release for each component. [maturity-levels.md](../../docs/maturity-levels.md) |
| `rc.freeze` | `P14-88`, `P14-82` | unmet (all 11) | Three SDK export inventories and a required change check exist. Verify the candidate's freeze and each remaining component's API surface. [check.py](../../tools/api_snapshot/check.py) |
| `rc.reference-docs` | `P8-01`, `P14-82` | unmet (all 11) | Count undocumented public names for each component in CI. A guide or a published documentation site supplies no zero-missing count. [sdks.md](../../docs/sdks.md) |
| `rc.migration` | `P2-06`, `P14-78`, `P14-82` | unmet (all 11) | The release policy asks for migration information. Assess an actual guide from the preceding Beta release. [versioning.md](../../docs/versioning.md) |
| `rc.security-review` | `P14-82` | unknown (all 11). Outside evidence required | Require a written component threat model and review by a person other than its author. The reporting policy alone cannot establish review. [SECURITY.md](../../SECURITY.md) |
| `rc.scorecard` | `P14-82`, `P2-48` | unmet (all 11) | Collect the public Scorecard result, automated dependency update evidence and per-push SAST coverage together. CI hygiene alone covers less. [workflows](../../.github/workflows) |
| `rc.signed` | `P2-06`, `P14-137`, `P14-82` | met (Python SDK). unknown (other 10) | The tagged workflow published all three SDKs. The Python wheel and sdist hashes match their PyPI attestations. npm 0.1.0 has SLSA provenance, while provenance for the separately listed staging placeholder is unverified. The crate has a published checksum and no recorded build attestation. [Release record](../log-2026-11.md#2026-11-21-setup--first-public-release-010-pypi-npm-cratesio-pages-github-releases) |
| `rc.perf-gate` | `P3-06`, `P3-14`, `P5-49`, `P14-82` | unmet (Trust layer, Collector, On-device trust core) | Verify enforced budgets on every claimed platform for trust, collector and on-device core. The collector's generated endpoint covers one scope. [collector.md](../../docs/collector.md) |
| `rc.soak` | `P3-11`, `P14-82` | unmet (Collector). unknown (Typing page, Devices) | The collector's registered 24-hour run has startup evidence only at this snapshot. Require terminal counts and memory evidence. Typing and devices need their own applicable coverage. [roadmap-standard.md](../../wiki/questions/roadmap-standard.md) |
| `rc.wider-use` | `P14-69`, `P10-05`, `P14-82` | unmet (all 11). Outside evidence required | Two outside groups must report use of the release candidate. A planned pilot or a single adopter cannot meet this count. [roadmap-standard.md](../../wiki/questions/roadmap-standard.md) |
| `rc.ui.wcag-manual` | `P14-73`, `P14-117`, `P14-82` | unknown (Typing page). Outside evidence required | Requires manual testing with two screen readers and switch access. The automated scan is separate evidence. [typing-ui.md](../../docs/typing-ui.md) |
| `rc.sdk.spec` | `P1-06`, `P7-01`, `P14-82` | met (Python SDK, TypeScript SDK, Rust SDK) | Bind the SDK version and full passing conformance-kit result to the current spec candidate for each SDK. [release-1.0-rc-checklist.md](../../spec/release-1.0-rc-checklist.md) |

## Stable (production-ready software)

| Published check | Tracker items | Scope and assessment | Evidence and outstanding work |
|---|---|---|---|
| `stable.semver` | `P1-03`, `P2-06`, `P14-82` | unmet (all 11) | Verify version 1.0.0 or higher and compatibility throughout the major release. The recorded SDK 0.1.0 releases establish Beta registry availability only. [versioning.md](../../docs/versioning.md) |
| `stable.deprecation-window` | `P14-78`, `P14-82` | unmet (all 11) | Policy specifies at least 12 months and two minor releases, whichever ends later. Check actual warnings and removals over that window. [versioning.md](../../docs/versioning.md) |
| `stable.support-window` | `P2-06`, `P14-82` | unmet (all 11) | Check support records for security fixes to the preceding major version for at least 12 months. A release procedure alone cannot demonstrate elapsed support. [SECURITY.md](../../SECURITY.md) |
| `stable.osps` | `P2-48`, `P14-82` | unknown (all 11) | Map every OSPS Baseline level 2 control to evidence. Branch protection addresses only part of that work. [maturity-levels.md](../../docs/maturity-levels.md) |
| `stable.maintainers` | `P9-02`, `P14-82` | unmet (all 11). Outside evidence required | Two active maintainers need review and release capability for the component. Governance documents define roles, not a second active maintainer. [GOVERNANCE.md](../../GOVERNANCE.md) |
| `stable.response` | `P14-82` | unknown (all 11) | The published policy sets the 7-day acknowledgement and 30-day plan targets. Assess the preceding six months of reports without disclosing report contents. [SECURITY.md](../../SECURITY.md) |
| `stable.independent-review` | `P14-82` | unknown (all 11). Outside evidence required | Require a public independent security review or audit of the component. Internal cold code review is a different activity. [maturity-levels.md](../../docs/maturity-levels.md) |
| `stable.real-users` | `P14-69`, `P10-05`, `P14-82` | unmet (all 11). Outside evidence required | Require public reports from three outside organisations or user groups using the component. Count independent groups, not replays or trial totals. [roadmap-standard.md](../../wiki/questions/roadmap-standard.md) |
| `stable.sdk.spec-final` | `P1-07`, `P7-01`, `P14-82` | unmet (Python SDK, TypeScript SDK, Rust SDK) | Final NTS 1.0 plus implementation by each SDK. The spec's separate release-candidate checklist does not establish this gate. [release-1.0-rc-checklist.md](../../spec/release-1.0-rc-checklist.md) |
| `stable.trust.online` | `P10-05`, `P5-02`, `P14-82` | unmet (Trust layer). Outside evidence required | Require ethics-approved live-user evidence that the wrong-commit bound holds. Offline calibration, synthetic tests and terminal replay bounds have different scope. [trust-guarantee.md](../../docs/trust-guarantee.md) |
| `stable.ui.usability` | `P14-36`, `P14-73`, `P14-82` | unmet (Typing page). Outside evidence required | Public usability study with target users including AAC users. Dwell automation and a generated correction do not establish user outcomes. [typing-ui.md](../../docs/typing-ui.md) |
| `stable.pretrained.reproduce` | `P14-02`, `P14-01`, `P14-82` | unmet (Pretrained decoders). Outside evidence required | An outside person reproduces each model's published numbers using hosted weights. Local author reruns and an audit of hashes are insufficient. [weights-licence-audit.md](../../docs/weights-licence-audit.md) |

## Maintaining the map

When a criterion changes, match its exact ID, component applicability and outside-evidence flag to the public JSON. When component evidence changes, assess that component under the published rule and follow the public page's level-change procedure. Refresh this crosswalk from the published assessment. A completed tracker task supplies evidence only within its stated scope. [Assessment procedure](../../docs/maturity-levels.md#7-how-to-change-a-level)
