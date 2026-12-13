# Independent review of the paired timing-only observations

**PASS for the two reported decoder observations. P6-15 remains open.** The observations use the protocol and producers registered at `bead8818`.

| Reviewed file | Git blob |
|---|---|
| observations-2026-12-12.md | `1e9996b6f7727c8f8e90e5fba5d551d71636768a` |
| emg2qwerty-timing-2026-12-12.json | `6d24e6b14b8b9e52c99f52ebfe2b8cd7777a9934` |
| emg2qwerty-guard-timing-2026-12-12.json | `4243c28f0aa2809e815cc485d19882590e55f546` |
| bigp3bci-timing-2026-12-12.json | `b20ec528c55f8ab4893b7b5a66d2a8f9eff194bf` |

**emg2qwerty.** The 1,135-session roster matched the registered split. Rescoring the saved private evidence through the normal CLI reproduced the published timing block exactly. The ten historical metric fields also matched. Exit 1 records the always-commit policy's failed controls. An independent calculation from the paired counts reproduced 243,068 real and 38,689 timing-only correct keys out of 479,484. Resampling 104 whole participants 2,000 times at seed 0 and dividing by the sampled key count gave a gain of 42.62 percentage points (95% interval 40.17 to 45.27). The archived real decoder result agrees on accuracy and 15,867 test prompts.

**bigP3BCI.** All 130 Study A EDF sizes and SHA-256 hashes matched the manifest. The producer keeps the flash structure and targets, replaces only EEG, and applies the shipped nested calibration fits to both arms. It scores the top choice including “no selection” on all known-target characters. The standalone aggregate gives 376 versus 0 correct across 468 characters from 13 participants, a gain of 80.34 points. The reported 66.45 to 92.74 point interval clears the registered zero boundary. The saved standalone output contains pooled counts and interval endpoints only. The EEG interval was checked against that output and the registered estimator. Independent resampling from EEG participant counts was unavailable. Review used existing evidence without refitting either decoder.

**Guard binding and reproduction recheck.** PASS. The two private evidence files have identical ordered participant counts and reference digests, with distinct submission digests. Rescoring each with its own submission reproduced the corresponding experiment JSON and the historical policy metrics. The guard exited 0 and always-commit exited 1. Swapping the evidence in either direction produced exit 2 before card creation. The PowerShell block parses and gives each policy its own submission, evidence and output paths. The recheck used saved evidence. Both bindings cover one decoder comparison.

**Public emg2qwerty cards.** Both local bindings are complete. The archived guard and always-commit JSON cards in `benchmark/results/v0.2/` lack `decoder_timing_control`, and their leaderboard entries do not display the diagnostic. Preserve the historical cards and expose each matching aggregate on its public card entry, including the paired interval and ambiguity flag. Rebuild and verify the public leaderboard and emg2qwerty track page. This step requires no decoder fitting.

**Other remaining scope.** KT-sEMG needs the paired raw-window oracle comparison clustered by test run. Toronto needs paired CNN fits for session-calibrated, cross-session and cross-subject scoring. Synchronous SpanishBCBL needs paired grouped-CV logistic fits on the original 20 blocks from 11 participants. I verified all 20 NPZ/sidecar pairs in the current 80-block, 23-participant index. Preserve their original relative order for the noise ordinals. The shared MLP with validation selection needs a separate comparison. The EEG result is standalone. Both intervals condition on one noise realization. Card coverage and the project records pass remain open.

## Public leaderboard integration review

**Changes requested.** Reviewed `leaderboard.py` blob `90ac2d8f3f5f89adcc58c64531ff4a0391600b6e` and `test_leaderboard_timing.py` blob `2f98ab23600d7b4a5ad08192771ca7e40e324deb` against `1e944799`. Five focused tests passed. All 14 leaderboard outputs matched local regeneration. A temporary site build produced 133 files and passed the existing local-link check.

1. **Evidence links are missing.** In the deployed layout, `benchmark/leaderboard.html` links to the correct entry anchors in `benchmark/tracks/emg2qwerty.html`, but both diagnostic paragraphs there contain only text. Neither policy-specific aggregate is copied as a site asset. The Markdown diagnostic identifies the policy only, and multiple decoders share the always-commit policy name. Link each diagnostic to its own public evidence and identify the oracle LDA in Markdown. Test the target from the built site and compare its submission digest with the bound row. The current link checker passes because the evidence href is absent.
2. **An unrelated partial archive can no longer render.** With a single valid KT-sEMG card in a temporary `benchmark/results/v0.2` tree and an `experiments` directory, the existing loader returned one card. The new renderer raised `FileNotFoundError` for the absent emg2qwerty always-commit card. Apply the binding check to approved card names actually present. Continue to reject missing or changed evidence for a present bound card.

The two displayed aggregates match their separately pinned submissions. The interval and ambiguity flag describe one pre-policy decoder comparison on 479,484 keys. All 57 entry identities and historical scorecard files were preserved. Compared with HEAD, the only leaderboard JSON row-field differences were the two diagnostics and ten decoder display names from the concurrent wording change. No archived metric or policy verdict changed.

## Public leaderboard focused recheck

**PASS. Both integration findings are closed.** Reviewed `leaderboard.py` at `baeedaa7d0008233778fa0ca9610c7cdf4a8684a`, `test_leaderboard_timing.py` at `4f0f4a8a43c103b0240afaf6436e1b53ebed0782` and `tools/site/build.js` at `e643d253724dbd135cc3c7916041417bfb9337ef`.

- The builder copies both aggregate files into the site's benchmark directory. For each policy, the links in the built Markdown leaderboard, HTML leaderboard and HTML track entry resolved to the reviewed aggregate bytes and the corresponding submission SHA-256. Markdown identifies both the decoder and policy.
- An independent rebuild into the same temporary output directory went from two bound cards to always-commit alone to a KT-sEMG-only archive. Each build retained the KT entry and only the evidence assets for bound cards still present. A present guard card with missing evidence failed, and stale or swapped evidence was rejected.

All seven focused tests passed, and all 16 generated leaderboard files matched regeneration. The earlier submission, metric and scientific-scope checks carry forward. Verification was local.
