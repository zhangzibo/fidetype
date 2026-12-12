# P19-09 step 3 results: GPU front end F1g on Gaddy silent EMG

Pre-registration: [preregistration-step3.md](preregistration-step3.md). Its SHA-256 `cadb2a138b299b360347a3cafb6cd3e2a2eb4d910051e8d255b78ebd813141ec` was checked on 2026-12-11 before any CPU stage, and every stage of `run_step3.py` checks it again. The file is not changed. Plan: [plan.md](plan.md). One speaker: every statement below is for this one speaker and this split.

**Status (2026-12-11, 23:57).** The GPU training and the CPU dev stage are done. The adapter review (section 3 of the pre-registration) gave "fix first". The fixes are made, and the tests and a smoke run pass (section 6). The test split is **not scored yet**. It runs once, after the frozen files are committed.

## 1. What was built (our own code, Apache-2.0)

| Part | Files | What it does |
|---|---|---|
| Adapter and CPU stages | [run_step3.py](run_step3.py) | `ModelG` loads F1g `best.pt` (weights, sessions, model config, training normalisation statistics) behind the `run_pipeline.Model` interface. Dev stage, smoke stage and test stage reuse the step-2 code of [run_pipeline.py](run_pipeline.py) (B0 decoder, step-2 grid, guard risk, metrics, bootstrap, Clopper-Pearson bounds, no-brain audit). Changed against step 2: the guard rule of section 3 (`fit_tau`, `decide`, `check_tau`), the C1 margin 0.05, the floor-failure and no-commit report, the frozen-code check, the run-once lock, and new output folders. `run_pipeline.py` is not changed |
| Unit tests | [test_run_step3.py](test_run_step3.py) | 20 CPU tests, synthetic data: `ModelG` equals the network output; short and empty input; a wrong checkpoint is refused; never commit at risk 1.0 (also through `run_one` with a stub decoder); `tau` rule and floor failure; `tau` None exactly on a floor failure; C1 margin; C5 floor-failure and no-commit report; frozen check (epoch, `best.pt`, pre-registration and code SHA-256); code tree hash; `freeze-code` keeps every selected value; the run-once lock (refuse, resume only with equal hashes, written before any decode); refusal without the pre-registration hash; refusal when a GPU is visible. Result: **20 passed** |

## 2. Training (GPU job, pre-registered budget)

| Measure | Value |
|---|---|
| Epochs / planned | 50 / 50, not capped |
| GPU time (counted) | 0.589 h of the 5.5 h cap |
| Selected epoch (lowest dev greedy PER) | 43 |
| Dev greedy PER at epoch 43 (GPU, batched) | 0.3693 |
| Dev greedy PER, time-shuffled input (GPU, epoch 43) | 1.0072 |
| Dev blank share at epoch 43 | 0.4149 |
| `best.pt` SHA-256 | `ef54725b8938d8c8ed438546d0f6f3e0196a321efdef8011c60d871c4718625b` |

The dev PER is below the expected range 0.40-0.60 (section 5 of the pre-registration). Dev is not clean (pre-registration section 1). Only test numbers count as results.

## 3. Dev selection (frozen before the test run; [results/step3/dev-selection.json](results/step3/dev-selection.json))

CPU, 1 thread. Dev greedy PER with the adapter (one recording at a time): **0.3694** (199 items). The GPU value was 0.3693. The difference is in the 4th decimal (CPU against GPU kernels, batch against single recording).

| lm_weight | word_bonus | dev WER | dev CER |
|---|---|---|---|
| 0.5 | 0.0 | 0.6859 | 0.409 |
| 0.5 | 3.0 | 0.687 | 0.4091 |
| 1.0 | 0.0 | 0.6859 | 0.4091 |
| 1.0 | 3.0 | 0.6867 | 0.4085 |
| **2.0** | **0.0** | **0.6849** | 0.4102 |
| 2.0 | 3.0 | 0.6851 | 0.41 |

Selected: lm_weight 2.0, word_bonus 0.0 (lowest dev WER).

Guard (section 3 rule):

| Measure | Value |
|---|---|
| Dev recordings with a non-empty text | 199 of 200 |
| Of these, risk below 1.0 | 197 |
| `tau` | **0.4411764705882353** (no floor failure) |
| Dev commits | 40 of 200 (coverage 0.2) |
| Exact sentence commits | 1 of 40 (sentence precision 0.025; CP one-sided 95 % lower bound 0.0013; wrong-commit rate upper bound 0.9987) |
| Committed-word precision | 0.4779 (lower bound 0.4426; 565 committed words) |
| Dev risk quantiles (10, 25, 50, 75, 90 %) | 0.377, 0.4857, 0.6, 0.6733, 0.7565 |

The step-3 rule is not degenerate on dev: `tau` is below 1.0, and the 20 % floor is met exactly.

**Frozen code hashes (added after the dev freeze).** The dev stage wrote `frozen.json` at 23:47:30 without code hashes. After the adapter review (finding M2), `--stage freeze-code` added the field `code_sha256` at 23:55:09: the SHA-256 of `run_step3.py` and `run_pipeline.py`, and a tree hash of `src/fidetype/trust/` and of `src/fidetype/pretrained/textdec.py`. The field `code_sha256_added` records this. It was added **before any test read and without a dev rerun**. Every selected value (B0 setting, `tau`, flags) is unchanged; a script compared the old and new file. A copy of `frozen.json` is in [results/step3/frozen.json](results/step3/frozen.json) (no sentence text). The test stage refuses to run when any of these hashes, the `best.pt` hash or the pre-registration hash differ.

