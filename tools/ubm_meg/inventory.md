# Full SpanishBCBL inventory for the frozen front end

## Event counts, 2027-01-02

The owner approved a local, read-only comparison of event records on the
eight blocks where the schedule exceeds the index. The smaller cohort
is part of this set. Do not add the two rows together.

| Scope | Scheduled | Empty records without a trigger | Cached | Paired keys |
|---|---:|---:|---:|---:|
| All affected blocks | 528 | 15 | 513 | 21,848 |
| Three in the personalization cohort | 198 | 5 | 193 | 7,837 |

For each affected block, the original log bytes matched the local inventory
digest. We compared the logged trial positions with the ordered cached
segments and counted keys at each position. All 15 omitted positions
had a fieldless MATLAB structure and no key trigger. The SDK pairs only
the common prefix of press and trigger lists. These positions contribute
zero paired keys. All retained positions, practice flags and per-position
counts agreed. Independent review reproduced the totals.

The [count diagnostic](event_counts.py) checks that a fieldless scalar has
no triggers before treating it as empty in a temporary view. The original
records and strict full-inventory verifier stay unchanged. This explains
the count differences only. It does not establish signal alignment, key
identity, custody or permission to fit a model. Keep the cohort fixed.
The missing publication trace below is separate. No signal arrays, model
outputs or training were needed.

## Earlier header review

**Nine of 80 indexed blocks needed additional evidence before sizing.**
The [draft protocol](protocol.md) requires the full roster. Dropping the
nine would change the comparison. This December 25 check used headers,
inventory records and file sizes only. It read no signal arrays, trial
payloads, sentence text or test outcomes.

| Completion trace | Schedule count agrees | Schedule exceeds cached count |
|---|---:|---:|
| Matches | 71 | 8 |
| Missing | 1 | 0 |

The schedules contain 5,280 entries. The index contains 5,265 segments.
The 23 recording codes map to 19 people. Every index row agrees with the
SDK mapping and original log assignment. All 222 distinct recording parts
and logs in these rows matched the inventory sizes. This check cannot
authenticate the bytes or establish alignment. Separately, 57 blocks
report a key match fraction of one. The remaining 23 stay in the inventory.
A partial match alone does not imply a missing completion record.

## Why one trace is missing

The [original report](../../experiments/2026-11-08-m1a-data/results.md)
at `d327596e` describes a block produced by a separate test run with
the same configuration version. The block without a completion trace
matches that report. It has 66 segments, full key matching and the only
header without a peak memory field.

The [launcher](../data/preprocess_spanishbcbl.py) skips cached blocks.
All six starts in the main log list this block as cached. None records
its completion. The three nonempty preprocessing console captures also
report a cache hit and no completion. These captures may repeat the
same launches. The report explains the gap but draws on the same cache,
so it cannot independently establish the block's origin.

## Reproduction

At revision `c263ec5e`, use the [metadata readers](../meg_personalization/cohort.py)
on the original v1 cache. Keep every row returned by `index_cache`. Do
not apply the smaller personalization cohort filter. For each row:

1. Check the SDK participant mapping, recording, continuation files,
   session directory and original log against `inventory`. Compare each
   file size with the inventory. Require no log reassignment.
2. Look up the recording key in `history`. Check the default build version,
   queued file, destination from session one block one, start, segment
   count, reported key match fraction and reassignment flag. Round the
   fraction to four decimals as in the [writer](../data/preprocess_spanishbcbl.py).
3. Compare `mat_counts` on the original log with the indexed segment
   count. This uses the schedule scalar and cell dimensions. It cannot
   determine which trials actually produced keys.

Recover independent publication evidence for the missing trace. Reconcile
the eight count differences against authorized event records before
release. The [SDK](../../src/fidetype/data/preprocess.py) omits trials
without keys, but these counts do not establish the cause. Even the 71
matching rows still need independent content pins, channel and clock
checks, trigger alignment and separate role manifests.
