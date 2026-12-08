# Admission and recovery

The published plan fixes the comparisons, order of attempts, controls and 45-hour ceiling. The production entry in the normal GPU queue is disabled. Enabling it requires independent code and admission review, a real allocation and verified private inputs. Run only through the normal queue.

### Private CPU preflight

Obtain an independent inventory of SHA-256 digests for the original Willett session files and both historical step-30,000 checkpoints. Verify checkpoint provenance against the original producing runs. A digest computed only from the candidate checkpoint provides no independent identification. If the originals or independent pins are unavailable, leave admission pending.

Prepare a private JSON object with `session_sha256` mapping each original session directory basename to the SHA-256 of its `sentences.mat`, and `checkpoint_sha256` mapping `p11-01-emg-decoder/train/generic/best.pt` and `p15-50/pretrain-I/final.pt` to their recorded SHA-256 digests. Keep this file outside the repository. The preparation command requires a CPU Python with NumPy, PyTorch and SciPy. Set both device masks to -1 and OMP_NUM_THREADS to 1.

```powershell
python -IB experiments/2026-12-08-willett-stable-head/prepare_inputs.py --trusted-pins <private-pins.json>
```

Preflight reads the retained original source and cache under the standard local data root. It reconstructs each row with the historical reader, checks its identity, target, signal, offsets and normalization, reproduces the ordered split and checks registered counts, source steps and vocabulary. It writes only the verified private receipt under `derived/p15-62-admission/inputs.json`. The queue worker rechecks all file hashes, source steps and split identities before fitting and on resume. Treat reviewed inputs and the receipt as immutable for the run.

### Execution

The queue uses the output directory `derived/p15-62`. The foreground process holds the single-writer lock and supervises the fitting and scoring subprocess. Its deadline starts before input verification. A hard cap terminates that subprocess, retains the last saved checkpoint and publishes attained counts. On an orderly stop the clock charges elapsed wall time and excludes time spent paused. After an unclean supervisory exit it conservatively charges the interval since the last opening, including unverified downtime. A backwards clock refuses recovery. This may end admission early.

Create the queue's pause file to request a checkpoint at the next step. Use the normal queue requeue procedure after a clean pause. Each attempt stores model, optimizer, step, skipped steps and its last 100 losses. Batch, augmentation and dropout RNGs are derived from attempt seed and step. Checkpoints are private and retained for every attempt. A sealed selection precedes evaluation. `summary.json` reports aggregate CER, intervals, controls, stability counts and terminal disposition. Within-seed paired bootstrap uses private edit counts, never published per sentence. A failed worker writes a diagnostic type and a terminal FAILED marker. Investigate a fault before authorizing further work.

### Generated CPU verification

The loader decodes the exact bytes it hashes for each private artifact. Replacing a cache pathname after verification cannot substitute a different split or checkpoint. At the hard deadline the supervisor can publish saved cohort results and counts from durable item scores. A cohort whose statistics did not finish remains incomplete. Reporting after the deadline never starts another bootstrap.

With both masks set to -1 and OMP_NUM_THREADS=1, run `python -IB -m pytest -q experiments/2026-12-08-willett-stable-head/test_runner.py`. The test constructs disposable originals, checkpoint tensors and private-format caches, invokes the runner in fresh interpreters, and compares a resumed checkpoint with an uninterrupted fit. The fixture uses a smaller trunk, 100 steps and two seeds. Only the queue's registered mode uses the full recipe and roster.

