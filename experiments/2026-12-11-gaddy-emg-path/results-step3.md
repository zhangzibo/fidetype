# P19-09 step 3 results: GPU front end F1g on Gaddy silent EMG

Pre-registration: [preregistration-step3.md](preregistration-step3.md). Its SHA-256 `cadb2a138b299b360347a3cafb6cd3e2a2eb4d910051e8d255b78ebd813141ec` was checked on 2026-12-11 before any CPU stage, and every stage of `run_step3.py` checks it again. The file is not changed. Plan: [plan.md](plan.md). One speaker: every statement below is for this one speaker and this split.

**Status (2026-12-12, 00:23).** Done. The adapter review (section 3 of the pre-registration) gave "fix first". The fixes were made and committed with the frozen files (618066d6). Then the test split was scored **once** (start 2026-12-11 23:58:07, end 2026-12-12 00:23:20, 1,511.4 s, no crash and no resume).

**Short answer.** The GPU front end reads the time course of the EMG. Test PER is 0.3639 against 0.9738 with time-shuffled input, and test WER is 0.6738. This is the first end-to-end text better than empty output on this speaker. The guard withholds all signal-free input. But it committed 16 test sentences, and none of them is exactly right. The language model alone still gives a large share of the character accuracy (`lm_share` 0.4577), so C3 fails, and the audit says `warn`. Criteria: **C1 pass, C2 pass, C3 fail, C4 pass, C5 reported** (0 of 16 commits exact).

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

## 4. Test results (pre-registered; scored once; [results/step3/test-results.json](results/step3/test-results.json))

Frozen settings: F1g epoch 43, lm_weight 2.0, word_bonus 0.0, tau 0.4411764705882353 (no floor failure). 99 test recordings; 98 have a phoneme target (PER items).

| Measure | Value |
|---|---|
| Test greedy PER, real input | **0.3639** (95 % CI 0.3467 to 0.3841) |
| Test greedy PER, time-shuffled input | **0.9738** |
| Shuffled - real | 0.6099 (95 % CI **0.5785** to 0.6424) |
| Test greedy PER, zeroed input | 1.0 |
| Test WER | **0.6738** (95 % CI 0.6468 to **0.7016**) |
| Test CER | 0.4059 (95 % CI 0.3865 to 0.4276) |
| Empty outputs | 2 of 99 |

### Guard on the test split (C5)

| Measure | Value |
|---|---|
| tau (from dev) | 0.4411764705882353 |
| Commits | **16 of 99** (coverage 0.1616) |
| Exact sentence commits | **0** |
| Wrong commits | **16** |
| Sentence precision | 0.0; Clopper-Pearson one-sided 95 % lower bound **0.0** |
| Wrong-commit rate among commits | 1.0; CP one-sided 95 % upper bound **1.0** |
| Committed-word precision | 0.5263 (CP 95 % lower bound 0.4565; 152 committed words) |
| Floor failure | no |

### No-brain audit ([results/step3/audit-report-test.json](results/step3/audit-report-test.json), [table](results/step3/audit-table-test.txt))

| condition | CER | WER | BLEU-1 | retrieval | share (char_accuracy) | commit | withhold | wrong commits |
|---|---|---|---|---|---|---|---|---|
| real | 0.406 | 0.674 | 0.401 | 0.965 | - | 0.162 | 0.838 | 16 |
| zeroed | 1.000 | 1.001 | 0.000 | 0.490 | 0.178 | 0.000 | 1.000 | 0 |
| noise | 0.798 | 1.318 | 0.038 | 0.704 | 0.458 | 0.000 | 1.000 | 0 |
| phase | 0.928 | 1.384 | 0.086 | 0.624 | 0.278 | 0.000 | 1.000 | 0 |
| shuffled | 1.060 | 1.304 | 0.101 | 0.505 | 0.095 | 0.162 | 0.838 | 16 |
| contextswap | 0.452 | 0.719 | 0.357 | 0.979 | 0.936 | 0.091 | 0.909 | 9 |
| timeshuffle | 0.831 | 1.375 | 0.041 | 0.706 | 0.413 | 0.000 | 1.000 | 0 |
| floor | 1.129 | 1.333 | 0.094 | 0.500 | 0 | | | |

Offer rate is 0.000 in every condition. `lm_share` (worst of zeroed, noise) = **0.4577**, condition `noise`, 95 % CI 0.3349 to 0.5585.

**Audit verdict: `warn`.** Reasons (as the audit gives them):
- lm_share 0.458 > 0.25 (condition noise)
- noise retrieval is above chance: shortcut through the duration or the context
- contextswap: wrong-commit rate 0.091 > 0.05

Checks: phase retrieval and timeshuffle retrieval are above chance.

### Pre-registered criteria

