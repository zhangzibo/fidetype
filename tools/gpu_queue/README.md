# GPU queue runner

The runner starts the next approved GPU job when the job before it ends. It runs one job at a time. It never commits a file. It restarts a job automatically only once, after a crash (see [Crash and restart policy](#crash-and-restart-policy)). Resource guards stop it from filling a disk or using up the RAM (see [Resource guards](#resource-guards)). It uses the Python standard library only.

Why: on 2026-11-25 the GPU was idle for about 49 h, because no process started the next job.

## Files

| File | Where | Committed |
|---|---|---|
| Queue: the approved jobs, in order | `tools/gpu_queue/queue.json` (or `--queue`) | yes |
| State: the status of each job | `~/bci-data/derived/gpu-queue/state.json` | no |
| Action log: one JSON line per action | `~/bci-data/derived/gpu-queue/actions.log` | no |
| Status file: one text line per guard event, for the orchestrator | `~/bci-data/derived/gpu-queue/status.log` | no |
| Run folders: `job.json`, `sup.json`, `exit.json` | `~/bci-data/derived/gpu-queue/runs/` | no |

Use `--state-dir` or the environment variable `FIDETYPE_GPU_QUEUE_STATE` to use a different state folder.

## Commands

```
python tools/gpu_queue/gpu_queue.py validate             # check the queue file; change nothing
python tools/gpu_queue/gpu_queue.py status [--json]      # show the state and the next action; change nothing
python tools/gpu_queue/gpu_queue.py tick [--dry-run]     # act (run this about every 30 min)
python tools/gpu_queue/gpu_queue.py requeue ID --note "why"   # a human clears a stop state
python tools/gpu_queue/gpu_queue.py prune ID              # checkpoint pruning of job ID (dry run unless its config says no)
```

`tick` does these steps:

1. It reads the queue and the state.
2. If a job runs, it does nothing more.
3. If the job ended, it records the new status from the exit code (table below).
4. A stop state holds the queue. Only an opted-in [watchdog pause](#optional-watchdog-recovery) can clear automatically.
5. Else it finds the first job that is not `done`. It starts the job only if all the rules below pass.

## Exit codes

| Exit code | Status | Next step |
|---|---|---|
| 0, and the `done_marker` file exists (if the job names one) | `done` | The next tick can start the next job. |
| 0, but the `done_marker` file does not exist | `ended_without_done` | Stop. |
| 4 | `waiting_at_gate` | Stop. A human checks and commits the gate file, then runs `requeue`. |
| 2 | `refused` | Stop. |
| 3 | `paused` | Stop. An opted-in watchdog pause can recover after consecutive start checks. |
| 5 | `data_stop` | Stop. |
| Another code, and the `fail_marker` file exists | `failed` | Stop. |
| Another code, or no exit code (the process was killed, or the PC restarted) | `killed` | One automatic restart, then stop (see below). |

A stop state stops the full queue. Use `requeue` for manual recovery. The next tick can then start the same job again from its checkpoint.

## Rules for a start

- The job has `"approved": true`. A job that is not approved never runs. It also blocks the jobs after it, because the order is important.
- No other GPU job runs. The runner reads each `guard_pid_files` entry and each job `pid_file`. A live pid blocks the start.
- The resource start checks pass (see [Resource guards](#resource-guards)).
- The `gate_files` of each job before it are committed, have no local change, and are the same on `origin/main` (the local ref; the runner does not fetch).
- The gate files of the job itself that exist on disk are committed too.

The runner logs a wait or a stop once. It does not log it again on each tick, until the reason changes. A resource block counts as the same reason while the same checks fail, also when the numbers change.

## Resource guards

The guards stop an automatic job from filling a disk or using up the RAM. They are strict on purpose. Set them in the `"resources"` object of the queue file. A key that is not in the file takes its default. "GB" means 2^30 bytes, as Windows Explorer shows it.

On macOS the guard estimates available RAM from the free and inactive page counts and the page size reported by `vm_stat`. It reads total physical RAM with `sysctl -n hw.memsize`. If either reading fails, the start check blocks the job and reports that it cannot read available RAM. [Apple's vm_stat output format](https://github.com/apple-oss-distributions/system_cmds/blob/main/vm_stat/vm_stat.c)

| Key | Default | Meaning |
|---|---|---|
| `start_out_disk_floor_gb` | 150 | Start check: free space on the job's output disk. |
| `start_system_disk_floor_gb` | 100 | Start check: free space on the system disk (pagefile, crash dumps). |
| `start_ram_floor_gb`, `start_ram_floor_frac` | 8, 0.25 | Start check: available RAM >= the larger of 8 GB and 25 % of the total RAM. |
| `watch_out_disk_floor_gb` | 75 | Watchdog: below this, request a pause. |
| `watch_system_disk_floor_gb` | 50 | Watchdog: below this, request a pause. |
| `watch_ram_floor_gb`, `watch_ram_floor_frac` | 4, 0.125 | Watchdog: available RAM below the larger of 4 GB and 12.5 % of the total. |
| `watch_ram_consecutive` | 3 | Watchdog: RAM must be low on this many checks in a row. Short peaks are normal. |
| `watch_interval_s` | 60 | Watchdog: seconds between checks. |
| `system_drive` | `null` | The system disk. `null` = `%SystemDrive%\` on Windows, `/` elsewhere. |
| `log_max_mb`, `log_backups` | 100, 5 | Log rotation at 100 MB, 5 old files kept (see below). |
| `max_auto_restarts` | 1 | Automatic restarts of a `killed` job. |

**Output disks.** Set `output_dir` to the primary output folder. For additional disks, add a non-empty list of folder paths, for example `"output_dirs": ["D:/scratch/cache", "E:/scratch/exports"]`. Relative paths use the job's `cwd`. The start check and watchdog apply the output floor to each folder, plus the separate system floor. The supervisor saves the paths at launch. Extra folders never change the pause marker or the scope of pruning.

If a job omits `output_dir`, the primary folder comes from `pid_file`, then `done_marker`, then `fail_marker`, then `log`. The runner follows junctions and links. A folder that does not exist yet uses its nearest existing parent. An unreadable disk blocks a start. During a run the watchdog records an unavailable reading as `null` and requests a disk pause only for measured low space. Its `watchdog.json` records `output_free_gb` by folder and retains `out_disk_free_gb` for the primary folder.

### Job declarations

`validate` and the queue runner warn on standard error for every approved job missing `output_dir`, `pause_file` or an enabled prune declaration with explicit `keep_last`. An enabled policy also requires a directory and a file pattern. Missing declarations do not change approval or the fallback paths. Invalid fields fail validation. Configure the pause file in a directory the job creates before it starts work.

Paths below are relative to `~/bci-data/derived/`. A pause entry of `pause` means `<output_dir>/pause`. Dry runs report candidates and leave files intact. This table describes the job contracts independently of approval.

| Job | Output folder | Pause file | Pruning |
|---|---|---|---|
| `p15-62` | `p15-62` | `pause` | Dry run |
| `p15-70-emg-seeds` | `f3-emg-seeds` | `pause` | Dry run |
| `f3-same-user` | `f3-same-user` | `pause` | Dry run |
| `p15-cg-commit-guard` | `p15-cg` | `pause` | Dry run |
| `p15-cg2` | `p15-cg2` | `pause` | Dry run |
| `p19-05-multi-person` | `p19-05-multi-person` | `pause` | Dry run |
| `p2-67-plan-b-resume-01` | `p2-67-plan-b-resume-01` | `gpu-queue/logs/p2-67-plan-b-resume-01.cancel` | Off. One bounded comparison with a cancellation marker and no rotating series. |
| `p19-09-gaddy-f1g` | `2026-12-11-gaddy-emg-path/gpu-f1g` | `pause` | Off. The trainer replaces fixed `ckpt.pt` and `best.pt` files. |

Only the final two jobs are exempt from the pruning warning. Both still need explicit output and pause paths.

### Start checks

Before a start, all of these must pass:

1. No other GPU job runs (guard pid files and job pid files).
2. Free space on each output disk >= `start_out_disk_floor_gb`.
3. Free space on the system disk >= `start_system_disk_floor_gb`.
4. Available RAM >= max(`start_ram_floor_gb`, `start_ram_floor_frac` x total RAM).

The job then starts at Normal priority, whatever the priority of the `tick` process is.

A reading that the runner cannot get counts as a failure. If a check fails, the job does not start. The runner writes a `wait` line to `actions.log` and a `BLOCKED` line to `status.log`. The next tick checks again.

### Watchdog

While a job runs, a thread in its supervisor process checks the disks and the RAM every `watch_interval_s` seconds. Each `tick` also does one check, in case the supervisor is gone. The latest reading is in `runs/<run>/watchdog.json`.

Below a watch floor, the watchdog writes the job's pause file once. The job stops at its next checkpoint and exits with code 3 (`paused`). The watchdog records a `watchdog_pause` action and a `PAUSE_REQUEST` line. It never kills, signals or reprioritises a process.

- The pause file is `pause_file` of the job. The default is `<output dir>/pause`, the file that the E2-pattern runners and `pause.py` use.
- For manual recovery, restore resources, check why the job paused, remove the pause file when safe, then run `requeue`. The launchers refuse to start while a pause file exists.

#### Optional watchdog recovery

Set `"watchdog_resume_checks": 3` on an approved cooperative job to require three consecutive healthy ticks. The field is optional and accepts integers of at least 2. Declare `pause_file` and `output_dir` explicitly. Use a dedicated pause path and a command that already resumes its checkpoint and respects pause and stop markers. Jobs with `timeout_s` cannot opt in.

The watchdog creates the marker exclusively and records its identity, contents and a fingerprint of the job settings in `runs/<run>/watchdog-pause.json`. Recovery requires a verified worker exit 3 (`source: process`) and a receipt for this attempt. A launcher exit or unknown source requires manual recovery. The tick that records the exit can count as the first check. Each recovery tick checks queue order, approval, gates, PID guards, all output disks, the system disk and RAM. Failed checks before removal reset the count. Status and dry runs never advance it.

At the required count the runner verifies the receipt again, removes only the matching watchdog marker and repeats start checks under the tick lock. The saved state stays paused until the unchanged command starts. A failed final check, including an invalid reading or a new operator pause, leaves the job paused for manual recovery even if the opt-in is later removed.

Missing or changed receipts, edited or replaced markers, changed job or resource settings and stop, done or failure markers also require manual recovery. To hold a watchdog-paused job, write a separate `stop` marker beside the pause file before the next tick. Asking for a pause when the file already exists can leave that file unchanged.

Follow `watchdog_recovery_armed`, `watchdog_recovery_check` (count and reason), `watchdog_resume_request`, `watchdog_requeued` or `watchdog_resume_blocked` in `actions.log`. The existing start event records the next attempt.

#### Watch a job that was already running

On Windows, use `attach` for an existing job that polls a pause file at checkpoints. The observer binds the PID to the Windows process creation timestamp. Other platforms refuse this command. Its PID file must be in the queue's `guard_pid_files` so regular ticks also block new starts while it runs. For example, with `private/run-a/run.pid` in that list, run from the checkout root:

```console
python -I tools/gpu_queue/gpu_queue.py attach --pid-file private/run-a/run.pid --pause-file private/run-a/pause
```

The observer checks immediately and then at `watch_interval_s`. It uses the same output-disk, system-disk and consecutive low-RAM rules as a supervised job. The output disk defaults to the PID file's directory. Pass `--output-dir` if the outputs are elsewhere. Use the actual pause marker for this run and keep its directory dedicated to the run until the observer exits. Have the worker write its PID file after initialization. If the file timestamp is at or before process creation, including when filesystem clock precision obscures the order, attachment is refused.

The command stays in the foreground. It stops when the process exits, the PID file no longer identifies that process, or a pause marker exists. Ctrl+C stops observation. The last reading is under `<state>/external/` and a successful pause request appears in `actions.log` and `status.log`. The external launcher retains responsibility for completion and recovery. New GPU jobs still use the approved queue.

### Status file

`status.log` has one line per event: `<time> <LEVEL> <job>: <message>`. The orchestrator reads it.

| Level | Event |
|---|---|
| `STARTED` | The runner started a job. |
| `ENDED` | The job is done. |
| `BLOCKED` | A start check failed (resources or another GPU job). |
| `WAIT` | Another wait (not approved, gate file). |
| `HALT` | A job is in a stop state. |
| `PAUSE_REQUEST` | The watchdog wrote the pause file. |
| `PAUSED` | The queue will check the watchdog receipt and start conditions. |
| `REQUEUE` | The watchdog pause cleared. Normal admission applies again. |
| `LOW` | A watch floor is reached, but the job has no pause file. A human must act. |
| `RESTART` | Automatic restart of a killed job. |
| `STOPPED` | The job ended in a stop state, or failed again after its restart. |
| `PRUNE` | A prune pass deleted files, or a dry run lists files, or pruning is refused. |
| `ERROR` | A guard could not do its work. |

### Checkpoint pruning

Pruning defaults to off. A job can enable a dry run with a `"prune"` object.

```json
"prune": {
  "enabled": true,
  "dir": "checkpoints",
  "pattern": "ckpt_*.pt",
  "keep_last": 3,
  "keep_patterns": ["*best*", "*selected*"],
  "keep_list": "keep.json",
  "dry_run": true,
  "min_age_s": 600,
  "interval_s": 900
}
```

Rules:

- The runner deletes only regular files directly in `dir` whose names match `pattern` (case matters). It never deletes folders or links. A pattern with no literal part (`*`, `*.*`) is refused.
- `dir` is relative to the output folder. It must be the output folder or a folder in it.
- It keeps the newest `keep_last` matching files (by modification time), files younger than `min_age_s`, files that match `keep_patterns` (case does not matter), and the files that the job names in `keep_list`. The keep list is a JSON list, a JSON object with a `"keep"` list, or one name per line. If the keep list exists and cannot be read, nothing is deleted.
- `dry_run` is `true` by default: the runner only lists what it would delete. Set `"dry_run": false` only after a dry run shows the right files.
- While the job runs, the watchdog runs a prune pass every `interval_s` seconds. `gpu_queue.py prune ID` runs one pass by hand.

### Log rotation

See [job-owned logs](job-logs.md) for the files each command writes,
the limits on growth and the reason each job needs no additional rotation.

`actions.log` and `status.log` rotate when they reach `log_max_mb`: `x.log` becomes `x.log.1`, and so on, up to `log_backups` old files. The job log in `gpu-queue/logs/` rotates the same way, before each start (the supervisor holds it open while the job runs). If a rotation fails (for example another process holds the file open), the file stays as it is.

## Crash and restart policy

A job is `killed` when it ends without a clean exit code: no exit code (the PC restarted, or the supervisor and the job are gone), or a code that is not in the table and no `fail_marker` file.

- The first time, the runner sets the job back to `pending` (`RESTART` line). The next tick starts it again after the start checks pass. The job resumes from its checkpoint.
- If it is `killed` again, the queue stops (`STOPPED` line). A human must act, then run `requeue`. `requeue` and a clean end reset the count.
- A job turns this off with `"auto_restart": false`. The killed-job rule excludes exit codes 2 to 5, `failed`, `ended_without_done` and `launch_error`. [Watchdog recovery](#optional-watchdog-recovery) is a separate opt-in for exit 3.

## Queue entry

```json
{
  "guard_pid_files": ["~/bci-data/derived/p15-54/run.pid"],
  "resources": {"start_out_disk_floor_gb": 150, "start_system_disk_floor_gb": 100},
  "jobs": [
    {
      "id": "example-run",
      "approved": false,
      "mode": "detached",
      "command": ["C:/venvs/fidetype-rocm/Scripts/python.exe", "experiments/EXAMPLE/launch.py"],
      "cwd": ".",
      "log": "~/bci-data/derived/gpu-queue/logs/example-run.log",
      "pid_file": "~/bci-data/derived/EXAMPLE/run.pid",
      "done_marker": "~/bci-data/derived/EXAMPLE/DONE",
      "fail_marker": "~/bci-data/derived/EXAMPLE/FAILED",
      "gate_files": ["experiments/EXAMPLE/results/selection.json"],
      "output_dir": "~/bci-data/derived/EXAMPLE",
      "pause_file": "~/bci-data/derived/EXAMPLE/pause",
      "auto_restart": true,
      "note": "free text"
    }
  ]
}
```

- `command` is a list of arguments. The runner does not use a shell.
- `mode`:
  - `foreground`: the command is the job. The supervisor waits for it.
  - `detached`: the command is a launcher that starts a detached run and prints `... pid N` (for example `launch.py` of P15-54). The supervisor opens a handle to pid N and waits on it. Thus it gets the real exit code of the run.
- A relative `cwd` or `gate_files` path starts at the repo root. A relative marker path starts at `cwd`.
- Declare `output_dir`, `pause_file` and the applicable `prune` policy before approval. `output_dirs` and `auto_restart` are optional. See [Job declarations](#job-declarations).

## How a job starts

`tick` starts a hidden, detached supervisor process (`gpu_queue.py _supervise <run folder>`). The supervisor starts the job command with no visible window (`CREATE_NO_WINDOW`). It writes the job output to `log`. When the job ends, it writes the exit code to `exit.json`. The `tick` process does not wait. It ends at once.

If the supervisor stops and the detached run continues, the runner waits for the run pid. Then there is no exit code: the status is `done` if the `done_marker` exists, else `killed`.

At each start, `tick` also writes `runs/<run>/viewer.json` once (job id, `log`, supervisor pid and its process start time, job folder = the folder of `pid_file`, else of `done_marker`). The live training viewer (`tools/live_view`) finds every queue job from these files. It never reads `state.json`. A failed write never stops the start.

## Scheduled task (example)

Use `pythonw.exe`, so that no window opens:

```
schtasks /Create /TN fidetype-gpu-queue /SC MINUTE /MO 30 /TR "\"C:\path\to\pythonw.exe\" \"C:\path\to\repo\tools\gpu_queue\gpu_queue.py\" tick"
```

The orchestrator can also run `tick` in its recurring check.

## Pause and resume a running job

`pause.py` pauses and resumes one long GPU job safely. The known jobs are in `pause_jobs.json` (output folder, pid file, log, launcher, start-line pattern). To add a job, add one entry.

```
python tools/gpu_queue/pause.py status   [--job ID]               # running? pids, priority, pause / stop / DONE file, last log line
python tools/gpu_queue/pause.py pause    [--job ID] [--timeout S] # write the pause file, wait for the exit, report the exit code
python tools/gpu_queue/pause.py resume   [--job ID] [--remove-stop]
                                                                   # remove the pause file, run the launcher, wait for the
                                                                   # start line, set Normal priority on the job processes
python tools/gpu_queue/pause.py priority [--job ID]               # set Normal priority on a running job (no restart)
python tools/gpu_queue/pause.py list
```

With one job in the file, `--job` is optional. Exit codes: 0 ok, 1 timeout or error, 2 refused (nothing changed).

- `pause` waits up to `pause_timeout_s` (E2: 900 s). On a timeout the pause file stays, so the job still stops at its next safe point. Exit code 3 of the job means "paused".
- `resume` refuses while the job still runs with a pause or stop file, when a `DONE` file exists, or when a `stop` file exists (use `--remove-stop`).
- Some trainers set BelowNormal priority on themselves at import. So `resume` sets Normal after the start line, not only at the launch.
- The tool opens only the job log and the pid file. It writes or removes only the pause (and stop) file. It never kills or signals a process.
- For a job that the queue runner started, a pause ends it with the status `paused`. Then use `requeue`, not `resume`.

## Tests

`tests/test_gpu_queue.py` and `tests/test_gpu_pause.py` use fake jobs (small scripts that exit with a given code). `tests/test_gpu_guards.py` tests the resource guards, pruning, log rotation and the restart cap with fake disk and RAM readings. `tests/test_gpu_output_guards.py` checks declaration warnings and multiple output disks with a simulated supervisor. `tests/test_gpu_queue_watchdog_resume.py` checks recovery counters, marker races and checkpoint continuation with CPU fakes.
