> **Research records. Not needed to use Fidetype.** To use Fidetype, start at the [README](../README.md). For a plain summary of the results, read [RESEARCH.md](../RESEARCH.md).

# Experiments

Each folder is one experiment run, named `YYYY-MM-DD-<task>-<short-name>`. A folder usually holds:

| File | What it is |
|---|---|
| `plan.md` (and often `config.json`) | The pre-registration: the question, the rules and the pass criteria, committed before any result |
| `results.md` | The results and the verdict, including negative results |
| `results/` | Aggregate result files (JSON). No raw recordings, no participant data and no weights |
| `*.py` | The code that ran the experiment |

A runner that uses the GPU writes `viewer.json` once in its output folder before the training starts (`tools/live_view/register.py`). Then the local live training viewer shows the run. See [tools/live_view/README.md](../tools/live_view/README.md).

Rules for runners of long jobs (new runs):

- **Saves:** write to a temp file, then call `fidetype.utils.atomic.replace_retry(tmp, target)`. On Windows, a plain `os.replace` fails with "Access is denied" while any other process (an editor, an indexer, a virus scan) has the target open. The helper retries with a short back-off and logs each retry.
- **Checkpoints:** save a resumable checkpoint every 10 minutes by default (`ckpt_minutes` 10), and add a CPU test that stops a run after a checkpoint and resumes it to the same result. A run may use a shorter interval when its plan says why. Runners that were frozen before 2026-12-02 keep their 4 minutes.
- **Priority:** the launcher starts the GPU run with `NORMAL_PRIORITY_CLASS`, or runs it in the `gpu` isolation class (`python -m fidetype.utils.isolation run --class gpu -- ...`: background CPUs, Normal priority). Code that lowers its own priority at start must call `fidetype.utils.isolation.is_gpu_class()` first and skip the step in that class. CPU smoke runs stay at BelowNormal.
- **CPU only:** set `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`. An empty value does not hide the GPU.
- **Pause and resume:** a `pause` or `stop` file in the output folder stops the run at its next safe point (exit code 3). `tools/gpu_queue/pause.py` writes the file, waits and resumes (see [tools/gpu_queue/README.md](../tools/gpu_queue/README.md)).

The folder names and the texts use internal task codes. The roadmap that defines them is in [wiki/questions/roadmap-standard.md](../wiki/questions/roadmap-standard.md).
