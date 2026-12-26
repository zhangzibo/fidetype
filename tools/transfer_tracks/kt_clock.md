# KT-sEMG clock for the clean transfer lane

The [paired benchmark](README.md) uses complete four-second windows from the
first EMG row, including silence. The [SDK](../../src/fidetype/adapters/kt_semg.py)
describes the two source clocks. This adapter takes already parsed inputs in
memory. It performs no file discovery, burst segmentation or key-centred cropping.

## Bind once per benchmark

```python
from tools.transfer_tracks import kt_clock, tracks

train, heldout = kt_clock.readers(plan, pins, load_clock, load_span, implants)
rows = tracks.benchmark(plan, train, heldout)
```

1. Supply independent, immutable `Pin(session, source_sha256, clock_sha256)`
   records as a tuple in [session order](windows.md). Use a distinct, externally
   verified source digest per run covering original samples, keys and start
   metadata. Keep pins private. Reject shared sources across roles.
2. On a session's first request, `load_clock(session)` returns a `Clock` with
   the observed session and source digest, naive local start, signed whole-hour
   UTC offset, first and last Unix microseconds of **all** key presses, and
   a tuple of per-window digests. Only the first 150 adaptation windows across
   sessions and all complete test windows need window digests. An independent
   verifier uses `span_digest` and then `clock_digest` to freeze the ordered
   evidence, including role, person, session, sample count, clock and rate.
   Never derive trusted pins from the candidate during replay.
3. `load_span(key, start, stop, lo_us, hi_us)` supplies a `Span` with the
   observed key, session-relative start row, original 8,000 × 32 sample
   matrix, and ordered tuple of `(unix_us, character)` pairs. Both intervals
   are half-open. Return only the requested range. The digest binds dtype,
   shape, C-order bytes, identity, start and events. Test clocks and spans
   stay unopened until the benchmark requests test input after fitting.

Use exact built-in integer microseconds derived from verified decimal source
units. Never round-trip through floating Unix seconds. The adapter considers
UTC−12 through UTC+14 as in the SDK. Exactly one offset must place both
extrema inside the recording and match the pin. The UTC origin is local
epoch microseconds minus the signed offset in microseconds. Each press maps
to `(unix_us - origin_us) // 500`. Row 8,000 starts the next window.
Out-of-order presses, collisions even on ignored characters, overlap between
opened sessions and missing endpoints in a requested span stop replay.

[Window readers](windows.py) retain exact lowercase letters and space, drop
other characters without rewriting prior labels, and compute 40-row RMS.
Only frames and label IDs reach the model. No timing features or margins.

## Limits and generated check

The caller must verify source identity, channel order, sample continuity,
time units and precision, event completeness including split Enter records,
and whether fixed offset and drift assumptions are defensible. The printed
EMG time column loses precision. Use row order. Avoid SDK helpers that sort,
deduplicate or silently drop records. Missing or out-of-run events require
upstream review. This mapping cannot recover them.

[KT-sEMG](../../wiki/entities/kt-semg-dataset.md) is copyright 2021 Nokia,
CC BY 4.0. Real use requires independent review, attribution, approved
chronological splits and source permissions. Reserved runs remain closed.
No cross-user claim follows from this single-typist lane.

With the README's CPU masks, run `.venv\Scripts\python.exe -I -B -m unittest
discover -s tools/transfer_tracks -p test_transfer_kt_clock.py` for generated
checks. For the full clean synthetic fit, use the same interpreter with
`-I -B -` from the repository root and print the row count only.

```python
import sys
sys.path.insert(0, ".")
from tools.transfer_tracks.test_transfer_kt_clock import generated_run
print(generated_run())
```
