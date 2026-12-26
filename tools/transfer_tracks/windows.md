# Session windows for P15-09

The [paired benchmark](README.md) takes two single-pass readers. Bind a fresh
pair for each call using the same frozen plan. Binding checks metadata only.
No file discovery, alignment, sampling-rate conversion or storage is included.

## Generated example

From the repository root, use the single-thread CPU masks in the README and
`.venv\Scripts\python.exe -I -B -` with this input. Each call exercises the
full synthetic benchmark. Only the number of aggregate rows is printed.

```python
import sys
sys.path.insert(0, ".")
from tools.transfer_tracks import tracks, windows
from tools.transfer_tracks.test_transfer_windows import CLEAN, RESEARCH, block, generated, roster

for plan in (CLEAN, RESEARCH):
    train, heldout = windows.readers(plan, roster(plan), block, generated)
    rows = tracks.benchmark(plan, train, heldout)
    print(len(rows))  # 12 clean, 18 research only
```

The fast tests substitute initialization for fitting. Run them with the same
masks and `-I -B -m unittest discover -s tools/transfer_tracks -p test_transfer_windows.py`.

## Caller contract

- Supply an independent tuple of `Session(dataset, split, person, session,
  rate_hz, sample_count)` records. Use built-in strings and nonnegative integer
  ordinals. List generic sessions in source order, then adaptation and test
  sessions in plan order. Omit validation entirely. Use 2000 Hz and the exact
  sample count including any partial tail.
- Each declared generic session contributes every complete window in order
  from zero, including silence. Only the research plan admits other people's
  `generic_train` sessions. Both plans check all target counts, request the
  first 150 adaptation windows across sessions and leave the remaining training
  windows untouched. The benchmark requests all approved test windows after
  fitting. The two readers share one cursor and reject skipped or repeated keys.
- For each EMG key, `read_range(key, start, stop)` returns
  `Block(key, start, samples, events)`. Read exactly the half-open session range
  starting at `8000 * key.index` and ending 8000 samples later. Return a dense,
  finite real NumPy array of shape `(8000, 32)` in original channel order.
  The output has 200 independent 40-sample RMS frames. The benchmark applies
  compression and checks CTC feasibility.
- Events are a tuple of strictly increasing `(session_sample, token)` pairs.
  Use integer positions within the same half-open range and one nonempty string
  per key event. A boundary event belongs to the next window. Exact lowercase
  ASCII letters and space become IDs 1–26 and 27. Other tokens, including
  Backspace, are dropped without changing earlier labels. No event positions
  enter the example.
- Provide a separate implant reader returning a `tracks.Example` for each
  declared implant training key. The caller owns approvals, split provenance,
  synchronization, channel identity, gap detection and event completeness.
  Range checks cannot detect relabeled, padded or omitted upstream content.
  Keep clean and research runs separate. The README's intended-use review
  and all real-input gates remain open.
