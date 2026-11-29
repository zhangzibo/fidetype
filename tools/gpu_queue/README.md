# GPU queue runner

The runner starts the next approved GPU job when the job before it ends. It runs one job at a time. It never retries a job, never restarts a job and never commits a file. It uses the Python standard library only.

Why: on 2026-11-25 the GPU was idle for about 49 h, because no process started the next job.

## Files

| File | Where | Committed |
|---|---|---|
| Queue: the approved jobs, in order | `tools/gpu_queue/queue.json` (or `--queue`) | yes |
| State: the status of each job | `~/bci-data/derived/gpu-queue/state.json` | no |
| Action log: one JSON line per action | `~/bci-data/derived/gpu-queue/actions.log` | no |
| Run folders: `job.json`, `sup.json`, `exit.json` | `~/bci-data/derived/gpu-queue/runs/` | no |

Use `--state-dir` or the environment variable `FIDETYPE_GPU_QUEUE_STATE` to use a different state folder.

## Commands

```
python tools/gpu_queue/gpu_queue.py validate             # check the queue file; change nothing
python tools/gpu_queue/gpu_queue.py status [--json]      # show the state and the next action; change nothing
python tools/gpu_queue/gpu_queue.py tick [--dry-run]     # act (run this about every 30 min)
python tools/gpu_queue/gpu_queue.py requeue ID --note "why"   # a human clears a stop state
```

`tick` does these steps:

1. It reads the queue and the state.
2. If a job runs, it does nothing more.
3. If the job ended, it records the new status from the exit code (table below).
4. If a job is in a stop state, it stops. A human must act.
5. Else it finds the first job that is not `done`. It starts the job only if all the rules below pass.

## Exit codes

| Exit code | Status | Next step |
|---|---|---|
| 0, and the `done_marker` file exists (if the job names one) | `done` | The next tick can start the next job. |
| 0, but the `done_marker` file does not exist | `ended_without_done` | Stop. |
| 4 | `waiting_at_gate` | Stop. A human checks and commits the gate file, then runs `requeue`. |
| 2 | `refused` | Stop. |
| 3 | `paused` | Stop. |
| 5 | `data_stop` | Stop. |
| Another code, and the `fail_marker` file exists | `failed` | Stop. |
| Another code, or no exit code (the process was killed) | `killed` | Stop. The runner never restarts it. |

A stop state stops the full queue. Only `requeue` clears it. The next tick then starts the same job again (the job resumes from its checkpoint).

## Rules for a start

- The job has `"approved": true`. A job that is not approved never runs. It also blocks the jobs after it, because the order is important.
- No other GPU job runs. The runner reads each `guard_pid_files` entry and each job `pid_file`. A live pid blocks the start.
- The `gate_files` of each job before it are committed, have no local change, and are the same on `origin/main` (the local ref; the runner does not fetch).
- The gate files of the job itself that exist on disk are committed too.

The runner logs a wait or a stop once. It does not log it again on each tick, until the reason changes.

## Queue entry

```json
{
  "guard_pid_files": ["~/bci-data/derived/p15-54/run.pid"],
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

## Tests

`tests/test_gpu_queue.py` uses fake jobs (small scripts that exit with a given code). The tests use the CPU only and take a few seconds.
