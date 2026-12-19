# GPU runner recovery inventory

Snapshot 2026-12-17 for [P2-27](../wiki/questions/roadmap-standard.md#p2-27-dry-run-resume-tests-in-a-new-process).
The [experiment rules](README.md) and [runner template](runner-template.md) require a generated CPU stop and a disk restart in a fresh interpreter. Compare the continuation and terminal outputs with a control.

**Coverage.** Each identified GPU runner with a stop and resume path has a fresh-process case below. No strict expected failures remain (P2-84: all seven cases fixed on 2026-12-18). Coverage alone does not establish equivalent recovery, GPU continuity or readiness for a live run. This is a source inventory. It does not report a new run of the entire suite.

Count the Python entry that owns the checkpoint or schedule. A launch script that only sets up a process and forwards arguments shares its target's row. Separate schedules, replay loops and wrappers that make resume decisions get their own evidence. The cases sample arms and stages. They do not exercise every configuration, driver, power setting or detached launch.

## Trainers and standalone entry points

Paths are relative to this directory unless they start with `../`. A bare test filename is beside its runner.

| Runner | Fresh-process test | Exercised boundary |
|---|---|---|
| `../src/fidetype/decoders/train.py` | `../tests/test_decoder_process_restart.py` | CLI step limit, saved config, dropout, AdamW and scheduler. Mean loss differs. |
| `../src/fidetype/decoders/train_sentence.py` | `../tests/test_decoder_process_restart.py` | Same CLI checks for the sentence model. Mean loss differs. |
| `2026-11-11-emg-toronto/train.py` | `../tests/test_toronto_trainer_restart.py` | Two-run schedule, patience and old checkpoints. Separate CPU dropout check. |
| `2026-11-13-confirmatory-t12/train_decoder.py` | `../tests/test_gru_trainer_restart.py` | Simulated updates, clean epoch stop. |
| `2026-11-13-confirmatory-t12-v2/train_decoder.py` | `../tests/test_gru_trainer_restart.py` | Epoch stop and saved configuration override. |
| `2026-11-13-m4-01-02-lookahead/train.py` | `../tests/test_gru_trainer_restart.py` | Epoch stop and interruption after mid-epoch publication. Checks lookahead draws. |
| `2026-11-14-m4-12-decoder-retrain/train.py` | `test_m412_resume.py` | Periodic and legacy checkpoints, validation interruption and stale history. |
| `2026-11-15-m4-13-long-train/train.py` | `test_train_resume.py` | Standalone trainer, deterministic and stochastic cases. New checkpoints hold the Torch RNG state. |
| `2026-11-16-p11-01-emg-decoder/train.py` | `test_p11_01.py` | Generic stage of the shared trainer. |
| `2026-11-23-t15-calibration-holdout/train_holdout.py` | `test_train_holdout.py` | Holdout fit. |
| `2026-11-24-a1-things-eeg2-image-gate/a1run.py` | `test_a1.py` | Dropout continuation and legacy warning. |
| `2026-12-08-willett-stable-head/runner.py` | `test_runner.py` | Fixture CLI, pause, checkpoint and terminal seal. |
| `2026-12-11-gaddy-emg-path/gpu_frontend.py` | `../tests/test_gaddy_frontend_restart.py` | Dry CLI, real CPU AdamW, dropout and masking. Pause after update 1, exit 3, continue through update 3. Compare best and last checkpoints, metrics and DONE. |
| `2026-12-11-multi-person-decoder/mpd.py` | `test_train_restart.py`, `test_broken_restart.py` | Tiny L cell through dry main, retry and terminal recovery. |

## E1, augmentation and schedules

| Runner | Fresh-process test | Exercised boundary |
|---|---|---|
| `2026-11-19-p15-08-e1-cross-body/run.py` | `test_e1.py`, `../tests/test_e1_adaptation_restart.py` | Text and adaptation grid. New adaptation checkpoints hold the skipped-loss count. The text stage still omits it. |
| `2026-11-20-p15-25-e1-same-lm/logits.py` | `../tests/test_e1_logits_restart.py` | Completed model outputs reused after one or two models. |
| `2026-11-20-p15-33-low-data-recipe/p33.py` | `test_p33.py` | Strong augmentation. |
| `2026-11-21-p15-35-synthetic-augmentation/p35.py` | `../tests/test_augmentation_process_restart.py` | Search, finite updates and skipped count. |
| `2026-11-21-p15-35b-synthetic-on-top/p35b.py` | `../tests/test_augmentation_process_restart.py` | On-top batch rule and skipped count. |
| `2026-11-22-p15-36-budget-matched/p36.py` | `../tests/test_augmentation_process_restart.py` | Budget transition and skipped count. |
| `2026-11-22-p15-41-more-seeds/p41.py` | `../tests/test_e1_schedule_restart.py` | Generated schedule results and block reuse. |
| `2026-11-23-p15-43-c2-30min/p43.py` | `../tests/test_e1_schedule_restart.py` | Schedule restart with generated results. |
| `2026-11-23-p15-45-c2-full-data/p45.py` | `../tests/test_e1_schedule_restart.py` | Schedule restart with generated results. |

## Replay, transfer and variant schedules

| Runner | Fresh-process test | Exercised boundary |
|---|---|---|
| `2026-11-23-e2-self-teaching-t15/e2.py` | `test_e2.py` | Frozen replay and word route initialization on resume. |
| `2026-11-23-f3-full-data-controls/f3.py` | `test_f3.py`, `test_f3_stage_resume.py` | Arm I pretraining, stage 1 selection and stage 2 deranged fit. |
| `2026-11-25-f3-small-data-falcon/f3s.py` | `test_f3s.py` | Target fit. |
| `2026-11-28-f3-emg-vs-scratch-seeds/emgseeds.py` | `test_emgseeds.py` | Plan B fit. |
| `2026-11-28-f3-same-user-pretraining/f3su.py` | `test_f3su.py` | Pretraining and target fit. |
| `2026-12-07-plan-b-resume/check_resume.py` | `test_check_resume.py` | The comparison driver spawns its own controls, pause and resume legs. |
| `2026-11-29-commit-guard-safety/cg.py` | `test_cg.py` | FB replay. |
| `2026-12-04-commit-guard-v2/cg2.py` | `../tests/test_cg2_process_restart.py` | Generated frozen replay through the replay loop. |
| `2026-11-28-training-speed-bench/bench.py` | `../tests/test_variant_process_restart.py` | Completed variant reuse and pending variant retry. |
| `2026-11-29-conv-speed-bench/bench.py` | `../tests/test_variant_process_restart.py` | Separate convolution schedule and saved controls. |
| `2026-11-28-training-speed-bench/bench_pageable.py` | `../tests/test_variant_process_restart.py` | Both pageable and `--async-pinned` dispatch. Even the control requires a new process after the reference variants. Fixed clock and simulated variants across all three bench scripts. |

## Defects, pins and exclusions

Keep the independent equality checks and strict expected failures. An unexpected pass needs review.

**P2-84 (2026-12-18).** All seven cases now pass without expected-failure markers. The pre-fix sources stay identifiable by the blob IDs below. New `latest.pt` files carry the missing value. A legacy checkpoint without it resumes as before and logs a warning. No historical result changes.

| Strict cases | Observable difference | Source identity at inspection | P2-84 status |
|---|---|---|---|
| 1 | M4-13 restores the checkpoint but stochastic continuation diverges. The deterministic case remains separate. | Frozen `train.py` blob `35a38050e1460cee063fc2415b63583b6dc93072`. | Fixed: `latest.pt` key `rng` (CPU and CUDA Torch RNG as bytes) restored on `--resume`. |
| 4 | One skipped loss before the stop becomes zero in the resumed result. Ordinary updates still have separate passing checks. | Pinned E1 `97ebd01202a383035f7e8c8f293801bcaafac172`, P15-35 `7f6115203f209467d36e87141e1f3d3ba27ef7bb`, P15-35b `4d39f15d8cf843dd2bafbfbebceacd944d00fdcc`, P15-36 `cb6e46f3186abc1d1698a3a1516ef60427ea953d`. | Fixed: `latest.pt` key `skipped` in E1 `run.py` (`train_run` only), `p35.py`, its copy `p35_lib.py` and `p35b.py`. P15-36 uses the `p35b.py` loop, so `p36.py` is unchanged. |
| 2 | Both SDK decoders restart the epoch loss sum and count at zero. The per-batch losses, model, optimizer, scheduler and RNG match. | The two SDK trainers above. The tests preserve the cumulative metric comparison. | Fixed after the [preprint 1 audit](2026-12-13-preprint1-lm-share-audit/freeze.json) ended: full checkpoints hold `running` (loss sum and count), restored on a mid-epoch resume; a legacy checkpoint logs a warning. |

The blob IDs identify the inspected sources. See the [roadmap record](../wiki/questions/roadmap-standard.md#p2-27-dry-run-resume-tests-in-a-new-process) for freeze history. P15-35b imports `p35_lib.py`, a copy with the same blob as P15-35. P15-36 reuses P15-35b. The later schedules reuse that training chain. A schedule check cannot establish counter recovery inside a reused fit. Legacy Toronto and A1 checkpoints can lack dropout RNG state. Their warnings do not reconstruct missing state.

- M1b and M1c delegate to `train`. M1-15 delegates to `train_sentence`. The async and seed queues delegate through launch scripts. Toronto, lookahead, M4-12 and M4-13 PowerShell wrappers dispatch to the named trainers. Detached shell and queue management are outside these CPU tests.
- [T12 stage 2](2026-11-23-e2-self-teaching-t15/t12_stage2_wrapper.py) pins trainer blob `6d3251706142ede343786943fcb7c73483ec33dc`. Its adapter requires a fresh output directory and offers no resume CLI. The current T12 v2 test does not certify that snapshot.
- CPU-only jobs such as the self-improvement pilot base fit, Gaddy CPU front end, per-person layer and MPD T15 control have separate contracts. The inventory also excludes inference-only readers of completed checkpoints.
- When adding a runner, check the launcher target, disk state owner and stop code. Add the generated process test and update the matching row. Run each experiment's tests separately to isolate local module names.
