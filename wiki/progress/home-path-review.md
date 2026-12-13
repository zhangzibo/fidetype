---
title: Tracked home-path inventory
type: overview
tags: [progress, review]
sources: []
updated: 2026-12-12
---

# Remaining tracked home-path matches

Baseline inventory before the reviewed tooling fixes for P8-12, 2026-12-12. `matchingLines` in `tools/hygiene/home-paths.js` found **609 files and 1,575 matching lines**. Each row identifies a repository file. A line counts once per occurrence, including repeated identical lines. The scan covers Git-tracked text. It found zero matches under `src/fidetype/` and `sdk/`.

| Disposition | Files | Matching lines |
| --- | ---: | ---: |
| Tooling | 3 | 3 |
| Tests | 8 | 15 |
| GPU scheduling records | 2 | 17 |
| Experiment code and launchers | 243 | 636 |
| Experiment configurations | 58 | 212 |
| Study plans and amendments | 95 | 181 |
| Experiment guides | 12 | 55 |
| Results, logs and reports | 181 | 298 |
| Project records | 5 | 86 |
| Tracker source and generated dashboard | 2 | 72 |
| **Total** | **609** | **1,575** |

## Tooling recheck

Three tools and tests/test_hub_cli.py passed static review after the cache propagation correction in tools/data/queue_after.ps1. Three stub cache checks and one focused test passed. The tracked inventory fell from 609 files and 1,575 matching lines to 605 files and 1,571 matching lines. The tables preserve the baseline for comparison. Remaining historical paths still require disposition.

## Baseline tooling

Review the three tool references first. Resolve machine-specific inputs at invocation or use a portable example where the match is explanatory. Preserve explicit overrides.

| Repository file | Matching lines |
| --- | ---: |
| `tools/data/queue_after.ps1` | 1 |
| `tools/env/setup_rocm.ps1` | 1 |
| `tools/live_view/register.py` | 1 |

## Tests

Check the purpose of each fixture or data gate. Use a generated path for literal-path tests and a configurable root for optional inputs. Preserve the skip behavior.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/test_p35.py` | 1 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/test_p35b.py` | 1 |
| `experiments/2026-11-22-p15-36-budget-matched/test_p36.py` | 3 |
| `experiments/2026-11-22-p15-41-more-seeds/test_p41.py` | 3 |
| `experiments/2026-11-23-e2-self-teaching-t15/test_e2.py` | 1 |
| `experiments/2026-11-23-p15-43-c2-30min/test_p43.py` | 3 |
| `experiments/2026-11-29-conv-speed-bench/test_bench.py` | 2 |
| `tests/test_hub_cli.py` | 1 |

## GPU scheduling records

Defer to the queue maintainer. Migrate queue or pause entries with their consumer when the affected jobs are idle.

| Repository file | Matching lines |
| --- | ---: |
| `tools/gpu_queue/pause_jobs.json` | 2 |
| `tools/gpu_queue/queue.json` | 15 |

## Experiment code and launchers

