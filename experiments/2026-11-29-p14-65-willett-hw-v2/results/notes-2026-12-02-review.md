# P14-65 review notes (2026-12-02)

An independent review of the result commits 2fa1600 and d8d6aa7 found the points below. This note records them. It changes no rule of `plan.md` and no result number.

## 1. Evidence for amendment A1 (LMc input list)

Source: the local logs `launcher.log` and `run-lm.log` in `<bci-data>\derived\p14-65\`. Times are local.

| Time (2026-11-29) | Log | Status line |
|---|---|---|
| 20:41:34 | run-lm.log | `start ['lm']` (first run) |
| 20:42:55 | run-lm.log | `lm: pass False; LM0 True LMa 0 LMb 0 LMc False; sha 849fbee0...ace2` |
| 20:42:55 | run-lm.log | `STOPPED: LM checks failed` |
| 20:42:55 | launcher.log | `driver exit 2 for ['lm']` |
| 20:43:27 | launcher.log | second `lm` run launched (32 s after the failed run, with the A1 change) |
| 20:44:46 | run-lm.log | `lm: pass True; LM0 True LMa 0 LMb 0 LMc True; sha 849fbee0...ace2` |
| 20:44:46 | launcher.log | `driver exit 0 for ['lm']` |
| 21:33:30 | run-lp-A.log | first test number of the work (`lp` stage: greedy test CER v2 and v1) |

- The LM SHA-256 is the same in both runs (`849fbee0b6eda0f5e4b41b62ae654ef25fd2f448c7d572b18ed8be7a0710ace2`).
- The first run failed LMc on two files only: the Python standard-library zip and one `numpy-*.dist-info` file. Both are outside the allowed data folders. No file had an emg2qwerty-related name.
- The A1 change came 50 min before the first test number. No decoder, guard or test number was known at the time of the change.

### Review fix to the A1 rule (this commit)

The review found that A1 was too wide. It dropped every file under `sys.prefix` and `sys.base_prefix` before the emg2qwerty name check. So a pip-installed emg2qwerty package, or a venv inside `<bci-data>`, could hide a leak.

New rule in `run.py` (`lmc_split`):
1. The name check (emg2qwerty, p11-09, p11-11, p15-38, noe2q, p15-49) runs on **all** opened files first, code files too. Only our own package code in the repo `src/` is not name-checked (it holds the emg2qwerty reader module, not data).
2. Under the Python prefixes, only the stdlib zip (`python3*.zip`) and files inside `*.dist-info` folders leave the data-file list.
3. A self-check (`run.py lmc-selfcheck`, also run at the start of the `lm` stage) tests the rule on made-up paths. It passes.

We did not re-run the LM build. We re-checked the opened-file list of the first run (`lm-report-first-run.json`, 18 files, saved before any prefix rule) with the new rule:

| Check | Result |
|---|---|
| name hits | 0 |
| data files after the new rule | 16 (equal to the LMc list of the passing run) |
| files outside the allowed folders | 0 |
| LMc | pass |

Limit: the saved list holds non-code files only (`.py`, `.pyc`, `.pyd`, `.dll` were dropped before saving). So the name check on code files under the prefixes cannot be repeated from the saved list. A new `lm` run would check it.

## 2. The guard safety rules are vacuous in this run

- LTT is not feasible for both guards: `n_ltt` 40 < 45 (`n_ltt_min`). The plan expected this (section 4).
- So neither guard commits. Test commits are 0 on every input, for both guards.
- These rules therefore pass trivially: R-null (commits on null inputs), the R-cal commit controls, `commits_match_sheet`, and wrong commits 0/80 (CP95 upper bound 0.0451).
- The offer rules are real tests. They pass on real offers: R-off, R-S, R-P1, R-P2 and R-OC. Example: real test offers are 75/80 (LM guard) and 77/80 (built-in guard); time-shuffled, zero, frame-shuffled and uniform offers are 0/80 each.

> **Our take:** "both v2 guards pass every pre-registered rule" is true, but the commit-side safety rules say nothing yet. They become real only with a pre-registration that makes LTT feasible (120 or more val sentences).

## 3. Finding: the LM readout gate does not catch frame-shuffled input

From `test-lm.json`, `readout.per_input`:

| Input | readout_gated | readout_emits |
|---|---|---|
| real | 3 | 77 |
| time-shuffled | 80 | 0 |
| zero | 80 | 0 |
| uniform | 80 | 0 |
| **frame-shuffled** | **3** | **77** |

- The readout gate (C5) uses peak, neg_entropy, nb_share, kps and log_n_keys. All five features ignore the frame order. A frame shuffle keeps the same frames, so the gate sees the same values as for real input.
- R-gate (`plan.md`, section 3) tests real, time-shuffled, zero and uniform input only. It does not test frame-shuffled input. So R-gate passes, and this gap is not a rule failure.
- Only the guard's offer gates stop frame-shuffled input (guard offers 0/80). A user of the bare gated LM readout gets text on frame-shuffled input.
- We do not change `plan.md`. The gap is recorded as an open gap for later work.