**References with digits and empty references.** Dev: 1 of 200 recordings has an empty reference text (no phoneme target; it is not in the 199 PER items). 2 dev references contain digits; both have a phoneme target. Test: 1 of 99 recordings has an empty reference text (98 PER items, 99 WER items). No test reference contains a digit. In the WER sum, an empty reference adds 0 reference words, and every word of its hypothesis counts as an insertion (step-2 code, unchanged).

## 4. Test results (pre-registered measures)

**Not run yet.** These fields stay empty until the one test run:

| Measure | Criterion | Value |
|---|---|---|
| Test greedy PER, real / time-shuffled, CI of (shuffled - real) | C1 (CI lower bound > 0.05) | pending |
| Test WER and its 95 % CI | C2 (WER < 1.0 and upper bound < 1.0) | pending |
| Audit `lm_share` | C3 (< 0.25) | pending |
| WITHHOLD rate on `zeroed` and `noise` | C4 (>= 0.95 each) | pending |
| Commits, wrong commits, sentence precision with its CP 95 % bound, floor failure (with no commit: precision None and `no_commits` true) | C5 (reported) | pending |
| Audit verdict | reported | pending |

## 5. Exploratory notes (not results)

- Smoke runs (6 dev recordings, placeholder settings lm_weight 1.0, word_bonus 3.0, tau 0.5; scratch folder only, with a lock of their own): the full test-stage code path ran without an error, before the review fixes (128 s) and after them (101 s, same numbers). Decode: about 4 s per recording on 1 thread. The numbers from 6 items mean nothing and are not reported.
- Run time: one dev grid setting took 1,003-1,197 s for 200 recordings on 1 thread (step 2 took about 14 s per setting with 8 threads and a weaker front end). Estimate for the test stage: about 99 x 8 decodes x 4 s = about 55 min. It must run detached.

## 6. Deviations and process notes

There are five deviations or process notes:

1. **Weights path.** The brief named `<bci-data>/derived/2026-12-11-gaddy-emg-path/gpu-f1g/best.pt`. `gpu_frontend.py` writes the weights to `<bci-data>/runs/gaddy-emg-f1g/best.pt` (config `run`), as its docstring says. The adapter reads that file. Not a change of plan.
2. **Review order.** Section 3 says the adapter gets its own review before it runs. The dev stage and the first smoke stage ran **before** that review. Both use dev data only. The review gave "fix first" and found no error that changes a number. The fixes (run-once lock, frozen code hashes, `tau`/floor-failure assertion, no-commit flag, more tests) do not change the dev decode, the B0 selection or `tau`. So the dev stage was not run again. The code hashes were added to `frozen.json` afterwards (section 3). The test stage runs only after the fixes and after the commit of the frozen files.
3. **Threads.** Step 2 ran with 4-8 threads. Step 3 runs with 1 thread (`OMP_NUM_THREADS=1`, brief rule). This changes only the run time.
4. **Lexicon file.** The lexicon (CMUdict plus the training G2P words) is written to `step3-test/` and not to the shared `derived/gaddy-emg/lm/` folder. The content is built by the same step-2 function.
5. **Guard rule detail.** `fit_tau` counts commits over all 200 dev recordings (empty text and risk 1.0 count as withheld), as section 3 says ("at least 20 % of the 200 dev recordings").

## 7. Files and privacy

- Repo (counts and scores only, no sentence text, no weights): `run_step3.py`, `test_run_step3.py`, `results/step3/dev-selection.json`, `results/step3/frozen.json` (copy), this file. The test stage adds `results/step3/test-started.json`, `test-results.partial.json`, `test-results.json`, `audit-report-test.json` and `audit-table-test.txt`.
- Local only, in `<bci-data>/derived/2026-12-11-gaddy-emg-path/step3-test/`: `frozen.json` (the file the test stage reads), `frozen.before-code-hashes.json`, `rows-dev.jsonl` (sentence text), `pipeline.log`, `dev-stage.out`, `smoke-stage.out`, `smoke-stage-2.out`, `smoke/`, the lexicon file. Weights: `<bci-data>/runs/gaddy-emg-f1g/{best,ckpt}.pt`.

## 8. Rerun and the test command

PowerShell, repo root:
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; $env:OMP_NUM_THREADS="1"
C:\venvs\fidetype-rocm\Scripts\python.exe -I -m pytest -q -p no:cacheprovider experiments\2026-12-11-gaddy-emg-path\test_run_step3.py
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_step3.py --stage dev
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\run_step3.py --stage freeze-code   # only for a frozen.json without code hashes
# after the frozen files are committed, once only (about 55 min; detached):
Start-Process -WindowStyle Hidden -FilePath C:\venvs\fidetype-rocm\Scripts\python.exe `
  -ArgumentList '-I','experiments\2026-12-11-gaddy-emg-path\run_step3.py','--stage','test' `
  -RedirectStandardOutput D:\bci-data\derived\2026-12-11-gaddy-emg-path\step3-test\test-stage.out `
  -RedirectStandardError D:\bci-data\derived\2026-12-11-gaddy-emg-path\step3-test\test-stage.err
```
Check: `Get-Content D:\bci-data\derived\2026-12-11-gaddy-emg-path\step3-test\pipeline.log -Tail 5`. Done when `results/step3/test-results.json` exists. The pre-audit metrics are in `results/step3/test-results.partial.json` about 10 min after the start.

Run-once lock: before any test decode, the stage writes `results/step3/test-started.json` (start time, SHA-256 of `frozen.json`, SHA-256 of `run_step3.py`, `run_pipeline.py` and `gpu_frontend.py`). A second start is refused. After a crash only, start again with `--resume-after-crash` added to the argument list. It runs only when every recorded hash still matches, and it adds the resume time to the lock. It decodes from the beginning (no partial state is reused). Stop: end the python process. Report any crash and resume as a deviation.
