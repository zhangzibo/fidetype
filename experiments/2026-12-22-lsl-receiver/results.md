# All 816 frame comparisons matched on the bounded receiver

2026-12-23. **Pass** on the full frozen manifest. The [registration](plan.md) and caller at `b376d9ec` preceded this run. The [earlier failure](../2026-12-15-lsl-frame-parity/results.md) remains in the record. This separate comparison used all 816 trials across 14 sessions. It did not select or retry the four incomplete trials.

## What changed

After a partial numeric read, the receiver collects available frames up to the original capacity and deadline. It requests no further wait. Marker handling and the poll budget stayed fixed. Across 6,092 additional zero-time reads the receiver collected 5,562 frames. The trial streams used fresh decodes and the original frozen guard.

| Check | Result |
|---|---:|
| Historical batch reference matches | 816/816 |
| Completed comparisons | 816/816 |
| Local LSL versus in-process frames | 816/816 |
| Local LSL versus batch | 816/816 |
| In-process frames versus batch | 816/816 |
| Frames received / sent | 161,503 / 161,503 |
| Markers received / sent | 816 / 816 |
| Polls executed / budget | 26,112 / 26,112 |
| Empty inlet tails | 1,632 / 1,632 |
| Heartbeats and faults | 0 |

Independent review verified the final checkpoint checksum, summary, terminal log and all 102 progress records. It did not reprocess the private inputs. Only aggregates appear here.

## Limits

This was a local Windows replay on one host. The result establishes agreement in this run. It does not explain the four earlier failures or establish a change in failure probability. The bounded receiver is an experiment caller. The SDK default remains unchanged.
