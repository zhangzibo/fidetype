---
title: P14-31 packaged T12 guard - plan and status
type: experiment
task: P14-31
updated: 2026-11-29
---

# P14-31: `load("t12-v2").guard()` with the committed T12 guard

**Status (2026-11-29): code done, real-data check not run.** The agent that wrote the code was not allowed to open `C:\Users\zhang\bci-data` (E2 runs until about 2026-12-01 03:00), except the pretrained cache. The check needs the T12 pickle LM, the derived T12 log-probs, the P14-03 decision file and the raw T12 `.mat` files.

## What is built (committed)
- `src/fidetype/pretrained/guards/t12-v2.guard.json`: the P14-03 guard at alpha 0.05, byte-equal to `experiments/2026-11-16-p14-03-replay-validation/results/guard-t12-a0.05.json` (`tcfg-ca5af419ca3738f1`; 25 / 400 commits, 15 wrong). Not changed.
- `src/fidetype/pretrained/_word3.py`: the word trigram KN LM of `experiments/2026-11-13-confirmatory-t12-v2/wordlm.py` in a pickle-free `.npz` (vocab + trigram counts; every other table is rebuilt at load). Scores are bit-equal to `WordKN3` (test).
- `textdec.py`: decoder id `phoneme-words-v1+word3` = `phoneme-words-v1` with `sentence_lm = char6 + beta * word3` (the P14-03 T12 route, beta 2.0). Equals `phoneme-words-v1` at beta 0 (test).
- `tools/pretrained/export_word3.py`: pickle -> `.npz` with a restricted unpickler and an exact score check.
- [run.py](run.py): export, manifest patch, decision checks.

## Done-when check (to run)
`.venv\Scripts\python.exe -I experiments/2026-11-29-p14-31-t12-guard/run.py export patch decide-a decide-b`, then with `--apply` once `decide-b` passes.

| Stage | Pass rule |
|---|---|
| export | `n_score_mismatch` = 0 |
| decide-a (stored PyTorch log-probs) | actions, raw actions and texts equal to P14-03 on 400 / 400 |
| decide-b (NumPy runtime on the raw `.mat` files) | the same, 400 / 400 (this is the done-when) |

If decide-a passes and decide-b differs on a few trials, the cause is the runtime (max log-prob diff 1.3e-3 against the GPU run, P14-01): report the count; do not change the guard.
After `--apply`: update `tests/test_pretrained.py` (`t12-v2` trust no longer null) and the docs table rows that say "word LM not exported yet".
