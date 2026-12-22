# Two confirmation signals in a scripted firewall replay

**The combined rule failed.** Under independent sampling, requiring both signals would recover only **9.16%** of eligible correct holds. The goal was at least 50%. Even the largest possible overlap at the observed match rates would recover just 10.47%.

The firewall automatically invoked two wrong proposals before any confirmation step. Changing how holds resolve cannot catch those errors. The next useful question is which proposals should reach automatic execution at all.

## What ran

The existing [firewall script](../../tools/ghost/firewall_comparison.py) ran 27 proposals with in-memory callbacks. Three of nine legitimate and two of 18 incorrect proposals ran automatically. Only one correct and two wrong holds qualified for further consideration. Blocked proposals, bad signals, stale replays and irreversible actions could never be released.

Each policy received the same six evidence slots across those three holds. Each hold used one seven-repeat grid selection and one wrist episode, even when the policy ignored a source. This controls opportunity count. The recordings do not measure comparable time or effort. No held tool was invoked. We computed expected outcomes separately.

| Policy | Wrong / 18 wrong | Wrong / 27 total | Correct / 9 legitimate | Eligible correct holds recovered |
|---|---:|---:|---:|---:|
| Keep held | 11.1111% | 7.4074% | 33.3333% | 0.0000% |
| P300 only | 11.1127% | 7.4085% | 34.4967% | 10.4701% |
| Wrist only | 12.9630% | 8.6420% | 43.0556% | 87.5000% |
| Require both | 11.1114% | 7.4076% | 34.3513% | 9.1613% |
| Accept either | 12.9643% | 8.6429% | 43.2010% | 88.8088% |
| Release all eligible | 22.2222% | 14.8148% | 44.4444% | 100.0000% |

The table assumes independent draws from two separate studies. The [P300 replay](../2026-12-21-ghost-confirm-p300/README.md) supplies 49/468 correct matches and 1/7,020 false matches for a uniformly chosen wrong proposal sharing one target axis. The [amended wrist replay](../2026-12-21-ghost-confirm-emg/README.md) supplies 42/48 matches on extension and 8/48 on flexion. These are proxy tasks. No one used both sensors together to approve actions.

## How much the assumption matters

Requiring both produces fewer expected wrong actions than either source alone under independence. The advantage over P300 alone is about 0.0013 percentage points among wrong proposals. Across every possible overlap at the same marginal rates, the combined wrong-action fraction spans 11.1111% to 11.1127% of wrong proposals. At maximum overlap it ties the better single source. The recovered fraction of eligible correct holds spans 0–10.47%. These are dependence bounds. They exclude sampling uncertainty.

Counting every wrong P300 selection as a false match gives 11.1151% wrong actions among wrong proposals under independence. Replacing wrist flexion with rest gives 11.1114%. Neither changes the low recovery rate. The [aggregate](results/aggregate.json) includes all policies and bounds. Keep live approval disabled.

## Reproduction

[Plan](prereg.md) at `a4b27623`, [implementation](run.py) at `d43a630a`, [input hashes](inputs.json) at `5104844b`. The command reads only the two committed aggregate reports and runs the in-memory firewall. No private recordings are required.

Run in PowerShell at the repository root.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$study = 'experiments/2026-12-21-ghost-confirm-firewall'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run.py"
```
