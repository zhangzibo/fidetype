# M4-12 checkpoint resume review

**Final verdict: PASS.** Both findings below are closed on `train.py` blob `343c5dd8173fd6f573791677453f1979b842c02a` and `test_m412_resume.py` blob `abfacbd65316a71438585fbe6573c67e8408dcf1`.

- Restoring the step-1 periodic checkpoint after validations at steps 2 and 4 made the real resume entry exit with code 1. Every run file retained its pre-attempt SHA-256 digest, including the validation history and best checkpoint.
- After a valid step-1 restart, the logged step-4 mean training loss matched the uninterrupted control exactly. The checkpoint retained one observation at interruption and reset the sum and count after logging.

The focused regression passed in deterministic and stochastic modes on generated inputs in fresh CPU processes (2 passed). The unaffected compatibility and pilot import checks carry forward from the original review.

## Original review

**Verdict: changes requested.** Reviewed working-tree Git blobs `7305ce372aff530cda898406738cf6fe02ddb0c9` (train.py) and `8f5f9ef97433fceb6bb97701bafce35c86b1b17b` (test_m412_resume.py) against `af0b63f18a688504cf3ca76ebebea77298023ee1`.

- **Medium — stale periodic checkpoint duplicates validation history.** A timed checkpoint contains `validation=None`. The history check at train.py line 315 only handles checkpoints that omit the key. On generated inputs I saved the step-1 periodic checkpoint, completed steps 2–4, restored that checkpoint alone and ran the real entry point with `--resume`. It exited successfully and changed the validation steps from `[2, 4]` to `[2, 4, 2, 4]`. Apply the ahead-of-checkpoint check to periodic checkpoints before training or publishing a best model. Cover the case alongside the stale validation-checkpoint test.
- **Low — the first logged training-loss mean after restart uses a shorter window.** A step-1 interruption in a four-step logging window changed the reported step-4 mean from 10.4086 to 10.6733. The final model, optimizer and Torch RNG matched exactly. This existing diagnostic limitation comes from reinitializing the window sum and count on startup. Preserve them if the logged loss curve must also reproduce.

Checks used generated inputs, fresh spawned processes and a single CPU thread. A genuine pre-change checkpoint resumed with the same model and optimizer as the old writer's own restart. Historical checkpoints lack the Torch RNG needed to reproduce an uninterrupted stochastic run. The pilot's import paths resolve its trainer and t15 module to M4-13 and its train_decoder module to T12 v2. Checked resolution without importing the pilot. GPU continuity was outside the review.
