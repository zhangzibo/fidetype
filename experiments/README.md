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

The folder names and the texts use internal task codes. The roadmap that defines them is in [wiki/questions/roadmap-standard.md](../wiki/questions/roadmap-standard.md).