These files can affect reruns. Before reuse, distinguish executable defaults from comments and compatibility checks. Parameterize active paths in a versioned runner and check equivalent input selection.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-08-beam-retune/run.py` | 1 |
| `experiments/2026-11-08-inspect-spanishbcbl/inspect_subject.py` | 1 |
| `experiments/2026-11-08-lm-beam/build_lms.py` | 9 |
| `experiments/2026-11-08-lm-beam/run_sim_benchmark.py` | 2 |
| `experiments/2026-11-08-m1-sanity/run.py` | 2 |
| `experiments/2026-11-08-m1b-decoder/launch.ps1` | 2 |
| `experiments/2026-11-08-m1b-decoder/plot_curves.py` | 1 |
| `experiments/2026-11-08-m1c-decoder-aux/plot_curves.py` | 1 |
| `experiments/2026-11-08-m1c-decoder-aux/run_queue.ps1` | 4 |
| `experiments/2026-11-08-m1c-decoder-aux/summarize.py` | 2 |
| `experiments/2026-11-08-m1c2-beam-lm/run.py` | 7 |
| `experiments/2026-11-08-m2-offer-words/run.py` | 2 |
| `experiments/2026-11-09-m1-15-sentence-context/analysis/analyse.py` | 4 |
| `experiments/2026-11-09-m1-15-sentence-context/analysis/extra.py` | 3 |
| `experiments/2026-11-09-m1-15-sentence-context/analysis/leak.py` | 4 |
| `experiments/2026-11-09-m1-15-sentence-context/ewpm_check.py` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/launch.ps1` | 3 |
| `experiments/2026-11-11-emg-toronto/launch.ps1` | 5 |
| `experiments/2026-11-11-m1-09-async-full/analysis/analyse.py` | 2 |
| `experiments/2026-11-11-m1-09-async-full/queue-r5.ps1` | 11 |
| `experiments/2026-11-11-m1-09-async-full/queue.ps1` | 10 |
| `experiments/2026-11-12-paper1-r1-analyses/common.py` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/queue.ps1` | 10 |
| `experiments/2026-11-12-paper1-r1-analyses/leakage/build_lms.py` | 3 |
| `experiments/2026-11-12-paper1-r1-analyses/leakage/run.py` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/user-model/run.py` | 5 |
| `experiments/2026-11-12-paper1-r3-analyses/common3.py` | 1 |
| `experiments/2026-11-12-paper1-r3-analyses/meg-seeds/run.py` | 3 |
| `experiments/2026-11-12-paper1-r4-analyses/common4.py` | 2 |
| `experiments/2026-11-12-paper1-r4-analyses/split-tables/run.py` | 1 |
| `experiments/2026-11-13-m2-18-empty-commits/scan_caches.py` | 2 |
| `experiments/2026-11-13-m2-18-empty-commits/t15_eval.py` | 3 |
| `experiments/2026-11-13-m4-01-02-lookahead/queue.ps1` | 6 |
| `experiments/2026-11-13-m4-01-02-lookahead/run.py` | 1 |
| `experiments/2026-11-13-m6-13-soak/launch_detached.py` | 1 |
| `experiments/2026-11-13-m6-13-soak/soak.py` | 1 |
| `experiments/2026-11-13-p12-intent-events/eval_intents.py` | 4 |
| `experiments/2026-11-13-p12-intent-events/shuffle_control.py` | 2 |
| `experiments/2026-11-14-m0-24-parallel/queue_splits.sh` | 3 |
| `experiments/2026-11-14-m3-01-02-ablations/abl.py` | 1 |
| `experiments/2026-11-14-m3-01-02-ablations/run_b2t.py` | 1 |
| `experiments/2026-11-14-m3-01-02-ablations/run_meg.py` | 1 |
| `experiments/2026-11-14-m4-12-decoder-retrain/launch_queue.py` | 1 |
| `experiments/2026-11-14-m4-12-decoder-retrain/queue.ps1` | 8 |
| `experiments/2026-11-14-m4-12-decoder-retrain/run.py` | 1 |
| `experiments/2026-11-14-p12-03-control/convert_mc_rtt.py` | 1 |
| `experiments/2026-11-14-p12-03-control/run_control.py` | 1 |
| `experiments/2026-11-14-trust-v5-candidate/run_meg.py` | 1 |
| `experiments/2026-11-14-trust-v5-candidate/run_splits.py` | 1 |
| `experiments/2026-11-14-trust-v5-candidate/v5x.py` | 1 |
| `experiments/2026-11-15-m2-19-trust-retune/decode.py` | 2 |
| `experiments/2026-11-15-m2-19-trust-retune/run.py` | 2 |
| `experiments/2026-11-15-m4-13-long-train/decode.py` | 1 |
| `experiments/2026-11-15-m4-13-long-train/eval.py` | 1 |
| `experiments/2026-11-15-m4-13-long-train/launch.py` | 1 |
| `experiments/2026-11-15-m4-13-long-train/queue.ps1` | 10 |
| `experiments/2026-11-15-m4-latency-quiet-rerun/launch.py` | 2 |
| `experiments/2026-11-15-m4-latency-quiet-rerun/rerun.py` | 1 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/common.py` | 1 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/launch_detached.py` | 2 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/replay_gated.py` | 2 |
| `experiments/2026-11-16-f2-e3-llm-grounding/launch_detached.py` | 2 |
| `experiments/2026-11-16-f2-e3-llm-grounding/run.py` | 2 |
| `experiments/2026-11-16-p11-01-emg-decoder/launch_prep.py` | 4 |
| `experiments/2026-11-16-p11-01-emg-decoder/launch_train.py` | 2 |
| `experiments/2026-11-16-p11-01-emg-decoder/train.py` | 2 |
| `experiments/2026-11-16-p14-03-replay-validation/run.py` | 2 |
| `experiments/2026-11-16-p14-05-safe-wpm/run.py` | 4 |
| `experiments/2026-11-16-p15-02-hooks/smoke.py` | 4 |
| `experiments/2026-11-16-p15-04-bandit/replay.py` | 3 |
| `experiments/2026-11-16-p15-06-halluc-bound/launch_detached.py` | 2 |
| `experiments/2026-11-16-p15-06-halluc-bound/report.py` | 1 |
| `experiments/2026-11-16-p15-06-halluc-bound/run.py` | 3 |
| `experiments/2026-11-16-p15-07-halluc-bench/run.py` | 2 |
| `experiments/2026-11-16-p5-01-personal/replay.py` | 4 |
| `experiments/2026-11-16-p5-01-personal/replay_p5_10.py` | 1 |
| `experiments/2026-11-16-p5-02-precision/run.py` | 2 |
| `experiments/2026-11-16-p5-11-online-replay/replay.py` | 3 |
| `experiments/2026-11-16-p6-01-tracks/run.py` | 3 |
| `experiments/2026-11-16-p6-02-scorer/run.py` | 6 |
| `experiments/2026-11-17-f2-m4-13/run.py` | 1 |
| `experiments/2026-11-17-p14-15-retune/run.py` | 3 |
| `experiments/2026-11-17-p14-18-19-followups/launch.py` | 2 |
| `experiments/2026-11-17-p14-18-19-followups/run.py` | 5 |
| `experiments/2026-11-17-p14-21-edit8-rows/launch.py` | 3 |
| `experiments/2026-11-17-p14-21-edit8-rows/run.py` | 2 |
| `experiments/2026-11-17-p15-03-f1-m4-13/run.py` | 1 |
| `experiments/2026-11-17-p15-15-halluc-0.2/add_m4_13.py` | 3 |
| `experiments/2026-11-17-p3-08-b2t25-collector-replay/run.py` | 2 |
| `experiments/2026-11-17-p4-10-onset/run.py` | 4 |
| `experiments/2026-11-17-p5-02-precision-m4-13/run.py` | 1 |
| `experiments/2026-11-17-p6-02b-v02-entries/run.py` | 2 |
| `experiments/2026-11-17-t15-split-audit/audit.py` | 4 |
| `experiments/2026-11-17-t15-split-audit/match.py` | 4 |
| `experiments/2026-11-17-trust-reruns-m4-13/common.py` | 2 |
| `experiments/2026-11-17-trust-reruns-m4-13/decode_cpu.py` | 3 |
| `experiments/2026-11-17-trust-reruns-m4-13/launch.py` | 2 |
| `experiments/2026-11-17-trust-reruns-m4-13/run_queue.py` | 2 |
| `experiments/2026-11-18-p14-28-reading-cost/run.py` | 3 |
| `experiments/2026-11-18-p15-13-gate-fix/launch.py` | 2 |
| `experiments/2026-11-18-p15-13-gate-fix/run.py` | 1 |
| `experiments/2026-11-18-p15-24-recal-rule/launch.py` | 2 |
| `experiments/2026-11-18-p15-24-recal-rule/run.py` | 2 |
| `experiments/2026-11-18-p5-23-learned-confidence/run.py` | 2 |
| `experiments/2026-11-18-p5-24-prefix-commits/run.py` | 2 |
| `experiments/2026-11-18-p5-27-streaming-prefix/run.py` | 2 |
| `experiments/2026-11-19-p11-09-emg-trust/launch.py` | 3 |
| `experiments/2026-11-19-p11-09-emg-trust/run.py` | 3 |
| `experiments/2026-11-19-p11-11-emg-nonvacuous/launch.py` | 3 |
| `experiments/2026-11-19-p11-11-emg-nonvacuous/run.py` | 3 |
| `experiments/2026-11-19-p14-01-pretrained/run.py` | 3 |
| `experiments/2026-11-19-p14-33-willett-hw/run.py` | 3 |
| `experiments/2026-11-19-p15-08-e1-cross-body/launch.py` | 1 |
| `experiments/2026-11-19-p15-08-e1-cross-body/run.py` | 3 |
| `experiments/2026-11-19-p15-22-llm-learned/launch.py` | 3 |
| `experiments/2026-11-19-p15-22-llm-learned/run.py` | 1 |
| `experiments/2026-11-19-p15-26-replication/launch.py` | 3 |
| `experiments/2026-11-19-p15-26-replication/run.py` | 1 |
| `experiments/2026-11-19-p5-28-hybrid-prefix/refcheck.py` | 3 |
| `experiments/2026-11-19-p5-28-hybrid-prefix/run.py` | 2 |
| `experiments/2026-11-20-p11-07-emg-beam-lm/launch.py` | 3 |
| `experiments/2026-11-20-p11-07-emg-beam-lm/run.py` | 2 |
| `experiments/2026-11-20-p11-12-emg-nosignal-gate/launch.py` | 3 |
| `experiments/2026-11-20-p11-12-emg-nosignal-gate/run.py` | 2 |
| `experiments/2026-11-20-p11-13-intended-text-cards/cards.py` | 2 |
| `experiments/2026-11-20-p11-14-emg-lm-confidence/cards.py` | 2 |
| `experiments/2026-11-20-p11-14-emg-lm-confidence/launch.py` | 3 |
| `experiments/2026-11-20-p11-14-emg-lm-confidence/run.py` | 2 |
| `experiments/2026-11-20-p14-41-willett-guard/launch.py` | 4 |
| `experiments/2026-11-20-p14-41-willett-guard/run.py` | 3 |
| `experiments/2026-11-20-p14-48-willett-lm-readout/launch.py` | 4 |
| `experiments/2026-11-20-p14-48-willett-lm-readout/run.py` | 3 |
| `experiments/2026-11-20-p14-49-willett-gate-blocked-lm/launch.py` | 4 |
| `experiments/2026-11-20-p14-49-willett-gate-blocked-lm/run.py` | 3 |
| `experiments/2026-11-20-p15-25-e1-same-lm/common.py` | 1 |
| `experiments/2026-11-20-p15-25-e1-same-lm/launch.py` | 5 |
| `experiments/2026-11-20-p15-25-e1-same-lm/logits.py` | 1 |
| `experiments/2026-11-20-p15-25-e1-same-lm/run.py` | 1 |
| `experiments/2026-11-20-p15-29-calibration-ci/launch.py` | 3 |
| `experiments/2026-11-20-p15-29-calibration-ci/run.py` | 1 |
| `experiments/2026-11-20-p15-33-low-data-recipe/launch.py` | 1 |
| `experiments/2026-11-20-p15-33-low-data-recipe/p33.py` | 3 |
| `experiments/2026-11-20-p15-34-margin-guard/launch.py` | 4 |
| `experiments/2026-11-20-p15-34-margin-guard/run.py` | 2 |
| `experiments/2026-11-20-p15-38-e1-lm-willett-blocked/common.py` | 1 |
| `experiments/2026-11-20-p15-38-e1-lm-willett-blocked/launch.py` | 3 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/f64_check.py` | 3 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/launch.py` | 4 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/run.py` | 2 |
| `experiments/2026-11-21-p11-16-emg-prefix-confidence/launch.py` | 4 |
| `experiments/2026-11-21-p11-16-emg-prefix-confidence/run.py` | 2 |
| `experiments/2026-11-21-p11-17-emg-calibration-ci/launch.py` | 4 |
| `experiments/2026-11-21-p11-17-emg-calibration-ci/run.py` | 2 |
| `experiments/2026-11-21-p11-18-emg-above-alpha/launch.py` | 4 |
| `experiments/2026-11-21-p11-18-emg-above-alpha/run.py` | 2 |
| `experiments/2026-11-21-p11-19-multi-split/launch.py` | 5 |
| `experiments/2026-11-21-p11-19-multi-split/run.py` | 2 |
| `experiments/2026-11-21-p11-20-emg-shift-robust/launch.py` | 4 |
| `experiments/2026-11-21-p11-20-emg-shift-robust/run.py` | 3 |
| `experiments/2026-11-21-p11-21-lx-margin/launch.py` | 5 |
| `experiments/2026-11-21-p11-21-lx-margin/run.py` | 2 |
| `experiments/2026-11-21-p11-21-lx-margin/x2_fresh.py` | 2 |
| `experiments/2026-11-21-p11-23-shift-margin-steps/launch.py` | 4 |
| `experiments/2026-11-21-p11-23-shift-margin-steps/run.py` | 2 |
| `experiments/2026-11-21-p13-13-refreeze-cards/run.py` | 3 |
| `experiments/2026-11-21-p14-54-willett-order-gate/run.py` | 2 |
| `experiments/2026-11-21-p14-55-willett-gate-robustness/launch.py` | 4 |
| `experiments/2026-11-21-p14-55-willett-gate-robustness/run.py` | 3 |
| `experiments/2026-11-21-p14-57-direction-aware-offer/launch.py` | 4 |
| `experiments/2026-11-21-p14-57-direction-aware-offer/run.py` | 3 |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/launch.py` | 1 |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/p35.py` | 3 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/launch.py` | 1 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/p35_lib.py` | 3 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/p35b.py` | 4 |
| `experiments/2026-11-21-p15-37-multi-split/launch.py` | 2 |
| `experiments/2026-11-21-p15-37-multi-split/run.py` | 2 |
| `experiments/2026-11-21-p15-40-sqrt-n-check/launch.py` | 2 |
| `experiments/2026-11-21-p15-40-sqrt-n-check/run.py` | 2 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/export_params.py` | 3 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/launch.py` | 4 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/run.py` | 2 |
| `experiments/2026-11-21-p5-31-offer-control/recheck_kt.py` | 2 |
| `experiments/2026-11-21-p5-31-offer-control/recheck_t15.py` | 2 |
| `experiments/2026-11-21-p5-31-offer-control/recheck_willett.py` | 2 |
| `experiments/2026-11-21-p5-33-withhold/run.py` | 5 |
| `experiments/2026-11-21-p5-35-external-prefix-score/run.py` | 3 |
| `experiments/2026-11-21-p6-10-overlap-check/build_map.py` | 2 |
| `experiments/2026-11-21-p6-10-overlap-check/retro_check.py` | 2 |
| `experiments/2026-11-22-p11-28-bx3-headroom/launch.py` | 5 |
| `experiments/2026-11-22-p11-28-bx3-headroom/run.py` | 2 |
| `experiments/2026-11-22-p14-59-ship-lo/run.py` | 3 |
| `experiments/2026-11-22-p15-36-budget-matched/launch.py` | 1 |
| `experiments/2026-11-22-p15-36-budget-matched/p36.py` | 4 |
| `experiments/2026-11-22-p15-41-more-seeds/launch.py` | 1 |
| `experiments/2026-11-22-p15-41-more-seeds/p41.py` | 3 |
| `experiments/2026-11-22-p5-36-frame-order/run.py` | 3 |
| `experiments/2026-11-22-p5-36b-two-direction-lm/launch.py` | 4 |
| `experiments/2026-11-22-p5-36b-two-direction-lm/run.py` | 3 |
| `experiments/2026-11-22-p5-37-fixed-threshold/data_audit.py` | 2 |
| `experiments/2026-11-22-p5-37-fixed-threshold/launch.py` | 4 |
| `experiments/2026-11-22-p5-37-fixed-threshold/run.py` | 3 |
| `experiments/2026-11-23-e2-self-teaching-t15/e2.py` | 1 |
| `experiments/2026-11-23-e2-self-teaching-t15/launch.py` | 1 |
| `experiments/2026-11-23-f3-full-data-controls/f3.py` | 2 |
| `experiments/2026-11-23-f3-full-data-controls/launch.py` | 1 |
| `experiments/2026-11-23-p14-60-ship-direction-gate/launch.py` | 4 |
| `experiments/2026-11-23-p14-60-ship-direction-gate/run.py` | 4 |
| `experiments/2026-11-23-p15-43-c2-30min/launch.py` | 1 |
| `experiments/2026-11-23-p15-43-c2-30min/p43.py` | 3 |
| `experiments/2026-11-23-p15-45-c2-full-data/launch.py` | 1 |
| `experiments/2026-11-23-p15-45-c2-full-data/p45.py` | 3 |
| `experiments/2026-11-23-p5-38-fast-direction-gate/launch.py` | 4 |
| `experiments/2026-11-23-p5-38-fast-direction-gate/run.py` | 4 |
| `experiments/2026-11-24-a1-things-eeg2-image-gate/a1run.py` | 3 |
| `experiments/2026-11-24-a1-things-eeg2-image-gate/download.py` | 3 |
| `experiments/2026-11-24-a1-things-eeg2-image-gate/launch.py` | 3 |
| `experiments/2026-11-24-b1-memory-state-gate/b1run.py` | 2 |
| `experiments/2026-11-24-b1-memory-state-gate/download.py` | 1 |
| `experiments/2026-11-24-b1-memory-state-gate/launch.py` | 6 |
| `experiments/2026-11-24-p14-63-multi-commit-decision/analyse.py` | 1 |
| `experiments/2026-11-24-p5-41-fast-builtin-direction-gate/launch.py` | 4 |
| `experiments/2026-11-24-p5-41-fast-builtin-direction-gate/run.py` | 4 |
| `experiments/2026-11-25-f3-small-data-falcon/f3s.py` | 2 |
| `experiments/2026-11-25-f3-small-data-falcon/launch.py` | 1 |
| `experiments/2026-11-25-p15-56-signal-check-tracks/run.py` | 3 |
| `experiments/2026-11-25-p5-42-per-user-null/run_e2q.py` | 2 |
| `experiments/2026-11-25-pooled-guard-check/run.py` | 4 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/emgseeds.py` | 1 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/launch.py` | 1 |
| `experiments/2026-11-28-f3-same-user-pretraining/f3su.py` | 2 |
| `experiments/2026-11-28-f3-same-user-pretraining/launch.py` | 1 |
| `experiments/2026-11-28-training-speed-bench/launch.py` | 2 |
| `experiments/2026-11-29-commit-guard-safety/cg.py` | 1 |
| `experiments/2026-11-29-commit-guard-safety/launch.py` | 3 |
| `experiments/2026-11-29-conv-speed-bench/launch.py` | 2 |
| `experiments/2026-11-29-p14-31-t12-guard/run.py` | 2 |
| `experiments/2026-11-29-p14-32-toronto-cnn/run.py` | 2 |
| `experiments/2026-11-29-p14-65-willett-hw-v2/release_guards.py` | 1 |
| `experiments/2026-11-29-p14-65-willett-hw-v2/run.py` | 2 |
| `experiments/2026-11-30-cal-scores-label-nulls/run.py` | 1 |
| `experiments/2026-11-30-p5-47-nontarget/run_shipped.py` | 1 |
| `experiments/2026-12-02-e2-analysis/analyze.py` | 1 |

