// Human review of remaining work that a work_type or a phase name cannot resolve.
// This is triage metadata. Status, size, priorities and completion criteria come from project records.
'use strict';

// A local step may be eligible while the parent task still has a data or release gate.
// Paths bound the proposed step. The orchestrator checks live claims and freezes before assignment.
const localSteps = {
  'P2-24': {
    action: 'Check the remaining trainer save call sites against the shared retry helper. Reproduce an open-target Windows save with generated inputs.',
    paths: ['src/fidetype/utils/atomic.py', 'tests/test_atomic_save.py'], resources: 'Windows CPU. Check current training imports before edits.',
  },
  'P2-28': {
    action: 'Inventory checkpoint intervals on new-run paths. Verify the ten-minute default or record the exception and exercise resume on generated inputs.',
    paths: ['experiments/README.md'], resources: 'CPU, new-run configurations only. Check live imports before changing defaults.',
  },
  'P2-37': {
    action: 'Verify how the watchdog handles an externally started simulated job using a temporary PID and pause marker. Document the supported route.',
    paths: ['tools/gpu_queue/README.md', 'tests/test_gpu_guards.py'], resources: 'CPU, isolated fake queue only', requires: ['P2-34'],
  },
  'P13-34': {
    action: 'Trace the legacy truth-ref read in pr.py and cover the chosen removal or documentation with a generated fixture.',
    paths: ['src/fidetype/benchmark/pr.py', 'docs/benchmark-truth-store.md'], resources: 'CPU, dummy inputs only. Check current import freezes at claim.',
  },
  'P8-12': {
    action: 'Audit the tracked path checker on generated Windows and Unix examples, then inventory affected source files before any edits.',
    paths: ['tools/hygiene/check.js'], resources: 'CPU. Check current path ownership and import freezes before touching reported files.',
  },
  'P2-53': {
    action: 'Verify which of the five patches already landed and assemble the combined regression manifest for the runbook.',
    paths: [], resources: 'CPU, checkout and patch inventory. Full suite and CI evidence remain.',
  },
  'P3-02': {
    action: 'Scope the missing language-model rescoring processor against the collector configuration and trust pipeline. The provisional rate limiter shipped in 61f277c.',
    paths: ['src/fidetype/collector'], resources: 'CPU and generated n-best streams. Check the existing processor contract before implementation.',
  },
  'P2-47': {
    action: 'Inspect the TypeScript SDK suite and identify a real headless-browser entry and CI job. Completion requires the hosted run and a maturity evidence link.',
    paths: [], resources: 'Read-only checkout scoping, then a browser-capable CI runner.',
  },
  'P5-12': {
    action: 'Draft the prospective drift comparison with the registered false-alarm, detection and delay thresholds. Stop before scoring.',
    paths: ['experiments/spread-aware-drift/plan.md'], resources: 'CPU, study design only',
    requires: ['P5-09'],
  },
  'P15-63': {
    action: 'Draft the versioned protocol for the two additional noise levels. Specify paired comparisons and preservation of historical cards.',
    paths: ['experiments/weaker-noise-controls/plan.md'], resources: 'CPU, protocol only. Review and publication precede scoring.',
    requires: ['P15-56'],
  },
  'P1-19': {
    action: 'Plant a per-message field type or requiredness mismatch in a fixture. Check the existing specdocs failure and close any coverage gap.',
    paths: ['tools/spec/specdocs.py', 'tests/test_spec_docs.py'], resources: 'CPU, generated spec fixture',
  },
  'P1-20': {
    action: 'Inventory prose-only RC4 fields against the per-message checker and prepare typed editorial tables. Escalate normative differences.',
    paths: ['spec/nts-1.0-rc4.md', 'tests/test_spec_docs.py'], resources: 'CPU, editorial scope only',
    requires: ['P1-19'],
  },
  'P8-14': {
    action: 'Render card() for every packaged manifest, identify display text with internal identifiers, and pin numerical output before changing display text.',
    paths: ['src/fidetype/pretrained', 'tests/test_pretrained_card_wording.py'], resources: 'CPU, packaged manifests only',
  },
  'P2-61': {
    action: 'Collect the test inventory, partition the slow trust-user checks, and compare the collected cases and shard durations.',
    paths: ['tests/test_trust_user_check.py', 'tests/test_trust_user_check_slow.py'], resources: 'CPU test timings, one thread',
    requires: ['P2-31'],
  },
  'P1-23': {
    action: 'Add absent, repeated and non-string Control.id vectors to the existing corpus and compare all three SDK verdicts.',
    paths: ['spec/conformance'], resources: 'CPU with Python, Node and Rust toolchains', requires: ['P1-18'],
  },
};

