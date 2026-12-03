<!-- DRAFT release notes for the Python toolkit 0.2.0. Not published. The date, the final test counts and the links get filled in at release time. When approved, this text replaces the [Unreleased] section of CHANGELOG.md. -->

## [0.2.0] - YYYY-MM-DD

Second public release of the Python toolkit (PyPI: `fidetype`). This release has **breaking changes**. Read "Breaking changes" before you upgrade. In 0.x, pin the minor version: `pip install "fidetype~=0.2.0"`.

Spec support (matrix in spec section 11.7):
- NeuralTextStream v0.1 streams: read, write, check. The default written `spec_version` stays `"0.1"`.
- NTS 1.0 RC4 (draft for public comment): the same rules as in 0.1.0, plus the four optional `trust_decision.input` keys of the hypothesis route (`is_final`, `t_start`, `t_end`, `stream_id`) that the registry now lists.
- Profiles: `v0.1`, `fep-0001` … `fep-0005`.

### Breaking changes

- **`PretrainedDecoder.decode(path)` is removed.** It was deprecated in 0.1.0 with a warning. `decode()` now takes only one input array and returns one stream. A path (`str` or `PathLike`) raises `TypeError`.
  - Migration: use `decode_file(path)` for a data file. It returns a list of streams, as `decode(path)` did.
  - The TypeScript and Rust SDKs have no such function. They do not change.
- **Accepts on the typing page never go into a guard calibration.** In the development versions after 0.1.0, a passed accept audit could add the user's accepted texts to a calibration. This path is removed, because an accepted text is not a reliable label: a user can accept a wrong text. The accept audit stays as a measurement only (miss rate on accepts and a corrected bound on wrong commits).
  - Removed: the `accept_audit`, `delta` and `min_wrong` arguments of `export_calibration`; the `--accept-audit`, `--delta` and `--min-wrong` options of `python -m fidetype.typing_ui.feedback export`; the row key `export.accept_audit`; `accept_audit.audit_summary` and `check_summary`.
  - `export_calibration(min_reliability="low")` raises `AcceptAuditError`. The calibration export and the feedback join refuse every accept row.
  - For tests and research only, the Python switch `unaudited_accepts=True` stays. Each row records it. The command line, the typing page and the app cannot set it, and the feedback join command refuses such rows.
- **`fidetype.signal`: the MEG preset expects input in tesla.** The module is new since 0.1.0, but development builds before this change did not convert units. Each preset now has a working unit (microvolts for EMG and EEG, femtotesla for MEG) and converts the input unit to it.
  - The default input unit of the `meg` preset is tesla (T), the unit that MNE uses when it loads MEG files.
  - If your MEG data is already in femtotesla, give the unit: `preset("meg", fs, n_channels, unit="fT")`. For gradiometers give one unit per channel, for example `unit=["T", "T/m", "T/m", ...]`.
  - Known units: V, mV, uV, nV; T, pT, fT; T/m, fT/cm. A unit of the wrong kind (tesla for an EEG preset) raises `ValueError`. `unit=None` means "not declared": no conversion and no check.

### Added

**Signal processing and devices**
- `fidetype.signal` (opt-in): causal streaming stages for live data. Stages: filters, notch, re-reference, envelope, running z-score, artifact flags, resampling, unit conversion (`Scale`) and a NaN / inf guard (`FiniteGuard`). There is one preset per sensor type. Every preset value is an option of `preset()`. `ProcessedSource` and `open_processed` apply a preset to a live source. They use the unit that the stream declares, keep the z-score statistics across a gap, and report the frames that a gap lost. See docs/signal-processing.md.
- `fidetype live --preset NAME` (opt-in): puts a signal preset between the live source and the model. Options: `--preset-opt KEY=VALUE`, `--unit`, and `--preset auto --device-profile ID`. The tool prints the processing chain at the start and writes it into the summary and the NTS header. Without `--preset`, nothing changes.
- `fidetype devices`: the consumer device profiles (BrainFlow and LSL) are now a command of the main CLI. The adapter registry lists them as `consumer-devices-brainflow` and `consumer-devices-lsl`. See docs/consumer-devices.md.
- LSL sources now read the channel units from the stream description (`LSLSource.info["channel_units"]`). The processed source states its output unit.

