# Personal guard replay on the P11 EMG decoder

This unregistered adapter compares a static guard with a drift-monitored guard for the same decoder and person. It operates on private, in-memory inputs. The implementation and generated tests supply no participant outcome.

## Eligible sessions

Supply the complete original session-to-user metadata and P11-01 split manifest. The adapter checks the eight-user salted selection among users with at least eight sessions, then sorts the selected person's session names in historical date order.

| Sessions for that person | Historical use | Use here |
|---|---|---|
| All before the final four | Personal decoder training | Excluded |
| Fourth- and third-last | Generic and personal checkpoint selection | Excluded |
| Second-last | First P11-01 test session, track validation | Initial fit and subsequent adaptation |
| Last | Second P11-01 test session, track test | Fixed-guard evaluation only |

Track validation is distinct from personal checkpoint validation. Track test is untouched by this adapter's fitting and feedback, but P11-09 already evaluated it. It cannot provide a fresh prospective confirmation. The historical salted prompt split (arm H) uses track-test prompts for calibration and is ineligible here. [P11-01 split writer](../2026-11-16-p11-01-emg-decoder/prep.py) · [P11-09 plan and amendments](../2026-11-19-p11-09-emg-trust/plan.md)

## Private inputs and scoring

Call `p11_personal.replay` once per person and arm. Use the same admitted artifacts and prefix size for both arms. Supply the actual private user identifier, original split manifest, session owners, per-user checkpoint SHA-256 and independently verified track roles. For both sessions supply the following, keyed by session:

- `Export(jsonl, prompts)` contains the UTF-8 bytes of the ordered events from P11-09 `replay_events` and the matching ordered `stage_prompts` rows. Supply **all** eligible prompts. The checked roster unit is the historical track session hash followed by the original prompt index. Prompt codes must match the independently supplied references.
- `bindings` supplies the independently verified stream `sha256`, original session `n_frames` and ordered `units`. Verify the event-to-prompt pairing, window offsets, original checkpoint and completeness against source records before admission. The stream has one weights digest and positional segment ends. It carries neither user identity nor prompt IDs. A digest computed from an unverified export cannot establish those bindings.
- `truths` supplies unit-to-key-code strings from the matching roster. Scored windows have at least three track keys and two pre-tail frames. The historical window includes 20 tail frames clipped at session end. The stream uses rounded 33-column key-CTC log probabilities, blank zero, 10 ms frames and a 0.5 s inter-prompt pause. Space maps to an underscore in guard text.
- `shuffled_prefix` maps initial-fit unit IDs to input-level time-shuffled key-CTC windows from the same checkpoint. P11-09 shuffled the **entire** validation session before decoding. Even its first output window can depend on features from the end of that session. Those historical arrays support the offline P11-09 control only. This chronological replay requires separately produced controls whose permutation and decoder inputs were restricted to features available at initial fit. [Historical window, control and event producers](../2026-11-19-p11-09-emg-trust/run.py)
- The independent validation-session binding must include `shuffled_control` with `session`, `weights_sha256`, `source_range="session-start-to-prefix-end"`, `source_end` (the exclusive end frame of the final initial-fit prompt, including its clipped tail), and `window_sha256` keyed by prefix unit. Hash each output matrix as C-order little-endian float32 bytes. Verify the source range, causal feature processing, input-level permutation and window alignment against producer records before supplying the binding. A digest verifies the supplied bytes; the producer record establishes their origin. Sampling uses seed zero, without replacement, up to 300 prefix windows.

The replay checks original session-frame intervals before constructing a guard. Starting with the first post-prefix prompt, each prompt must start at or after the previous prompt's exclusive tailed end. Equality is allowed. This covers the initial-fit/adaptation boundary and every possible later candidate-fit/check boundary. Synthetic stream pauses do not establish separation in the source session. If the roster fails this check, the complete replay is ineligible; dropping prompts would change the cohort.

Choose `initial_count` (at least 20 with later validation prompts remaining) and `n_recal` (at least 20) before inspecting outcomes. Each arm starts a fresh SDK profile for the actual user. Initial calibration uses the built-in log-probability decoder and LTT at alpha 0.05 and delta 0.1. A refused calibration raises and yields no held-out score. The drift arm takes each later validation decision before supplying its simulated oracle correction. SDK proposals use the older fit block and the next 48 labels for checking. The static arm keeps its initial guard. Both arms call the resulting guard directly on track test. Evaluation references enter only the completeness checks and scoring.

The returned summary is private per-person evidence. It reports action counts, wrong commits over all held prompts, the two-sided CP95 interval, commit coverage, and precision over commits (undefined with zero commits). Pool counts across admitted users before public reporting. A prompt-level interval does not establish a between-user guarantee. This adapter supplies neither safe WPM nor a measured useful operating point.

The historical collector latency run sampled 30 test prompts per user and supplied a pooled guard. Its streams or aggregate report alone cannot satisfy this adapter. A measured comparison needs complete paired validation and test exports, shuffled prefix controls, verified rosters and checkpoint identities, authorization for the licensed data, and a locked feedback and comparison protocol. Keep identifiers, profiles, per-user results, text, signals and weights private. The other three P15-19 methods remain separate.