// The second column is the remaining technical contribution. The third is its admission or evidence gate.
const residuals = new Map([
  ['M4-04', 'Prepare reproducibility material for the second paper.', 'Paper results and author release.'],
  ['M6-03', 'Validate acquisition under the approved protocol.', 'Ethics approval and consented volunteers.'],
  ['M6-04', 'Measure effective WPM on the real user path.', 'Consented users and approved study.'],
  ['M6-10', 'Measure paced LSL latency over LAN and Wi-Fi.', 'Second authorized host on the same network.'],
  ['M6-12', 'Measure timestamps, drops, units and latency through BrainFlow.', 'Supported physical EEG board and operator.'],
  ['P1-07', 'Resolve implementation feedback against the release candidate.', 'Two independent decoder groups and Stable release decision.'],
  ['P1-15', 'Draft keys and producer conformance evidence from observed sensor metadata.', 'A real eligible producer and reviewed semantic conventions.'],
  ['P2-06', 'Verify the remaining native and managed package routes in release CI.', 'SDK availability, registry access and release authority.'],
  ['P2-10', 'Add and exercise the Python 3.15 matrix entry.', 'Compatible dependencies, including h5py cp315 wheels.'],
  ['P2-12', 'Run Android instrumentation and the iOS simulator parity checks.', 'Compatible Android and Apple runners.'],
  ['P2-29', 'Benchmark compiled trainers on the target Windows backend.', 'Upstream Triton support for Windows ROCm.'],
  ['P2-48', 'Verify branch protection against the D-11 settings.', 'Authorized repository administrator.'],
  ['P2-60', 'Evaluate CI mitigation against actual macOS queue cancellations.', 'Hosted runner availability and run evidence.'],
  ['P2-75', 'Verify the C API build under the macOS capacity policy.', 'Hosted macOS runner capacity.'],
  ['P4-06', 'Run adapter conformance on real devices.', 'Hardware, permission and operator.'],
  ['P4-19', 'Replay a GUI v5 recording with a nonzero marker.', 'Openly licensed recording with the required marker.'],
  ['P4-23', 'Measure paced end-to-end LSL latency between hosts.', 'Two networked hosts and eligible streams.'],
  ['P4-25', 'Verify exact round trip and conformance on real third-party decoder CSV. Generated mapped-column and quoting coverage shipped in 3f3e845.', 'Eligible third-party decoder output with trial identifiers, usable scores and real quoting cases.'],
  ['P4-32', 'Apply the presets and check physical signal metadata.', 'Real devices and P4-06.'],
  ['P4-40', 'Estimate residual flag sensitivity and false flags.', 'Independently labelled mains faults and clean blocks.'],
  ['P5-43', 'Benchmark a compiled direction gate if the dependency is accepted.', 'Owner deferred numba.'],
  ['P5-49', 'Measure fixed-point p50 and p99 on board.', 'Eligible embedded target. Desktop measurements already exist.'],
  ['P5-59', 'Amend and validate the rest-window null track.', 'Permitted data with actual rest labels and prior registration.'],
  ['P5-63', 'Compare frozen offer retention on 300 unused intended attempts.', 'Independent eligible bank with aligned scores and role metadata.'],
  ['P6-12', 'Verify training overlap or declare the unresolved coverage.', 'Published decoder training block lists or equivalent evidence.'],
  ['P8-04', 'Capture the verified replay and prepare the demo recording.', 'Eligible input and owner voice-over or review.'],
  ['P9-01', 'Verify DCO and CODEOWNERS checks against the chosen policy.', 'Owner licence and patent policy.'],
  ['P9-04', 'Reconcile objections with the published maturity checks.', 'Recorded governance objection window and disposition.'],
  ['P12-07', 'Verify the assistive-device integration under the agreed protocol.', 'Devices, ethics approval and volunteers.'],
  ['P12-08', 'Run the registered accidental-click and throughput analysis.', 'Authorized acquisition of the registered intracortical inputs.'],
  ['P14-01', 'Verify the one-line decoder load and NTS output from a clean install.', 'Eligible hosted weights and a clean test environment.'],
  ['P14-07', 'Exercise the live EMG-to-decision demo.', 'Available wristband and operator.'],
  ['P14-29', 'Estimate checking time per commit with the specified users.', 'Eligible AAC/BCI timing evidence or approved study.'],
  ['P14-30', 'Reproduce the pretrained README on a clean machine.', 'Hosted eligible weights and independent clean install.'],
  ['P14-36', 'Run the registered typing UI usability tasks and measures.', 'Ethics, consent and accessible input devices.'],
  ['P14-37', 'Verify the end-user installer through its download and installation path.', 'Release asset and target-machine evidence; signing has its own gate.'],
  ['P14-69', 'Measure the first real end-to-end assistive user path.', 'Ethics, volunteers, device and installable UI.'],
  ['P14-73', 'Run manual screen-reader and switch-access tasks.', 'Real assistive setup and users.'],
  ['P14-108', 'Check the upstream bridge example against Asterics Grid.', 'Upstream maintainer acceptance.'],
  ['P14-126', 'Measure the effect of copying an offered label.', 'Approved study with independent real-user evidence.'],
  ['P14-128', 'Measure the decision-to-feedback margin.', 'Real time-aligned LSL or BrainFlow device.'],
  ['P14-129', 'Apply the measured accept bound to the audit unlock.', 'D-19 holds the unlock until P14-126.'],
  ['P14-137', 'Verify the signed installer through the release pipeline.', 'Release evidence, SignPath eligibility and owner application.'],
  ['P14-139', 'Replay public speech with the matched published decoder.', 'Eligible published speech weights and release route.'],
  ['P15-33', 'Compare low-data heads with a signal-reading control.', 'Preregistered val-only pilot and admitted GPU capacity.'],
  ['P15-39', 'Recompute calibration-inclusive safe WPM and uncertainty.', 'Sufficient new labelled T15-like calibration data.'],
  ['P15-58', 'Prepare and verify predictions against the submission format.', 'Suitable model result, account and owner approval to submit.'],
  ['P15-61', 'Estimate the noticing-rate lower bound from independent feedback.', 'Eligible real or realistic confirmation data.'],
  ['P15-91', 'Test the registered committing harmful-decoder contrast.', 'Reviewed start rules, D-24, safety approval and guarded GPU admission.'],
  ['P16-14', 'Evaluate the per-image gate and prior control.', 'Owner acceptance of NSD terms, admitted GPU and plan.'],
  ['P17-02', 'Collect and report the registered home-use metrics.', 'Approved protocol, eligible app and consented users.'],
  ['P17-05', 'Validate de-identification, recording quality and dataset card.', 'Approved protocol, consent and available capture hardware.'],
  ['P17-11', 'Supply technical evidence for the registered study or filing.', 'Clinical partner, ethics and legal review.'],
  ['P18-03', 'Build two units and measure noise, SNR and battery life.', 'Reference design, driver, hardware purchase and bench access.'],
].map(([id, action, gate]) => [id, { action, gate }]));

