# Shipped M4-13 offer gate on synthetic non-target segments

On the registered bank, the shipped gate suppressed every ungated offer on rest and other-movement segments. It retained 287 of 299 offers on other-modality segments. Both arms committed on the same single other-modality segment. The scorer checked the commit's text and extent and the candidates of every retained offer in memory.

Each row covers 300 paired segments. Rate cells show count, percent and two-sided exact 95% Clopper–Pearson interval in percent. The commit column applies to both arms.

| Kind | Commits, both arms | Ungated offers | Shipped offers | Offers retained / suppressed |
|---|---:|---:|---:|---:|
| Rest | 0, 0% [0, 1.22] | 300, 100% [98.78, 100] | 0, 0% [0, 1.22] | 0 / 300 |
| Other movement | 0, 0% [0, 1.22] | 300, 100% [98.78, 100] | 0, 0% [0, 1.22] | 0 / 300 |
| Other modality | 1, 0.33% [0.01, 1.84] | 299, 99.67% [98.16, 99.99] | 287, 95.67% [92.70, 97.67] | 287 / 12 |

Both arms passed the registered commit rule in each kind. The one-sided 95% upper bounds were 0.994% for rest and other movement and 1.571% for other modality, each below 5%. Offers have no pass threshold. These results describe synthetic decoder outputs conditional on the 701-template bank. Real-world interruption rates and target-input usefulness require separate evidence.

The ungated guard was `tcfg-1016759f08a3f9a1`. The shipped arm had the same config plus `ogate-0d7abf6ff3a18122` (coherence threshold 0.1869751254594959). Both arms were measured afresh. A separate read-only recount checked all 900 paired ordinals, all 12 rate estimates and their two-sided intervals, and all six one-sided commit decisions against the private checkpoint. [Aggregate results and provenance hashes](results.json)

## Reproduction

Run from the repository root with the local M4-13 assets under `<bci-data>/pretrained`. The script reads the canonical `derived/m4-13/logprobs-m4-13-long0-val_eval.npz`, its decode metadata and the session roster. It verifies the release files and both guard IDs. It then regenerates the registered bank from 701 templates and checks its complete digest before either arm scores a segment. This run used Python 3.12.16 and NumPy 2.5.4.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$dataRoot = Join-Path $env:USERPROFILE 'bci-data'
$releaseDir = Join-Path $dataRoot 'pretrained'
$study = 'experiments/2026-12-07-p5-60-gated-nontarget'
.venv\Scripts\python.exe -I -B "$study/replay_registered.py" --execute-reviewed --data-root $dataRoot --model-dir $releaseDir
```

The command prints the aggregate JSON on success. The private checkpoint at `<bci-data>/derived/p5-60/pairs.sqlite` binds each pair of action codes to the software, guards and segment bank. Run the same command to resume after interruption.

The package manifest changed after registration. The launcher reads the package source from Git revision `867b9e2538e6f668c2a393802ef8309d5625a714` into a temporary directory and runs the registered scorer with that package. The released weights, three text-decoder assets and saved guard are loaded locally with verification enabled and downloads disabled. [Registration](plan.md) · [Scorer](score.py) · [Launcher](replay_registered.py)

All four registered scorer tests passed against the registration package. Running those tests against the later checkout exercised the manifest pin: the normal-entry test refused the changed release manifest. A second invocation of the registered launcher resumed the completed checkpoint and reproduced `results.json` byte for byte.

**Independent review, 2026-12-12: pass.** A fresh read-only reviewer verified both guard IDs, the bank and software digests, all 900 paired ordinals, the offer transitions, the intervals and the commit verdicts. The reviewer also checked offline asset loading and exercised pair admission and retry on CPU.
