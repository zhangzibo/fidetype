# Review desk

Practice checking four packing slips at a time. The assistant suggests what to review. You decide whether the quantities match. No order is sent or changed.

## Open the desk

From a checkout with Fidetype installed, choose a new local HTML filename.

```powershell
python -I -B apps/ghost-assistant/app.py --output "$env:TEMP/review-desk.html"
```

Open the file in a browser. It works offline. To make another set, change the filename and add `--seed 42`. The command refuses to overwrite an existing file.

Compare the requested and packed quantities. Flag a mismatch only when the numbers differ. The adaptive queue uses generated signals. The fixed queue uses positions 3, 8, 13 and 18. Both ask for four decisions from the same 20 slips. Switching queues can show you the same order twice, so a repeat is useful for practice but cannot establish that the assistant improved performance.

## What changes

- With good signals, the four highest error estimates determine which slips enter the review queue. The four selected slips stay in their original order. You still need to check each one.
- A low attention estimate can offer a break. A memory cue can bring back an earlier slip as context. Neither cue adds an extra decision.
- The desk adjusts its level of detail within the session. It does not save a personal profile.

## What stays local

The generator writes one self-contained file with fictional orders and suggested checks. It includes no sensor traces, model weights or participant records. The page sends no requests and the session ends when you reload it. Anyone who has the file can read the fictional examples.

The [review policy](../../src/fidetype/ghost/io/assistant.py) also accepts batches of derived state events. Use a trusted host to group exactly 20 completed items. For zero-based index `i`, bind a single report per state to the logical replay interval `i ≤ t0 < t1 ≤ t_emit < i+1`, with `t0 = i`. Use exactly the provenance fields `marker="review_item"`, `item=str(i)` and `quality="good"`. Only use a good-quality tag after independent validation. Keep sources as a tuple and provenance as a dictionary.

```python
from fidetype.ghost.io.assistant import plan

# No usable reports. Both modes fall back to scheduled checks.
windows = [() for _ in range(20)]
assert plan(windows, adaptive=True) == plan(windows, adaptive=False)
```

The policy ignores duplicate or abstained reports of a state. It fills any remaining slots from the schedule. Its rankings apply to completed batches. They cannot authorize an action or measure a person's attention in real time.

## Evaluate selection on recordings

The [registered replay](../../tools/ghost/assistant_plan.md) is separate from practice. It uses [public cursor recordings](https://doi.org/10.5281/zenodo.6415455) and the same review policy. It never sends feedback to the people in the recordings. A hit means a flagged trial had a recorded cursor rotation. It does not imply that a person noticed or corrected the mistake.

To reproduce the comparison, use the [upstream acquisition instructions](../../wiki/entities/iwane-2023-errp-multisession.md) and a checkout with NumPy, SciPy, MNE and Fidetype installed. Set `FIDETYPE_BCI_DATA` to the local data root and choose a fresh private output name. Run from the repository root.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
python -I -B tools/ghost/assistant_study.py --output review-repeat
```

The command checks the [source lock](../../tools/ghost/assistant_lock.json) and input inventory. Read `derived/ghost-assistant/review-repeat/aggregate.json` under the data root. Keep the report local. Compare the number of errors flagged under `arms.G.hits` and `arms.fixed.hits`. Both arms spend four reviews per batch. Check `withheld` before reading a comparison. A suppressed result has no verdict. The replay measures selection only. It does not evaluate the effects of interruptions, reminders or coaching.
