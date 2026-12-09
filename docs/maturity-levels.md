# Maturity levels: what Beta, Release Candidate and Stable require

**Status:** Alpha ([status levels](glossary.md#status-levels)). This page is the checklist behind the levels. The levels themselves are in the glossary.

The [glossary](glossary.md#status-levels) names six levels: Development, Alpha, Beta, Release Candidate, Stable and Deprecated. This page makes the three upper levels measurable. Each level is a list of checks. A component gets a level only when it passes every check of that level and of all lower levels.

Fidetype is research software. **It is not a medical device**, at every level. "Stable" means that the software is ready for research and product use. It does not mean that it is approved for clinical use.

The same checks are in a machine-readable file, [maturity-levels.json](maturity-levels.json). A test (`tests/test_maturity_levels.py`) makes sure that the file, this page and the [README status table](../README.md#status) agree.

## 1. How to read this page

- Each check has an id, for example `beta.ci`. The id is the same in the JSON file.
- A check marked **Outside** needs people outside the project: users, an ethics committee, partners, reviewers or hardware owners. The project cannot finish these checks alone. They are blocked externally until those people take part.
- A check can be **n/a** (not applicable) for a component. For example, a time budget is n/a for a file format reader that has no real-time part.
- The assessment in [section 6](#6-assessment-beta-checks-today) uses only evidence in the repository and in its CI configuration. If the evidence is not there, the state is **unknown**, not met.

## 2. Where the levels come from

We did not invent the levels. Each check copies a rule from an established project or standard:

| Source | What we take from it |
|---|---|
| [OpenTelemetry maturity levels](https://opentelemetry.io/docs/specs/otel/maturity-levels/) | The ladder Alpha, Beta, Release Candidate, Stable, Deprecated. Beta: interfaces "as Stable where possible", and some non-critical production use first. Release Candidate: "feature-complete", only special-case breaking changes. Deprecated: stays for at least two minor releases or six months, "whichever happens later" |
| [OpenTelemetry versioning and stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/) | A stable API keeps working in every later minor version of the same major version. An SDK major version stays supported for at least one year after the next major version |
| [Kubernetes feature stages](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) | Beta is "well tested", is not dropped, and a breaking change comes with migration instructions. Stable stays in many later releases |
| [Kubernetes deprecation policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/) | A stable API is not removed within a major version. A beta API gets a fixed window between deprecation and removal |
| [Semantic Versioning 2.0.0](https://semver.org/) | 0.y.z is initial development. 1.0.0 defines the public API. A breaking change needs a new major version |
| [Python deprecation policy (PEP 387)](https://peps.python.org/pep-0387/) | A deprecation warning stays for at least two minor releases before the removal, and the deprecation period lasts at least two years (five years preferred). We take the two-release rule. Our time window is shorter (see `stable.deprecation-window`) |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Level AA for user-facing pages, for example 2.4.11 Focus Not Obscured and 2.5.8 Target Size (Minimum) |
| [OpenSSF Scorecard](https://scorecard.dev/) | Automated security checks: branch protection, token permissions, dependency updates, fuzzing, static analysis, signed releases |
| [OSPS Baseline](https://baseline.openssf.org/) | Security controls per maturity level: block direct commits to the primary branch, ask for explicit confirmation before the primary branch is deleted, publish a disclosure policy, publish a changelog, sign releases, list dependencies |

## 3. Beta: complete for its scope, try it in pilots

A Beta component is complete for the scope that its page states. Its public API changes only with notice. You can try it in pilots that do not depend on it.

### 3.1 Checks for every component

| Id | Check | How to check it | Outside |
|---|---|---|---|
| `beta.ci` | The tests of the component run in CI on every push and pull request. The combined CI job is required before a merge | The CI workflow, and the branch rule that requires the combined job | |
| `beta.platforms` | CI runs the tests on every platform that the component claims (operating systems, language versions, runtimes) | The CI matrix against the claims in the component's page | |
| `beta.install` | CI installs the built package in a clean environment and runs the component from it | A CI step that installs the wheel, the npm tarball or the packaged crate outside the checkout | |
| `beta.api` | The public API is declared in one place (module exports, type declarations, a schema). The changelog marks each breaking change and says how to migrate | The exports list, and "Breaking" entries with a migration note in the changelog | |
| `beta.deprecation` | A written rule: before a public name is removed or changed, a deprecation warning stays for at least one minor release | The rule in the release policy ([versioning.md](versioning.md#3-the-deprecation-rule-for-0x)), and warnings in the code | |
| `beta.docs` | A user guide with a status line and a quick-start example. CI runs the example | The guide, and the test or CI step that runs the example | |
| `beta.limits` | The main page of the component has a known-limits or open-items section | A section with this name in the guide | |
| `beta.changelog` | Each release has a changelog entry ([OSPS-BR-04.01](https://baseline.openssf.org/)) | The changelog file of the package | |
| `beta.security` | All four basics: a private way to report a vulnerability ([OSPS-VM-01.01, OSPS-VM-02.01](https://baseline.openssf.org/)); read-only CI tokens by default ([Scorecard](https://scorecard.dev/) Token-Permissions); a CI scan for secrets and data files; a primary branch that nobody can change without the required checks ([OSPS-AC-03.01](https://baseline.openssf.org/): an enforcement mechanism prevents direct commits), and that nobody can force-push or delete. [OSPS-AC-03.02](https://baseline.openssf.org/) asks only that a deletion of the primary branch needs explicit confirmation; to block force-push and deletion is our own, stricter rule | SECURITY.md, the workflow permissions, the hygiene job, the branch rules | |
| `beta.perf` | If timing matters, a time budget is written down and CI measures it | A budget in the guide, and a CI test or bench step | |
| `beta.outside-use` | At least one person or group outside the maintainers used the component for a non-critical task, and there is a public record (an issue, a discussion, a benchmark entry or a note in the docs) | A link to the record | Outside |

### 3.2 Extra checks per component

| Component | Id | Check | Outside |
|---|---|---|---|
| Trust layer | `beta.trust.bound-tests` | Tests check on simulated data that the stated wrong-commit bound holds | |
| Trust layer | `beta.trust.datasets` | The guarantee page lists the public datasets on which the bound was checked, with links to the results | |
| Python, TypeScript and Rust SDKs | `beta.sdk.conformance` | The SDK passes the full conformance kit, and the parity jobs (Python = TypeScript = Rust) are in CI | |
| Python, TypeScript and Rust SDKs | `beta.sdk.registry` | A release is on the package registry (PyPI, npm, crates.io) | |
| TypeScript SDK | `beta.ts.browser` | Because the SDK claims browser support, its tests run in at least one real browser engine in CI | |
| Rust SDK | `beta.rust.no-std` | CI builds the `no_std` core for a bare-metal target | |
| Collector | `beta.collector.ops` | The health and metrics endpoints have tests | |
| Benchmark | `beta.bench.frozen` | Each track version has fixed splits, a versioned scorer and metric, and a rerun recipe. CI checks that the leaderboard is up to date | |
| Benchmark | `beta.bench.truth-store` | The private truth store works, so CI can score a submitted pull request without the test truth in the public repository | |
| Pretrained decoders | `beta.pretrained.weights` | The weights are downloadable, with a checksum for each file | |
| Pretrained decoders | `beta.pretrained.cards` | Each model has a model card and a manifest in the package | |
| Pretrained decoders | `beta.pretrained.licence` | A written licence audit covers the training data, the code and the language model of each model | |
| Typing page | `beta.ui.keyboard` | An automated browser test in CI does the main tasks with the keyboard only | |
| Typing page | `beta.ui.wcag-auto` | An automated accessibility scan (for example axe-core) against [WCAG 2.2](https://www.w3.org/TR/WCAG22/) level AA rules runs in CI and finds no violation | |
| Typing page | `beta.ui.local-security` | Tests check that the local server refuses requests from other web sites (Origin) and from wrong host names (DNS rebinding) | |
| Devices | `beta.devices.real-device` | Each device that the support matrix calls supported ran on a real device, and the evidence is in the repository | Outside |
| Devices | `beta.devices.matrix` | A script makes the support matrix from metadata in the code, and CI fails when the two differ | |
| On-device trust core | `beta.core.parity` | CI checks that the core gives the same decisions as the Python guard on every test vector | |
| On-device trust core | `beta.core.embedded-time` | The decision time is measured on at least one real embedded target | |

## 4. Release Candidate: the proposed final version

A Release Candidate passes all Beta checks. It is feature-complete for its scope. Only changes from review follow. A breaking change is allowed only to fix a review finding, and the changelog announces it before the release.

| Id | Check | Applies to | Outside |
|---|---|---|---|
| `rc.scope` | The page lists the scope of the component, and no open item changes the public API | all | |
| `rc.freeze` | The public API is frozen. A list of all public names (or an API snapshot test) fails CI when a name changes | all | |
| `rc.reference-docs` | Every public name has reference documentation (docstrings, type docs, rustdoc). A CI check counts the names without documentation, and the count is 0 | all | |
| `rc.migration` | A migration guide from the last Beta release exists | all | |
| `rc.security-review` | A written threat model, and a review of it by a person who did not write the code | all | Outside |
| `rc.scorecard` | [OpenSSF Scorecard](https://scorecard.dev/) runs in CI and its result is public. Dependency updates are automated. Static analysis (SAST) runs on every push | all | |
| `rc.signed` | Releases are built in CI with verifiable provenance, and hashes or signatures are published with each release ([OSPS-BR-06.01](https://baseline.openssf.org/)) | all | |
| `rc.perf-gate` | The time budget is a CI gate on every claimed platform, not only a report | components with a time budget | |
| `rc.soak` | A long run (at least 24 hours of replayed input) shows no memory growth and no lost events | collector, typing page, devices | |
| `rc.wider-use` | At least two groups outside the maintainers used the release candidate, and they reported their results | all | Outside |
| `rc.ui.wcag-manual` | A manual check with at least two screen readers and with switch access finds no WCAG 2.2 level AA failure | typing page | Outside |
| `rc.sdk.spec` | The SDK implements the current NTS release candidate and passes 100 % of its conformance kit | SDKs | |

## 5. Stable: ready for research and products

A Stable component passes all Release Candidate checks. It keeps its promises for a fixed time.

| Id | Check | Applies to | Outside |
|---|---|---|---|
| `stable.semver` | The package version is 1.0.0 or later. No breaking change happens within a major version ([SemVer](https://semver.org/) rules 5 and 8) | all | |
| `stable.deprecation-window` | A deprecated name keeps working for at least 12 months and at least two minor releases, whichever is later. The two minor releases follow [PEP 387](https://peps.python.org/pep-0387/) and [OpenTelemetry](https://opentelemetry.io/docs/specs/otel/maturity-levels/). The 12 months are our own rule: longer than the six months of OpenTelemetry, shorter than the two years of PEP 387 | all | |
| `stable.support-window` | After a new major version, the previous major version gets security fixes for at least 12 months ([OpenTelemetry](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/)) | all | |
| `stable.osps` | The project meets every [OSPS Baseline](https://baseline.openssf.org/) level 2 control | all | |
| `stable.maintainers` | At least two active maintainers can review and release the component | all | Outside |
| `stable.response` | The response times in SECURITY.md (acknowledge in 7 days, plan in 30 days) were met for every report in the last 6 months | all | |
| `stable.independent-review` | An independent security review or audit of the component is public | all | Outside |
| `stable.real-users` | At least three organisations or user groups outside the project use the component, and their reports are public | all | Outside |
| `stable.sdk.spec-final` | The SDK implements the final NTS 1.0 spec | SDKs | |
| `stable.trust.online` | A study with real users (with ethics approval) shows that the wrong-commit bound holds in live use | trust layer | Outside |
| `stable.ui.usability` | A usability study with target users, including people who use AAC, is public | typing page | Outside |
| `stable.pretrained.reproduce` | A person outside the project reproduced the published numbers of each model from the hosted weights | pretrained decoders | Outside |

## 6. Assessment: Beta checks today

State on 2026-12-01. Only evidence in the repository and its CI configuration counts. The details of each check (state and evidence) are in [maturity-levels.json](maturity-levels.json).

The quick-start assessment was updated on 2026-12-08. Ten guides have executable examples. The pretrained decoder guide still needs weights that a new user can download. Its synthetic tutorial runs separately. The on-device guide was exercised on a host CPU.

The [evidence checker](../tools/maturity/README.md) lists every check as derived or manual. It compares declared states with local sources and reports disagreements. Manual checks retain the recorded judgement and its limits. The component level is a separate decision.

| Component | Declared level | Met | Unmet | Unknown | n/a | Main blockers for Beta |
|---|---|---|---|---|---|---|
| Trust layer | Alpha | 11 | 2 | 0 | 0 | security basics; no outside use |
| Python SDK | Alpha | 10 | 2 | 0 | 1 | security basics; no outside use |
| TypeScript SDK | Alpha | 11 | 2 | 0 | 1 | security basics; no outside use |
| Rust SDK | Alpha | 11 | 2 | 0 | 1 | security basics; no outside use |
| Collector | Alpha | 10 | 2 | 0 | 0 | security basics; no outside use |
| Benchmark | Alpha | 9 | 3 | 0 | 1 | private truth store not working yet; security basics; no outside entry |
| Pretrained decoders | Development | 9 | 4 | 0 | 1 | weights not downloadable; quick start runs in synthetic mode only |
| Typing page | Alpha | 11 | 2 | 0 | 1 | not tested with users |
| Devices | Alpha | 7 | 4 | 1 | 1 | no real device tested (Outside); extras not tested from the built package |
| On-device trust core | Development | 9 | 4 | 0 | 0 | no measurement on a real embedded target; time budget not measured in CI |
| AAC bridge | Development | 8 | 2 | 0 | 1 | not tested with a real AAC app or with users; security basics; no outside use |

What this shows:

- **No component meets Beta today.** The declared levels (Alpha, and Development for the pretrained decoders, the on-device trust core and the AAC bridge) agree with the checks.
- The AAC bridge passes 8 Beta checks, but it is at Development, not Alpha. It is a first version. CI tests it only against a fake AAC app. Nobody tested it by hand with Asterics Grid in a browser, or with users.
- Two blockers are common to all components. The branch rule lets administrators bypass the required checks, and it does not block a force-push or a deletion. No person outside the project has a public record of use.
- The written deprecation rule for 0.x releases is in [versioning.md](versioning.md). It meets `beta.deprecation` for every component.
- `beta.ci` asks that CI runs the tests and that the combined job is required. It does not ask that the last run is green. On 2026-12-01 the last four CI runs on `main` failed on one job (the macOS conformance job). Fix such a failure before a level changes.
- The NTS format and conformance suite are not in this table. The spec has its own [release-candidate checklist](../spec/release-1.0-rc-checklist.md).

### 6.1 Release Candidate and Stable assessments

Assessment date: 2026-12-08. Each column counts applicable criteria. The three SDKs each passed all 36 entries of the RC4 draft conformance kit. For the Python SDK, both published distribution hashes match the PyPI release attestations. The final specification, independent use reports and live-user studies have separate requirements. The JSON gives the evidence or missing measurement for every cell.

| Component | RC met | RC unmet | RC unknown | RC n/a | Stable met | Stable unmet | Stable unknown | Stable n/a |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Trust layer | 0 | 6 | 3 | 0 | 0 | 6 | 3 | 0 |
| Python SDK | 2 | 5 | 2 | 0 | 0 | 6 | 3 | 0 |
| TypeScript SDK | 1 | 5 | 3 | 0 | 0 | 6 | 3 | 0 |
| Rust SDK | 1 | 5 | 3 | 0 | 0 | 6 | 3 | 0 |
| Collector | 0 | 7 | 3 | 0 | 0 | 5 | 3 | 0 |
| Benchmark | 0 | 5 | 3 | 0 | 0 | 5 | 3 | 0 |
| Pretrained decoders | 0 | 5 | 3 | 0 | 0 | 6 | 3 | 0 |
| Typing page | 0 | 5 | 5 | 0 | 0 | 6 | 3 | 0 |
| Devices | 0 | 5 | 4 | 0 | 0 | 5 | 3 | 0 |
| On-device trust core | 0 | 6 | 3 | 0 | 0 | 5 | 3 | 0 |
| AAC bridge | 0 | 5 | 3 | 0 | 0 | 5 | 3 | 0 |

## 7. How to change a level

1. Update the states and the evidence in [maturity-levels.json](maturity-levels.json).
2. Update the applicable counts in section 6.
3. Change the level in the [README status table](../README.md#status) or on the component's page, in the same pull request.
4. Run `pytest tests/test_maturity_levels.py`. It fails when one of these is false:
   - Every criterion id, level and state in the JSON file is valid, and each component has exactly the Beta, Release Candidate and Stable checks that apply to it.
   - Every criterion id is in sections 3 to 5 of this page, the page has no other ids, and the **Outside** marks on this page agree with the JSON file.
   - The README status table gives the same level as the JSON file for every component that has a README row, and each assessed README row has a component.
   - The status line (`**Status:** <level>`) of the page of **every** component gives the level of the JSON file.
   - A component meets every applicable check through its declared level. An unknown or unmet check prevents promotion.
   - The table in section 6 gives, for each component, the level, the four counts and the "Main blockers" text of the JSON file (`blockers`). A component with an unmet or unknown Beta check has a non-empty blockers text.

   The test does not check that the evidence text is true. A person must check the evidence.

## See also

- [Glossary: status levels](glossary.md#status-levels): the six levels in short.
- [Versioning and deprecation](versioning.md): the deprecation rule for 0.x releases (`beta.deprecation`) and the later Stable window.
- [Releasing the SDKs](RELEASING.md): the version rules for each SDK.
- [Governance](../GOVERNANCE.md#5-stability-levels): stability levels of the spec and the public API.
- [SECURITY.md](../SECURITY.md): how to report a vulnerability.