**Typing page and app links**
- `fidetype ui`: the typing page. It is a local web page that works offline, at phone width, with a keyboard and with a screen reader. It shows the typed text, partial commits, the decoder's uncommitted guesses and abstentions. The user can accept, correct, delete or undo. Sources: a demo, a decision log, an NTS stream through a saved guard, or `fidetype live`. CI checks the page against the WCAG 2.2 A and AA rules. See docs/typing-ui.md.
- `fidetype aac-bridge`: serves committed text (final commits only) to an AAC app on a local, read-only HTTP endpoint. The first supported app is Asterics Grid (live elements). Status: Development. See docs/aac-bridge.md.

**Trust layer**
- Full and partial commits are marked at the source. `TrustResult.is_prefix` and `TrustResult.extent` (`"full"`, `"prefix"` or `None`). New module `fidetype.commits` with `commit_extent`, `is_prefix_commit`, `is_full_commit`, `mark_complete`, `describe_commit`. Every `COMMIT` event of a sentence guard, of `fidetype live` and of the Collector `guard` processor now has `complete`. An app must not show a partial commit as a whole sentence.
  - Note: because of the new keys, the hashes of new decision events of sentence guards change. Old ledgers stay valid. The guard configuration identity does not change.
- `TrustGuard.decide(x, input_ref={...})`: the caller can name its own copy of the input in the decision (audit data only; the decision does not change). Keys that the guard owns (for example `research_only`) raise `ValueError`.
- Stream integrity check (opt-in, `fidetype.trust.integrity`): `TrustGuard.decide(x, frame_times=...)` and `GuardSession.push(chunk, times=...)` check that frame times increase strictly. A stream that fails gets WITHHOLD with an `integrity` audit record. No decision changes on a stream whose times are in order.
- Offer gates: new frame-order features (`time_asym`, `nb_time_asym`, `nb_decay_asym`, `lm_direction`, `lm_beam_direction`) and negated features. A gate list has one identity (`offer_gate_id`, `guard_id`) in the audit header and the model card.
- Calibration across users (opt-in): `fidetype.trust.calibrate(users=..., user_check=..., user_bound=...)`. The user check tests whether the certificate can come from who the user is, not from the signal. `user_bound="each"` or `"all"` raises the commit threshold so that it holds for each calibration user. See docs/trust-guarantee.md section 10d.

**Pretrained models**
- Two new models with downloadable weights. The weights are separate release files, not part of the package. Load them with `fidetype.pretrained.load(name, weights="path/to/the/release/folder")`. The loader checks the SHA-256 of each file before use. Licences: `LICENSE-WEIGHTS.md`.
- **`willett-hw-v2`**: an implant handwriting decoder for one participant (T5) of Willett et al. 2021. Greedy character error rate on the 80 test sentences: 0.1798 (version 1: 0.3051). With the language-model readout and its no-signal gate: 0.0821. Weights and guard files CC0-1.0. The language-model file is CC BY 2.0 FR (attribution required).
- **`toronto-semg-cnn`**: a forearm surface-EMG key-press classifier for the Toronto sEMG typing dataset (19 participants, trained on day 1, tested on day 2). Key accuracy on day 2: 0.168 (27 classes; uniform chance 0.037, majority class 0.338). Weights CC-BY-4.0 (attribution required).

**Known limits of the new models** (from the model cards; read them before you use a model):
- `willett-hw-v2`:
  - **The guards offer but do not commit yet.** The 106 validation sentences are too few to certify a commit threshold, so both guards only OFFER choices or WITHHOLD. Safe WPM is 0.00. A guard that can commit needs about 120 or more calibration sentences.
  - **The offer gates are needed against shuffled input.** Without the offer gates, the guards offer on frame-shuffled decoder frames (297 / 300 and 296 / 300) as often as on real input. With the two default gates (frame-order coherence, and "the frames must not decode better time-reversed"), the guards offer on 0 / 300 frame-shuffled inputs. Keep the gates on. `m.guard(offer_gate=False)` switches them off; then the offers do not depend on the signal. The direction gate needs the language-model file.
  - **The no-signal gate of the language-model readout misses frame-shuffled input.** It gives text on 77 / 80 frame-shuffled inputs, as on real input. Only the guards' offer gates stop these inputs. Treat a text from `m.text(stream, readout="lm")` as a suggestion, not as evidence that the signal was read.
  - One participant, 10 sessions, offline replay. Only these 10 sessions are supported. The training recipe is unstable (2 of 5 seeds trained). The direction gate was tested only on sentences that also trained the decoder. Do not score this model on the benchmark track `willett-hw`: most of that track's test trials are in this model's training data.
