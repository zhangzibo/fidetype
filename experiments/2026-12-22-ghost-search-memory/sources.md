# Search scene acquisition

[Study plan](prereg.md) · [Acquisition code](fetch.py) · [Inventory SHA-256](inventory.sha256)

## Source and event definition

Use the encoding part of [OpenNeuro ds005189](https://openneuro.org/datasets/ds005189)
under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The
[public S3 listing](https://s3.amazonaws.com/openneuro.org/?list-type=2&prefix=ds005189/)
provides the object identities. The inventory digest fixes the selection
even if the current listing later changes.

The [OSF task script](https://files.us.osf.io/v1/resources/esr5q/providers/osfstorage/6655290cd835c41fda4cddd7)
in the [study project](https://osf.io/esr5q/) defines the markers. Its
SHA-256 is `276d58dfed1a45bb764c8cc0bea01b125e1ffb9c4ba2450e981734a0d100511e`.
Lines 108–114 send 10 after the Search scene flip. Lines 151–158 send
20 for Memorization. Recognition uses different codes. The task order
varies. Check the two chronological blocks against the Encode table's
task names, task numbers and trial counters when present. Do not infer
order from a filename or an identifier.

The structural check found 29 recordings with 50 onsets per task and
one with 55 per task. Exclude that entire recording by marker count
before opening behavior. The extra five per task are consistent with
practice, but their identity is uncertain. Never trim, relabel or use
recognition outcomes to select events. Stop if the roster or pattern
changes. In every included recording use all 50 Search scene onsets in
order. The study runner separately verifies the target and fixation joins.

## Acquisition gates

The untruncated listing must yield exactly 30 complete sets of one
`.vhdr`, one `.vmrk`, one `.eeg`, one `Encode_beh.tsv` and one
`Test_beh.tsv`. Sort the 150 triples of full key, integer size and ETag
lexicographically, retaining the ETag's double quotes. Serialize the
array with Python `json.dumps(rows, separators=(",", ":")).encode()`,
without a trailing newline. Require SHA-256
`7091b9a28ec7dea3dde7cb981b5ccbac5b823bad7ab5fedc4978fce2b2107708`.
Keep the actual listing private.

1. Verify both BrainVision metadata files for all 30 recordings.
   Require linked filenames, one segment, 62 distinct channels, 1,000 Hz,
   multiplexed little-endian float32 and 1 µV per unit. Require each task
   to form one block of scene markers. Lock eligibility by counts.
2. Cache both behavioral files for all 30 recordings. Check encoding
   order only for the 29 selected recordings. Acquisition treats the
   recognition table as opaque bytes.
3. For each selected marker subtract one from its one-based sample position
   to obtain `s`. Fetch the half-open sample interval [s − 1000, s + 2500).
   The inclusive HTTP byte range runs from `248*(s-1000)` through
   `248*(s+2500)-1`. Require 868,000 bytes per window. Send no full EEG
   requests. This gives 1,450 ranges totaling 1,258,600,000 bytes.
4. Use two download threads, HTTPS and `If-Match`. Require the exact
   ETag, byte length and identity encoding. Accept a range only with
   HTTP 206 and the exact `Content-Range`, including source length.
   Verify complete small objects against their single-part MD5 ETags.
   For partial EEG, the server's object identity and range headers bind
   the response. A local SHA-256 detects subsequent changes. It cannot
   independently verify unseen bytes in the full recording.

## Commands and private cache

Use the CPU environment with NumPy and Requests. The `inventory` command
only checks the remote listing in memory. Run `fetch` only after independent
review and commit of both the registration and implementation.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-search-memory/fetch.py inventory
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-search-memory/fetch.py fetch
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-search-memory/fetch.py verify
```

Set `FIDETYPE_BCI_DATA` to the existing private data root if it differs
from the default `bci-data` under the home directory. All downloads stay
under `<bci-data>/raw/ghost-search-memory/`. Keep this directory private,
including the manifest, filenames and receipts. Run one writer at a time.
Repeat `fetch` to resume. It checks completed files and retries missing
ones. Incomplete writes use a separate temporary file. Stop for review
on any conflicting receipt, source or file. No automatic substitution.

Each file has a receipt binding its source triple, byte interval and
SHA-256. The completion receipt binds all 1,570 receipt digests, the
manifest digest and the LF-normalized acquisition code hash. Both
`verify` and `fetch.records(base)` are offline and verify the complete
cache before use. This assumes trusted local receipt storage.

## Reader contract

Pass the data root as `base`. The iterator yields 29 tuples in sorted
source roster order. Each tuple is
`(enc_tsv_path, test_tsv_path, channels, epochs)`. The paths are private
`Path` objects. Channel names follow the header. Epochs have shape
`(50, 62, 3500)` in chronological Search order, native float32 µV, with
the trigger at sample index 1000. The reader only transposes interleaved
samples. It applies no referencing, filtering, alignment adjustment or
feature extraction. A fixed window can extend past the response or scene
offset. Keep the study's interpretation limits.
