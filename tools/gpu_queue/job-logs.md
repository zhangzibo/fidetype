# Job-owned logs

Companion to the [queue README](README.md) for P2-40, gap 326. This
inventory covers all eight commands in [queue.json](queue.json) on
2026-12-16, including disabled entries. It describes the writers in the
checkout. It uses no live logs or measured file sizes.

## What rotates

[The queue](gpu_queue.py) checks actions.log and status.log before an
append and each configured job log before starting its supervisor. The
threshold is 100 MiB with five backups. This is a best-effort check,
not a live size limit. A launch gets its own supervisor.out. A foreground
command sends stdout and stderr to the configured job log.

Each detached entry below uses three additional files under its output
folder. The launcher appends one start record to `launcher.log` and redirects
the worker's stdout and stderr to `run.out`. The worker appends timestamped
progress to `run.log` and prints it, so that copy also reaches `run.out`.
These files stay at stable paths for the viewer, pause checks where
configured, and restart diagnosis. Moving an open file can fail on Windows
or leave writes going to an old file. There is no queue rotation of these
three files.

## Per-job decision

Keep a continuous record for each finite schedule below. Counts cover
ordinary progress without repeated work after interruptions. They exclude
setup, summaries, warnings and tracebacks. Hours refer to the runner's
budget, not a bound on bytes or elapsed time across all launches.

| Queue ID | Mode | Writer and reason to retain the job files without rotation |
|---|---|---|
| `p15-70-emg-seeds` | detached | [Plan B](../../experiments/2026-11-28-f3-emg-vs-scratch-seeds/emgseeds.py) has 20 seed slots across groups, each with three normal and two deranged arms. Even allowing two extras per deranged arm and three attempts per fit, 20 × 9 × 3 × 8 = **4320** progress lines at 800 steps per fit. The group and total budgets are 6 and 11 hours. Retain the small retry history with its gates. |
| `f3-same-user` | detached | [Plan A](../../experiments/2026-11-28-f3-same-user-pretraining/f3su.py) has four 10,000-step pretrains. Five seeds each cover F and O budgets with 5 + 8 and 5 + 8 + 11 progress lines respectively. Three normal and three deranged arms with up to two extra derangements and three attempts give 400 + 5 × 37 × 12 × 3 = **7060** progress lines. The 8/20-hour track/total gates can cut this short. Keep one history across both gates. |
| `p15-cg-commit-guard` | detached | [First guard](../../experiments/2026-11-29-commit-guard-safety/cg.py) logs at session boundaries. Ten runs × 36 sessions (S9–S44) give **360** session summaries before stops, plus run and guard messages. The admission budget is 30 hours. Keep this small sequence intact for replay diagnosis. |
| `p15-cg2` | detached | [Second guard](../../experiments/2026-12-04-commit-guard-v2/cg2.py) has two seeds, each with F and FB over 36 sessions and HX0, HX and HT over 18 after S26. That gives **252** session summaries and up to six harm attempts across seeds, under a 15-hour admission budget. One log preserves the relation between branches. |
| `p2-67-plan-b-resume-01` | foreground | [Resume probe](../../experiments/2026-12-07-plan-b-resume/check_resume.py) uses a fresh root. The inherited F3 logger writes `control-a/run.log`, `control-b/run.log` and `interrupted/run.log`. Two controls run four steps each. Pause at one and resume for three share the third log. These 12 updates need no rollover. The child processes inherit the queue capture. |
| `p19-09-gaddy-f1g` | detached | [Front end](../../experiments/2026-12-11-gaddy-emg-path/gpu_frontend.py) logs one metrics record per completed epoch, at most **50** scheduled epochs with a 5.5-hour budget. Resume trims `metrics.jsonl` to the checkpoint epoch. Splitting this small machine-readable history would interfere with recovery. Other scripts in that directory are separate commands. |
| `p19-05-multi-person` | detached | [Core schedule](../../experiments/2026-12-11-multi-person-decoder/mpdlib.py) has 2 initial units + 2 seeds × (4 budgets × 3 arms + 1 long fit) + 3 controls = **31** units before cuts. [The runner](../../experiments/2026-12-11-multi-person-decoder/mpd.py) allows two attempts per core unit, logs unit boundaries and pilot decisions, and has a 10-hour core budget. There is no regular per-update log. Keep the pilot and cut decisions together. |
| `p15-62` | foreground | [Stable head](../../experiments/2026-12-08-willett-stable-head/runner.py) has no separate append-only progress log. It replaces structured progress, fit, score and terminal files within a 45-hour budget. There is no job log to rotate outside the queue capture. |

[F3 training](../../experiments/2026-11-25-f3-small-data-falcon/f3s.py)
logs every 100 steps and at the endpoint, once when both coincide.
At an illustrative 1 KiB per progress line, even the larger schedule
uses about 6.9 MiB per copy. Reaching 100 MiB from those 7060 lines
alone would take over 14 KiB per line on average. The guard jobs use
[E2 logging](../../experiments/2026-11-23-e2-self-teaching-t15/e2.py).
Their `ledger.jsonl`, checkpoint copies and `items/<session>.jsonl` are
state and evidence. Rotating them as diagnostic text risks losing
history needed for recovery or scoring.

## When this decision stops applying

There is no hard byte bound on arbitrary stdout, repeated errors, manual
requeues or lost work. The configured killed-job retry limit of one where
enabled does not cap manual restarts. Review volume before further launches
if warnings repeat, a file approaches 100 MiB, or a writer starts logging
per item or batch. Reassess rotation in the writer before extending such
a workload. Leave active files and recovery records untouched. Disk guards
are a separate safeguard.

The [focused tests](../../tests/test_gpu_job_logs.py) check coverage,
production schedules and generated files only. From the checkout root
with both device visibility variables set to -1 and OMP_NUM_THREADS=1, run
`.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider tests/test_gpu_job_logs.py`.
