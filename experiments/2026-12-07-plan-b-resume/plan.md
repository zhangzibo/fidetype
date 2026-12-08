# Generated checkpoint resume comparison

Prospective protocol, 2026-12-07. Plan B recorded a pause at step 372 for F/E-b12-s45. This check exercises the same E training and checkpoint code with generated inputs. It cannot establish the counterfactual trajectory of the historical run.

## Fixed comparison

Use Plan B's generated CPU fixture, including its two training sessions, tiny trunk and generated E source checkpoint. Keep the E arm, budget 12 and seed 45 fixed for every leg. Use a five-step learning rate schedule. Stop at update four using the runner's partial-run interface so its real `latest.pt` includes the model and optimizer. There is no evaluation. Use a fresh directory outside the checkout for each comparison.

1. Train control A through four updates in one process.
2. Train control B from the same source through four updates in a second process.
3. Place the runner's pause file before starting a third process. After update one, require the runner's pause exception and load its saved checkpoint on CPU. Verify step, loss count, optimizer moments and update counters.
4. Start a fourth process with newly constructed inputs and model. Clear the probe's own pause marker. The runner reloads the saved checkpoint and performs three more updates.

Load all three four-step checkpoints on CPU with `weights_only=True`. Compare every model tensor, AdamW slot, parameter group, counter and loss value, including the ordered loss window and pending loss block. Require identical structure, shapes, dtypes and discrete values. Reject nonfinite values, skipped steps or incomplete checkpoints.

## CPU gate

One CPU thread, both GPU masks set to `-1`. Require identical bits in both controls and the resumed run for every floating-point value, including the sign of zero. CI runs `test_check_resume.py`. For a local aggregate run use `python -IB check_resume.py --out <new-private-directory>` with the same caps.

## Prospective GPU gate

After protocol publication and review, use the GPU queue on an idle GPU with a separate approved entry, a ten-minute cap and the queue's normal hardware guards. Use the queue's GPU interpreter, a single CPU thread, and a new private output directory on the derived drive. The proposed payload arguments are `-IB check_resume.py --device cuda --out <new-private-directory>`, with the script path resolved from this folder. The ROCm build of PyTorch uses the `cuda` device API. The queue supervisor must stop all child processes on cancellation or timeout. An externally interrupted comparison is incomplete. Start any authorized replacement comparison in a new directory.

Run one comparison in the fixed order above. Use the same device, backend settings and input seeds for all legs. Record the revision, device, PyTorch and backend versions, wall time, step counts, all four reference losses and maximum differences. For each floating-point tensor use the maximum absolute difference across its entries. For each Python float, including each step loss, use its absolute difference. The resumed-to-A difference must be at most the B-to-A difference on **each** such value or tensor. One failure fails the comparison. Never pool the tolerance across tensors or steps. A passing CPU comparison and a passing GPU comparison are separate results.

Keep the generated checkpoint files in private scratch storage. Publish only the comparison settings, aggregate differences, pass/fail and a failing field when applicable.
