# E vs R at 12 sentences per session, more seeds (follow-up to P15-54): how to run it

**Status: plan only.** The pre-registration is [plan.md](plan.md). No runner exists yet. No run has started. The GPU run needs a separate user approval, and it starts only after the E2 job ends. It is not in the GPU queue.

| file | what it does |
|---|---|
| `plan.md` | the pre-registration: question, two groups (fresh test sessions F with 12 seeds, reused P15-54 test sessions O with 8 seeds), arms R / E / E0, controls C2(E), C2(R), C1, rules, outcome table, GPU estimate (about 7.6 GPU h expected, 9.1 h with allowances) |
| `emg_seeds_rules.py` | the pre-registered rules as pure functions: session roles, the N-seed verdict, the outcome labels |
| `test_emg_seeds_rules.py` | CPU tests: roles, verdict, a full enumeration of the outcome table, and a check that the verdict and arm-label code equal the sister plan's |

CPU test (no data, no GPU):
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; C:\venvs\fidetype-rocm\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments\2026-11-28-f3-emg-vs-scratch-seeds
```

Arms E and E0 use a research-only checkpoint (emg2qwerty-derived, CC BY-NC-SA 4.0). Their weights stay on the local machine and cannot ship.

To do before a run (plan section 12): a thin runner over the P15-54 runner, its CPU tests and a smoke test that never reads a test session. Output folder: `C:\Users\zhang\bci-data\derived\f3-emg-seeds\`. Check, stop and resume commands follow the P15-54 [README](../2026-11-25-f3-small-data-falcon/README.md) pattern and are added with the runner.
