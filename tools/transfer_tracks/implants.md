# Implant training sentences for P15-09

This prospective adapter uses generated examples only. A real run still needs
independent review and registration of the cuts, roster and input processing.
The [handwriting boundary failure](../handwriting_track/boundaries.md) remains
open. The extra second in earlier cuts reached other trials' delays, including
validation and excluded trials. Do not reuse or trim those cuts.

## Input contract

Bind a fresh reader for each [benchmark](README.md) call.

```python
source = implants.reader(plan, approved, load_train)
train, heldout = windows.readers(plan, sessions, read_range, source)
rows = tracks.benchmark(plan, train, heldout)
```

Supply an independently frozen tuple of `Trial(key, role, bin_ms, start, stop,
bins)` in plan source order, omitting generic EMG. Each key identifies the
dataset, split, person, session and original trial index. Both split and the
independently assigned role must be `train`. Check Willett block membership and
exclusions against the [E1 split](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md)
and T15 membership against the approved training inventory upstream. No held
loader is required. Use built-in strings and integer ordinals and timings.

The reader checks the full roster before loading. It calls
`load_train(key, start, stop)` once per expected key. Return a
`Sentence(observed, frames, transcript)` with a `Trial` derived from the source
metadata, a dense NumPy matrix and a string. Do not echo the request as evidence.
Use zero-based half-open native bin intervals.

- **Willett.** Supply only the full writing interval from go to sentence end
  within one block, with `bins` independently taken from the stated writing
  length. No delay or added tail. Require 192 channels of nonnegative integer
  counts per 10 ms bin, each at most 2⁵² for exact float64 pair sums. Sum rows
  0 and 1, 2 and 3, and so on. Discard only a final unpaired bin after checking
  the complete input. Restart at each go cue. The reader rejects overlaps among
  supplied writing intervals for the same person and session.
- **T15.** Use the entire training trial from zero to its declared length.
  Preserve all 512 finite real features per 20 ms bin, including signed values.
  Both sources retain original channel order and units. The benchmark applies
  signed log compression once.
- **Transcripts.** Convert Willett `>` to a space. Keep only exact lowercase
  ASCII letters and literal spaces in order, including repeats, as IDs 1–26
  and 27. Drop all other characters, including uppercase, punctuation and
  pause cues. Reject empty targets and impossible CTC alignments.

The caller must verify provenance, timestamps, scale and separation from **all**
other trials and delays, including omitted roles. Matching metadata cannot
authenticate a relabeled trial or prove completeness. Keep the clean and
research lanes separate. The research intended-use review is still required.

## Generated checks

Use the README's single-thread CPU masks and `.venv\Scripts\python.exe -I -B`.
Run `-m unittest discover -s tools/transfer_tracks -p test_transfer_implants.py`
for fast checks with fitting stubbed in the integration test. For both full
generated benchmarks, pass `-` and the following input from the repository root.

```python
import sys
sys.path.insert(0, ".")
from tools.transfer_tracks.test_transfer_implants import CLEAN, RESEARCH, generated_run

for plan in (CLEAN, RESEARCH):
    print(generated_run(plan))  # aggregate row count only
```
