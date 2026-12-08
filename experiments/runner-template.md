# Stop and resume test for a new GPU runner

Fill in the runner command, generated fixture, pause request, checkpoint path and expected terminal result in the experiment's test. Run all three legs on CPU with `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` and `OMP_NUM_THREADS=1`.

| Leg | Action | Evidence to check |
|---|---|---|
| Control | Start the runner on generated inputs in an empty scratch directory. Let it finish. | Terminal status, update count and final outputs. |
| Stop | Start the same fixture and seed in a second directory. Request a pause or stop after at least one update and wait for the process to exit. | The expected stop status and a readable checkpoint at an intermediate update. |
| Resume | Clear the fixture's stop request as the launcher would. Start a fresh interpreter with the runner's normal resume arguments and the second directory. | The runner restores its state from disk, performs only the remaining updates and reaches the same terminal result as the control. |

Compare the state the runner needs, such as model and optimizer state, guard decisions or a replay ledger. Check the update sequence for gaps and duplicates. Specify any timing fields excluded from equality. The [holdout trainer test](2026-11-23-t15-calibration-holdout/test_train_holdout.py) uses spawned interpreters and compares every final checkpoint field except elapsed training time.
