# Select a checkpoint and word-LM weight for each exposure

**A common tie policy still needs to be locked before any actual use.** This adapter implements the defined unique-winner path on generated candidate evidence. It fits the selection parameters from per-item measurements. Training weights, decoding the candidate library, generating assessment decisions and registering a study are separate steps.

The T12 trainer pools greedy phoneme edit counts across visible items and divides by the total reference phoneme count (denominator at least one). It retains the earliest strictly best epoch and stops after 20 consecutive epochs without improvement or at epoch 120. Equal epoch PER already has a historical rule. For that checkpoint, the word-LM grid is 0, 0.5, 1 and 2. The objective is the number of exact top-1 sentences on the same complete visible roster. If multiple weights share the maximum in either arm, the command exits 2 with `Pending selection` and empty stdout. It saves neither winner and emits no decisions or comparison. [Historical checkpoint selection](../2026-11-13-confirmatory-t12-v2/train_decoder.py) · [Grid and objective](../2026-11-13-confirmatory-t12-v2/config.json) · [Word-route evaluation](../2026-11-13-confirmatory-t12-v2/lm_tune.py)

For a synthetic exercise from the repository root:

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$script='experiments/2026-12-07-precision-transfer/fit_counterbalanced.py'
.venv\Scripts\python.exe -I -B $script library.json --packet-a a.json --evidence-a evidence-a --packet-b b.json --evidence-b evidence-b
```

Use the two packets from [selector preparation](selector-inputs.md). The common library JSON contains `training`, the digest of the common fitting-data, preprocessing, training-seed and budget manifest, and `epochs`, an array in training order starting at epoch 1. Each entry contains `checkpoint`, the checkpoint digest, and `artifacts`, a mapping from the four string keys `"0"`, `"0.5"`, `"1"`, `"2"` to the digests of the corresponding complete fitted pipelines. The library must cover both arms through their stopping points. The original run's single saved best checkpoint cannot stand in for the candidate library.

Each arm reads only paths constructed from its validated visible IDs and common candidate digests. The input layout under its evidence directory is `<item>/<candidate>.json`. Each record repeats the two digests as `item` and `candidate`. For checkpoints, include integer `edits` (greedy phoneme edit distance) and `phones` (reference length). For a complete pipeline, include Boolean `exact` (top-1 sentence equals the full reference). Only the chosen checkpoint's four word routes are read. Missing evidence is an input error. Never substitute a partial denominator. The curator must authenticate the measurements, artifacts, assignments and common training record and enforce separate access for the selectors. This paired command runs on the trusted curator side.

On success, capture stdout privately as the `selectors` object of the [paired decision producer](paired-decision-export.md). It contains ordered private roster IDs. Its common procedure digest binds the supplied library and training digest to the selection rules and stopping budget. Use the actual chosen artifacts for subsequent assessments and derive each selection setting from its selector manifest as described in the producer guide. A selector result by itself supplies no assessment outcomes.
