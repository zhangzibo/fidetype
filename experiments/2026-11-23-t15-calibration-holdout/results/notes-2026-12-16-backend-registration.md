# Local GRU backend registration review

2026-12-16 · [P15-80, gap 287](../../../wiki/questions/roadmap-standard.md#p15-80-t15-calibration-hold-out-retrain-gru-backend-amendment) · Reviewed at `f22fb254`

**Decision already registered.** [Amendment 2](../amendment-2.md) selects the hybrid GRU, original synchronous M4-13 feed, fp32 and cuDNN disabled for the local retrain. This meets the backend registration criterion. This review records evidence only. It does not amend the recipe, admit a run or report a hold-out result.

## Order of evidence

| Commit | Evidence available at that point |
|---|---|
| `29c1dc96`, Nov 23 | The [plan](../plan.md#order-and-outputs) requires the wrapper, downstream scripts, CPU tests and tune-only smoke before training. [Amendment 1](../amendment-1.md) later changed the split. |
| `14287017`, `e3bb6607`, Nov 29 | [Runs 2 and 3](../../2026-11-28-training-speed-bench/README.md) measured synchronous hybrid. In quiet run 3 native took 1.248 s/step and hybrid 0.734 (1.70×). Hybrid had zero non-finite losses and maximum relative window difference 1.6e-6. Fused took 0.674 s/step and uses a different backward path. |
| `7ac0cce9`, Dec 2 | In the [300-step comparison](../../2026-11-28-training-speed-bench/results/nosync2/results.json), G_hybrid_sync passed the curve check with zero non-finite losses and median 0.781 s/step. H2_hybrid_nosync_fixed had 287 non-finite losses in 300 steps. The [hybrid check](../../2026-11-28-training-speed-bench/results/nosync2/grad_checks.json) reports zero relative output error and maximum relative gradient error 6.765584998902341e-07 over 29 gradients. |
| `a7cc7da7`, Dec 6, 20:12:04 PST | Amendment 2 committed the choice before the training wrapper existed in the repository. |
| `a5786073`, Dec 7, 09:46:28 PST | The first committed [wrapper](../train_holdout.py) already selected hybrid. The amendment is its Git ancestor. The [study record](../../../wiki/questions/roadmap-standard.md#p15-48-t15-calibration-hold-out-retrain) still lists the real tune-only smoke, admission and training as outstanding. |

## Implementation trace

- `load_backend` imports the [bench](../../2026-11-28-training-speed-bench/bench.py) trainer and `set_gru_mode`. The wrapper checks ROCm, fp32, cuDNN off, 115,000 steps, batch 64, seed 0 and the bucket sampler. Its replacement for `patch_model` calls the original patch first, then selects `hybrid`. The selector binds `hybrid_gru_forward` on each existing GRU. No fused backward or asynchronous feed is selected.
- The [M4-13 trainer](../../2026-11-15-m4-13-long-train/train.py) calls the patch before restoring model and optimizer state on resume. Its training step still calls synchronous `collate` and reads the loss each step. The wrapper delegates batch selection to the original sampler and keeps the same trainer entry for fresh and resumed runs.
- The wrapper verifies the amended split, filters training keys and uses `derived/t15-calho/runs/m4-13-calho-s0`. It tracks the cumulative 60-hour cap, checks validation PER at one quarter of the budget and requires the final checkpoint at step 115,000.

Six generated CPU cases in [test_train_holdout.py](../test_train_holdout.py) passed on Dec 16. The selector was `-k "normal_entry or altered_split or broken_run_is_terminal or cumulative_cap_before_backend or loss_streak"`. These fixtures substitute the backend and check wrapper behavior, including patch order. Numerical evidence comes from the earlier bench. Neither the fixtures nor the short bench establish full-run duration or convergence.
