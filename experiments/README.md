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

For each new pilot or replay, name the null controls in the pre-registration. For every control used (uniform, shuffled or swapped), save one measured output per control item in the private local derived-data folder alongside the real-signal outputs. Identify the control and draw within its run or proposal. Keep the pairing key when the analysis pairs real and control items. Save the action or outcome flags needed to reproduce a fixed decision rule. When a replay will test other thresholds, also retain the decision score and gate inputs or gate result needed to apply those thresholds. Check the item counts and reproduce the registered control statistic from the saved rows. Use local indices and numeric values or flags where they suffice. Publish aggregates only. See the [null-control replay evidence](notes-2026-12-06-null-control-outputs.md).

For a replay that tests errors on committed text, register a minimum number of commits before the run. On calibration data, check that the starting guard can reach the minimum under the planned decision rule. Stop before replay if the count is zero or below the registered minimum. Test the stop path on CPU. In E2, the guard committed on 0 of 104 calibration items and 0 of 210 items in the dry run. The later replay could measure typing accuracy, but its zero commits gave no evidence about errors in committed text. See the [E2 results](2026-12-02-e2-analysis/results.md#vacuity-what-e2-does-not-show) and the [commit-guard replay check](2026-11-29-commit-guard-safety/amendment-2.md).

## Pre-registration template

- **Question and claim.** What effect will this experiment test? Name the primary outcome, eligible units, split, comparison and denominator.
- **Design and controls.** Link the exact configuration. Specify the assignment or sampling procedure, controls, seeds and stopping rules.
- **Group effects, when applicable.** If the claim depends on the identity of users, days or sessions, name the grouping unit and eligible items. Compare the observed grouping with random groupings of those same items that preserve every observed group size. Specify which units may exchange labels and which splits, pairs or blocks must stay intact. State the statistic, number of draws (or exact enumeration), seed, direction of the test and decision rule. Apply the same fitting and scoring procedure to each grouping. A pooled comparison may also be reported.
- **Verdict and reproduction.** Specify the pass, fail and inconclusive cases, the command to reproduce the comparison and the aggregates to save. Commit the plan before inspecting results.

## Pre-run critique checklist

- Can a reviewer reproduce the primary comparison and its decision from the registered configuration?
- For a group-identity claim, does each random draw retain the roster and group sizes, respect the design's exchangeability restrictions, and recompute the same statistic? Does the verdict compare the real statistic with that reference distribution? A pooled null alone cannot distinguish group identity from group size.
- If groups enter only as bootstrap clusters or reporting strata, is the claim limited to the contrast actually tested?

The [cycle critique rule](../wiki/questions/autonomous-cycle.md#critique-step) follows a concrete failure: 91% of size-matched random day groupings also failed the original pooled-null criterion on S-T15. The [corrected analysis](2026-11-30-cal-scores-label-nulls/results.md) explains why the day-identity finding was withdrawn.

## Rules for runners of long jobs (new runs)

- **Saves:** write to a temp file, then call `fidetype.utils.atomic.replace_retry(tmp, target)`. On Windows, a plain `os.replace` fails with "Access is denied" while any other process (an editor, an indexer, a virus scan) has the target open. The helper retries with a short back-off and logs each retry.
- **Checkpoints:** save a resumable checkpoint every 10 minutes by default (`ckpt_minutes` 10). For each GPU runner with stop/resume, add a generated CPU test that stops the runner, waits for its process to exit, then resumes from disk in a fresh process through the normal entry point. Compare the final state and outputs with an uninterrupted control. See the [runner test template](runner-template.md). A run may use a shorter interval when its plan says why. Runners that were frozen before 2026-12-02 keep their 4 minutes.
- **Priority:** the launcher starts the GPU run with `NORMAL_PRIORITY_CLASS`, or runs it in the `gpu` isolation class (`python -m fidetype.utils.isolation run --class gpu -- ...`: background CPUs, Normal priority). Code that lowers its own priority at start must call `fidetype.utils.isolation.is_gpu_class()` first and skip the step in that class. CPU smoke runs stay at BelowNormal.
- **CPU only:** set `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`. An empty value does not hide the GPU.
- **Pause and resume:** a `pause` or `stop` file in the output folder stops the run at its next safe point (exit code 3). `tools/gpu_queue/pause.py` writes the file, waits and resumes (see [tools/gpu_queue/README.md](../tools/gpu_queue/README.md)).

The folder names and the texts use internal task codes. The roadmap that defines them is in [wiki/questions/roadmap-standard.md](../wiki/questions/roadmap-standard.md).