## Experiment configurations

These files describe run inputs or destinations. Preserve the original configurations for reproduction. Use portable roots in a successor configuration before rerunning.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-08-m1b-decoder/config-real-1subj-small.json` | 2 |
| `experiments/2026-11-08-m1b-decoder/config-real-1subj.json` | 2 |
| `experiments/2026-11-08-m1b-decoder/config-real-multi.json` | 2 |
| `experiments/2026-11-08-m1b-decoder/config-real.json` | 2 |
| `experiments/2026-11-08-m1b-decoder/config-synthetic.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r0-baseline.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r1-small.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r2-small-aux0.5.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r3-small-aux1.0.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r4a-pretrain-keys.json` | 2 |
| `experiments/2026-11-08-m1c-decoder-aux/config-r4b-small-aux0.5-pretrained.json` | 3 |
| `experiments/2026-11-08-m2-real-keystroke/config.json` | 4 |
| `experiments/2026-11-09-m1-15-sentence-context/config-full-r1.json` | 2 |
| `experiments/2026-11-09-m1-15-sentence-context/config-r2.json` | 2 |
| `experiments/2026-11-09-m1-15-sentence-context/config-r3.json` | 2 |
| `experiments/2026-11-09-m1-15-sentence-context/config.json` | 2 |
| `experiments/2026-11-10-b2t25-trust/config.json` | 5 |
| `experiments/2026-11-11-emg-toronto/config.json` | 5 |
| `experiments/2026-11-11-g1-async-meg-trust/config.json` | 4 |
| `experiments/2026-11-11-m1-09-async-full/config-r4a-full-medium.json` | 2 |
| `experiments/2026-11-11-m1-09-async-full/config-r4a-full.json` | 2 |
| `experiments/2026-11-11-m1-09-async-full/config-r4b-full-medium.json` | 3 |
| `experiments/2026-11-11-m1-09-async-full/config-r4b-full.json` | 3 |
| `experiments/2026-11-11-m1-09-async-full/config-r5-medium.json` | 3 |
| `experiments/2026-11-11-m2-13-conformal/config.json` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/config-r4a-full-medium-s1.json` | 2 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/config-r4a-full-medium-s2.json` | 2 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/config-r4b-full-medium-s1.json` | 3 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/config-r4b-full-medium-s2.json` | 3 |
| `experiments/2026-11-13-confirmatory-t12-v2/config.json` | 8 |
| `experiments/2026-11-13-confirmatory-t12/config.json` | 6 |
| `experiments/2026-11-13-m4-01-02-lookahead/config.json` | 5 |
| `experiments/2026-11-13-m4-06-real-replay/config.json` | 4 |
| `experiments/2026-11-13-m4-08-incremental/config.json` | 3 |
| `experiments/2026-11-13-m4-09-fast-lexicon/config.json` | 2 |
| `experiments/2026-11-13-m4-10-bounded-caches/config.json` | 2 |
| `experiments/2026-11-14-m4-12-decoder-retrain/config.json` | 6 |
| `experiments/2026-11-15-m4-13-long-train/config.json` | 4 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/config.json` | 2 |
| `experiments/2026-11-16-f2-e3-llm-grounding/config.json` | 1 |
| `experiments/2026-11-19-p15-08-e1-cross-body/config.json` | 1 |
| `experiments/2026-11-20-p15-25-e1-same-lm/config.json` | 3 |
| `experiments/2026-11-20-p15-33-low-data-recipe/config.json` | 3 |
| `experiments/2026-11-20-p15-38-e1-lm-willett-blocked/config.json` | 7 |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/config.json` | 8 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/config.json` | 7 |
| `experiments/2026-11-22-p15-36-budget-matched/config.json` | 7 |
| `experiments/2026-11-22-p15-41-more-seeds/config.json` | 5 |
| `experiments/2026-11-23-e2-self-teaching-t15/config.json` | 2 |
| `experiments/2026-11-23-f3-full-data-controls/config.json` | 5 |
| `experiments/2026-11-23-p15-43-c2-30min/config.json` | 21 |
| `experiments/2026-11-23-p15-45-c2-full-data/config.json` | 4 |
| `experiments/2026-11-25-f3-small-data-falcon/config.json` | 9 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/config.json` | 1 |
| `experiments/2026-11-28-f3-same-user-pretraining/config.json` | 3 |
| `experiments/2026-11-28-training-speed-bench/config.json` | 1 |
| `experiments/2026-11-29-commit-guard-safety/config.json` | 2 |
| `experiments/2026-11-29-conv-speed-bench/config.json` | 7 |

## Study plans and amendments

Keep the dated protocol intact. Give any future rerun a portable input-location mapping in its own instructions.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-13-confirmatory-t12-v2/preregistration.md` | 5 |
| `experiments/2026-11-13-confirmatory-t12/PROTOCOL.md` | 3 |
| `experiments/2026-11-13-m6-13-soak/plan-full-rerun.md` | 1 |
| `experiments/2026-11-13-m6-13-soak/plan.md` | 1 |
| `experiments/2026-11-14-m3-01-02-ablations/plan.md` | 1 |
| `experiments/2026-11-14-m4-12-decoder-retrain/plan.md` | 3 |
| `experiments/2026-11-14-p12-03-control/plan.md` | 1 |
| `experiments/2026-11-14-trust-v5-candidate/plan.md` | 1 |
| `experiments/2026-11-15-m2-19-trust-retune/plan.md` | 4 |
| `experiments/2026-11-15-m4-13-long-train/plan.md` | 1 |
| `experiments/2026-11-15-m4-latency-quiet-rerun/plan.md` | 2 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md` | 2 |
| `experiments/2026-11-16-f2-e3-llm-grounding/plan.md` | 3 |
| `experiments/2026-11-16-p11-01-emg-decoder/plan.md` | 6 |
| `experiments/2026-11-16-p14-03-replay-validation/plan.md` | 1 |
| `experiments/2026-11-16-p15-04-bandit/plan.md` | 2 |
| `experiments/2026-11-16-p15-06-halluc-bound/plan.md` | 1 |
| `experiments/2026-11-16-p5-01-personal/plan.md` | 3 |
| `experiments/2026-11-16-p5-02-precision/plan.md` | 1 |
| `experiments/2026-11-16-p5-11-online-replay/plan.md` | 2 |
| `experiments/2026-11-17-f2-m4-13/plan.md` | 1 |
| `experiments/2026-11-17-p14-15-retune/plan.md` | 3 |
| `experiments/2026-11-17-p14-18-19-followups/plan.md` | 1 |
| `experiments/2026-11-17-p14-21-edit8-rows/plan.md` | 1 |
| `experiments/2026-11-17-p15-03-f1-m4-13/plan.md` | 1 |
| `experiments/2026-11-17-p4-10-onset/plan.md` | 2 |
| `experiments/2026-11-17-p5-02-precision-m4-13/plan.md` | 1 |
| `experiments/2026-11-17-trust-reruns-m4-13/plan.md` | 4 |
| `experiments/2026-11-18-p14-28-reading-cost/plan.md` | 2 |
| `experiments/2026-11-18-p15-13-gate-fix/plan.md` | 1 |
| `experiments/2026-11-18-p15-24-recal-rule/plan.md` | 1 |
| `experiments/2026-11-18-p5-23-learned-confidence/plan.md` | 2 |
| `experiments/2026-11-18-p5-24-prefix-commits/plan.md` | 1 |
| `experiments/2026-11-18-p5-27-streaming-prefix/plan.md` | 1 |
| `experiments/2026-11-19-p11-09-emg-trust/plan.md` | 1 |
| `experiments/2026-11-19-p11-11-emg-nonvacuous/plan.md` | 1 |
| `experiments/2026-11-19-p15-08-e1-cross-body/plan.md` | 2 |
| `experiments/2026-11-19-p15-22-llm-learned/plan.md` | 4 |
| `experiments/2026-11-19-p15-26-replication/plan.md` | 1 |
| `experiments/2026-11-19-p5-28-hybrid-prefix/plan.md` | 2 |
| `experiments/2026-11-20-p11-07-emg-beam-lm/plan.md` | 1 |
| `experiments/2026-11-20-p11-12-emg-nosignal-gate/plan.md` | 1 |
| `experiments/2026-11-20-p11-14-emg-lm-confidence/plan.md` | 1 |
| `experiments/2026-11-20-p14-41-willett-guard/plan.md` | 2 |
| `experiments/2026-11-20-p14-48-willett-lm-readout/plan.md` | 3 |
| `experiments/2026-11-20-p14-49-willett-gate-blocked-lm/plan.md` | 3 |
| `experiments/2026-11-20-p15-25-e1-same-lm/plan.md` | 3 |
| `experiments/2026-11-20-p15-29-calibration-ci/plan.md` | 1 |
| `experiments/2026-11-20-p15-33-low-data-recipe/plan.md` | 4 |
| `experiments/2026-11-20-p15-34-margin-guard/plan.md` | 2 |
| `experiments/2026-11-20-p15-38-e1-lm-willett-blocked/plan.md` | 3 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/plan.md` | 2 |
| `experiments/2026-11-21-p11-16-emg-prefix-confidence/plan.md` | 2 |
| `experiments/2026-11-21-p11-17-emg-calibration-ci/plan.md` | 2 |
| `experiments/2026-11-21-p11-18-emg-above-alpha/plan.md` | 2 |
| `experiments/2026-11-21-p11-19-multi-split/plan.md` | 1 |
| `experiments/2026-11-21-p11-20-emg-shift-robust/plan.md` | 2 |
| `experiments/2026-11-21-p11-21-lx-margin/plan.md` | 1 |
| `experiments/2026-11-21-p11-23-shift-margin-steps/plan.md` | 2 |
| `experiments/2026-11-21-p14-54-willett-order-gate/plan.md` | 1 |
| `experiments/2026-11-21-p14-55-willett-gate-robustness/plan.md` | 1 |
| `experiments/2026-11-21-p14-57-direction-aware-offer/plan.md` | 1 |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/plan.md` | 4 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/plan.md` | 3 |
| `experiments/2026-11-21-p15-37-multi-split/plan.md` | 3 |
| `experiments/2026-11-21-p15-40-sqrt-n-check/plan.md` | 2 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/plan.md` | 2 |
| `experiments/2026-11-22-p11-28-bx3-headroom/plan.md` | 1 |
| `experiments/2026-11-22-p14-59-ship-lo/plan.md` | 1 |
| `experiments/2026-11-22-p15-36-budget-matched/plan.md` | 3 |
| `experiments/2026-11-22-p15-41-more-seeds/plan.md` | 3 |
| `experiments/2026-11-22-p4-22-nbest-readers/plan.md` | 1 |
| `experiments/2026-11-22-p5-36-frame-order/plan.md` | 1 |
| `experiments/2026-11-22-p5-36b-two-direction-lm/plan.md` | 1 |
| `experiments/2026-11-22-p5-37-fixed-threshold/plan.md` | 1 |
| `experiments/2026-11-23-certified-click-rate/plan.md` | 2 |
| `experiments/2026-11-23-e2-self-teaching-t15/amendment-1.md` | 2 |
| `experiments/2026-11-23-e2-self-teaching-t15/plan.md` | 2 |
| `experiments/2026-11-23-f3-full-data-controls/plan.md` | 1 |
| `experiments/2026-11-23-p15-43-c2-30min/plan.md` | 4 |
| `experiments/2026-11-23-p15-45-c2-full-data/plan.md` | 4 |
| `experiments/2026-11-23-t15-calibration-holdout/plan.md` | 2 |
| `experiments/2026-11-24-a1-things-eeg2-image-gate/plan.md` | 1 |
| `experiments/2026-11-24-b1-memory-state-gate/plan.md` | 1 |
| `experiments/2026-11-25-f3-small-data-falcon/amendment-1.md` | 1 |
| `experiments/2026-11-25-f3-small-data-falcon/plan.md` | 3 |
| `experiments/2026-11-25-p15-56-signal-check-tracks/plan.md` | 2 |
| `experiments/2026-11-25-p5-42-per-user-null/plan.md` | 2 |
| `experiments/2026-11-25-pooled-guard-check/plan.md` | 2 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/amendment-1.md` | 1 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/plan.md` | 2 |
| `experiments/2026-11-28-f3-same-user-pretraining/amendment-1.md` | 1 |
| `experiments/2026-11-28-f3-same-user-pretraining/plan.md` | 2 |
| `experiments/2026-11-29-commit-guard-safety/plan.md` | 1 |
| `experiments/2026-11-30-p5-47-nontarget/plan.md` | 1 |

## Experiment guides

Review command examples before reuse. Use checkout-relative paths or a documented data-root setting in maintained instructions.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-08-inspect-spanishbcbl/README.md` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/README.md` | 4 |
| `experiments/2026-11-11-m1-09-async-full/README.md` | 3 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/README.md` | 5 |
| `experiments/2026-11-23-e2-self-teaching-t15/README.md` | 9 |
| `experiments/2026-11-25-f3-small-data-falcon/README.md` | 8 |
| `experiments/2026-11-28-f3-emg-vs-scratch-seeds/README.md` | 6 |
| `experiments/2026-11-28-f3-same-user-pretraining/README.md` | 6 |
| `experiments/2026-11-28-training-speed-bench/README.md` | 4 |
| `experiments/2026-11-29-commit-guard-safety/README.md` | 3 |
| `experiments/2026-11-29-conv-speed-bench/README.md` | 4 |
| `experiments/2026-12-02-e2-analysis/README.md` | 2 |