// Specific evidence gates after a partial engineering milestone.
const holds = {
  'M1-10': 'Registered low-data recipe, validation partition and training capacity.',
  'M1-11': 'Eligible disjoint subjects, pretraining recipe and GPU capacity.',
  'M2-12': 'Retuned beam and independent calibration inputs.',
  'P2-01': 'Resolve the remaining 1.0 spec and SDK surface before a release.',
  'P2-03': 'Verify the remaining WASM target and release requirements.',
  'P2-04': 'Resolve the remaining SDK 1.0 compatibility and release requirements.',
  'P4-03': 'Verify a CI run that executes the MNE Raw replay test with its optional dependency installed.',
  'P6-03': 'Three eligible baseline cards on distinct tracks and reproducible static leaderboard generation.',
  'P11-02': 'Eligible MEG/EMG inputs, disjoint subjects and registered training capacity.',
  'P11-03': 'Eligible decoder outputs, local language prior and registered grounding controls.',
  'P12-05': 'Target Apple HID environment and verified intent mapping.',
  'P13-04': 'Intent and cursor profiles from P12 before defining the ranking metrics.',
  'P4-41': 'Labelled or controlled weak-mains segments for a matched detection comparison.',
  'P4-42': 'Eligible Mendeley segments and a matched baseline for the scaling comparison.',
  'P4-43': 'Eligible artifact-heavy EEG segments and independent artifact evidence.',
  'P4-47': 'Authoritative KT-sEMG unit documentation or calibration evidence.',
  'P4-52': 'Eligible Study A calibration data and a prespecified comparison across sequences.',
  'P4-53': 'Independent lag-control evidence on eligible Study A data.',
  'P13-31': 'Eligible B2T outputs and truth for the label-null fallback-loss calculation.',
  'P14-02': 'D-02 approved clean weights for release. Verify per-file eligibility, hosting and clean download before reporting completion.',
  'P2-67': 'The registered GPU comparison completed. Integrate the reviewed result and reconcile tracker completion.',
  'P3-11': 'Reserve the full continuous 24-hour soak window.',
  'P4-04': 'Native BCI2000 and OpenViBE installations for the remaining runtime evidence.',
  'P4-12': 'Registered split and CPU budget for real fit and held-out scoring.',
  'P4-30': 'Matched licensed EEG inputs and registered training/evaluation budget.',
  'P4-46': 'Independent clean-channel labels for a post-warm-up false-flag denominator.',
  'P5-25': 'Authorized T15/T12 replay with the registered frozen score and feedback.',
  'P5-26': 'Eligible T15 calibration and evaluation under the frozen three-way split.',
  'P5-60': 'Eligible matched real observations for the preregistered comparison.',
  'P6-15': 'Comparable real observations for the timing-only control on each eligible track.',
  'P8-03': 'Three eligible real replays and authorized evidence capture.',
  'P15-48': 'Reviewed tune-only smoke, split admission and guarded GPU capacity.',
  'P15-90': 'Next applicable E0 plan needs a control or a preregistered rationale.',
  'P15-93': 'The monitor-only decision needs execution under the approved comparison.',
  'P15-65': 'Reserve adequate free RAM for a full single-thread CPU smoke on the registered runner revision.',
  'P15-60': 'Access to the eligible calibration repeats under the registered split.',
  'P8-19': 'Decide whether the public identifier mapping is required before editing the generator.',
  'P15-103': 'A matched contrast that identifies the cause beyond the published finite roster.',
};

