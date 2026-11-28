# Same-user pretraining with controls (follow-up to P15-54): how to run it

**Status: plan only.** The pre-registration is [plan.md](plan.md). No runner exists yet. No run has started. The GPU run needs a separate user approval, and it starts only after the E2 job ends. It is not in the GPU queue.

| file | what it does |
|---|---|
| `plan.md` | the pre-registration: question, two tracks (fresh test sessions F, reused P15-54 test sessions O), arms R / P / PD, controls C2, C2\*, C1, rules, outcome table, GPU estimate (about 14.4 GPU h expected, 17.0 h with allowances) |
| `same_user_rules.py` | the pre-registered rules as pure functions: session roles (time-ordered), the N-seed verdict, the outcome labels |
| `test_same_user_rules.py` | CPU tests: roles, verdict, and a full enumeration of the outcome table (every input has one named label; every label is reachable) |

CPU test (no data, no GPU):
```powershell
$env:HIP_VISIBLE_DEVICES="-1"; C:\venvs\fidetype-rocm\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments\2026-11-28-f3-same-user-pretraining
```

To do before a run (plan section 12): a thin runner over the P15-54 runner, its CPU tests and a smoke test that never reads a test session. Output folder: `C:\Users\zhang\bci-data\derived\f3-same-user\`. Check, stop and resume commands follow the P15-54 [README](../2026-11-25-f3-small-data-falcon/README.md) pattern and are added with the runner.