- `toronto-semg-cnn`:
  - A weak decoder: about one key in six is right on a new day. Use it with a language model and the trust layer, not alone.
  - No trust guard ships with it. Calibrate your own with `fidetype.trust.calibrate`.
  - Key times come from the keylogger, the filters are not causal, and the presses are isolated and paced. It is not a real-time decoder. Only the 19 participants of the dataset are supported.

**Windows installer (PREVIEW, unsigned)**
- A per-user Windows installer with its own Python. It needs no admin rights and installs no model weights. It adds Start-menu entries ("Fidetype typing page (demo)" and "Fidetype command prompt") and an optional PATH entry. The uninstaller removes them.
- **This is a preview.** The installer is not signed. Windows SmartScreen shows "Unknown publisher". Check the SHA-256 of the download before you run it. It is a build artifact of the `installer` workflow, not a file of this release. See docs/install-windows.md.

**Other**
- Benchmark: the 21 score cards of tracks v0.1 now also have a Safe WPM v0.2 block (the headline). Their v0.1 blocks do not change.
- `fidetype.utils.isolation`: a job class `gpu` for jobs whose main work runs on the GPU.
- `fidetype.pretrained.lmreadout`: `hd_quantile`, `quantile_lo` and `ScoreGate.with_lo` for score-gate thresholds.
- `fidetype.utils.deprecation`: helpers for the deprecation rule (`warn_deprecated`, `deprecated`, `earliest_removal`, `deprecation_message`).

### Changed

- **Safe WPM v0.2 is the default metric.** It adds the time to read each commit (0.5 s per commit and 0.3 s per committed word). Several commits per trial are now part of the adopted metric. `metric_version="0.1"` (CLI `--metric-version 0.1`) gives every earlier number. A score without the number of commits per trial, for a guarantee on several commits, is no longer an adopted headline. See docs/safe-wpm.md.
- Score cards and leaderboard: each card has a v0.1 block and a v0.2 block. The leaderboard shows Safe WPM v0.2 as the headline column and v0.1 as a second column. No committed card value changed.
- `calibration_draw_interval` warns, and marks the result as not a headline, when there are fewer than 80 draws or when the draw scheme is not stated.
- Calibration across users: the verdict `partial` now compares the real users with random groups of the same sizes. Before, random groups could also give `partial`. No decision or threshold changes.
- The learned commit score rounds its clip bounds. A newly fitted learned guard now gets the same configuration identity on Windows, Linux and macOS. Saved guard files do not change.
- `willett-hw` (version 1): both guards now ship two offer gates (frame-order coherence, then the direction gate). Both guards therefore need the local language-model file. The language-model readout has a stricter no-signal gate and a new guard file (`willett-hw.lm3.guard.json`). Commits do not change.
- A pretrained manifest with an offer gate must also carry a passed offer null control. Otherwise the manifest does not load.
- Faster language-model beam search, with bit-identical results. The direction offer gate costs less time per offer.
- Device-support matrix: the `lsl` transport is now `replay-only` (tested on real recorded trials over a real LSL loopback). The `text-nbest` row cites real reads of public decoder output.
- Deprecation rule ([docs/versioning.md](docs/versioning.md)): in 0.x a deprecated public name keeps working, with a warning, for at least one minor release before it is removed.

### Fixed

- `fidetype.signal`: a channel unit list with an empty entry no longer counts as one unit for all channels.
- Typing page: a deleted decision no longer fades its label below the WCAG 4.5:1 text contrast.
- `fidetype.pretrained.lmreadout.hd_quantile` no longer needs scipy, so it works on a core install. The results do not change.