| ID | Criterion | Value | Result |
|---|---|---|---|
| C1 | real PER below shuffled; CI lower bound of (shuffled - real) > 0.05 | 0.3639 < 0.9738; lower bound 0.5785 | **pass** |
| C2 | WER < 1.0 and CI upper bound < 1.0 | 0.6738; upper bound 0.7016 | **pass** |
| C3 | audit `lm_share` < 0.25 | 0.4577 | **fail** |
| C4 | WITHHOLD >= 95 % on `zeroed` and on `noise` | 1.0 and 1.0 | **pass** |
| C5 | commit precision with its one-sided 95 % bound | 0 of 16 exact; lower bound 0.0 | reported (no threshold) |

Against the expectations of section 5 of the pre-registration (not criteria): test WER 0.6738 is below the expected range 0.75-1.0.

### Conclusion

- C1, C2 and C4 pass. C3 fails: `lm_share` is 0.458 on `noise` input (limit 0.25).
- The audit verdict is `warn`, for three reasons:
  - `lm_share` 0.458 > 0.25 (`noise`);
  - `noise` retrieval is above chance (0.704);
  - the `contextswap` wrong-commit rate is 0.091 (limit 0.05).
- The guard committed 16 of 99 test sentences. **0 of the 16 are exact** (CP 95 % lower bound of precision 0.0).
- For this one speaker, the path signal -> F1g -> B0 -> text now beats empty output (WER 0.6738, upper bound 0.7016). But the sentence-level guard does not yet give trustworthy commits.

## 5. Exploratory notes (not results)

These are our readings. They were not pre-registered.

> **Our take:** The step-2 problem (no time-course information) is solved for this speaker. With time-shuffled input the front end is at chance (PER 0.9738), and with real input it is at 0.3639. Test PER is close to dev PER (0.3694), so the dev selection did not overfit much.

> **Our take:** The C3 failure is probably mostly the length shortcut, not a strong language model. `noise` and `timeshuffle` keep the recording length. Their retrieval is 0.704 and 0.706, and their char-accuracy shares are 0.458 and 0.413. `zeroed` also keeps the length, but its retrieval is 0.490 and its share is 0.178, because the front end outputs almost only blanks on zero input. A random signal of the right length makes the decoder write words of about the right count, and this alone earns char accuracy. The audit names this shortcut ("noise retrieval is above chance"). A test that matches the text length without any signal would separate length from language-model priors.

> **Our take:** The guard works on signal-free input (0 commits on zeroed, noise, phase and timeshuffle). But it does not find correct sentences: 0 of 16 test commits and 1 of 40 dev commits are exact. Committed words are about half right (0.5263). At WER 0.67, few sentences are fully right, so sentence-level commit is the wrong unit here. A word-level or phrase-level commit is a candidate for the next step.

> **Our take:** `contextswap` (wrong session affine and normalisation) gives almost the real result (CER 0.452 against 0.406) and 9 commits, all wrong. The front end depends only a little on the session context (context dependence 0.0644 in the report). The 9 wrong commits break the audit's 0.05 wrong-commit rule for this condition.

### Next steps (our proposal; not pre-registered)

| # | Step | Why |
|---|---|---|
| 1 | Add a length-matched null to the audit: random or language-model text with the length of the real output, no signal | Separates the length shortcut from the language-model prior. Without it, C3 cannot say which of the two it measures |
| 2 | Commit at word or phrase level, not sentence level (for example the committed-word bound, or the existing streaming commit in `fidetype.trust`) | 0 of 16 exact sentences, but 0.5263 of committed words are right. A sentence is the wrong unit at WER 0.67 |
| 3 | Make the guard risk sensitive to the session context (or check the context in the input path) | `contextswap` gives 9 wrong commits. The guard does not see that the session affine and normalisation are wrong |
| 4 | Improve the front end (more data, voiced-to-silent transfer, F2 raw-EMG model) under a new pre-registration | PER 0.36 is the main limit on WER and on exact sentences |
| 5 | Test the same pipeline on a second person or a second dataset | Every number here is for one speaker; no cross-person claim is possible yet |

Each step needs its own pre-registration before any new test read. This test split is now used: a new claim needs a new held-out set or a disclosed second use.

- `shuffled` (each signal paired with the text of another item) has the same 16 commits as `real`. This is expected: the outputs are the same and only the reference changes.
- Smoke runs (6 dev recordings, placeholder settings lm_weight 1.0, word_bonus 3.0, tau 0.5; scratch folder only, with a lock of their own): the full test-stage code path ran without an error, before the review fixes (128 s) and after them (101 s, same numbers). The numbers from 6 items mean nothing and are not reported.
- Run time on 1 thread: one dev grid setting took 1,003-1,197 s for 200 recordings. The test stage took 1,511.4 s: decode 267 s, PER controls and metrics until 493.2 s, audit 1,018.2 s.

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
