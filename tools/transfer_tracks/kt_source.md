# KT training window audit

[Source reader](kt_source.py) for the [clean lane](README.md). Generated checks
only. No authorization, file discovery, training or evaluation. KT-sEMG v1.1
is copyright 2021 Nokia, CC BY 4.0.

## Minimum evidence

For a **count and time check** an independent custodian can provide one
authenticated row per cleared training run. Bind the run and source identity,
training role, current exclusions, exact sample count including the tail,
verified 2 kHz continuous sampling from row zero, and UTC start in integer
microseconds. Require a verified channel order before treating the count as
usable. Keep the roster private. The last training end must be at or before
an independently authorized later boundary to establish separation. A cutoff
alone cannot establish that a later evaluation is eligible.

For a **source check** this reader additionally needs permission to read and
hash each cleared training triple (original TSV-formatted CSV, key log and
local start file). The count-only permission does not grant that access.
Require independent confirmation of channel identity, complete key-downs,
decimal Unix seconds, offset, drift and continuity. Row order provides the
sample clock. The printed Time column cannot prove continuity. Reject a
repeated 16-name header even when its bytes are authenticated. Do not infer
electrode positions, rename columns or silently drop affected runs.

## Private caller contract

1. Use only an independently approved subset of the [training candidates](../e1_c2/kt_split.py)
   (1–13, 17, 18, 20). Coordinate holds with the [whole-run draft](../causal_emg/kt-plan.md)
   and calibration work. Exclude the full guard pool, SDK calibration and test,
   audit holds and any other reserved runs. There is no automatic holdout.
2. Freeze an ordered tuple of `Run` records with role `personal_train`,
   explicit clearance and continuity, signed whole-hour offset and SHA-256
   of each original part. Supply `channels` as 32 distinct ordered names,
   `reserved` as a tuple of additional excluded run numbers and `cutoff_us`
   as the exclusive UTC boundary or `None` for training chronology alone.
   Obtain `digest(runs, channels=channels, reserved=reserved, cutoff_us=cutoff_us)`
   from an independent verifier. Never use the candidate as its own authority.
3. Call `inspect(runs, open_part, channels=channels, reserved=reserved,
   cutoff_us=cutoff_us, expected_sha256=pin)`. The callback receives only an
   authorized run number and `_ts.txt`, `_keys.txt` or `.csv`. Return a binary
   stream context manager bound to that exact original. No directory scan.
   Errors abort the roster. Keep individual clocks, identities and hashes local.
4. Read `result.complete` and `result.adapt`. Compare the sum of per-run
   floors of rows / 8,000 with 150. All runs, including those beyond window
   150, must be chronological and disjoint through their final partial rows.
   A short total is a shortfall. Never pool tails or substitute another run.

For a separately authorized replay, `retain=True` keeps only the first 150
complete training windows in memory. Route only training requests from
[kt_clock.readers](kt_clock.md) to `result.load_clock` and `result.load_span`.
Person 0 and session ordinals start at zero. The source digest is SHA-256 of
compact ASCII JSON `["kt-files-v1",csv_sha256,keys_sha256,start_sha256]`
followed by LF. Span samples are little-endian float32 in header order.
Use independent source and clock pins. Test access remains separate.

Run the generated checks with the README CPU masks and
`.venv\Scripts\python.exe -I -B -m unittest discover -s tools/transfer_tracks -p test_transfer_kt_source.py`.