// Individually audited other/outside classifications with a technical remainder.
const technical = {
  'P1-19': 'Field-table tooling and planted-mismatch regression.',
  'P1-20': 'Typed field coverage by the per-message checker.',
  'P2-36': 'Verify the private-index workflow with the required parallel evidence.',
  'P8-10': 'Render card-derived display names and check public wording.',
  'P8-11': 'Check generated API coverage for both public modules.',
  'P8-18': 'Audit the wording checker scope and test any approved widening.',
  'P13-25': 'Verify the next applicable registered group test implements the comparison.',
  'P13-33': 'Verify a scoring run after owner-managed credential rotation.',
  'P14-02': 'Verify eligible hosted weight downloads against their SHA-256 manifests.',
  'P14-68': 'Check component evidence and machine-readable maturity assessments.',
  'P14-77': 'If approved after user tests, implement and test the remainder-label design.',
  'P14-82': 'Test release-candidate and Stable assessments in the maturity JSON.',
  'P14-83': 'Replace unknown quick-start assessments with executable evidence.',
  'P14-115': 'Check the AAC bridge README row against the maturity JSON.',
  'P16-13': 'After the data terms are resolved, assess eligibility and design the EEG study if permitted.',
  'P17-09': 'Verify end-to-end scoring of the first outside submission on the launched hub.',
  'P18-08': 'Assemble and check the conformance kit for the standards package.',
};

// Each audited exclusion retains its tracker row and criterion in the coverage view.
const nontechnical = new Map();
for (const [ids, reason] of [
  ['R-59', 'Recurring coordination and records. Technical workflow changes have separate items.'],
  ['M3-03 P11-04 P14-08 P15-12 P15-31 P15-57 P16-01', 'Literature, results or paper writing from existing evidence.'],
  ['P1-24 P12-04 P14-87', 'Editorial cross-reference or profile notes.'],
  ['P10-01 P16-03 P17-03 P17-10', 'Communications, protocol, ethics or regulatory documents.'],
  ['M3-05', 'The SDK release shipped. Posting the preprint remains.'],
  ['M3-06 M3-07 M3-08 M3-23 M3-26 M4-05 P10-02 P11-05', 'Author, endorser, venue or peer-review action.'],
  ['M7-02 M7-04 M7-05 P10-03 P10-04 P10-05', 'Owner outreach, partner agreement or recruitment.'],
  ['M7-03 P5-06 P7-03 P9-02 P9-03 P17-04 P18-09', 'Owner, legal, institutional or sponsor action.'],
  ['P6-04 P7-04 P13-05', 'Outside implementer, submission or contribution.'],
  ['P16-05', 'Clinical partner and ethics approval for any real stimulation work.'],
]) for (const id of ids.split(' ')) nontechnical.set(id, reason);

module.exports = { localSteps, residuals, holds, technical, nontechnical };
