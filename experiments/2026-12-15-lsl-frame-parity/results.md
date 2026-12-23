# Four frame streams did not complete

2026-12-22. The [registered replay](plan.md) at `1ed7b729` required all 816 three-way comparisons to match with zero faults. **The run failed.** All 812 completed comparisons agreed.

| Check | Count |
|---|---:|
| Attempted | 816 |
| Historical batch references matched | 816 |
| Completed three-way comparisons | 812 |
| LSL and local frames agreed | 812 |
| LSL and batch agreed | 812 |
| Local frames and batch agreed in completed comparisons | 812 |
| Incomplete transport | 4 |

The [caller](caller.py) could not verify that the receiver had consumed the expected frames and markers within the fixed polling budget on four attempts. These attempts stopped before the final comparison. The aggregate cannot distinguish a delay from missing or extra events or a counting error. It gives no verdict on decision agreement for those attempts.

The independent check reconciled the final checkpoint, summary and 102 progress records. No trial was retried. The next diagnostic should use generated frames with the original polling budget and separate counts for frames, markers, heartbeats and unread events. Keep it separate from this result.
