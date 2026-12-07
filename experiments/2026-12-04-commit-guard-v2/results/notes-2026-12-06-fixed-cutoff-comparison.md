# T12 and fixed-decoder T15 at the 0.99 cutoff

On T12, 6 of 117 eligible validation candidates were wrong (5.13%). Across the pool, 17 of 127 were wrong (13.39%). Most pool errors occurred in phase C. On T15, only 16 candidates reached the same cutoff across the check block and phase C. [Earlier analysis specifying 0.99](notes-2026-12-06-t12-error-analysis.md)

| Participant and session role | Items | Eligible | Wrong | Wrong / eligible |
|---|---:|---:|---:|---:|
| T12 check block, validation | 800 | 117 | 6 | 5.13% |
| T12 check block, first 5 pool items per session | 100 | 15 | 1 | 6.67% |
| T12 phase C, last 35 pool items per session | 700 | 112 | 16 | 14.29% |
| T15 fixed decoder, check block | 1,620 | 3 | 0 | 0/3 |
| T15 fixed decoder, phase C | 4,495 | 13 | 0 | 0/13 |

Each item counts once, including items from uncertified sessions. Eligibility requires the frozen guard’s text and risk gate to pass and its finite first-word score to be at least 0.99, before session certification or alarms. Both decoders use the registered loss: the first word must match for a multiword prediction, and a one-word prediction must match the full reference. T12 scores were recomputed on CPU from the pinned cached streams. All 700 phase-C scores and risks matched the saved replay. The T15 counts use the saved F-U1 decisions. Both fixed-decoder seeds agreed within each participant and were counted once. [Scoring rules](../cg2.py) · [T12 replay](../t12_replay.py)

The higher T12 pool error rate is descriptive. Validation trials informed decoder selection, and the later pool trials also occupy a different recording block from validation. Only 15 early pool candidates qualified, limiting the within-pool comparison. The T15 rows match the roles of check block and phase C, but their source partitions differ from T12’s. With just 3 and 13 eligible T15 candidates, zero observed errors gives little basis for attributing the difference to score transfer. These candidate counts do not revise the registered T12 **T-F** or T15 core **P** verdicts. [T12 result](t12.json) · [T15 result](results.json)
