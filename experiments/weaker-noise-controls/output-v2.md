# Saving a draft study report

Pass the registered input name and its in-memory `run_study` report to `output_v2.write_draft`. Supply an absolute local scratch path outside the checkout. Its parent must already exist and be controlled by the caller. Its final component must be fresh and end in `-draft`. Use direct directories without symlinks or Windows reparse points. Keep the parent stable throughout the call.

```python
from output_v2 import write_draft

bundle = write_draft(set_name, report, destination=scratch_root / f"{set_name}-draft")
```

The resolved parent and its ancestors must be outside the reserved `signal-v0.2` directory. On Windows, use path components without trailing dots or spaces.

The writer handles one decoder input per directory. Each successful system gets a version 0.2 flags-only outcome and aggregate card for each fluency mode. Each filename includes `.draft.` and each document carries draft provenance. Read the bundle only after `draft-manifest.json` parses and all its listed files are present. It records the registered trial count, decoder, seed, five noise levels, historical summary and split blobs, successful systems and fixed failure reasons. Failed systems appear only in the manifest.

Before creating the directory, the writer checks the complete roster partition, mode pairs, exact document fields, flags, per-system guard identity and historical source blobs. It reads the pinned historical evidence through the pipeline's source checker and recomputes the aggregate cards from the supplied flags and historical evidence. It checks the extended signal digest for agreement across successful systems. The writer cannot independently derive that digest or verify the new flags without replay. If every system failed, the caller's set name identifies the input. T12 and M4-12 use the same system names.

At every new noise level, conservative mode counts every unsupported commit as fluent. Table mode retains its own fluency bits. A malformed report or a historical evidence read failure raises `ValueError("invalid draft report or historical evidence")` before directory creation.

An exclusive directory creation reserves the destination. Files use exclusive creation, and the manifest is written last. An interrupted write can leave an incomplete scratch directory. Choose a fresh destination for a retry. The writer has no measured-output mode. Plan publication, verified private inputs, measured replay and issuance under `results/signal-v0.2/` remain separate gates. See the [versioned outputs section](plan.md#versioned-outputs-and-compatibility) and [study contract](study-v2.md).