## Results, logs and reports

Retain the historical evidence. Sanitize path metadata in the writer or in a separately prepared publication copy.

| Repository file | Matching lines |
| --- | ---: |
| `experiments/2026-11-08-beam-retune/results/sweep_log.txt` | 1 |
| `experiments/2026-11-08-beam-retune/results/trust_log.txt` | 1 |
| `experiments/2026-11-08-lm-beam/results.md` | 1 |
| `experiments/2026-11-08-m1a-data/results.md` | 3 |
| `experiments/2026-11-08-m1b-decoder/results.md` | 8 |
| `experiments/2026-11-08-m1c-decoder-aux/results.md` | 4 |
| `experiments/2026-11-08-m1c2-beam-lm/results.md` | 2 |
| `experiments/2026-11-08-m2-offer-words/results.md` | 1 |
| `experiments/2026-11-08-m2-real-keystroke/results.md` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/results-full-r1-r3.md` | 3 |
| `experiments/2026-11-09-m1-15-sentence-context/results.md` | 5 |
| `experiments/2026-11-09-m1-15-sentence-context/results/train_log-full-r1.txt` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/results/train_log-r2.txt` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/results/train_log-r3.txt` | 1 |
| `experiments/2026-11-09-m1-15-sentence-context/results/train_log.txt` | 1 |
| `experiments/2026-11-11-emg-toronto/results.md` | 1 |
| `experiments/2026-11-11-g1-async-meg-trust/results.md` | 1 |
| `experiments/2026-11-11-g1-async-meg-trust/results/harness-async.json` | 1 |
| `experiments/2026-11-11-g1-async-meg-trust/results/harness-sync.json` | 1 |
| `experiments/2026-11-11-m1-09-async-full/results.md` | 3 |
| `experiments/2026-11-11-m1-09-async-full/results/beam-m1-09-r4b-full-medium/run_log.txt` | 1 |
| `experiments/2026-11-11-m1-09-async-full/results/beam-m1-09-r4b-full/run_log.txt` | 1 |
| `experiments/2026-11-11-m1-09-async-full/results/beam-m1-09-r5-medium/run_log.txt` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/results/beam-m1-09-r4b-full-medium-s1/run_log.txt` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/gpu-seeds/results/beam-m1-09-r4b-full-medium-s2/run_log.txt` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/leakage/results.md` | 1 |
| `experiments/2026-11-12-paper1-r1-analyses/leakage/results/build_report.json` | 2 |
| `experiments/2026-11-12-paper1-r3-analyses/SUMMARY.md` | 1 |
| `experiments/2026-11-12-paper1-r3-analyses/meg-seeds/results/run-cer.log` | 1 |
| `experiments/2026-11-12-paper1-r3-analyses/meg-seeds/results/seed-1/harness-seed1.json` | 1 |
| `experiments/2026-11-12-paper1-r3-analyses/meg-seeds/results/seed-2/harness-seed2.json` | 1 |
| `experiments/2026-11-12-paper1-r4-analyses/SUMMARY.md` | 1 |
| `experiments/2026-11-12-paper1-r4-analyses/forward-chain/results.md` | 1 |
| `experiments/2026-11-12-paper1-r4-analyses/split-tables/results.md` | 1 |
| `experiments/2026-11-12-paper1-r4-analyses/split-tables/results/manifest.json` | 1 |
| `experiments/2026-11-13-confirmatory-t12-v2/results.md` | 1 |
| `experiments/2026-11-13-confirmatory-t12-v2/results/decoder.json` | 1 |
| `experiments/2026-11-13-confirmatory-t12-v2/results/pilot-p3-decoder.json` | 1 |
| `experiments/2026-11-13-confirmatory-t12/results.md` | 2 |
| `experiments/2026-11-13-confirmatory-t12/results/decoder.json` | 1 |
| `experiments/2026-11-13-m2-18-empty-commits/results.md` | 2 |
| `experiments/2026-11-13-m4-01-02-lookahead/results.md` | 3 |
| `experiments/2026-11-13-m4-01-02-lookahead/results/run.log` | 4 |
| `experiments/2026-11-13-m4-06-real-replay/results.md` | 1 |
| `experiments/2026-11-13-m4-08-incremental/results.md` | 1 |
| `experiments/2026-11-13-m4-09-fast-lexicon/results.md` | 1 |
| `experiments/2026-11-13-m4-10-bounded-caches/results.md` | 1 |
| `experiments/2026-11-13-m6-13-soak/results-full/measurement_env.json` | 2 |
| `experiments/2026-11-13-m6-13-soak/results-full/summary.json` | 2 |
| `experiments/2026-11-13-m6-13-soak/results.md` | 2 |
| `experiments/2026-11-13-p12-intent-events/results.md` | 1 |
| `experiments/2026-11-14-m0-24-parallel/results.md` | 1 |
| `experiments/2026-11-14-m4-12-decoder-retrain/results.md` | 2 |
| `experiments/2026-11-14-m4-12-decoder-retrain/results/run.log` | 2 |
| `experiments/2026-11-15-m2-19-trust-retune/results.md` | 1 |
| `experiments/2026-11-15-m4-13-long-train/results/eval.json` | 1 |
| `experiments/2026-11-15-m4-13-long-train/results/eval.log` | 1 |
| `experiments/2026-11-15-m4-latency-quiet-rerun/results/run.log` | 1 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/results-gated.md` | 1 |
| `experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md` | 1 |
| `experiments/2026-11-16-f2-e3-llm-grounding/results.md` | 3 |
| `experiments/2026-11-16-f2-e3-llm-grounding/results/results-t12.json` | 1 |
| `experiments/2026-11-16-f2-e3-llm-grounding/results/results-t15.json` | 1 |
| `experiments/2026-11-16-p11-01-emg-decoder/results.md` | 1 |
| `experiments/2026-11-16-p11-01-emg-decoder/results/results.json` | 1 |
| `experiments/2026-11-16-p14-03-replay-validation/results.md` | 1 |
| `experiments/2026-11-16-p14-04-live/results.md` | 1 |
| `experiments/2026-11-16-p14-05-safe-wpm/results.md` | 2 |
| `experiments/2026-11-16-p14-05-safe-wpm/results/run.log` | 1 |
| `experiments/2026-11-16-p15-02-hooks/results/smoke.json` | 1 |
| `experiments/2026-11-16-p15-04-bandit/results.md` | 1 |
| `experiments/2026-11-16-p15-06-halluc-bound/results.md` | 1 |
| `experiments/2026-11-16-p15-07-halluc-bench/results.md` | 1 |
| `experiments/2026-11-16-p5-01-personal/results.md` | 1 |
| `experiments/2026-11-16-p5-02-precision/results.md` | 1 |
| `experiments/2026-11-16-p5-11-online-replay/results.md` | 1 |
| `experiments/2026-11-16-p6-01-tracks/results.md` | 1 |
| `experiments/2026-11-16-p6-02-scorer/results.md` | 1 |
| `experiments/2026-11-16-p6-02-scorer/results/e2q.json` | 1 |
| `experiments/2026-11-16-p6-02-scorer/results/kt.json` | 1 |
| `experiments/2026-11-16-p6-02-scorer/results/t12.json` | 1 |
| `experiments/2026-11-16-p6-02-scorer/results/willett.json` | 1 |
| `experiments/2026-11-17-f2-m4-13/results.md` | 1 |
| `experiments/2026-11-17-f2-m4-13/results/dryrun-m4-12/results-p15-06.json` | 3 |
| `experiments/2026-11-17-f2-m4-13/results/dryrun-m4-12/results-t15.json` | 1 |
| `experiments/2026-11-17-f2-m4-13/results/dryrun-m4-12/run-p15-05.log` | 3 |
| `experiments/2026-11-17-f2-m4-13/results/results-p15-06.json` | 3 |
| `experiments/2026-11-17-f2-m4-13/results/results-t15.json` | 1 |
| `experiments/2026-11-17-f2-m4-13/results/run-p15-05.log` | 1 |
| `experiments/2026-11-17-p14-15-retune/results.md` | 1 |
| `experiments/2026-11-17-p14-18-19-followups/results.md` | 1 |
| `experiments/2026-11-17-p14-21-edit8-rows/results.md` | 1 |
| `experiments/2026-11-17-p15-03-f1-m4-13/results.md` | 1 |
| `experiments/2026-11-17-p15-03-f1-m4-13/results/dryrun-m4-12/results.json` | 2 |
| `experiments/2026-11-17-p15-03-f1-m4-13/results/results.json` | 4 |
| `experiments/2026-11-17-p15-15-halluc-0.2/results.md` | 1 |
| `experiments/2026-11-17-p3-08-b2t25-collector-replay/results.md` | 2 |
| `experiments/2026-11-17-p4-10-onset/results.md` | 1 |
| `experiments/2026-11-17-p5-02-precision-m4-13/results.md` | 1 |
| `experiments/2026-11-17-p5-02-precision-m4-13/results/dryrun-m4-12/results.json` | 2 |
| `experiments/2026-11-17-p5-02-precision-m4-13/results/results.json` | 2 |
| `experiments/2026-11-17-p6-02b-v02-entries/results.md` | 2 |
| `experiments/2026-11-18-p14-28-reading-cost/results.md` | 1 |
| `experiments/2026-11-18-p15-13-gate-fix/results.md` | 1 |
| `experiments/2026-11-18-p15-13-gate-fix/results/dryrun-m4-12/results.json` | 2 |
| `experiments/2026-11-18-p15-13-gate-fix/results/results.json` | 4 |
| `experiments/2026-11-18-p15-24-recal-rule/results.md` | 1 |
| `experiments/2026-11-18-p15-24-recal-rule/results/dryrun-m4-12/results.json` | 2 |
| `experiments/2026-11-18-p15-24-recal-rule/results/results.json` | 4 |
| `experiments/2026-11-18-p5-23-learned-confidence/results.md` | 1 |
| `experiments/2026-11-18-p5-24-prefix-commits/results.md` | 1 |
| `experiments/2026-11-18-p5-27-streaming-prefix/results.md` | 2 |
| `experiments/2026-11-19-p11-09-emg-trust/results.md` | 1 |
| `experiments/2026-11-19-p11-11-emg-nonvacuous/results.md` | 1 |
| `experiments/2026-11-19-p14-01-pretrained/results.md` | 1 |
| `experiments/2026-11-19-p14-33-willett-hw/results.md` | 1 |
| `experiments/2026-11-19-p15-08-e1-cross-body/results.md` | 1 |
| `experiments/2026-11-19-p15-22-llm-learned/results.md` | 1 |
| `experiments/2026-11-19-p15-22-llm-learned/results/results.json` | 2 |
| `experiments/2026-11-19-p15-26-replication/results.md` | 1 |
| `experiments/2026-11-19-p5-28-hybrid-prefix/results.md` | 2 |
| `experiments/2026-11-20-p11-07-emg-beam-lm/results.md` | 2 |
| `experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md` | 2 |
| `experiments/2026-11-20-p11-13-intended-text-cards/results.md` | 1 |
| `experiments/2026-11-20-p11-14-emg-lm-confidence/results.md` | 2 |
| `experiments/2026-11-20-p14-41-willett-guard/results.md` | 3 |
| `experiments/2026-11-20-p14-48-willett-lm-readout/results.md` | 3 |
| `experiments/2026-11-20-p14-49-willett-gate-blocked-lm/results.md` | 4 |
| `experiments/2026-11-20-p15-25-e1-same-lm/results.md` | 2 |
| `experiments/2026-11-20-p15-29-calibration-ci/results.md` | 1 |
| `experiments/2026-11-20-p15-33-low-data-recipe/results.md` | 1 |
| `experiments/2026-11-20-p15-34-margin-guard/results.md` | 1 |
| `experiments/2026-11-20-p15-38-e1-lm-willett-blocked/results.md` | 2 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/results.md` | 2 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/results/iso-latency.json` | 2 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/results/iso-latency2.json` | 2 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/results/iso-latency4.json` | 2 |
| `experiments/2026-11-20-p3-12-emg-latency-budget/results/results.json` | 6 |
| `experiments/2026-11-21-p11-16-emg-prefix-confidence/results.md` | 2 |
| `experiments/2026-11-21-p11-17-emg-calibration-ci/results.md` | 2 |
| `experiments/2026-11-21-p11-18-emg-above-alpha/results.md` | 2 |
| `experiments/2026-11-21-p11-19-multi-split/results.md` | 2 |
| `experiments/2026-11-21-p11-20-emg-shift-robust/results.md` | 2 |
| `experiments/2026-11-21-p11-21-lx-margin/results.md` | 2 |
| `experiments/2026-11-21-p11-21-lx-margin/results/results.json` | 4 |
| `experiments/2026-11-21-p11-21-lx-margin/results/run.log` | 2 |
| `experiments/2026-11-21-p11-23-shift-margin-steps/results.md` | 2 |
| `experiments/2026-11-21-p13-13-refreeze-cards/results.md` | 1 |
| `experiments/2026-11-21-p14-54-willett-order-gate/results.md` | 1 |
| `experiments/2026-11-21-p14-55-willett-gate-robustness/results.md` | 2 |
| `experiments/2026-11-21-p14-55-willett-gate-robustness/results/run.log` | 13 |
| `experiments/2026-11-21-p14-57-direction-aware-offer/results.md` | 2 |
| `experiments/2026-11-21-p15-35-synthetic-augmentation/results.md` | 1 |
| `experiments/2026-11-21-p15-35b-synthetic-on-top/results.md` | 1 |
| `experiments/2026-11-21-p15-37-multi-split/results.md` | 1 |
| `experiments/2026-11-21-p15-40-sqrt-n-check/results.md` | 1 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/results.md` | 2 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/results/iso-latency.json` | 2 |
| `experiments/2026-11-21-p3-13-streaming-crt-loop/results/results.json` | 2 |
| `experiments/2026-11-21-p5-35-external-prefix-score/results.md` | 1 |
| `experiments/2026-11-21-p6-10-overlap-check/results.md` | 1 |
| `experiments/2026-11-22-p11-28-bx3-headroom/results.md` | 2 |
| `experiments/2026-11-22-p14-59-ship-lo/results.md` | 1 |
| `experiments/2026-11-22-p15-36-budget-matched/results.md` | 1 |
| `experiments/2026-11-22-p15-41-more-seeds/results.md` | 1 |
| `experiments/2026-11-22-p4-21-lsl-replay/results.md` | 1 |
| `experiments/2026-11-22-p5-36-frame-order/results.md` | 1 |
| `experiments/2026-11-22-p5-36b-two-direction-lm/results.md` | 1 |
| `experiments/2026-11-22-p5-37-fixed-threshold/results.md` | 1 |
| `experiments/2026-11-23-f3-full-data-controls/results.md` | 1 |
| `experiments/2026-11-23-p15-43-c2-30min/results.md` | 1 |
| `experiments/2026-11-23-p15-45-c2-full-data/results.md` | 1 |
| `experiments/2026-11-23-p5-38-fast-direction-gate/results.md` | 1 |
| `experiments/2026-11-23-p5-38-fast-direction-gate/results/run.log` | 4 |
| `experiments/2026-11-24-b1-memory-state-gate/results.md` | 1 |
| `experiments/2026-11-24-p5-41-fast-builtin-direction-gate/results.md` | 1 |
| `experiments/2026-11-25-f3-small-data-falcon/results.md` | 1 |
| `experiments/2026-11-25-p15-56-signal-check-tracks/results.md` | 1 |
| `experiments/2026-11-25-p5-42-per-user-null/results.md` | 2 |
| `experiments/2026-11-25-pooled-guard-check/results.md` | 2 |
| `experiments/2026-11-28-training-speed-bench/audit.md` | 1 |

## Project records

Preserve historical entries. Use portable examples in new records and update actionable instructions when they are next maintained.

| Repository file | Matching lines |
| --- | ---: |
| `HANDOFF.md` | 60 |
| `wiki/log.md` | 12 |
| `wiki/questions/frontier-decoder-quality.md` | 1 |
| `wiki/questions/open-gaps.md` | 2 |
| `wiki/questions/roadmap-standard.md` | 11 |

## Tracker source and generated dashboard

Review the tracker entries at their source and regenerate the dashboard together. Both tracked representations contribute to the counts.

| Repository file | Matching lines |
| --- | ---: |
| `wiki/progress/index.html` | 36 |
| `wiki/progress/tracker.json` | 36 |
