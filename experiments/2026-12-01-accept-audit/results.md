---
title: P14-110 accept audit - coverage on synthetic data
type: experiment
task: P14-110
updated: 2026-12-01
---

# Accept audit: coverage on synthetic data

Run: `run.py --reps 400` (CPU, 716 s). Outputs: [results/results.json](results/results.json), [results/run.log](results/run.log). Synthetic sentences only; no participant data. 400 replicates per setting (not 1 000 as in the first run), to keep the run under 15 min with the new settings. Seeds do not overlap between settings for any `--reps` below 5e7 (the seed range of each setting is in `results.json`).

Each run drives the real typing-page session with check items on (rate 0.2, 1 000 decisions; 3 000 for the tight settings) and writes a real feedback file. Each decision carries segment times on a fake clock, so the session's link rule runs as with a live source. The simulated user accepts a wrong commit with probability `m` (`m_check` on check attempts), else corrects 0.8 / deletes 0.2. On a right commit the user accepts 0.70, leaves it alone 0.25, deletes by mistake 0.05 (tight: 0.75 / 0.25 / 0). True wrong-commit rate per item: 0.135. δ = 0.1. "miss cov" is against the daily `m` (what the bound needs; target 0.95). "bound cov" target 0.90. "informative" = share of runs that pass the export gate (≥ 5 answered wrong check commits, bound < 1).

| Setting | silent as accept | m (daily) | m (check) | miss cov | bound cov | mean m upper | mean bound | vacuous | informative | uncertain links / run |
|---|---|---|---|---|---|---|---|---|---|---|
| random subset | no | 0.10 | 0.10 | 0.995 | 1.000 | 0.266 | 0.523 | 0.000 | 1.000 | 0 |
| random subset | no | 0.30 | 0.30 | 0.990 | 1.000 | 0.506 | 0.727 | 0.090 | 0.910 | 0 |
| random subset | no | 0.50 | 0.50 | 0.983 | 1.000 | 0.687 | 0.924 | 0.573 | 0.427 | 0 |
| random subset | yes | 0.10 | 0.10 | 1.000 | 1.000 | 0.268 | 0.253 | 0.000 | 1.000 | 0 |
| random subset | yes | 0.30 | 0.30 | 0.975 | 1.000 | 0.491 | 0.318 | 0.000 | 1.000 | 0 |
| random subset | yes | 0.50 | 0.50 | 0.950 | 1.000 | 0.687 | 0.442 | 0.022 | 0.978 | 0 |
| copy effect | no | 0.30 | 0.15 | **0.615** | 1.000 | 0.329 | 0.535 | 0.000 | 1.000 | 0 |
| copy effect | yes | 0.30 | 0.15 | **0.598** | 1.000 | 0.325 | 0.233 | 0.000 | 1.000 | 0 |
| tight | yes | 0.30 | 0.30 | 0.973 | 0.995 | 0.407 | 0.178 | 0.000 | 1.000 | 0 |
| tight + copy effect | yes | 0.30 | 0.15 | **0.107** | **0.547** | 0.238 | 0.138 | 0.000 | 1.000 | 0 |
| wrong link, earlier rule | no | 0.30 | 0.30 | **0.000** | 1.000 | 0.161 | 0.420 | 0.000 | 1.000 | 0 |
| wrong link, earlier rule | yes | 0.30 | 0.30 | **0.005** | 1.000 | 0.161 | 0.184 | 0.000 | 1.000 | 0 |
| wrong link, link rule | no | 0.30 | 0.30 | 1.000 | 1.000 | 0.711 | 0.987 | 0.882 | 0.117 | 11.3 |
| wrong link, link rule | yes | 0.30 | 0.30 | 1.000 | 1.000 | 0.711 | 0.717 | 0.120 | 0.880 | 11.4 |

Wrong link setting: in 30 % of check items the prompt appears while the user is in the middle of a free-use sentence. The user takes that result as the answer to the prompt and rejects it, then types the prompt. In 10 % of real attempts the segment starts less than 0.4 s after the prompt. "Earlier rule" = the next final decision gets the check item (the rule of commit 7989ae2, emulated by a subclass).

- When check items behave like daily use, the exact bound of the miss rate covers at or above target (0.950 to 1.000). The corrected bound covers in 0.995 to 1.000 of runs.
- The corrected bound is wide in most settings (about 2x to 7x the true rate). Its coverage of 1.000 there shows slack in the feedback bound (false deletes, commits left alone that count as wrong), not that the method is safe under a copy effect.
- In the tight setting the slack is gone. With the copy effect, the corrected bound covers in only 0.547 of runs (target 0.90). The copy effect is the main limit of prompted check items.
- With the earlier link rule, wrong links made the rejected free-use results look like caught errors: miss-rate coverage fell to 0.000 to 0.005. The link rule (free use if the segment started before the prompt; uncertain links count as misses) restores coverage to 1.000, at the cost of a wide bound: the gate refuses accepts in 12 % (silent as accept) to 88 % of runs.
